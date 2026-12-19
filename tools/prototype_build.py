"""Author a local prototype, its painted charts, UV1 and append operation."""
import json
from pathlib import Path

import bpy
from mathutils import Vector
import numpy as np

from evidence import digest, save
from palette import load_profile
from prototype_mesh import design
from prototype_paint import atlas, project
from studio_practice import environment
from studio_scene import ASSET_KEY, save_copy
from studio_checks import verify
from ao_layout import unwrap, check_charts
from kit import instance, layer, image_material


def camera_for(mesh):
    scene = bpy.context.scene
    environment(layer("Review"))
    cam = scene.camera
    cam.name = "PrototypeView"
    low, high = np.min([tuple(v.co) for v in mesh.vertices], axis=0), np.max(
        [tuple(v.co) for v in mesh.vertices], axis=0
    )
    center = Vector((low + high) / 2)
    size = max(high - low)
    cam.location = center + Vector((1.4, -3.1, 1.25)) * size
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_start = max(0.0001, size / 10000)
    cam.data.clip_end = max(100, size * 10)
    cam.data.ortho_scale = size * 1.82
    return [low.tolist(), high.tolist()]


def probes(mesh, obj, skin, atlas_rgb, charts, filename):
    """Sample a specified printed texel. The target is the chart, not its recipe tint."""
    tests = []
    for name, chart in charts.items():
        faces = [tri for tri in mesh.loop_triangles if skin.charts[tri.polygon_index][0] == name]
        t = max(faces, key=lambda tri: tri.area)
        uv = [tuple(mesh.uv_layers[0].uv[i].vector) for i in t.loops]
        for factor in ((0.227, 0.315, 0.458), (0.351, 0.408, 0.241), (0.482, 0.267, 0.251)):
            u, v = np.dot(factor, uv) * atlas_rgb.shape[1::-1]
            if min(abs(u - round(u)), abs(v - round(v))) > 0.01:
                break
        x, y = int(u), len(atlas_rgb) - 1 - int(v)
        point = np.dot(factor, [tuple(mesh.vertices[i].co) for i in t.vertices])
        color = bytes(atlas_rgb[y, x]).hex().upper()
        chart["sample"] = {"xy": [x, y], "hex": color, "face": t.polygon_index}
        tests.append(
            dict(
                kind="color",
                id=name,
                object=obj.name,
                point=point.tolist(),
                normal=list(t.normal),
                image=filename,
                hex=color,
                alpha="opaque",
            )
        )
    return tests


def measure_paint(obj, skin, charts):
    """Report actual UV0 coverage per finish after reopening, including narrow returns."""
    from studio_textures import geometry, read_buffer
    from texture_metrics import footprint, coverage
    from paint_checks import source

    mesh = obj.data
    image = source(obj.material_slots[0].material, mesh.uv_layers[0].name).image
    xyz, uv, _ = geometry(obj, bpy.context.scene.unit_settings.scale_length)
    rows = footprint(xyz, uv * np.asarray(image.size))
    polygons = read_buffer(mesh.loop_triangles, "polygon_index", 1, np.int32).ravel()
    names = np.array([name for name, coords in skin.charts])[polygons]
    for key, chart in charts.items():
        chart["coverage"] = coverage(rows[names == key])
    return coverage(rows)


