"""Repack existing UV0 grid charts without changing any mesh topology."""

from collections import defaultdict
from fnmatch import fnmatchcase
import zlib

import numpy as np

from texture_metrics import quantiles
from texture_paint import filter_chart, pack, surface_paint


def source_grid(pixels, grid, size, pad):
    """Return top-left tile IDs and chart-local coordinates for each UV loop."""
    grid = np.asarray(grid, dtype=np.int32)
    if np.any(np.mod(size, grid)):
        raise ValueError("Grid must divide the source dimensions")
    cell = size // grid
    scale = cell - 2 * pad - 1
    if np.any(scale < 2):
        raise ValueError("Requested padding consumes a grid cell")
    index = np.floor(pixels / cell).astype(np.int32)
    origin = index * cell + pad + 0.5
    uv = (pixels - origin) / scale
    if (
        not np.isfinite(uv).all()
        or np.any(index < 0)
        or np.any(index >= grid)
        or np.min(pixels - origin) < -0.003
        or np.max(pixels - origin - scale) > 0.003
    ):
        raise ValueError("UV outside the chart interior. Check the grid, inner padding and repeats")
    return index[..., 1] * grid[0] + index[..., 0], uv


def zone_for(zones, mesh, key, shape):
    for i, z in enumerate(zones):
        if z.get("shape", shape) != shape:
            continue
        if ("tiles" not in z or key in z["tiles"]) and fnmatchcase(
            mesh.casefold(), z.get("mesh", "*").casefold()
        ):
            return i
    return -1


def seed_for(text):
    return zlib.crc32(text.encode("utf8"))


def spans(xyz, uv):
    # World dimensions of a complete normalized chart inferred from a clipped triangle.
    p, q = xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0]
    a, b = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    det = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])
    safe = np.where(det > 1e-10, det, np.inf)
    dx = np.linalg.norm(p * b[:, 1, None] - q * a[:, 1, None], axis=1) / safe
    dy = np.linalg.norm(q * a[:, 0, None] - p * b[:, 0, None], axis=1) / safe
    area = np.linalg.norm(np.cross(p, q), axis=1) * 0.5
    return np.column_stack((dx, dy, area))


