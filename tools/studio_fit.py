"""Build base-color pages on a copy and verify their Blender bindings after reopening."""

from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np

from evidence import digest, save
from studio_color import binding, image_bytes, image_hash
from studio_scene import fingerprint, save_copy
from studio_textures import geometry, read_buffer
from texture_layout import Layout
from texture_paint import pigment, reduce_page, filter_chart
from paint_checks import source

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "example"))
from paint import png

CHART_KEY = "studio_atlas_v1"


def page_users(r):
    pages = {a["image"]: a for a in r["pages"]}
    for name, page in pages.items():
        img = bpy.data.images.get(name)
        if (
            not img
            or not img.packed_file
            or len(img.packed_files) != 1
            or img.library
            or img.source != "FILE"
            or img.colorspace_settings.name != "sRGB"
            or img.is_dirty
            or img.is_float
        ):
            raise ValueError("Select a local packed 8-bit sRGB file image: " + name)
        raw = img.packed_file.data
        if raw[:8] != b"\x89PNG\r\n\x1a\n" or raw[24:26] != b"\x08\x02":
            raise ValueError(
                "Only RGB8 PNG pages can be fitted. Keep cutout and packed masks separate: " + name
            )
        if hashlib.sha256(raw).hexdigest() != page["sha256"]:
            raise ValueError("Packed image revision changed: " + name)
        if CHART_KEY in img and ("repack" in page or "size" in page or page.get("divide", 1) > 1):
            raise ValueError("Already repacked. Fit from the original grid: " + name)
    refs = {}
    for mat in bpy.data.materials:
        if not mat.node_tree:
            continue
        nodes = [n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]
        hits = [n for n in nodes if n.image.name in pages]
        if not hits:
            continue
        if mat.library or len(hits) != 1:
            raise ValueError("Ambiguous or linked material: " + mat.name)
        tex = hits[0]
        name = tex.image.name
        if "repack" in pages[name] or pages[name].get("check_uv"):
            if any(n.type == "GROUP" for n in mat.node_tree.nodes):
                raise ValueError("Cannot prove independent UV use in a shader group: " + mat.name)
            for n in nodes:
                if n == tex:
                    continue
                links = n.inputs["Vector"].links
                if (
                    len(links) != 1
                    or links[0].from_node.type != "UVMAP"
                    or not links[0].from_node.uv_map
                    or links[0].from_node.mute
                    or links[0].is_muted
                    or not links[0].is_valid
                    or links[0].from_node.from_instancer
                ):
                    raise ValueError("Unresolved second texture on " + mat.name)
        refs[mat] = (name, tex, nodes)
    images = {bpy.data.images[k] for k in pages}
    for img, parents in bpy.data.user_map(subset=images).items():
        if any(p not in refs or refs[p][0] != img.name for p in parents):
            raise ValueError("Image has a non-material or shared node group user: " + img.name)
    users = defaultdict(dict)
    used_refs = set()
    mats = defaultdict(set)
    scales = {}
    links = defaultdict(set)
    hits = defaultdict(int)
    uv_seen = set()
    current = set(bpy.context.scene.objects)
    for scene in bpy.data.scenes:
        if scene != bpy.context.scene:
            current.difference_update(scene.objects)
    for o in bpy.data.objects:
        if o.type != "MESH":
            if any(s.material in refs for s in o.material_slots):
                raise ValueError("A non-mesh object uses a fitted page: " + o.name)
            continue
        mesh = o.data
        for idx, slot in enumerate(o.material_slots):
            m = slot.material
            if m not in refs:
                if slot.link != "DATA":
                    links[mesh].add(idx)
                continue
            if (
                o.library
                or mesh.library
                or slot.link != "DATA"
                or not mesh.uv_layers
                or not mesh.uv_layers[0].active_render
                or o.modifiers
                or mesh.shape_keys
                or o.animation_data
                or mesh.animation_data
                or o not in current
                or o.instance_type != "NONE"
                or o.constraints
            ):
                raise ValueError("Use local mesh slots and active UV0 on " + o.name)
            name, tex, nodes = refs[m]
            used_refs.add(m)
            uv = mesh.uv_layers[0].name
            uv_key = (m, tuple(mesh.uv_layers.keys()))
            if uv_key not in uv_seen:
                field, unused = binding(m, uv, r.get("node_prefix"))
                if field != tex or source(m, uv) != tex or tex.outputs["Alpha"].is_linked:
                    raise ValueError(
                        "Expected a direct RGB base texture without alpha use in " + m.name
                    )
                if "repack" in pages[name] or pages[name].get("check_uv"):
                    for n in nodes:
                        if (
                            n != tex
                            and n.inputs["Vector"].links[0].from_node.uv_map
                            not in mesh.uv_layers.keys()[1:]
                        ):
                            raise ValueError("A second map shares UV0 on " + m.name)
                uv_seen.add(uv_key)
            users[name].setdefault(mesh, set()).add(idx)
            mats[name].add(m.name)
            hits[name] += 1
        if any(slot.material in refs for slot in o.material_slots):
            t = np.array(o.matrix_world.to_3x3())
            if not np.isfinite(t).all() or abs(np.linalg.det(t)) < 1e-12:
                raise ValueError("Invalid scale on " + o.name)
            # A bounding metric covers the longest use along each local axis, including shear.
            # Selecting one placement by volume misses long, thin instances.
            axes = np.sqrt(np.abs(t.T @ t).sum(axis=1))
            scales[mesh] = (o, np.maximum(scales[mesh][1], axes) if mesh in scales else axes)
    if set(refs) != used_refs:
        raise ValueError("Resolve materials without mesh users before fitting")
    for name in pages:
        if not users[name]:
            raise ValueError("Image not used by any mesh slots: " + name)
        for mesh, indices in users[name].items():
            if links.get(mesh, set()) & indices:
                raise ValueError("Conflicting instance material on " + mesh.name)
    # Mesh data may survive without an object, for example in an asset library.
    # Such a mesh would keep the old UVs when an image was remapped globally.
    for mesh in bpy.data.meshes:
        if mesh not in scales and any(mat in refs for mat in mesh.materials):
            raise ValueError("Unresolved mesh user of a fitted page: " + mesh.name)
    return users, mats, hits, scales


