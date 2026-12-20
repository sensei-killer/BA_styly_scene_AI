"""Probe and rebake selected level receivers without erasing a shared AO page."""

import hashlib
from pathlib import Path
import struct
import zlib

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

from contact_metrics import FreeSpace, Strip, hemisphere, probes, residual, bilinear
from evidence import digest, save
from studio_ao import mobile
from studio_fit import inventory, install
from studio_scene import object_named, require_plain, fingerprint, save_copy
from studio_textures import read_buffer, geometry


def gray_png(path, data):
    def chunk(tag, value):
        return (
            struct.pack(">I", len(value)) + tag + value + struct.pack(">I", zlib.crc32(tag + value))
        )

    rows = b"".join(b"\0" + row.tobytes() for row in data[::-1])
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">II5B", data.shape[1], data.shape[0], 8, 0, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(rows, 6))
        + chunk(b"IEND", b"")
    )


def gray(image):
    w, h = image.size
    if not (1 < w <= 8192 and 1 < h <= 8192 and w * h <= 33554432):
        raise ValueError("Use a linear page up to 32 megapixels")
    raw = np.empty((h, w, 4), np.float32)
    image.pixels.foreach_get(raw.ravel())
    if (
        not np.isfinite(raw).all()
        or raw.min() < 0
        or raw.max() > 1
        or not np.all(raw[:, :, 3] == 1)
        or not np.array_equal(raw[:, :, 0], raw[:, :, 1])
        or not np.array_equal(raw[:, :, 1], raw[:, :, 2])
    ):
        raise ValueError("Use a dedicated grayscale AO page without opacity or other channels")
    return np.rint(raw[:, :, 0] * 255).astype(np.uint8)


def mapped(node):
    links = node.inputs["Vector"].links
    if (
        node.mute
        or len(links) != 1
        or not links[0].is_valid
        or links[0].is_muted
        or links[0].from_node.type != "UVMAP"
        or links[0].from_node.mute
        or links[0].from_node.from_instancer
        or node.projection != "FLAT"
    ):
        raise ValueError("Require a direct, named UV input on " + node.name)
    return links[0].from_node.uv_map


def independent(node, layer):
    links = node.inputs["Vector"].links
    if (
        len(links) == 1
        and links[0].is_valid
        and not links[0].is_muted
        and links[0].from_node.type == "TEX_COORD"
        and not links[0].from_node.mute
        and links[0].from_socket.identifier
        in ("Reflection", "Normal", "Generated", "Object", "Camera", "Window")
    ):
        return True
    uv = mapped(node)
    return bool(uv) and uv != layer


def resolve(name, layer):
    image = bpy.data.images.get(name)
    if (
        not image
        or image.library
        or image.is_dirty
        or image.is_float
        or image.colorspace_settings.name != "Non-Color"
        or image.source != "FILE"
        or len(image.packed_files) != 1
        or image.packed_file.data[24:26] not in (b"\x08\0", b"\x08\x02")
    ):
        raise ValueError("Expected one packed local gray or RGB8 linear PNG")
    if not image.packed_file.data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Expected a PNG")
    mats = set()
    for mat in bpy.data.materials:
        if not mat.node_tree:
            continue
        nodes = mat.node_tree.nodes
        hits = [n for n in nodes if n.type == "TEX_IMAGE" and n.image == image]
        if not hits:
            continue
        if (
            mat.library
            or len(hits) != 1
            or mapped(hits[0]) != layer
            or any(n.type == "GROUP" for n in nodes)
        ):
            raise ValueError("Ambiguous AO binding on " + mat.name)
        for n in nodes:
            if n.type == "TEX_IMAGE" and n.image and n != hits[0] and not independent(n, layer):
                raise ValueError("Another texture shares the AO coordinates")
        mats.add(mat)
    if not mats or bpy.data.user_map(subset={image})[image] - mats:
        raise ValueError("Missing direct AO users or an unsupported dependency")
    seen = set()
    top = 0.0
    for o in bpy.data.objects:
        if not any(slot.material in mats for slot in o.material_slots):
            continue
        if (
            o.type != "MESH"
            or any(slot.link != "DATA" for slot in o.material_slots)
            or o.library
            or o.data.library
            or o.modifiers
        ):
            raise ValueError("Unresolved AO user " + o.name)
        me = o.data
        if me in seen:
            continue
        seen.add(me)
        if (
            len(me.uv_layers) < 2
            or me.uv_layers[1].name != layer
            or not me.uv_layers[0].active_render
        ):
            raise ValueError("Expected active UV0 and named UV1 on " + me.name)
        values = read_buffer(me.uv_layers[1].uv, "vector", 2, np.float32)
        idx = read_buffer(me.polygons, "material_index", 1, np.int32).ravel()
        sel = np.isin(idx, [i for i, m in enumerate(me.materials) if m in mats])
        use = values[np.repeat(sel, read_buffer(me.polygons, "loop_total", 1, np.int32).ravel())]
        if len(use):
            if not np.isfinite(use).all() or use.min() < 0 or use.max() > 1:
                raise ValueError("Out-of-bounds AO on " + me.name)
            top = max(top, float(use[:, 1].max()))
    if any(me not in seen and any(m in mats for m in me.materials) for me in bpy.data.meshes):
        raise ValueError("Unresolved mesh user")
    return image, mats, seen, top


