"""Bounded SceneDesk edits for static meshes. Always work on an in-memory copy."""
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
from uuid import uuid4

import bpy
from mathutils import Matrix, Vector
import numpy as np

from contract import parse, validate, TOOLS
from evidence import digest

ASSET_KEY = "scene_asset_v1"


def objects():
    return [ob for ob in bpy.context.scene.objects if ob.type == "MESH"]


def object_named(name):
    ob = bpy.context.scene.objects.get(name)
    if not ob or ob.type != "MESH":
        raise ValueError("Missing mesh object in the active scene: " + name)
    if ob.library:
        raise ValueError("Use a local mesh for " + name)
    return ob


def unsupported(o):
    reasons = []
    if o.library or o.data.library or o.override_library:
        reasons.append("library")
    if o.parent or o.children:
        reasons.append("hierarchy")
    if o.constraints or o.modifiers or o.data.shape_keys:
        reasons.append("evaluated geometry")
    if o.animation_data or o.data.animation_data or o.rigid_body:
        reasons.append("animation")
    if o.instance_type != "NONE":
        reasons.append("procedural instances")
    if abs(o.matrix_world.to_3x3().determinant()) < 1e-12:
        reasons.append("singular transform")
    if len(o.users_scene) > 1:
        reasons.append("multiple scenes")
    return reasons


def require_plain(o):
    reasons = unsupported(o)
    if reasons:
        raise ValueError(o.name + " is outside static edit scope: " + ", ".join(reasons))
    return o


def rules(o):
    if ASSET_KEY not in o.data:
        return {}
    mark = parse(o.data[ASSET_KEY])
    variants = TOOLS["edit"][1]["properties"]["ops"]["items"]["oneOf"]
    schema = next(s for s in variants if s["properties"]["kind"]["enum"] == ["mark"])
    validate({**mark, "kind": "mark", "object": o.name}, schema)
    return mark


def peers(o):
    return sorted(x.name for x in bpy.data.objects if x.type == "MESH" and x.data == o.data)


def describe(o, users, scale):
    textures = []
    for i, slot in enumerate(o.material_slots):
        mat = slot.material
        if not mat or not mat.node_tree:
            continue
        for n in mat.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image:
                textures.append(
                    dict(
                        slot=i,
                        node=n.name,
                        image=n.image.name,
                        space=n.image.colorspace_settings.name,
                        packed=bool(n.image.packed_file),
                    )
                )
    try:
        profile = rules(o)
    except (ValueError, TypeError) as exc:
        profile = {"invalid": str(exc)}
    return dict(
        object=o.name,
        mesh=o.data.name,
        shared_by=len(users),
        peers=sorted(users)[:16],
        at_m=list(o.matrix_world.translation * scale),
        size_m=list(o.dimensions * scale),
        matrix_world=[list(row) for row in o.matrix_world],
        collections=sorted(c.name for c in o.users_collection),
        uv=[u.name for u in o.data.uv_layers],
        custom_normals=o.data.has_custom_normals,
        materials=[s.name for s in o.material_slots],
        images=textures,
        edit_blockers=unsupported(o),
        profile=profile,
    )


def catalog(r):
    all_objects = objects()
    users = defaultdict(list)
    scale = bpy.context.scene.unit_settings.scale_length
    for o in all_objects:
        users[o.data].append(o.name)
    if r.get("objects"):
        matches = [object_named(name) for name in r["objects"]]
    else:
        term = r.get("find", "").casefold()
        matches = sorted(
            (o for o in all_objects if term in (o.name + " " + o.data.name).casefold()),
            key=lambda o: o.name,
        )
    if "near_m" in r:
        center = Vector(r["near_m"])

        def distance(ob):
            points = [ob.matrix_world @ Vector(p) * scale for p in ob.bound_box]
            nearest = [max(min(x), min(c, max(x))) for c, x in zip(center, zip(*points))]
            return math.dist(center, nearest)

        matches = [
            o
            for dist, _, o in sorted((distance(o), o.name, o) for o in matches)
            if dist <= r["radius_m"]
        ]
    limit = r.get("limit", len(matches) if "objects" in r else 12)
    rows = [describe(o, users[o.data], scale) for o in matches[:limit]]
    return dict(
        objects=len(all_objects),
        meshes=len(users),
        matches=len(matches),
        engine=bpy.context.scene.render.engine,
        cameras=sorted(o.name for o in bpy.context.scene.objects if o.type == "CAMERA"),
        omitted=len(matches) - len(rows),
        items=rows,
        meters_per_unit=scale,
        scope="Active scene mesh objects. Catalog entries are not placement checks.",
    )