def make_layout(r, meshes, scales, size):
    layout = Layout(r, size)
    scale = bpy.context.scene.unit_settings.scale_length
    for m, materials in sorted(meshes.items(), key=lambda p: p[0].name):
        tri = m.loop_triangles
        slot = read_buffer(tri, "material_index", 1, np.int32).ravel()
        mask = np.isin(slot, tuple(materials))
        if not np.any(mask):
            continue
        loops = read_buffer(tri, "loops", 3, np.int32)[mask]
        poly = read_buffer(tri, "polygon_index", 1, np.int32).ravel()[mask]
        obj, axes = scales[m]
        xyz, uv, _ = geometry(obj, scale, np.diag(axes))
        try:
            layout.insert(m.name, xyz[mask], uv[mask], loops, poly)
        except ValueError as exc:
            raise ValueError(m.name + ": " + str(exc)) from exc
    notes = layout.plan()
    worst = 0
    loops = 0
    for name in layout.bindings:
        ids, changed, error = layout.uv_changes(name)
        worst = max(worst, error)
        layer = bpy.data.meshes[name].uv_layers[0].uv
        values = read_buffer(layer, "vector", 2, np.float32)
        values[ids] = changed
        layer.foreach_set("vector", values.ravel())
        if not np.array_equal(read_buffer(layer, "vector", 2, np.float32), values):
            raise RuntimeError("UV readback mismatch: " + name)
        loops += len(ids)
    info = dict(
        padding=layout.padding,
        grid=r["grid"],
        charts=notes,
        uv_loops=loops,
        budget_fraction=layout.ratio,
        max_source_drift_px=worst,
        faces=layout.faces,
    )
    return layout, info


def install(old, file, layout):
    name = old.name
    props = {k: old[k] for k in old.keys() if k != CHART_KEY}
    new = bpy.data.images.load(str(file), check_existing=False)
    new.colorspace_settings.name = old.colorspace_settings.name
    new.alpha_mode = old.alpha_mode
    new.use_fake_user = old.use_fake_user
    new.pack()
    if not new.packed_file or image_hash(new) != digest(file):
        raise RuntimeError("Packing failed for " + name)
    for k, v in props.items():
        new[k] = v
    if layout:
        new[CHART_KEY] = json.dumps(layout, separators=(",", ":"))
    elif CHART_KEY in old:
        new[CHART_KEY] = old[CHART_KEY]
    # The open scene is still the input. save_copy rebases relative image paths on save.
    new.filepath_raw = bpy.path.relpath(str(file))
    for packed in new.packed_files:
        packed.filepath = "//Textures/" + file.name
    old.user_remap(new)
    bpy.data.images.remove(old)
    new.name = name
    if new.name != name:
        raise RuntimeError("Image name changed")
    new.buffers_free()


def secondary():
    h = hashlib.sha256()
    for m in sorted(bpy.data.meshes, key=lambda m: m.name):
        if m.users:
            for uv in list(m.uv_layers)[1:]:
                h.update((m.name + "/" + uv.name).encode())
                h.update(read_buffer(uv.uv, "vector", 2, np.float32).tobytes())
    return h.hexdigest()


def inventory():
    return {i.name: image_hash(i) for i in bpy.data.images if i.packed_file and i.users}


