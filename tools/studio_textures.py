"""Inspect bound UV0 surfaces in Blender. Never measure a whole atlas as one facade."""

from collections import Counter, defaultdict
from pathlib import Path

import bpy
import numpy as np

from contract import parse

from evidence import save, digest
from studio_color import binding, fmatch, image_bytes, image_hash
from texture_metrics import footprint, coverage, colors, paint_samples, assess


def read_buffer(seq, key, width, dtype):
    data = np.empty(len(seq) * width, dtype)
    if len(seq):
        seq.foreach_get(key, data)
    return data.reshape(-1, width)


def geometry(o, scale, transform=None):
    m = o.data
    tris = m.loop_triangles
    v = read_buffer(m.vertices, "co", 3, np.float32)
    if transform is None:
        transform = np.array(o.matrix_world.to_3x3(), dtype=np.float64)
    points = v @ (transform * scale).T
    xyz = points[read_buffer(tris, "vertices", 3, np.int32)]
    uv = read_buffer(m.uv_layers[0].uv, "vector", 2, np.float32)
    coords = uv[read_buffer(tris, "loops", 3, np.int32)].astype(np.float64)
    ids = read_buffer(tris, "material_index", 1, np.int32).ravel()
    return xyz, coords, ids


class Measurements:
    def __init__(self):
        self.geo = []
        self.samples = []

    def add(self, stats, pixels):
        self.geo.append(stats[:, :4].astype(np.float32))
        self.samples.append(pixels.astype(np.float32))

    def report(self):
        if not self.geo:
            return {}
        return {
            **coverage(np.concatenate(self.geo).astype(np.float64)),
            **colors(np.concatenate(self.samples).astype(np.float64)),
        }


def gather(r, omitted):
    by_image = defaultdict(list)
    seen = set()
    active_slots = {}
    bound = {}
    role_cache = {}
    for o in sorted(bpy.context.scene.objects, key=lambda x: x.name):
        if o.type != "MESH":
            continue
        m = o.data
        candidates = tuple(
            i
            for i, q in enumerate(r["roles"])
            if ("object" not in q or fmatch(o.name, q["object"]))
            and ("mesh" not in q or fmatch(m.name, q["mesh"]))
        )
        if not candidates:
            omitted["Outside object roles"] += 1
            continue
        if not m.uv_layers or not m.uv_layers[0].active_render:
            omitted["Missing active UV0"] += 1
            continue
        if not o.material_slots:
            omitted["Missing material slots"] += 1
            continue
        if m not in active_slots:
            active_slots[m] = set(
                read_buffer(m.polygons, "material_index", 1, np.int32).ravel().tolist()
            )
        for idx, slot in enumerate(o.material_slots):
            if idx not in active_slots[m]:
                omitted["Unused slot"] += 1
                continue
            mat = slot.material
            if not mat:
                omitted["Empty slot"] += 1
                continue
            try:
                key = (mat, m.uv_layers[0].name)
                if key not in bound:
                    bound[key] = binding(*key, r.get("node_prefix"))
                tex, group = bound[key]
            except ValueError as exc:
                omitted[str(exc)] += 1
                continue
            lookup = (mat, candidates)
            if lookup not in role_cache:
                role_cache[lookup] = tuple(
                    i
                    for i in candidates
                    if all(
                        key not in r["roles"][i] or fmatch(text, r["roles"][i][key])
                        for key, text in (
                            ("image", tex.image.name),
                            ("material", mat.name),
                            ("group", group),
                        )
                    )
                )
            matches = role_cache[lookup]
            if not matches:
                omitted["Outside roles"] += 1
                continue
            tests = [r["roles"][i] for i in matches]
            key = (m, idx, mat, matches)
            if r.get("instances", "unique") == "unique":
                t = np.array(o.matrix_world.to_3x3())
                # Translation and yaw do not affect surface orientation, area or UV density.
                key += (tuple((t.T @ t).round(6).flat), tuple(t[2].round(6)), np.linalg.det(t) < 0)
                if key in seen:
                    omitted["Linked at same scale"] += 1
                    continue
                seen.add(key)
            by_image[tex.image].append((o, idx, tex.extension, tests))
    return by_image


def original_tiles(image, shape):
    if "studio_atlas_v1" not in image:
        return None
    record = parse(image["studio_atlas_v1"])
    if not isinstance(record, dict) or not isinstance(record.get("charts"), list):
        raise ValueError("Invalid chart metadata")
    grid = record.get("grid")
    if (
        not isinstance(grid, list)
        or len(grid) != 2
        or any(type(k) != int or not 1 <= k <= 256 for k in grid)
    ):
        raise ValueError("Missing the source grid")
    labels = np.full(shape, -1, np.int32)
    for chart in record["charts"]:
        if (
            not isinstance(chart, dict)
            or not isinstance(chart.get("rect"), list)
            or len(chart["rect"]) != 4
            or any(type(i) != int for i in chart["rect"])
            or type(chart.get("tile")) != int
            or not 0 <= chart["tile"] < grid[0] * grid[1]
        ):
            raise ValueError("Invalid chart entry")
        x, y, w, h = chart["rect"]
        if min(x, y) < 0 or min(w, h) < 2:
            raise ValueError("Invalid chart location")
        region = labels[y : y + h, x : x + w]
        if region.shape != (h, w) or (region != -1).any():
            raise ValueError("Invalid packed chart rectangles")
        region[:] = chart["tile"]
    return grid, labels