def destination(name):
    root = bpy.context.scene.collection
    if not name or name == root.name:
        return root
    c = bpy.data.collections.get(name)
    if not c or c not in tuple(root.children_recursive) or c.library:
        raise ValueError("Expected an existing local collection in this scene: " + name)
    return c


def set_transform(o, op):
    scale = bpy.context.scene.unit_settings.scale_length
    old = o.matrix_world.copy()
    position = Vector(op["at_m"]) / scale if "at_m" in op else old.translation.copy()
    position += Vector(op.get("delta_m", [0, 0, 0])) / scale
    target = Matrix.Rotation(math.radians(op.get("yaw_deg", 0)), 4, "Z") @ old
    target.translation = position
    o.matrix_world = target
    bpy.context.view_layer.update()
    if (
        max(abs(a - b) for left, right in zip(o.matrix_world, target) for a, b in zip(left, right))
        > 1e-5
    ):
        raise ValueError("Transform did not survive evaluation on " + o.name)
    return list(o.matrix_world.translation * scale)


def edit(op):
    k = op["kind"]
    name = op.get("name")
    if k == "collection":
        if bpy.data.collections.get(name) or name == bpy.context.scene.collection.name:
            raise ValueError("Collection already exists: " + name)
        destination(op.get("parent")).children.link(bpy.data.collections.new(name))
        return dict(kind=k, collection=name, parent=op.get("parent"))
    if name and bpy.data.objects.get(name):
        raise ValueError("Object name already in use: " + name)
    change = {"kind": k, "subject": op["object"]}
    if k == "append":
        if digest(op["library"]) != op["sha256"]:
            raise ValueError("Library changed")
        with bpy.data.libraries.load(op["library"], link=False) as (available, load):
            if op["object"] not in available.objects:
                raise ValueError("Missing source in library")
            load.objects = [op["object"]]
        o = load.objects[0]
        if o is None or o.type != "MESH":
            raise ValueError("Append requires one static mesh")
        require_plain(o)
        destination(op.get("collection")).objects.link(o)
        recorded = o.get("studio_meters_per_unit")
        supplied = op.get("source_meters_per_unit")
        if (
            recorded is not None
            and supplied is not None
            and not math.isclose(recorded, supplied, rel_tol=1e-6)
        ):
            raise ValueError("Library unit metadata conflicts with source_meters_per_unit")
        units = recorded if recorded is not None else supplied
        if not isinstance(units, (int, float)) or not math.isfinite(units) or units <= 0:
            raise ValueError("Set source_meters_per_unit from a catalog of the library")
        destination_unit = bpy.context.scene.unit_settings.scale_length
        o.scale *= units / destination_unit
        o["studio_meters_per_unit"] = destination_unit
        change["unit_factor"] = units / destination_unit
        o.name = name
        o["desk_origin"] = op["object"]
        o["desk_id"] = uuid4().hex
        bpy.context.view_layer.update()
    else:
        o = require_plain(object_named(op["object"]))
        if k == "remove":
            if o.users > len(o.users_collection) or o.use_fake_user:
                raise ValueError("Cannot remove a referenced object")
            bpy.data.objects.remove(o, do_unlink=True)
            return change
        if k == "instance":
            if "collection" not in op and len(o.users_collection) != 1:
                raise ValueError("Choose a destination collection for a multi-collection prototype")
            c = destination(op.get("collection", o.users_collection[0].name))
            o = o.copy()
            o.name = name
            o["desk_id"] = uuid4().hex
            c.objects.link(o)
            bpy.context.view_layer.update()
        elif k == "rename":
            o.name = name
        elif k == "unique":
            change["before"] = peers(o)
            o.data = o.data.copy()
        elif k == "relink":
            c = destination(op["collection"])
            change["from"] = sorted(col.name for col in o.users_collection)
            if o.name not in c.objects:
                c.objects.link(o)
            for col in tuple(o.users_collection):
                if col != c:
                    col.objects.unlink(o)
            change["to"] = c.name
        elif k == "mark":
            family = peers(o)
            if len(family) > 1 and not op.get("shared"):
                raise ValueError(
                    "Mark affects linked meshes. Use unique first or shared=true after reviewing peers."
                )
            for member in family:
                require_plain(object_named(member))
            profile = {k: op[k] for k in ("anchors", "front", "mobile") if k in op}
            o.data[ASSET_KEY] = json.dumps(profile, sort_keys=True, allow_nan=False)
            change.update(affected=family, profile=profile)
        elif k == "texture":
            if op["slot"] >= len(o.material_slots):
                raise ValueError("Missing material slot")
            slot = o.material_slots[op["slot"]]
            if not slot.material or not slot.material.node_tree:
                raise ValueError("Expected a node material")
            mat = slot.material.copy()
            tex = mat.node_tree.nodes.get(op["node"])
            if not tex or tex.type != "TEX_IMAGE" or not tex.image:
                raise ValueError("Choose an existing direct image node")
            image = bpy.data.images.load(op["image"], check_existing=False)
            if image.file_format != "PNG" or not all(image.size):
                raise ValueError("Expected a readable replacement PNG")
            image.colorspace_settings.name = tex.image.colorspace_settings.name
            image.alpha_mode = tex.image.alpha_mode
            image.pack()
            if (
                not image.packed_file
                or hashlib.sha256(image.packed_file.data).hexdigest() != op["sha256"]
            ):
                raise ValueError("Packed replacement differs from the declared PNG")
            tex.image = image
            slot.link = "OBJECT"
            slot.material = mat
            change.update(material=mat.name, image=image.name, sha256=op["sha256"])
    if k in ("append", "move", "instance"):
        change["at_m"] = set_transform(o, op)
    if name and o.name != name:
        raise ValueError("Blender renamed the requested object")
    change.update(object=o.name, mesh=o.data.name, linked=peers(o))
    return change