def render_objects():
    # A collection can be linked in several places. One visible path is enough.
    objects = set()

    def visit(node):
        if node.exclude or node.collection.hide_render:
            return
        objects.update(node.collection.objects)
        for child in node.children:
            visit(child)

    visit(bpy.context.view_layer.layer_collection)
    return objects


def caster_tree(lo, hi, scale, named, visible, solo=None):
    points = []
    tris = []
    included = []
    omitted = []
    for o in [solo] if solo else sorted(bpy.context.scene.objects, key=lambda o: o.name):
        if o.type != "MESH" or o.hide_render or o not in visible:
            continue
        corners = np.array([o.matrix_world @ Vector(v) for v in o.bound_box]) * scale
        if (lo > corners.max(0)).any() or (hi < corners.min(0)).any():
            continue
        if mobile(o, named):
            omitted.append(o.name)
            continue
        me = require_plain(o).data
        if not me.loop_triangles:
            continue
        tri = read_buffer(me.loop_triangles, "vertices", 3, np.int32)
        v = read_buffer(me.vertices, "co", 3, np.float32)
        m = np.array(o.matrix_world)
        p = (v @ m[:3, :3].T + m[:3, 3]) * scale
        xyz = p[tri]
        keep = ((xyz.max(axis=1) >= lo) & (xyz.min(axis=1) <= hi)).all(1)
        if not keep.any():
            continue
        included.append(o.name)
        who, ids = np.unique(tri[keep].ravel(), return_inverse=True)
        tris.extend((ids.reshape(-1, 3) + len(points)).tolist())
        points.extend(p[who].tolist())
    if not tris:
        raise ValueError("No static surfaces near receiver")
    return BVHTree.FromPolygons(points, tris, all_triangles=True), included, omitted


def visibility(tree, xyz, r):
    dirs = list(map(Vector, hemisphere(r.get("samples", 64))))
    rad = r.get("radius_m", 0.61)
    bias = r.get("bias_m", 0.006)
    power = r.get("power", 2.08)
    out = np.empty(len(xyz))
    cast = tree.ray_cast
    for i, (x, y, z) in enumerate(xyz):
        pos = Vector((x, y, z + bias))
        total = 0.0
        for d in dirs:
            dist = cast(pos, d, rad)[3]
            if dist is not None:
                total += max(0, 1 - dist / rad) ** 1.37
        out[i] = 0.175 + 0.825 * max(0.0, 1 - total / len(dirs)) ** power
    return out


def project(spec, o, mats, scale):
    z = spec["z_m"]
    xyz, _, slots = geometry(o, scale)
    xyz += np.array(o.matrix_world.translation) * scale
    idx = np.isin(slots, [i for i, m in enumerate(o.data.materials) if m in mats])
    idx &= (np.abs(xyz[:, :, 2] - z) < 0.0001).all(1)
    idx &= np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0])[:, 2] > 1e-10
    if not idx.any():
        raise ValueError("No upward level faces at this elevation on " + o.name)
    tris = o.data.loop_triangles
    loops = read_buffer(tris, "loops", 3, np.int32)
    polys = read_buffer(tris, "polygon_index", 1, np.int32).ravel()
    if np.isin(polys[~idx], polys[idx]).any():
        raise ValueError("Part of a polygon lies off the plane")
    return xyz[idx], loops[idx], np.unique(polys[idx]).tolist()


