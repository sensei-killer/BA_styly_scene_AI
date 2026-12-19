"""Trace UV0 albedo bindings, measure local tone families, and verify a painted point."""
from collections import Counter, defaultdict
from fnmatch import fnmatchcase
from hashlib import sha256
from pathlib import Path

import bpy
import numpy as np

from ao_checks import weights
from evidence import digest, save
from paint_checks import source
from tones_metrics import ramp, aggregate_profile


def image_bytes(img):
    w, h = img.size
    if (
        img.source != "FILE"
        or img.colorspace_settings.name != "sRGB"
        or img.is_float
        or img.depth not in (24, 32)
        or not w
        or not h
        or img.channels != 4
    ):
        raise ValueError("Expected an available 8-bit sRGB base image")
    if w * h > 33554432:
        raise ValueError("Split base images above 32 megapixels")
    values = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(values)
    if not np.isfinite(values).all():
        raise ValueError("Nonfinite image buffer")
    return np.rint(values.reshape(h, w, 4).clip(0, 1) * 255).astype(np.uint8)


def image_hash(image):
    if image.packed_file:
        return sha256(image.packed_file.data).hexdigest()
    path = Path(bpy.path.abspath(image.filepath, library=image.library))
    if not path.is_file():
        raise ValueError("Missing base image")
    return digest(path)


def check_color(o, rule, cache):
    me = o.data
    if not me.uv_layers or not me.uv_layers[0].active_render:
        raise ValueError("Use the active first UV layer")
    uv0 = me.uv_layers[0]
    hits = []
    for tri in me.loop_triangles:
        xyz = [me.vertices[i].co for i in tri.vertices]
        coeff = weights(rule["point"], rule["normal"], xyz)
        if coeff:
            uv = np.dot(coeff, [tuple(uv0.uv[i].vector) for i in tri.loops])
            hits.append((tri.polygon_index, tri.material_index, uv))
    if not hits:
        raise ValueError("No matching surface point and unit outward normal")
    face, slot, uv = hits[0]
    if any(p != face or s != slot or not np.allclose(t, uv, atol=1e-6, rtol=0) for p, s, t in hits):
        raise ValueError("Ambiguous UV or face. Move the point away from a seam")
    if slot >= len(o.material_slots):
        raise ValueError("No material slot at target")
    tex = source(o.material_slots[slot].material, uv0.name)
    img = tex.image
    if not np.all((0 <= uv) & (uv < 1)):
        raise ValueError("Use a non-repeating interior UV within the first tile")
    if img not in cache:
        cache[img] = image_bytes(img), image_hash(img)
    raw, identity = cache[img]
    h, w = raw.shape[:2]
    x, y = int(uv[0] * w), int(uv[1] * h)
    value = raw[y, x]
    actual = bytes(value[:3]).hex().upper()
    expected = rule["hex"].upper()
    delta = max(abs(a - b) for a, b in zip(bytes.fromhex(actual), bytes.fromhex(expected)))
    info = dict(
        face=face,
        image=img.name,
        sha256=identity,
        xy_top_left=[x, h - y - 1],
        uv0=uv.tolist(),
        role=rule.get("role"),
        profile_sha256=rule.get("profile_sha256"),
        expected=expected,
        actual=actual,
        alpha_byte=int(value[3]),
        max_channel_error=delta,
        limit=rule.get("max_delta", 0),
    )
    if img.name != rule["image"]:
        return "WRONG_IMAGE", info
    if (rule["alpha"] == "opaque" and np.any(raw[:, :, 3] != 255)) or (
        rule["alpha"] == "cutout" and value[3] < rule.get("cutoff", 128)
    ):
        return "COLOR_ALPHA", info
    return ("WRONG_COLOR" if delta > info["limit"] else None), info


