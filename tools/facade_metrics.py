"""Measure pane families, non-affine panel projections and repeated edge damage."""

from collections import defaultdict
from itertools import combinations
import colorsys
import numpy as np

from texture_metrics import quantiles


def panel_changes(xyz, uv, loops, polygons, limit=0.05):
    """A horizontal cut across a planar trapezoid should have a constant U derivative.

    Match the two triangles on a common diagonal in space AND UV. Never join across a
    seam, change a cap, extrapolate, or change a partly selected polygon.
    """
    panels = []
    if not len(xyz):
        return panels
    n = np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1.0e-15)
    diagonal = defaultdict(list)
    for i in np.flatnonzero((np.abs(n[:, 2]) < 0.98) & (np.ptp(xyz[:, :, 2], axis=1) > 0.04)):
        for a, b in [(0, 1), (1, 2), (2, 0)]:
            if abs(xyz[i, a, 2] - xyz[i, b, 2]) < 1e-5 or np.min(abs(uv[i, a] - uv[i, b])) < 1.0e-6:
                continue
            k = tuple(sorted(tuple(np.r_[xyz[i, t], uv[i, t]]) for t in (a, b)))
            diagonal[k].append(int(i))
    for key, pair in diagonal.items():
        if len(pair) != 2 or n[pair[0]] @ n[pair[1]] < 0.9999999:
            continue
        x = xyz[pair].reshape(6, 3)
        t = uv[pair].reshape(6, 2)
        bottom = abs(x[:, 2] - x[:, 2].min()) < 0.00001
        top = abs(x[:, 2] - x[:, 2].max()) < 0.00001
        if bottom.sum() != 3 or top.sum() != 3:
            continue
        if any(
            len(np.unique(x[k], axis=0)) != 2 or np.ptp(t[k, 1]) > 1.0e-6 for k in (bottom, top)
        ):
            continue
        if t[top, 1].min() <= t[bottom, 1].max():
            continue
        base = x[bottom][np.argsort(t[bottom, 0])]
        axis = base[-1] - base[0]
        length = np.linalg.norm(axis)
        if length < 0.03:
            continue
        u = (x - base[0]) @ (axis / length)
        if any(
            (u[b] - u[a]) * (t[b, 0] - t[a, 0]) <= 0
            for k in (bottom, top)
            for a, b in combinations(np.flatnonzero(k), 2)
            if abs(u[b] - u[a]) > 1.0e-7
        ):
            continue
        width = np.ptp(u)
        if width < 0.04 or np.ptp(t[:, 0]) < 1.0e-6:
            continue
        # A valid sheared parallel grid can have different row origins.
        geom_widths = np.array([np.ptp(u[k]) for k in (bottom, top)])
        if min(geom_widths) / width < 0.15:
            continue
        ratios = [np.ptp(t[k, 0]) / w for k, w in zip((bottom, top), geom_widths)]
        if min(ratios) <= 1.0e-9:
            continue
        error = 1 - min(ratios) / max(ratios)
        if error <= limit:
            continue
        # The shared edge must be the diagonal, not the boundary of adjacent bays.
        high = np.argmax([k[2] for k in key])
        left = [
            np.isclose((np.array(key[j][:3]) - base[0]) @ (axis / length), u[k].min(), atol=1.0e-6)
            for j, k in ((1 - high, bottom), (high, top))
        ]
        if left[0] == left[1]:
            continue
        proposal = t.copy()
        proposal[:, 0] = t[:, 0].min() + (u - u.min()) / width * np.ptp(t[:, 0])
        ids = loops[pair].ravel()
        panels.append(
            dict(
                faces=np.unique(polygons[pair]).tolist(),
                error=round(float(error), 6),
                triangles=pair,
                span_m=round(float(width), 5),
                loops=ids.tolist(),
                uv=proposal.astype(np.float32).tolist(),
            )
        )
    return panels