def fingerprint():
    """Hash the active scene's authored mesh buffers and material bindings, once per mesh."""
    scene = bpy.context.scene
    obs = sorted(objects(), key=lambda o: o.name)
    groups = defaultdict(hashlib.sha256)

    def record(key, *values):
        groups[key].update(
            json.dumps(values, separators=(",", ":"), allow_nan=False).encode() + b"\n"
        )

    def buffer(key, owner, rows, prop, width, integer=False):
        values = np.empty(len(rows) * width, np.int32 if integer else np.float32)
        if len(values):
            rows.foreach_get(prop, values)
        record(key, owner, prop, len(rows))
        groups[key].update(values.tobytes())

    memberships = defaultdict(list)
    for container in list(bpy.data.collections) + [sc.collection for sc in bpy.data.scenes]:
        for item in container.objects:
            memberships[item].append(container.name)
    record("layout", scene.name, scene.unit_settings.scale_length)
    for col in sorted(
        [scene.collection, *scene.collection.children_recursive], key=lambda c: c.name
    ):
        record("layout", col.name, sorted(c.name for c in col.children))
    for o in obs:
        record(
            "layout",
            o.name,
            o.data.name,
            [list(row) for row in o.matrix_world],
            sorted(memberships[o]),
            [(s.link, s.name) for s in o.material_slots],
            o.hide_render,
            o.hide_viewport,
            o.get("desk_id"),
            o.get("desk_origin"),
            o.get("studio_meters_per_unit"),
        )
    for m in sorted({o.data for o in obs}, key=lambda x: x.name):
        record("profiles", m.name, m.get(ASSET_KEY), m.has_custom_normals)
        buffer("positions", m.name, m.vertices, "co", 3)
        buffer("normals", m.name, m.corner_normals, "vector", 3)
        buffer("topology", m.name, m.loops, "vertex_index", 1, True)
        buffer("topology", m.name, m.polygons, "loop_start", 1, True)
        buffer("topology", m.name, m.polygons, "material_index", 1, True)
        for layer in m.uv_layers:
            record("uv", m.name, layer.name, layer.active_render)
            buffer("uv", m.name, layer.uv, "vector", 2)
    materials = {s.material for o in obs for s in o.material_slots if s.material}
    for mat in sorted(materials, key=lambda x: x.name):
        t = mat.node_tree
        if t:
            record(
                "materials",
                mat.name,
                sorted(
                    (n.name, n.type, n.image.name if n.type == "TEX_IMAGE" and n.image else "")
                    for n in t.nodes
                ),
                sorted(
                    (
                        l.from_node.name,
                        l.from_socket.identifier,
                        l.to_node.name,
                        l.to_socket.identifier,
                    )
                    for l in t.links
                ),
            )
    for img in sorted(bpy.data.images, key=lambda x: x.name):
        if img.packed_file and img.users:
            record(
                "packed",
                img.name,
                img.colorspace_settings.name,
                img.alpha_mode,
                hashlib.sha256(img.packed_file.data).hexdigest(),
            )
    return {key: h.hexdigest() for key, h in groups.items()}