def binding(material, uv, prefix):
    if not prefix:
        return source(material, uv), ""
    # Custom shaders require a caller-designated node and a direct UV0 link.
    # This measures the designated texture, never the final shader result.
    if not material or not material.node_tree:
        raise ValueError("No material graph")

    def nodes(tree, stack):
        if tree in stack or len(stack) > 8:
            return
        for n in tree.nodes:
            if n.mute:
                continue
            if n.type == "GROUP" and n.node_tree:
                yield from nodes(n.node_tree, stack + [tree])
            if (
                n.type == "TEX_IMAGE"
                and n.image
                and (n.name.startswith(prefix) or n.label.startswith(prefix))
            ):
                yield n, tree.name

    hits = list(nodes(material.node_tree, []))
    if len(hits) != 1:
        raise ValueError("No unique designated texture")
    tex, group = hits[0]
    links = tex.inputs["Vector"].links
    if len(links) != 1 or not links[0].is_valid or links[0].is_muted or tex.projection != "FLAT":
        raise ValueError("Missing direct UV link")
    parent = links[0].from_node
    if parent.type != "UVMAP" or parent.from_instancer or parent.mute or parent.uv_map != uv:
        raise ValueError("Designated node does not use UV0")
    return tex, group


def fmatch(text, pattern):
    return fnmatchcase(text.casefold(), pattern.casefold())


def surface(nz):
    if abs(nz) < 0.2:
        return "wall"
    if abs(nz) > 0.9:
        return "top" if nz > 0 else "bottom"
    return "slope"


def sample_scene(request, entry, scene_no, open_scene):
    open_scene(entry["path"])
    raw = {}
    unavailable = {}
    contributing = set()
    witnesses = defaultdict(dict)
    skipped = Counter()
    roles = request["roles"]
    ambiguous = Counter()
    unmatched = 0
    for o in sorted(bpy.context.scene.objects, key=lambda x: x.name):
        if o.type != "MESH":
            continue
        m = o.data
        if not m.uv_layers or not m.uv_layers[0].active_render or not len(m.loop_triangles):
            skipped["Missing active UV0 or triangles"] += 1
            continue
        layer = m.uv_layers[0]
        try:
            normal_matrix = o.matrix_world.to_3x3().inverted().transposed()
        except ValueError:
            skipped["Singular transform"] += 1
            continue
        uv = np.empty(len(m.loops) * 2, np.float32)
        layer.uv.foreach_get("vector", uv)
        loops = np.empty(len(m.loop_triangles) * 3, np.int32)
        m.loop_triangles.foreach_get("loops", loops)
        coords = uv.reshape(-1, 2)[loops.reshape(-1, 3)].mean(axis=1, dtype=np.float64)
        slots = {}
        for i, slot in enumerate(o.material_slots):
            mat = slot.material
            try:
                tex, group = binding(mat, layer.name, request.get("node_prefix"))
                img = tex.image
                candidates = [
                    rule
                    for rule in roles
                    if all(
                        fmatch(key, rule.get(field, "*"))
                        for field, key in (
                            ("material", mat.name),
                            ("object", o.name),
                            ("group", group),
                        )
                    )
                ]
                if not candidates:
                    skipped["Outside requested roles"] += 1
                    continue
                if img in unavailable:
                    raise ValueError(unavailable[img])
                if img not in raw:
                    try:
                        values = image_bytes(img)
                        if request["alpha"] == "opaque" and np.any(values[:, :, 3] != 255):
                            raise ValueError("Nonopaque image in opaque mode")
                        raw[img] = (image_hash(img), values)
                    except ValueError as exc:
                        unavailable[img] = str(exc)
                        raise
                slots[i] = (tex, candidates, mat.name)
            except ValueError as exc:
                skipped[str(exc)] += 1
        for tri, coord in zip(m.loop_triangles, coords):
            if tri.material_index not in slots or tri.area < 1e-12:
                continue
            tex, rules, material = slots[tri.material_index]
            side = surface((normal_matrix @ tri.normal).normalized().z)
            matched = [r["role"] for r in rules if r.get("surface", "any") in ("any", side)]
            if not matched:
                unmatched += 1
                continue
            role = matched[0]
            if len(matched) > 1:
                ambiguous[role] += 1
            if not np.isfinite(coord).all():
                skipped["Nonfinite UV point"] += 1
                continue
            if tex.extension == "REPEAT":
                coord = coord % 1
            elif np.any(coord < 0) or np.any(coord >= 1):
                skipped["Outside non-repeating chart"] += 1
                continue
            key, values = raw[tex.image]
            h, w = values.shape[:2]
            x, y = min(w - 1, int(coord[0] * w)), min(h - 1, int(coord[1] * h))
            location = (key, x, h - 1 - y)
            if location in witnesses[role]:
                continue
            rgba = values[y, x]
            if request["alpha"] == "cutout" and rgba[3] < request.get("cutoff", 128):
                skipped["Below alpha cutoff"] += 1
                continue
            contributing.add(key)
            witnesses[role][location] = (
                tuple(map(int, rgba)),
                (scene_no, o.name, int(tri.index), material),
            )
    summary = {
        "index": scene_no,
        "scene_sha256": entry["sha256"],
        "images": [
            {
                "sha256": s,
                "name": i.name,
                "width": a.shape[1],
                "height": a.shape[0],
                "alpha_mode": i.alpha_mode,
                "contributed": s in contributing,
            }
            for i, (s, a) in raw.items()
        ],
        "counts": {k: len(v) for k, v in witnesses.items() if v},
        "skipped": dict(skipped),
        "ambiguous_triangles_first_match": dict(ambiguous),
        "orientation_unmatched_triangles": unmatched,
    }
    return summary, witnesses


