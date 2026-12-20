"""Locate the first geometric hit of a camera sample and inspect its two raw maps."""

from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Vector
import numpy as np

from evidence import digest, save
from studio_color import binding, image_bytes, image_hash
from studio_contacts import gray, mapped
from studio_scene import require_plain


def camera_ray(scene, cam, xy):
    """Full camera gate, including camera shift and render aspect. Start on the near plane."""
    data = cam.data
    if data.type not in ("ORTHO", "PERSP"):
        raise ValueError("Choose an orthographic or perspective camera")
    corners = np.array(data.view_frame(scene=scene))
    x0, y0, z = corners.min(axis=0)
    x1, y1, _ = corners.max(axis=0)
    x = x0 + (x1 - x0) * xy[0]
    y = y1 - (y1 - y0) * xy[1]
    m = cam.matrix_world.normalized()
    if data.type == "ORTHO":
        a = m @ Vector((x, y, -data.clip_start))
        b = m @ Vector((x, y, -data.clip_end))
    else:
        d = Vector((x, y, z)) / abs(float(z))
        a = m @ (d * data.clip_start)
        b = m @ (d * data.clip_end)
    return a, (b - a).normalized(), (b - a).length


def triangle(me, face, location):
    for t in me.loop_triangles:
        if t.polygon_index != face:
            continue
        p, q, r = (np.array(me.vertices[i].co) for i in t.vertices)
        basis = np.stack((q - p, r - p), axis=1)
        weights, _, rank, _ = np.linalg.lstsq(basis, location - p, rcond=None)
        if rank != 2:
            continue
        b, c = weights
        if min(1 - b - c, b, c) >= -2e-5:
            return list(t.loops), np.array([1 - b - c, b, c])
    raise ValueError("Move off the boundary of the hit polygon")


def add_map(queues, row, kind, tex, layer, indices, weights):
    img = tex.image
    if img.library or img.is_dirty or len(img.packed_files) != 1:
        raise ValueError("Use a clean local packed image")
    uv = weights @ np.array([list(layer.uv[i].vector) for i in indices])
    if not np.isfinite(uv).all() or not ((uv >= 0) & (uv < 1)).all():
        raise ValueError("Choose an interior sample on a non-repeating map")
    queues[img, kind].append((row, uv, layer.name))


def inspect_face(r, hit, queues, row):
    _, location, normal, face, ob, mat = hit
    row.update(object=ob.name, face=face, normal=list(normal))
    if ob.type != "MESH" or ob.hide_render or face < 0:
        raise ValueError("Hit is hidden from rendering or is outside the mesh scope")
    require_plain(ob)
    if not np.allclose(np.array(mat), np.array(ob.matrix_world), atol=1e-5, rtol=0):
        raise ValueError("Instance transform differs from the original")
    me = ob.data
    if face >= len(me.polygons):
        raise ValueError("Missing original polygon")
    p = mat.inverted() @ location
    row.update(mesh=me.name, local=list(p))
    indices, w = triangle(me, face, np.array(p))
    row["loops"] = indices
    slot = me.polygons[face].material_index
    if slot >= len(ob.material_slots):
        raise ValueError("No material on this face")
    material = ob.material_slots[slot].material
    if not material or not material.node_tree:
        raise ValueError("No material graph")
    row["material"] = material.name
    try:
        if not me.uv_layers or not me.uv_layers[0].active_render:
            raise ValueError("Missing active UV0")
        layer = me.uv_layers[0]
        tex, _ = binding(material, layer.name, r.get("node_prefix"))
        add_map(queues, row, "base", tex, layer, indices, w)
    except ValueError as exc:
        row["unmeasured"]["base"] = str(exc)
    try:
        uv = r.get("uv", "AO")
        if len(me.uv_layers) < 2 or me.uv_layers[1].name != uv:
            raise ValueError("No matching second UV layer")
        nodes = []
        for n in material.node_tree.nodes:
            if (
                n.type != "TEX_IMAGE"
                or not n.image
                or n.image.colorspace_settings.name != "Non-Color"
            ):
                continue
            try:
                if mapped(n) == uv:
                    nodes.append(n)
            except ValueError:
                continue
        if len(nodes) != 1:
            raise ValueError("No unique direct Non-Color map on UV1")
        add_map(queues, row, "ao", nodes[0], me.uv_layers[1], indices, w)
    except ValueError as exc:
        row["unmeasured"]["ao"] = str(exc)