def build(r, open_scene):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    folder = Path(r["out"])
    tex = folder / "Textures"
    tex.mkdir()
    skin = design(r)
    colors = {
        s["role"]: s["hex"] for s in load_profile(r["profile"], r["profile_sha256"])["swatches"]
    }
    budget = r.get("texture_budget", {})
    data, charts, path = atlas(
        tex, r["finishes"], colors, r.get("seed", 482), r["name"], skin, budget
    )
    mat = image_material("M_" + r["name"], path)
    mesh = bpy.data.meshes.new("SM_" + r["name"])
    mesh.from_pydata(skin.vertices, [], skin.faces, shade_flat=False)
    if mesh.validate():
        raise ValueError("Blender repaired invalid mesh data")
    mesh.materials.append(mat)
    uv = mesh.uv_layers.new(name="UVMap")
    corners = [
        project(charts[name], u, v, data.shape[1::-1])
        for name, coords in skin.charts
        for u, v in coords
    ]
    uv.uv.foreach_set("vector", np.asarray(corners, np.float32).ravel())
    mesh.update()
    mesh.normals_split_custom_set(skin.normals)
    mesh.update()
    obj = instance(layer("Prototype"), r["name"], mesh, (0, 0, 0))
    profile = {"front": [0, -1, 0], "mobile": False, "anchors": []}
    mesh[ASSET_KEY] = json.dumps(profile)
    obj["studio_meters_per_unit"] = 1.0
    layout = unwrap({"Part": mesh}, 1024)
    check_charts([mesh], 1024, layout["padding_px"])
    bounds = camera_for(mesh)
    bpy.context.view_layer.update()
    tests = probes(mesh, obj, skin, data, charts, path.name)
    target = folder / "Prototype.blend"
    readback = save_copy(target, open_scene)
    actual = measure_paint(bpy.context.scene.objects[r["name"]], skin, charts)
    report = verify(tests, None)
    if report["failed"]:
        raise RuntimeError(
            "UV0 readback failed on " + str([s for s in report["rows"] if not s["pass"]])
        )
    key = digest(target)
    base = {"scene": str(target), "base_sha256": key}
    save(folder / "check.json", {**base, "tests": tests})
    density = budget.get("px_m", 120)
    save(
        folder / "measure.json",
        dict(
            kind="measure",
            source=str(target),
            source_sha256=key,
            out=str(folder / "density"),
            alpha="opaque",
            require_complete=True,
            max_page_side=budget.get("max_side", 2048),
            roles=[
                dict(role="Prototype", object=r["name"], range_px_m=[density * 0.5, density * 1.75])
            ],
        ),
    )
    save(
        folder / "view.json",
        {**base, "camera": "PrototypeView", "base_color": True, "out": str(folder / "views")},
    )
    op = dict(
        kind="append",
        object=r["name"],
        name=r["name"],
        library=str(target),
        sha256=key,
        at_m=[0, 0, 0],
        source_meters_per_unit=1,
    )
    save(folder / "append-op.json", op)
    save(
        folder / "charts.json",
        {
            "profile_sha256": r["profile_sha256"],
            "charts": charts,
            "texture_size": list(data.shape[1::-1]),
            "target_px_m": density,
            "coverage": actual,
            "atlas_sha256": digest(path),
            "ao_unwrap": layout,
        },
    )
    detail = dict(
        scene=str(target),
        scene_sha256=key,
        readback=readback,
        object=r["name"],
        vertices=len(skin.vertices),
        faces=len(skin.faces),
        volume_m3=skin.volume,
        bounds_m=bounds,
        front_local=profile["front"],
        material="M_" + r["name"],
        atlas=str(path),
        texture_size=list(data.shape[1::-1]),
        target_px_m=density,
        coverage=actual,
        measure_request=str(folder / "measure.json"),
        charts=str(folder / "charts.json"),
        profile_sha256=r["profile_sha256"],
        check_request=str(folder / "check.json"),
        view_request=str(folder / "view.json"),
        swatches_checked=len(tests),
        append_op=op,
        uv1="AO",
        baked_ao=False,
    )
    if r["kind"] == "wall":
        detail["opening_centers_local"] = [
            [a["x_m"], r["depth_m"] / 2, a["bottom_m"]] for a in r["openings"] if "infill" not in a
        ]
    if r["kind"] == "sweep":
        detail["end_centers_local"] = [r["path_m"][i] for i in (0, -1)]
    return dict(
        status="ok",
        code="PROTOTYPE_BUILT",
        data=detail,
        next="Review coverage or run textures with measure_request. Render view_request. Set append_op.at_m in an edit preview, then check the actual site and bake AO.",
    )