def contacts(r, open_scene):
    dest = Path(r["out"])
    scale = bpy.context.scene.unit_settings.scale_length
    apply = r.get("apply", False)
    patch = r.get("repair", False)
    named = set(r.get("mobile", []))
    for name in named:
        object_named(name)
    renderable = render_objects()
    if apply:
        baseline = fingerprint()
        expected = inventory()
    image, mats, meshes, top = resolve(r["image"], r.get("uv", "AO"))
    old = gray(image)
    image.buffers_free()
    h, w = old.shape
    page = old.copy()
    if patch and r.get("free_space"):

        def occupied():
            for me in sorted(meshes, key=lambda m: m.name):
                tris = me.loop_triangles
                slots = read_buffer(tris, "material_index", 1, np.int32).ravel()
                indices = read_buffer(tris, "loops", 3, np.int32)
                mask = np.isin(slots, [i for i, m in enumerate(me.materials) if m in mats])
                yield read_buffer(me.uv_layers[1].uv, "vector", 2, np.float32)[indices[mask]]

        band = FreeSpace(w, h, occupied(), r.get("padding", 8))
    else:
        band = Strip(w, h, top, r.get("padding", 8))
    stats = []
    edited = {}
    for spec in r["receivers"]:
        print("Probing contacts", spec, flush=True)
        o = require_plain(object_named(spec["object"]))
        me = o.data
        if me not in meshes or mobile(o, named) or o.hide_render or o not in renderable:
            raise ValueError("Use a static visible AO receiver on this page")
        peers = sorted(
            (p for p in bpy.data.objects if p.type == "MESH" and p.data == me), key=lambda p: p.name
        )
        shared = len(peers) > 1
        if shared:
            if not r.get("shared_self_only"):
                raise ValueError("Linked receivers require explicit shared_self_only")

            def direction(p):
                vec = np.array(p.matrix_world.to_3x3())[2]
                return vec / np.linalg.norm(vec)

            axis = direction(o)
            for user in peers:
                require_plain(user)
                if (
                    mobile(user, named)
                    or user.name not in bpy.context.scene.objects
                    or not np.allclose(direction(user), axis, atol=0.000001)
                    or user.matrix_world.to_3x3().determinant()
                    * o.matrix_world.to_3x3().determinant()
                    <= 0
                ):
                    raise ValueError("Shared receiver has incompatible users")
        if me.users > len(peers) + int(me.use_fake_user):
            raise ValueError("Unknown mesh reference on receiver")
        xyz, loops, faces = project(spec, o, mats, scale)
        layer = me.uv_layers[1].uv
        if me not in edited:
            edited[me] = read_buffer(layer, "vector", 2, np.float32), set()
        values, used = edited[me]
        ids, first, rev = np.unique(loops.ravel(), return_index=True, return_inverse=True)
        if used.intersection(ids.tolist()):
            raise ValueError("Overlapping repair targets")
        used.update(ids.tolist())
        corners = xyz.reshape(-1, 3)[first]
        q, uv, area = probes(xyz, values[loops])
        density = r.get("px_m", 22)
        margin = r.get("radius_m", 0.61) + band.padding / density + 0.12
        tree, casters, excluded = caster_tree(
            corners.min(0) - margin,
            corners.max(0) + margin,
            scale,
            named,
            renderable,
            o if shared else None,
        )
        truth = visibility(tree, q, r)
        tolerance = r.get("tolerance", 0.17)
        info = dict(
            **spec,
            mesh=me.name,
            faces=faces,
            triangles=len(xyz),
            casters=casters,
            excluded=excluded,
            linked=[p.name for p in peers],
            self_only=shared,
            uv_loops=len(ids),
            scale_ratios={
                p.name: (
                    np.linalg.norm(np.array(p.matrix_world.to_3x3()), axis=0)
                    / np.linalg.norm(np.array(o.matrix_world.to_3x3()), axis=0)
                )
                .round(5)
                .tolist()
                for p in peers
            }
            if shared
            else {},
            before=residual(truth, bilinear(old, uv) / 255, q, area, tolerance),
        )
        if patch:
            mapped_uv, loc, box = band.allocate(
                corners[:, :2], density, min(200000000 // r.get("samples", 64), 3000000)
            )
            x, y, dx, dy = box
            if len(loc) * r.get("samples", 64) > 200000000:
                raise ValueError("Split this projection or reduce the sample budget")
            z = xyz[0, 0, 2]
            pos = np.column_stack((loc, np.full(len(loc), z)))
            print("Sampling", len(loc), "texels", flush=True)
            new = visibility(tree, pos, r).reshape(dy, dx)
            page[y : y + dy, x : x + dx] = np.rint(new * 255).astype(np.uint8)
            values[ids] = mapped_uv
            _, proposed, _ = probes(xyz, values[loops])
            info.update(
                box_bottom_up=box,
                after=residual(truth, bilinear(page, proposed) / 255, q, area, tolerance),
            )
        stats.append(info)
    record = dict(
        source=r["base_sha256"],
        image=image.name,
        original=hashlib.sha256(image.packed_file.data).hexdigest(),
        size=[w, h],
        protected_v=top,
        receivers=stats,
        options={
            k: v for k, v in r.items() if k not in ("out", "scene", "apply", "preview_sha256")
        },
    )
    if patch:
        file = dest / "Contacts.png"
        gray_png(file, page)
        record.update(sha256=digest(file))
    path = dest / "contacts.json"
    save(path, record)
    data = dict(
        report=str(path),
        report_sha256=digest(path),
        saved=False,
        before=[s["before"]["dark_m2"] for s in stats],
        after=[s["after"]["dark_m2"] for s in stats] if patch else [],
        levels=[
            dict(
                object=s["object"],
                z_m=s["z_m"],
                self_only=s["self_only"],
                **{
                    phase: {
                        key: s[phase][key]
                        for key in ("dark_m2", "light_m2", "dark_fraction", "light_fraction")
                    }
                    for phase in ("before", "after")
                    if phase in s
                },
            )
            for s in stats
        ],
    )
    if r.get("preview_sha256", data["report_sha256"]) != data["report_sha256"]:
        return dict(
            status="failed",
            code="STALE_PREVIEW",
            data=data,
            next="Review the new projection and pin its report.",
        )
    failures = []
    for item in stats:
        summary = item["after" if patch else "before"]
        if any(
            summary[label + "_fraction"] > r.get("max_" + label + "_fraction", 0.02)
            for label in ("dark", "light")
        ):
            failures.append(dict(object=item["object"], z_m=item["z_m"]))
    if failures:
        data["failures"] = failures
        return dict(
            status="failed",
            code="CONTACT_RESIDUE",
            data=data,
            next="Inspect failed levels, bias, thin overlays and chart resolution.",
        )
    if apply:
        expected[image.name] = record["sha256"]
        for mesh, (val, _) in edited.items():
            mesh.uv_layers[1].uv.foreach_set("vector", val.ravel())
            if not np.array_equal(read_buffer(mesh.uv_layers[1].uv, "vector", 2, np.float32), val):
                raise RuntimeError("AO UV write failed")
        install(image, file, None)
        after = save_copy(dest / "Pending.blend", open_scene)
        changed = sorted(k for k in set(after) | set(baseline) if baseline.get(k) != after.get(k))
        if set(changed) - {"uv", "packed"} or inventory() != expected:
            raise RuntimeError("Unplanned change while rebaking")
        packed = bpy.data.images[r["image"]]
        if packed.colorspace_settings.name != "Non-Color" or not np.array_equal(gray(packed), page):
            raise RuntimeError("Linear AO changed after saving")
        data.update(readback=after, changed=changed, saved=True)
    return dict(
        status="ok",
        code="CONTACTS_REPAIRED" if apply else "CONTACTS_PREVIEW" if patch else "CONTACTS_CHECKED",
        data=data,
        next="Inspect lit and unlit views. Verify the caster list and rerun on the saved scene.",
    )