def study(request, open_scene):
    folder = Path(request["out"])
    groups = defaultdict(list)
    evidence = {
        "files": [],
        "roles": request["roles"],
        "alpha": request["alpha"],
        "node_prefix": request.get("node_prefix"),
        "origin": "top-left",
        "method": "Unique UV0 triangle centroid texels per role and scene. Equal weight per contributing scene.",
        "brightness": "Encoded sRGB index with weights 0.2126, 0.7152 and 0.0722",
        "percentile_bands": [[5, 15], [45, 55], [85, 95]],
    }
    if request["alpha"] == "cutout":
        evidence["cutoff"] = request.get("cutoff", 128)
    seen = set()
    for entry in request["sources"]:
        if entry["sha256"] in seen:
            continue
        seen.add(entry["sha256"])
        info, witnesses = sample_scene(request, entry, len(seen), open_scene)
        evidence["files"].append(info)
        for role, items in witnesses.items():
            if items:
                groups[role].append(items)
    rows = {name: ramp(values) for name, values in groups.items()}
    evidence["ramps"] = rows
    missing = [rule["role"] for rule in request["roles"] if rule["role"] not in groups]
    source = folder / "study.json"
    save(source, evidence)
    data = {
        "files": len(seen),
        "contributing_files": sum(bool(row["counts"]) for row in evidence["files"]),
        "evidence": str(source),
        "missing_roles": missing,
        "ramps": {},
        "ambiguous_triangles": sum(
            sum(row["ambiguous_triangles_first_match"].values()) for row in evidence["files"]
        ),
        "collapsed_roles": [k for k, v in rows.items() if v["collapsed"]],
    }
    profile = {
        "version": "1.0",
        "space": "sRGB",
        "provenance": "measured",
        "evidence_sha256": digest(source),
        "swatches": [],
    }
    for name, row in rows.items():
        data["ramps"][name] = {
            "scenes": row["scenes"],
            "samples": row["samples"],
            "rgb": [s["hex"] for s in row["tones"].values()],
        }
        for band, info in row["tones"].items():
            profile["swatches"].append(
                {"role": name + "_" + band, "group": name, "hex": info["hex"]}
            )
    if rows:
        from palette import validate_profile

        path = folder / "profile.json"
        validate_profile(profile)
        save(path, profile)
        data["profile"] = str(path)
        data["profile_sha256"] = digest(path)
        bands = aggregate_profile(rows)
        validate_profile(bands)
        aggregate = folder / "bands.json"
        save(aggregate, bands)
        data["bands"] = str(aggregate)
        data["bands_sha256"] = digest(aggregate)
    return {
        "code": "TONES_INCOMPLETE" if missing else "TONES_MEASURED",
        "data": data,
        "status": "needs_review" if missing else "ok",
        "next": "Inspect source coverage, skipped slots and the sampled UV0 faces. Use the profile with palette or a color test.",
    }
