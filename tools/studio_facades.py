"""Inspect fitted or declared charts in their building context. Operate on one mesh once."""

from collections import Counter, defaultdict
from pathlib import Path

import bpy
import numpy as np

from contract import parse
from daylight_paint import fitted_regions
from evidence import digest, save
from facade_metrics import compare, compare_buildings, edge_damage, pane_stats, panel_changes
from studio_color import binding, image_bytes, image_hash, fmatch
from studio_scene import fingerprint, save_copy, require_plain
from studio_fit import page_users, secondary, inventory
from studio_textures import geometry, read_buffer
from texture_metrics import footprint


def regions(image, raw, rule):
    h, w = raw.shape[:2]
    if "studio_atlas_v1" in image:
        layout = parse(image["studio_atlas_v1"])
        regions = fitted_regions((h, w), layout)
        if "charts" in rule:
            requested = list(map(tuple, rule["charts"]))
            if not all(x in regions for x in requested):
                raise ValueError("Use exact fitted chart bounds")
            return [(regions[rect], list(rect)) for rect in requested]
        entries = [(tile, list(rect)) for rect, tile in regions.items()]
        if "grid" in rule and layout.get("grid") != rule["grid"]:
            raise ValueError("Use the original grid dimensions on a fitted page")
    elif "charts" in rule:
        return list(enumerate(rule["charts"]))
    elif "grid" in rule:
        nx, ny = rule["grid"]
        if w % nx or h % ny:
            raise ValueError("Grid must divide the page")
        dx, dy = w // nx, h // ny
        entries = [(x + y * nx, [x * dx, y * dy, dx, dy]) for y in range(ny) for x in range(nx)]
    else:
        if "tiles" in rule:
            raise ValueError("Supply a grid or fitted page")
        return [(0, [0, 0, w, h])]
    return [(tile, rect) for tile, rect in entries if "tiles" not in rule or tile in rule["tiles"]]


def assign(shape, charts):
    h, w = shape
    lookup = np.full((h, w), -1, np.int32)
    for i, (tile, rect) in enumerate(charts):
        if (
            type(tile) != int
            or tile < 0
            or not isinstance(rect, list)
            or len(rect) != 4
            or any(type(x) != int for x in rect)
        ):
            raise ValueError("Malformed chart")
        x, y, dx, dy = rect
        part = lookup[y : y + dy, x : x + dx]
        if min(x, y) < 0 or min(dx, dy) < 2 or part.shape != (dy, dx) or (part != -1).any():
            raise ValueError("Clipped or overlapping chart regions")
        part[:] = i
    return lookup


def gather(r):
    omitted = Counter()
    groups = defaultdict(dict)
    counts = Counter()
    seen = set()
    users = defaultdict(list)
    active_slots = {}
    for o in sorted(bpy.context.scene.objects, key=lambda o: o.name):
        if o.type != "MESH":
            continue
        mesh = o.data
        if not mesh.polygons or any(ref.link != "DATA" for ref in o.material_slots):
            omitted["Empty or overridden mesh"] += 1
            continue
        if o.modifiers or mesh.shape_keys or o.instance_type != "NONE":
            omitted["Evaluated mesh"] += 1
            continue
        users[mesh].append(o.name)
        if not mesh.uv_layers or not mesh.uv_layers[0].active_render:
            omitted["No active UV0"] += 1
            continue
        if mesh not in active_slots:
            active_slots[mesh] = set(
                np.unique(read_buffer(mesh.polygons, "material_index", 1, np.int32))
            )
        for slot, ref in enumerate(o.material_slots):
            if slot not in active_slots[mesh]:
                continue
            key = mesh, slot
            if key in seen:
                continue
            seen.add(key)
            try:
                tex, _ = binding(ref.material, mesh.uv_layers[0].name, r.get("node_prefix"))
            except ValueError as e:
                omitted[str(e)] += 1
                continue
            for i, rule in enumerate(r["surfaces"]):
                if not fmatch(tex.image.name, rule["image"]) or not fmatch(
                    mesh.name, rule.get("mesh", "*")
                ):
                    continue
                if not fmatch(ref.material.name, rule.get("material", "*")):
                    continue
                groups[tex.image].setdefault((mesh, i), (o, set()))[1].add(slot)
                counts[i] += 1
    return groups, users, omitted, counts