def replacement(path, w, h):
    import struct

    with Path(path).open("rb") as stream:
        header = stream.read(26)
    if header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" or header[16:26] != struct.pack(
        ">IIBB", w, h, 8, 2
    ):
        raise ValueError("A replacement must be a same-size RGB8 PNG")
    image = bpy.data.images.load(path, check_existing=False)
    try:
        data = image_bytes(image)
        if (data[:, :, 3] != 255).any():
            raise ValueError("No alpha in replacement paint")
        return data[::-1, :, :3].copy()
    finally:
        bpy.data.images.remove(image)


def fit(r, open_scene):
    folder = Path(r["out"])
    paints = {p["id"]: p for p in r.get("paints", [])}
    apply = r.get("apply", False)
    if apply:
        before = fingerprint()
        secondary_uv = secondary()
        expected = inventory()
    users, mats, hits, scales = page_users(r)
    folder.joinpath("Textures").mkdir()
    manifest = {}
    for i, page in enumerate(r["pages"]):
        name = page["image"]
        img = bpy.data.images[name]
        print("Fitting", i + 1, name, flush=True)
        raw = image_bytes(img)
        if np.any(raw[:, :, 3] != 255):
            raise ValueError("A mask or alpha page must remain unchanged: " + name)
        rgb = raw[::-1, :, :3]
        h, w = rgb.shape[:2]
        layout = None
        ledger = None
        if "replacement" in page:
            pixels = replacement(page["replacement"], w, h)
        elif "retouch" in page:
            from daylight_paint import retouch
            from contract import parse

            pixels, ledger = retouch(
                rgb, page["retouch"], paints, parse(img[CHART_KEY]) if CHART_KEY in img else None
            )
        elif "repack" in page:
            atlas, layout = make_layout(page["repack"], users[name], scales, (w, h))
            pixels = atlas.render(rgb, paints, page.get("paint"))
            del atlas
        else:
            painted = pigment(rgb, paints.get(page.get("paint")))
            if "size" in page:
                pixels = filter_chart(painted, *page["size"])
            else:
                pixels = reduce_page(painted, page.get("divide", 1))
            del painted
        del raw, rgb
        img.buffers_free()
        file = folder / "Textures" / ("Base_%03d.png" % i)
        png(file, pixels)
        stamp = digest(file)
        info = dict(
            file="Textures/" + file.name,
            source_sha256=page["sha256"],
            sha256=stamp,
            before=[w, h],
            after=list(pixels.shape[1::-1]),
            materials=sorted(mats[name]),
            mesh_slots=hits[name],
            unique_meshes=len(users[name]),
            layout=layout,
        )
        if ledger is not None:
            info["retouched"] = ledger
        if "replacement" in page:
            info["replacement_sha256"] = page["replacement_sha256"]
        if not layout and CHART_KEY in img:
            info["retained_layout"] = json.loads(img[CHART_KEY])
        manifest[name] = info
        del pixels
        if apply:
            install(img, file, layout)
            expected[name] = stamp
    path = folder / "pages.json"
    save(path, dict(source=r["base_sha256"], pages=manifest))
    data = dict(
        pages=str(path),
        pages_sha256=digest(path),
        count=len(manifest),
        saved=False,
        before_texels=sum(a["before"][0] * a["before"][1] for a in manifest.values()),
        after_texels=sum(a["after"][0] * a["after"][1] for a in manifest.values()),
    )
    if r.get("preview_sha256", data["pages_sha256"]) != data["pages_sha256"]:
        return dict(
            status="failed",
            code="STALE_PREVIEW",
            data=data,
            next="Review this preview and pin pages_sha256 before saving a copy.",
        )
    if apply:
        after = save_copy(folder / "Pending.blend", open_scene)
        changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
        allowed = {"uv", "packed"} if any(m["layout"] for m in manifest.values()) else {"packed"}
        if set(changed) - allowed or secondary_uv != secondary() or inventory() != expected:
            raise RuntimeError(
                "Unplanned change to geometry, secondary UVs, slots or packed images"
            )
        for key, info in manifest.items():
            image = bpy.data.images[key]
            if (
                "retained_layout" in info
                and json.loads(image[CHART_KEY]) != info["retained_layout"]
            ):
                raise RuntimeError("Retained chart layout changed on " + key)
            if list(image.size) != info["after"] or (
                info["layout"] and json.loads(image[CHART_KEY]) != info["layout"]
            ):
                raise RuntimeError("Readback failed on " + key)
            image.buffers_free()
        data.update(
            readback=after,
            changed=changed,
            saved=True,
            secondary_uv_sha256=secondary_uv,
            untouched_packed=len(expected) - len(manifest),
        )
    return dict(
        code="TEXTURES_FITTED" if apply else "TEXTURES_PREVIEW",
        status="ok",
        data=data,
        next="Inspect the fitted scene with textures measure and matched cameras."
        if apply
        else "Inspect the page manifest and artwork. Use apply and a fresh output folder to save the copy.",
    )