def pane_stats(rgb, uv, areas, faces, min_chroma):
    """Summarize the sky-colored parts of the actual UV footprints by physical area."""
    h, w = rgb.shape[:2]
    # Equal, deterministic bent-grid samples over the interior of each triangle.
    x, y = np.meshgrid((np.arange(9) + 0.5) / 9, (np.arange(9) + 0.5) / 9)
    v = np.sqrt(x.ravel())
    bary = np.c_[1 - v, v * (1 - y.ravel()), v * y.ravel()]
    samples = []
    mass = []
    used = []
    for offset in range(0, len(uv), 4096):
        batch = slice(offset, offset + 4096)
        xy = (bary @ uv[batch]) * [w, h]
        i, j = xy.astype(int).clip([0, 0], [w - 1, h - 1]).transpose(2, 0, 1)
        p = rgb[j, i, :3].astype(np.int16)
        r, g, b = p.transpose(2, 0, 1)
        # Accept cool glazing. Reject the pale frame, warm interiors, black gaskets and clipped sky.
        glass = (b - r >= min_chroma) & (g > r) & (b + 10 >= g) & (b >= 58) & (r < 213)
        keep = (glass.mean(axis=1) >= 0.18) & (areas[batch] > 1e-10)
        good = glass & keep[:, None]
        samples.append(p[good])
        mass.append(np.repeat(areas[batch], good.sum(axis=1)) / len(bary))
        used.extend(faces[batch][keep].tolist())
    weights = np.concatenate(mass)
    if len(weights) < 12 or weights.sum() <= 0:
        return None
    pix = np.concatenate(samples).astype(float)
    y = pix @ [0.2126, 0.7152, 0.0722]
    center = [int(quantiles(k, weights, [0.5])[0]) for k in pix.T]
    hue = colorsys.rgb_to_hsv(*center)[0] * 360
    return dict(
        srgb=bytes(center).hex().upper(),
        luma=quantiles(y, weights),
        hue=round(hue, 2),
        chroma=max(center) - min(center),
        m2=round(float(weights.sum()), 6),
        samples=len(weights),
        faces=sorted(set(used)),
    )


def compare(rows, options):
    hits = []
    for i, j in combinations(range(len(rows)), 2):
        a, b = rows[i], rows[j]
        if a["family"] != b["family"]:
            continue
        hue = abs(a["hue"] - b["hue"])
        gap = dict(
            hue=round(min(hue, 360 - hue), 2),
            luma=abs(a["luma"][1] - b["luma"][1]),
            chroma=abs(a["chroma"] - b["chroma"]),
        )
        failed = []
        for label, default in [("hue", 15), ("luma", 45), ("chroma", 48)]:
            if label == "hue" and min(a["chroma"], b["chroma"]) < 25:
                continue
            if gap[label] > options.get("max_" + label, default):
                failed.append(label)
        if failed:
            hits.append(dict(pair=[i, j], delta=gap, failed=failed))
    return hits


def compare_buildings(meshes, options):
    """Compare independent meshes only when a caller identifies their common building."""
    groups = {}
    for spec in options.get("buildings", []):
        members = spec["meshes"]
        panes = [
            dict(mesh=name, pane=i, **q)
            for name in members
            for i, q in enumerate(meshes.get(name, {}).get("panes", []))
        ]
        if len(panes) > 512:
            raise ValueError("Split building comparisons above 512 charts")
        eligible = set()
        pairs = 0
        for a, b in combinations(panes, 2):
            if a["mesh"] == b["mesh"] or a["family"] != b["family"]:
                continue
            eligible.update([a["mesh"], b["mesh"]])
            pairs += 1
        errors = [
            e
            for e in compare(panes, options)
            if panes[e["pair"][0]]["mesh"] != panes[e["pair"][1]]["mesh"]
        ]
        groups[spec["id"]] = dict(
            panes=[dict(mesh=q["mesh"], pane=q["pane"]) for q in panes],
            comparisons=pairs,
            mismatches=errors,
            unmeasured=sorted(set(members) - eligible),
        )
    return groups