def wear(raw, rect, faces, rule):
    x, y, w, h = rect
    hits = edge_damage(
        raw[y : y + h, x : x + w],
        rule.get("depth", 5),
        rule.get("contrast", 44),
        rule.get("polished", False),
    )
    if len(hits) < rule.get("min_pixels", 3):
        return None
    return dict(
        pixels=len(hits),
        xy_top_left=[[x + i, y + j] for i, j in hits[:6]],
        uses=len(faces),
        faces=faces[:32],
    )


def scan(r, change=False):
    groups, users, omitted, matches = gather(r)
    scale = bpy.context.scene.unit_settings.scale_length
    output = {}
    pages = {}
    claimed = defaultdict(set)
    evidence = defaultdict(set)
    seen_charts = defaultdict(set)
    requested = defaultdict(set)
    used_rects = defaultdict(set)
    measured_rects = defaultdict(set)
    eligible = Counter()
    pending = defaultdict(dict)
    selected = Counter()
    for image, usage in sorted(groups.items(), key=lambda t: t[0].name):
        print("Inspecting", image.name, flush=True)
        if image.is_dirty or len(image.packed_files) != 1 or image.library:
            raise ValueError("Use packed, local base textures for inspection")
        raw = image_bytes(image)[::-1]
        h, w = raw.shape[:2]
        if np.any(raw[:, :, 3] != 255):
            raise ValueError("Keep cutout pages outside facade rules")
        pages[image.name] = image_hash(image)
        for rule_id in sorted({i for _, i in usage}):
            rule = r["surfaces"][rule_id]
            rects = regions(image, raw, rule)
            lookup = assign((h, w), rects)
            requested[rule_id].update((image.name, tuple(rect)) for _, rect in rects)
            for (m, i), (o, slots) in usage.items():
                if i != rule_id:
                    continue
                xyz, uv, ids = geometry(o, scale)
                mask = np.isin(ids, tuple(slots))
                if not mask.any():
                    continue
                tri = m.loop_triangles
                loops = read_buffer(tri, "loops", 3, np.int32)[mask]
                poly = read_buffer(tri, "polygon_index", 1, np.int32).ravel()[mask]
                xyz, uv = xyz[mask], uv[mask]
                if not np.isfinite(uv).all() or not np.isfinite(xyz).all():
                    raise ValueError("Nonfinite coordinates on " + m.name)
                points = uv * [w, -h] + [0, h]
                x, y = np.floor(points.mean(1)).astype(int).T
                valid = (x >= 0) & (y >= 0) & (x < w) & (y < h)
                keys = np.full(len(x), -1, int)
                keys[valid] = lookup[y[valid], x[valid]]
                omitted["Outside chart selection"] += int((keys == -1).sum())
                for chart_id in np.unique(keys[keys >= 0]):
                    tile, rect = rects[chart_id]
                    x0, y0, dx, dy = rect
                    keep = keys == chart_id
                    inside = (
                        (points >= [x0 - 0.001, y0 - 0.001])
                        & (points <= [x0 + dx + 0.001, y0 + dy + 0.001])
                    ).all(axis=(1, 2))
                    omitted["Cross-chart triangles"] += int((keep & ~inside).sum())
                    keep &= inside
                    if not keep.any():
                        continue
                    used = set(poly[keep].tolist())
                    if claimed[m].intersection(used):
                        raise ValueError("Conflicting chart selectors on " + m.name)
                    claimed[m].update(used)
                    seen_charts[i].add(tile)
                    key = image.name, tuple(rect)
                    used_rects[i].add(key)
                    selected[i] += int(keep.sum())
                    record = output.setdefault(
                        m.name, dict(objects=users[m], panes=[], warps=[], wear=[])
                    )
                    item = dict(rule=i, image=image.name, tile=tile, rect=rect)
                    faces = poly[keep]
                    if rule["kind"] == "trim":
                        unique = np.unique(faces).tolist()
                        if len(unique) < rule.get("min_uses", 8):
                            continue
                        if min(dx, dy) < 2 * rule.get("depth", 5) + 3 or (
                            rule.get("polished") and max(dx, dy) < 3 * min(dx, dy)
                        ):
                            omitted["Unsuitable trim dimensions"] += len(unique)
                            continue
                        eligible[i] += 1
                        evidence[i].add(tile)
                        measured_rects[i].add(key)
                        result = wear(raw, rect, unique, rule)
                        if result:
                            record["wear"].append(dict(**item, **result))
                        continue
                    p, t = xyz[keep], uv[keep]
                    area = footprint(p, t * [w, h])[:, 0]
                    stats = pane_stats(raw[::-1], t, area, faces, rule.get("min_chroma", 16))
                    if not stats or stats["m2"] < r.get("min_area_m2", 0.25):
                        omitted["Insufficient glazing"] += int(keep.sum())
                        continue
                    eligible[i] += 1
                    evidence[i].add(tile)
                    measured_rects[i].add(key)
                    record["panes"].append(
                        dict(**item, family=rule.get("family", "Building"), **stats)
                    )
                    if not rule.get("test_uv", True):
                        continue
                    relevant = np.isin(faces, stats["faces"])
                    warped = panel_changes(
                        p[relevant],
                        t[relevant],
                        loops[keep][relevant],
                        faces[relevant],
                        r.get("max_warp", 0.05),
                    )
                    for q in warped:
                        vertices = q.pop("loops")
                        values = q.pop("uv")
                        q.pop("triangles")
                        record["warps"].append(dict(**item, **q))
                        if change:
                            for f in q["faces"]:
                                if not set(m.polygons[f].loop_indices) <= set(vertices):
                                    raise ValueError("Cannot repair part of a polygon")
                            for index, value in zip(vertices, values):
                                if pending[m].setdefault(index, value) != value:
                                    raise ValueError("Ambiguous UV correction on " + m.name)
            del lookup
        del raw
        image.buffers_free()
    for v in output.values():
        v["mismatches"] = compare(v["panes"], r)
    if pending:
        # Prove no independent texture shares UV0, even for off-camera linked users.
        affected = {w["image"] for key, v in output.items() for w in v["warps"]}
        page_users(
            dict(
                pages=[dict(image=k, sha256=pages[k], check_uv=True) for k in sorted(affected)],
                node_prefix=r.get("node_prefix"),
            )
        )
        for mesh, updates in pending.items():
            for ob in users[mesh]:
                require_plain(bpy.data.objects[ob])
            layer = mesh.uv_layers[0].uv
            current = read_buffer(layer, "vector", 2, np.float32)
            current[list(updates)] = list(updates.values())
            layer.foreach_set("vector", current.ravel())
            if not np.array_equal(current, read_buffer(layer, "vector", 2, np.float32)):
                raise RuntimeError("Stored UVs differ from requested coordinates")
    coverage = []
    for i, spec in enumerate(r["surfaces"]):
        missing = sorted(set(spec.get("tiles", [])) - evidence[i])
        unused = sorted(requested[i] - used_rects[i])
        unmeasured = sorted(used_rects[i] - measured_rects[i])
        coverage.append(
            dict(
                selected_rectangles=len(requested[i]),
                measured_rectangles=len(measured_rects[i]),
                unused_rectangles=unused,
                unmeasured_rectangles=unmeasured,
                incomplete=bool(spec.get("require_all_charts") and (unused or unmeasured)),
                rule=i,
                triangles=selected[i],
                slots=matches[i],
                charts=len(seen_charts[i]),
                measured_charts=len(evidence[i]),
                measurements=eligible[i],
                missing_tiles=missing,
            )
        )
    return dict(
        meshes=output,
        pages=pages,
        coverage=coverage,
        buildings=compare_buildings(output, r),
        unmatched=[
            i
            for i, row in enumerate(coverage)
            if not eligible[i] or row["missing_tiles"] or row["incomplete"]
        ],
        skipped=dict(omitted),
        changed_loops=sum(map(len, pending.values())),
        selected_triangles=sum(selected.values()),
    )