def save_copy(path, open_scene):
    before = fingerprint()
    bpy.context.preferences.filepaths.save_version = 0
    # Avoid Blender desktop thumbnail writes outside the requested output.
    bpy.context.preferences.filepaths.file_preview_type = "NONE"
    if path.exists() or bpy.ops.wm.save_as_mainfile(
        filepath=str(path), copy=True, relative_remap=True
    ) != {"FINISHED"}:
        raise RuntimeError("Could not save to a fresh path")
    open_scene(path)
    after = fingerprint()
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    if changed:
        raise RuntimeError("Readback mismatch in " + ", ".join(changed))
    return before


def execute(tool, r, open_scene, native):
    from studio_checks import verify

    if tool == "catalog":
        return dict(
            code="CATALOG_READ",
            status="ok",
            data=catalog(r),
            next="Use source_sha256 as base_sha256. Check named subjects before previewing edits.",
        )
    data = {}
    if tool == "edit":
        data["changes"] = []
        for op in r["ops"]:
            data["changes"].append(edit(op))
            bpy.context.view_layer.update()
        data["ao_stale"] = any(
            op["kind"] in ("append", "instance", "move", "remove", "mark", "texture")
            for op in r["ops"]
        )
        data["saved"] = False
    tests = r.get("tests", [])
    if tests:
        data["checks"] = verify(tests, native)
        if data["checks"]["failed"]:
            return dict(
                code="CHECK_FAILED",
                status="failed",
                data=data,
                next="Inspect the failed witnesses and adjust a copy. No scene has been saved.",
            )
    else:
        data["checks"] = {"count": 0, "scope": "No geometric, placement or paint checks requested."}
    if tool == "check":
        return dict(
            code="CHECK_PASSED",
            status="ok",
            data=data,
            next="Only the declared tests passed. Inspect adjacent objects, views and AO separately.",
        )
    if not r.get("apply"):
        return dict(
            code="EDIT_PREVIEW",
            status="ok",
            data=data,
            next="Review changes, shared users and checks. Set apply=true, base_sha256 and a fresh out to save.",
        )
    path = Path(r["out"]) / "Pending.blend"
    data["readback"] = save_copy(path, open_scene)
    if tests:
        replay = verify(tests, native)
        if replay != data["checks"]:
            raise RuntimeError("Named checks changed on readback")
    data["saved"] = True
    return dict(
        code="EDIT_SAVED",
        status="ok",
        data=data,
        next="Inspect the copy and rerun the affected block audit. Refresh stale AO before sign-off.",
    )