def samples(queues):
    # Load each map once. Incoming coordinates start at bottom left in Blender.
    for (img, kind), entries in queues.items():
        try:
            if kind == "ao" and (
                img.source != "FILE"
                or img.is_float
                or img.packed_file.data[24:26] not in (b"\x08\0", b"\x08\x02")
                or not img.packed_file.data.startswith(b"\x89PNG\r\n\x1a\n")
            ):
                raise ValueError("Read visibility only from a linear gray or RGB8 PNG")
            pixels = image_bytes(img) if kind == "base" else gray(img)
            sha = image_hash(img)
            h, w = pixels.shape[:2]
            for row, uv, layer in entries:
                x, y = np.floor(uv * [w, h]).astype(int)
                data = dict(
                    image=img.name,
                    sha256=sha,
                    layer=layer,
                    uv=uv.tolist(),
                    size=[w, h],
                    pixel=[int(x), int(h - 1 - y)],
                )
                if kind == "ao":
                    data["visibility"] = round(float(pixels[y, x]) / 255, 6)
                else:
                    data["srgb"] = bytes(pixels[y, x, :3]).hex().upper()
                    data["alpha"] = int(pixels[y, x, 3])
                row[kind] = data
            del pixels
        except ValueError as exc:
            for row, _, _ in entries:
                row["unmeasured"][kind] = str(exc)
        finally:
            img.buffers_free()


def trace(r):
    scene = bpy.context.scene
    scale = scene.unit_settings.scale_length
    graph = bpy.context.evaluated_depsgraph_get()
    rows = []
    queues = defaultdict(list)
    for spot in r["points"]:
        cam = scene.objects.get(spot["camera"])
        if cam is None or cam.type != "CAMERA":
            raise ValueError("Missing camera " + spot["camera"])
        a, d, limit = camera_ray(scene, cam.evaluated_get(graph), spot["xy"])
        hit = scene.ray_cast(graph, a, d, distance=limit)
        row = dict(**spot, unmeasured={}, failed=[])
        rows.append(row)
        if not hit[0]:
            row["unmeasured"]["surface"] = "No geometric hit inside the clip range"
            if "expect" in spot:
                row["failed"].append("object")
            continue
        row["at_m"] = list(hit[1] * scale)
        if "expect" in spot and hit[4].name != spot["expect"]:
            row["failed"].append("object")
        try:
            inspect_face(r, hit, queues, row)
        except ValueError as exc:
            row["unmeasured"]["surface"] = str(exc)
    samples(queues)
    for row in rows:
        if "range_visibility" in row and "ao" in row:
            lo, hi = row["range_visibility"]
            if not lo <= row["ao"]["visibility"] <= hi:
                row["failed"].append("visibility")
    failed = [a["id"] for a in rows if a["failed"]]
    partial = [
        a["id"]
        for a in rows
        if "base" not in a or ((r.get("require_ao") or "range_visibility" in a) and "ao" not in a)
    ]
    dest = Path(r["out"]) / "trace.json"
    save(
        dest,
        dict(
            source=r["base_sha256"],
            points=rows,
            scope="First geometric hit on the active view layer. Full camera gate. Nearest raw texel. Alpha, filtering, lighting and shader mixing are outside this test.",
        ),
    )
    data = dict(
        report=str(dest),
        report_sha256=digest(dest),
        probes=len(rows),
        failed=failed,
        unmeasured=partial,
        base_samples=sum("base" in row for row in rows),
        ao_samples=sum("ao" in row for row in rows),
    )
    if failed:
        return dict(
            status="failed",
            code="TRACE_CONFLICT",
            data=data,
            next="Inspect the first hit and layer values. Check an unexpected object for a gap or obstruction.",
        )
    if partial:
        return dict(
            status="needs_review",
            code="TRACE_INCOMPLETE",
            data=data,
            next="Inspect the missing samples and shader bindings.",
        )
    return dict(
        status="ok",
        code="TEXTURES_TRACED",
        data=data,
        next="Compare base paint, visibility and a lit view. Use contacts to test AO against geometry.",
    )