def counts(report):
    meshes = list(report["meshes"].values())
    conflicts = [v for v in meshes if v["mismatches"]]
    return dict(
        building_mismatches=sum(len(g["mismatches"]) for g in report["buildings"].values()),
        unmeasured_buildings=[k for k, g in report["buildings"].items() if g["unmeasured"]],
        meshes=len(meshes),
        users=sum(len(m["objects"]) for m in meshes),
        panes=sum(len(m["panes"]) for m in meshes),
        glazed_meshes=sum(bool(m["panes"]) for m in meshes),
        comparable_meshes=sum(
            any(
                a["family"] == b["family"] for i, a in enumerate(m["panes"]) for b in m["panes"][:i]
            )
            for m in meshes
        ),
        mismatch_meshes=len(conflicts),
        mismatch_users=sum(len(m["objects"]) for m in conflicts),
        mismatches=sum(len(m["mismatches"]) for m in conflicts),
        warps=sum(len(m["warps"]) for m in meshes),
        wear=sum(len(m["wear"]) for m in meshes),
    )


def inspect(r, open_scene):
    dest = Path(r["out"])
    change = r.get("straighten", False)
    apply = r.get("apply", False)
    if apply:
        before = fingerprint()
        ao = secondary()
        expected = inventory()
    first = scan(r, change)
    current = scan(r) if change and first["changed_loops"] else first
    report = dict(
        source=r["base_sha256"],
        measurement=first,
        after=current if first is not current else None,
        options={
            k: v for k, v in r.items() if k not in ("scene", "out", "apply", "preview_sha256")
        },
    )
    path = dest / "facades.json"
    save(path, report)
    data = dict(
        report=str(path),
        report_sha256=digest(path),
        saved=False,
        before=counts(first),
        after=counts(current),
        changed_loops=first["changed_loops"],
        unmatched=current["unmatched"],
        selected_rectangles=sum(c["selected_rectangles"] for c in current["coverage"]),
        measured_rectangles=sum(c["measured_rectangles"] for c in current["coverage"]),
        unused_rectangles=sum(len(c["unused_rectangles"]) for c in current["coverage"]),
        unmeasured_rectangles=sum(len(c["unmeasured_rectangles"]) for c in current["coverage"]),
        skipped=current["skipped"],
    )
    if r.get("preview_sha256", data["report_sha256"]) != data["report_sha256"]:
        return dict(
            status="failed",
            code="STALE_PREVIEW",
            data=data,
            next="Inspect and pin the fresh report.",
        )
    if any(data["after"][name] for name in ("warps", "wear", "mismatches", "building_mismatches")):
        return dict(
            status="failed",
            code="FACADE_CONFLICT",
            data=data,
            next="Review the named faces and charts. Inspect both unlit paint and day views.",
        )
    if (
        not current["meshes"]
        or data["unmatched"]
        or data["after"]["unmeasured_buildings"]
        or current["skipped"].get("Cross-chart triangles")
        or (any(s["kind"] == "glass" for s in r["surfaces"]) and not data["after"]["panes"])
    ):
        return dict(
            status="needs_review",
            code="FACADES_INCOMPLETE",
            data=data,
            next="Resolve uncovered regions or crossing triangles before repair.",
        )
    if apply:
        if not first["changed_loops"]:
            raise ValueError("No proven UV corrections to apply")
        after = save_copy(dest / "Pending.blend", open_scene)
        changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
        if changed != ["uv"] or secondary() != ao or inventory() != expected:
            raise RuntimeError(
                "A UV repair changed geometry, material, packed pixels or a secondary UV"
            )
        data.update(saved=True, readback=after, changed=changed, secondary_uv_sha256=ao)
    return dict(
        status="ok",
        code="FACADES_STRAIGHTENED"
        if apply
        else "FACADES_PREVIEW"
        if change
        else "FACADES_CHECKED",
        data=data,
        next="Review the measured coverage, side panels and glass gradients in matching views.",
    )
