"""Export this teaching block and verify the re-import, including shared instances.

This uses a background process and is specific to the sample's single-slot
meshes, unapplied object transforms and file-backed Base Color nodes.
"""
import bpy
import json
import hashlib
import numpy as np
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
import occlusion


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def snapshot(objects):
    instances = {}
    geometry = {}
    for o in objects:
        if o.type != "MESH":
            continue
        me = o.data
        instances[o.name] = (me.name, np.array(o.matrix_world), [s.name for s in o.material_slots])
        if me.name in geometry:
            continue

        def field(data, key, n, kind="f"):
            a = np.empty(len(data) * n, kind)
            data.foreach_get(key, a)
            return a.reshape(-1, n)

        indices = field(me.loops, "vertex_index", 1, "i")[:, 0]
        geometry[me.name] = {
            "triangles": len(me.loop_triangles),
            "corners": field(me.vertices, "co", 3)[indices],
            "normals": field(me.corner_normals, "vector", 3),
            "uv": {layer.name: field(layer.uv, "vector", 2) for layer in me.uv_layers},
        }
    return instances, geometry


def run():
    path = Path(bpy.data.filepath)
    require(
        bpy.app.background
        and path.name == "SunnyQuay.blend"
        and bpy.context.scene.name == "SunnyQuay",
        "Use the generated file in a background process",
    )
    root = path.parent
    target = root / "SunnyQuay.fbx"
    report_path = root / "roundtrip.json"
    require(not target.exists() and not report_path.exists(), "Use a fresh build folder")
    group = bpy.data.collections["SunnyQuay"]
    before, meshes = snapshot(group.all_objects)
    manifest = json.loads((root / "ao.json").read_text("utf-8"))
    separate = occlusion.check_pages(group, manifest)
    images = {}
    for im in bpy.data.images:
        if im.type != "IMAGE":
            continue
        file = root / "Textures" / im.name
        require(
            file.is_file() and im.packed_file and im.packed_file.data == file.read_bytes(),
            "Missing or changed external image: " + im.name,
        )
        images[file.name] = hashlib.sha256(file.read_bytes()).hexdigest()
    # Set the export graph explicitly in this temporary process only.
    for mat in bpy.data.materials:
        nodes = mat.node_tree.nodes
        for n in list(nodes):
            if n.type == "OUTPUT_MATERIAL" and n.target == "EEVEE":
                nodes.remove(n)
        for n in nodes:
            if n.type == "OUTPUT_MATERIAL":
                n.is_active_output = True
    bpy.ops.object.select_all(action="DESELECT")
    for o in group.all_objects:
        o.select_set(o.type == "MESH")
    result = bpy.ops.export_scene.fbx(
        filepath=str(target),
        use_selection=True,
        object_types={"MESH"},
        use_mesh_modifiers=False,
        mesh_smooth_type="OFF",
        bake_anim=False,
        path_mode="RELATIVE",
        embed_textures=False,
        axis_forward="-Z",
        axis_up="Y",
        use_space_transform=True,
        apply_scale_options="FBX_SCALE_UNITS",
    )
    require(result == {"FINISHED"}, "FBX export failed")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    status = bpy.ops.wm.fbx_import(
        filepath=str(target), use_custom_normals=True, validate_meshes=True, use_anim=False
    )
    require(status == {"FINISHED"}, "FBX import failed")
    bpy.context.view_layer.update()
    after, rebuilt = snapshot(bpy.context.scene.objects)
    require(before.keys() == after.keys(), "Object list changed on import")
    require(len(meshes) == len(rebuilt), "Instances no longer share the expected mesh count")
    links = {}
    max_xyz = max_angle = max_uv = 0.0
    for name, (geo, transform, slots) in before.items():
        new, matrix, newslots = after[name]
        require(links.setdefault(geo, new) == new, "Shared mesh split: " + geo)
        require(slots == newslots, "Materials changed: " + name)
        require(
            np.isfinite(matrix).all() and np.max(abs(matrix - transform)) < 0.0001,
            "Transform changed: " + name,
        )
    for original, imported in links.items():
        a, b = meshes[original], rebuilt[imported]
        require(a["triangles"] == b["triangles"], "Triangle count changed: " + original)
        require(list(a["uv"]) == list(b["uv"]), "UV layer names/order changed: " + original)
        # The sample fixes the corner order. Deliberately flag reordering too.
        require(a["corners"].shape == b["corners"].shape, "Corner count changed: " + original)

        def delta(u, v):
            require(np.isfinite(v).all(), "Invalid buffer: " + original)
            return float(np.max(abs(u - v)))

        max_xyz = max(max_xyz, delta(a["corners"], b["corners"]))
        for key, uv in a["uv"].items():
            max_uv = max(max_uv, delta(uv, b["uv"][key]))
        u = a["normals"].astype("d")
        v = b["normals"].astype("d")
        length = np.linalg.norm(v, axis=1)
        require(np.max(abs(length - 1)) < 0.001, "Invalid normals: " + original)
        angle = np.degrees(np.arctan2(np.linalg.norm(np.cross(u, v), axis=1), (u * v).sum(axis=1)))
        max_angle = max(max_angle, float(angle.max()))
    require(
        max_xyz < 1e-4 and max_uv < 1e-5 and max_angle < 0.1,
        f"Inspect position/UV/normal differences: {max_xyz} / {max_uv} / {max_angle}",
    )
    tex = {}
    for mat in bpy.data.materials:
        for node in mat.node_tree.nodes:
            if node.type == "TEX_IMAGE" and node.image:
                p = Path(bpy.path.abspath(node.image.filepath)).resolve()
                require(p.parent == (root / "Textures").resolve(), "Unexpected texture directory")
                require(
                    hashlib.sha256(p.read_bytes()).hexdigest() == images[p.name], "Texture changed"
                )
                tex.setdefault(mat.name, set()).add(p.name)
    desired = {
        "M_Asphalt": {"BC_Asphalt.png"},
        "M_Quay": {"BC_Quay.png"},
        **{"M_Quay_" + page: {"BC_Quay.png"} for page in occlusion.PAGES},
    }
    require(tex == desired, "Check imported base color mapping: " + str(tex))
    stats = {
        "pass": True,
        "objects": len(before),
        "unique_meshes": len(meshes),
        "max_local_position_delta": max_xyz,
        "max_uv_delta": max_uv,
        "max_normal_degrees": max_angle,
        "images_sha256": images,
        "base_color": {k: sorted(v) for k, v in tex.items()},
        "separate_ao": separate,
    }
    report_path.write_text(json.dumps(stats, indent=2), "utf-8")
    print("ROUNDTRIP OK", len(before), "instances", max_angle, "degrees")


if __name__ == "__main__":
    run()