class Layout:
    def __init__(self, rule, size):
        self.rule = rule
        self.size = np.array(size)
        self.zones = rule.get("zones", [])
        self.grid = rule["grid"]
        self.cell = self.size // self.grid
        self.inner = rule["inner_pad"]
        self.padding = rule.get("padding", 4)
        self.parts = defaultdict(list)
        self.bindings = defaultdict(list)
        self.subjects = defaultdict(set)
        self.faces = 0

    def insert(self, mesh, xyz, uv, loops, polygons):
        pixel = uv.astype(np.float64).copy()
        pixel[..., 1] = 1 - pixel[..., 1]
        pixel *= self.size
        tile, local = source_grid(pixel, self.grid, self.size, self.inner)
        if np.any(tile != tile[:, 0, None]):
            raise ValueError("Face crosses a chart boundary on " + mesh)
        ids, first, inverse = np.unique(loops.ravel(), return_index=True, return_inverse=True)
        original = local.reshape(-1, 2)[first]
        grouping = np.full(len(ids), -1, np.int64)
        p = np.asarray(polygons, np.int64)
        ids_by_tile = tile[:, 0]
        chart_scales = None
        if any(z.get("trim") for z in self.zones):
            # Collapse each polygon's triangulation to a single UV scale.
            tri = spans(xyz, local)
            owner = np.unique(p, return_inverse=True)[1].ravel()
            area = np.bincount(owner, weights=tri[:, 2])
            dims = np.column_stack(
                [
                    np.bincount(owner, weights=tri[:, k] * tri[:, 2]) / np.maximum(area, 1e-12)
                    for k in (0, 1)
                ]
            )
            chart_scales = dims[owner[first // 3]]
        if any("shape" in z for z in self.zones):
            # Use one orientation per polygon even on concave or triangulated panels.
            axes = spans(xyz, local)
            _, owners = np.unique(p, return_inverse=True)
            signed = (axes[:, 0] - axes[:, 1]) * axes[:, 2]
            tall = np.bincount(owners.ravel(), weights=signed)[owners.ravel()] < 0
            ids_by_tile = ids_by_tile + np.prod(self.grid) * tall
        for k in np.unique(ids_by_tile):
            key = int(k % np.prod(self.grid))
            select = ids_by_tile == k
            shape = "portrait" if k != key else "landscape"
            ix = zone_for(self.zones, mesh, key, shape)
            zone = self.zones[ix] if ix >= 0 else {}
            count = zone.get("versions", 1)
            variants = np.zeros(len(p), np.int64)
            if count > 1:
                # Choose once per complete face. Do not split a painting across tessellation.
                tri_coords = local[select]
                faces, tri_id = np.unique(p[select], return_inverse=True)
                tri_id = tri_id.ravel()
                lo = np.full((len(faces), 2), np.inf)
                hi = -lo.copy()
                np.minimum.at(lo, tri_id, tri_coords.min(axis=1))
                np.maximum.at(hi, tri_id, tri_coords.max(axis=1))
                whole = np.all(hi - lo > 0.985, axis=1)
                codes = (faces * 2654435761 + seed_for(mesh)) % 4294967296
                codes = (codes ^ (codes >> 16)) % count
                variants[select] = np.where(whole, codes, 0)[tri_id]
            for version in np.unique(variants[select]):
                mask = select & (variants == version)
                chart = (key, ix, int(version))
                self.subjects[chart].add(mesh)
                self.parts[chart].append(spans(xyz[mask], local[mask]))
                ids_in_chart = np.unique(inverse.reshape(-1, 3)[mask])
                if np.any(grouping[ids_in_chart] >= 0):
                    raise ValueError("A UV loop belongs to more than one chart")
                grouping[ids_in_chart] = 1
                lengths = chart_scales[ids_in_chart] if zone.get("trim") else None
                self.bindings[mesh].append(
                    (chart, ids[ids_in_chart], original[ids_in_chart], lengths)
                )
        if np.any(grouping < 0):
            raise ValueError("Unmapped UV loops")
        self.faces += len(np.unique(polygons))

    def plan(self):
        if not self.parts:
            raise ValueError("No active grid charts")
        source = self.cell - 2 * self.inner
        dimensions = {}
        minimum = {}
        self.notes = {}
        for key, groups in self.parts.items():
            idx, iz, ver = key
            z = self.zones[iz] if iz >= 0 else {}
            data = np.concatenate(groups)
            good = data.min(axis=1) > 1e-10
            px = z.get("px_m", self.rule.get("px_m", 120))
            floor = z.get("min_size", np.minimum(source, 24))
            if np.any(floor > source):
                raise ValueError("Cannot enlarge an undersized source chart")
            if good.any():
                dx, dy, w = data[good].T
                span = np.array([quantiles(val, w, [0.60])[0] for val in (dx, dy)])
                if self.rule.get("floor_px_m"):
                    protected = np.ceil(span * self.rule["floor_px_m"]) + 1
                    floor = np.maximum(floor, np.minimum(protected, source)).astype(int)
                size = np.maximum(np.ceil(span * px) + 1, floor)
                size = np.minimum(source, np.ceil(size / 4) * 4)
            else:
                size = np.minimum(source, np.maximum(floor, [32, 32]))
            dimensions[key] = tuple(map(int, size))
            minimum[key] = np.asarray(floor)
            self.notes[key] = dict(
                tile=idx,
                zone=iz,
                version=ver,
                mesh_count=len(self.subjects[key]),
                target_px_m=px,
                minimum=list(map(int, floor)),
                paint=z.get("paint"),
                area_m2=round(float(data[:, 2].sum()), 5),
            )
        budget = self.rule.get("max_side", 2048)
        for pct in range(100, -1, -4):
            proposed = {
                key: tuple(map(int, np.maximum(minimum[key], np.ceil(np.asarray(wh) * pct / 100))))
                for key, wh in dimensions.items()
            }
            try:
                self.width, self.height, positions = pack(proposed, budget, self.padding)
                if self.width * self.height > min(
                    int(np.prod(self.size)), self.rule.get("max_texels", budget**2)
                ):
                    raise ValueError("Repacking would grow this page")
            except ValueError:
                if pct == 0:
                    raise ValueError(
                        "Minimum chart sizes do not fit the page cap or original pixel budget"
                    )
                continue
            for key, value in dimensions.items():
                self.notes[key]["requested"] = list(value)
            self.ratio = pct / 100
            dimensions = proposed
            break
        for key, wh in dimensions.items():
            self.notes[key]["rect"] = [*positions[key], *wh]
        return list(self.notes.values())

    def uv_changes(self, mesh):
        records = self.bindings[mesh]
        ids = []
        values = []
        maximum = 0
        for key, loops, local, scale in records:
            note = self.notes[key]
            rect = np.array(note["rect"])
            if scale is not None:
                # Trim plates take a centered strip. Printed artwork always retains its full panel.
                ratio = np.where(
                    scale > 1e-8,
                    np.clip(scale * note["target_px_m"], 2, rect[2:] - 1) / (rect[2:] - 1),
                    1.0,
                )
                note["trimmed_loops"] = note.get("trimmed_loops", 0) + int(
                    (ratio < 1).any(axis=1).sum()
                )
                local = (local - 0.5) * ratio + 0.5
            shape = np.array([self.width, self.height])
            pixels = rect[:2] + 0.5 + local * (rect[2:] - 1)
            coords = pixels / shape
            coords[:, 1] = 1 - coords[:, 1]
            coords = coords.astype(np.float32)
            check = coords.astype(np.float64)
            check[:, 1] = 1 - check[:, 1]
            back = (check * shape - rect[:2] - 0.5) / (rect[2:] - 1)
            maximum = max(
                maximum, float(np.max(np.abs(local - back) * (self.cell - 2 * self.inner - 1)))
            )
            values.append(coords)
            ids.append(loops)
        if maximum > 0.02:
            raise ValueError("Excessive chart coordinate drift on " + mesh)
        return np.concatenate(ids), np.concatenate(values), maximum

    def render(self, rgb, paints, default):
        output = np.zeros((self.height, self.width, 3), np.uint8)
        pad = self.padding
        cols = self.grid[0]
        dx, dy = self.cell
        border = self.inner
        for key, note in self.notes.items():
            tile = key[0]
            u, v = (tile % cols) * dx, (tile // cols) * dy
            original = rgb[v + border : v + dy - border, u + border : u + dx - border]
            x, y, w, h = note["rect"]
            style = paints.get(note["paint"] or default)
            painting = surface_paint(original, style, seed_for(str(key)))
            data = filter_chart(painting, w, h)
            output[y - pad : y + h + pad, x - pad : x + w + pad] = np.pad(
                data, ((pad, pad), (pad, pad), (0, 0)), mode="edge"
            )
        return output