def edge_damage(pixels, depth=5, contrast=44, polished=False):
    """Find interrupted paint at repeated chart margins. Continuous rules are quiet."""
    h, w = pixels.shape[:2]
    if min(h, w) < 2 * depth + 3:
        return []
    if max(h, w) >= 3 * min(h, w):
        p = pixels if h > w else pixels.transpose(1, 0, 2)
        n = len(p)
        center = np.median(p[n // 5 : n - n // 5, :, :3], axis=0)
        # Thin end caps may have legitimate outlines. Count local departures from
        # the typical transverse profile after subtracting each row's median shift.
        ids = []
        for y0 in [0] if polished else (0, n - depth):
            delta = p[y0 : y0 + (n if polished else depth), :, :3] - center
            err = np.max(abs(delta - np.median(delta, axis=1, keepdims=True)), axis=2)
            # A regular mitred corner has a legitimate step on both sides.
            err[:, :3] = 0
            err[:, -3:] = 0
            for y, x in np.column_stack(np.nonzero(err > contrast)):
                ids.append((int(x), int(y + y0)) if h > w else (int(y + y0), int(x)))
    else:
        ids = []
    value = pixels[:, :, :3].astype(np.float32)
    mask = np.zeros((h, w), bool)
    for idx in range(4):
        strip = np.rot90(value, idx)[:depth]
        # Long axis only. The opposing, parallel bevel line must stay out of the estimate.
        n = strip.shape[1]
        if n < 15 or max(h, w) >= 3 * n:
            continue
        border = min(depth + 1, (n - 4) // 2)
        center = np.median(strip[:, border : n - border], axis=1)
        err = np.max(abs(strip - center[:, None]), axis=2) > contrast
        err[:, :border] = False
        err[:, -border:] = False
        np.rot90(mask, idx)[:depth] |= err
    for x, y in ids:
        mask[y, x] = True
    return np.column_stack(np.nonzero(mask))[:, ::-1].tolist()


def tame_edges(pixels, depth=5, contrast=44):
    """Retain bevels while removing localized chips across frequently repeated trim."""
    out = pixels.copy()
    for idx in range(4):
        strip = np.rot90(out, idx)[:depth]
        n = strip.shape[1]
        if n < 15 or max(out.shape[:2]) >= 3 * n or min(out.shape[:2]) < 2 * depth + 3:
            continue
        border = min(depth + 1, (n - 4) // 2)
        field = strip[:, border : n - border, :3]
        mid = np.median(field, axis=1)[:, None]
        err = np.max(abs(field - mid), axis=2)
        hit = err > contrast
        pad = np.pad(hit, ((1, 1), (1, 1)))
        hot = np.logical_or.reduce(
            [pad[j : j + depth, i : i + field.shape[1]] for j in range(3) for i in range(3)]
        )
        field[:] = np.where(hot[:, :, None], np.round(mid), field)
    # Preserve hardware in the interior of long end plates. Rebuild only
    # interrupted cap pixels from the typical cross section, including its bevel.
    h, w = out.shape[:2]
    if max(h, w) >= 3 * min(h, w) and min(h, w) >= 2 * depth + 3:
        p = out if h > w else out.transpose(1, 0, 2)
        n = len(p)
        center = np.median(p[n // 5 : n - n // 5, :, :3], axis=0)
        for start in (0, n - depth):
            strip = p[start : start + depth, :, :3]
            drift = np.median(strip - center, axis=1, keepdims=True)
            bad = np.max(abs(strip - center - drift), axis=2) > contrast
            bad[:, :3] = False
            bad[:, -3:] = False
            strip[:] = np.where(bad[:, :, None], (center + drift).round().clip(0, 255), strip)
    return out