def select(rule, stats, uv, original=None):
    side = rule.get("surface", "any")
    z = stats[:, 4]
    mask = np.ones(len(stats), bool)
    if side == "wall":
        mask = np.abs(z) < 0.2
    if side == "top":
        mask = z > 0.9
    if side == "bottom":
        mask = z < -0.9
    if side == "slope":
        mask = (np.abs(z) >= 0.2) & (np.abs(z) <= 0.9)
    if "grid" in rule:
        cols, rows = rule["grid"]
        point = uv.mean(axis=1) % 1
        if original is None:
            ids = np.floor(point[:, 0] * cols) + cols * (rows - 1 - np.floor(point[:, 1] * rows))
        else:
            grid, labels = original
            if grid != rule["grid"]:
                raise ValueError("Measure with the original tile grid after repacking")
            if np.any((uv < 0) | (uv >= 1)):
                raise ValueError("Repeating coordinates on a fitted chart")
            h, w = labels.shape
            ix = (point[:, 0] * w).astype(int)
            iy = h - 1 - (point[:, 1] * h).astype(int)
            ids = labels[iy, ix]
            if (ids < 0).any():
                raise ValueError("UV sample outside the fitted chart rectangles")
        mask &= np.isin(ids, rule["tiles"])
    return mask


def measure_scene(r, source, roles, details, number):
    skipped = Counter()
    scale = bpy.context.scene.unit_settings.scale_length
    pages = {}
    pages_by_image = gather(r, skipped)
    for image, uses in pages_by_image.items():
        print("Measuring", number, image.name, len(uses), flush=True)
        try:
            raw = image_bytes(image)
            stamp = image_hash(image)
        except ValueError as exc:
            skipped[str(exc)] += len(uses)
            continue
        height, width = raw.shape[:2]
        original = (
            original_tiles(image, (height, width))
            if any("grid" in s for _, _, _, rules in uses for s in rules)
            else None
        )
        page = Measurements()
        members = set()
        cutoff = r.get("cutoff", 128) if r["alpha"] == "cutout" else 0
        if r["alpha"] == "opaque" and np.any(raw[:, :, 3] != 255):
            skipped["Nonopaque base"] += len(uses)
            del raw
            image.buffers_free()
            continue
        for obj, idx, extension, rules in uses:
            xyz, uv, slots = geometry(obj, scale)
            keep = slots == idx
            if not np.any(keep):
                skipped["Unused slot"] += 1
                continue
            xyz, uv = xyz[keep], uv[keep]
            if extension != "REPEAT" and (uv.min() < 0 or uv.max() > 1):
                skipped["Unsupported extension outside first tile"] += 1
                continue
            stats = footprint(xyz, uv * [width, height])
            available = stats[:, 0] > 1e-12
            skipped["Zero area triangles"] += int((~available).sum())
            for rule in rules:
                mask = available & select(rule, stats, uv, original)
                if not np.any(mask):
                    continue
                available &= ~mask
                group = rule["role"]
                part = stats[mask]
                samples = paint_samples(
                    xyz[mask], uv[mask], part[:, 0], raw, extension == "REPEAT", cutoff
                )
                roles[group].add(part, samples)
                page.add(part, samples)
                members.add(obj.data.name)
                if r.get("subjects"):
                    details.append(
                        dict(
                            scene=number,
                            mesh=obj.data.name,
                            object=obj.name,
                            role=group,
                            material=obj.material_slots[idx].material.name,
                            image=image.name,
                            **coverage(part),
                            **colors(samples),
                        )
                    )
                if not np.any(available):
                    break
            skipped["Unclassified triangles"] += int(available.sum())
        del raw
        image.buffers_free()
        if members:
            pages[image.name] = dict(
                width=width,
                height=height,
                sha256=stamp,
                meshes=len(members),
                rgba8_bytes=width * height * 4,
                **page.report(),
            )
    return dict(
        file=Path(source["path"]).name,
        sha256=source["sha256"],
        meters_per_unit=scale,
        pages=pages,
        skipped=dict(skipped),
    )


def measure(r, open_scene):
    folder = Path(r["out"])
    roles = defaultdict(Measurements)
    details, files = [], []
    for i, source in enumerate(r["sources"], 1):
        open_scene(source["path"])
        files.append(measure_scene(r, source, roles, details, i))
    report = {k: v.report() for k, v in roles.items()}
    status, code, assessment = assess(report, files, r)
    path = folder / "footprint.json"
    save(
        path,
        dict(
            files=files,
            roles=report,
            subjects=details,
            **assessment,
            alpha=r["alpha"],
            rules=r["roles"],
            instances=r.get("instances", "unique"),
        ),
    )
    return dict(
        status=status,
        code=code,
        data=dict(
            report=str(path),
            sha256=digest(path),
            files=len(files),
            roles=report,
            **assessment,
            pages=sum(len(f["pages"]) for f in files),
        ),
        next="Inspect omissions, surface area and the thin axis before fitting a shared page. Compare painted detail in matched views.",
    )
