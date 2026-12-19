"""Run with Blender in a fresh background process. Never writes to a source .blend."""
import argparse
from contextlib import contextmanager
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import paint
import district
import occlusion
from kit import image_material, layer, instance


def lighting(group, scene):
    sun = bpy.data.lights.new("SummerSun", "SUN")
    sun.energy = 2.72
    sun.angle = math.radians(5.5)
    sun.color = (1.0, 0.935, 0.844)
    ob = instance(group, "Sun", sun, (0, 0, 15))
    ob.rotation_euler = Vector((-0.57, 0.48, -0.89)).to_track_quat("-Z", "Y").to_euler()
    world = bpy.data.worlds.new("MarineSky")
    scene.world = world
    nodes = world.node_tree.nodes
    links = world.node_tree.links
    sky = nodes["Background"]
    # Keep cool skylight independent from the stronger visible horizon gradient.
    other = nodes.new("ShaderNodeBackground")
    other.inputs[0].default_value = (0.55, 0.72, 1.0, 1.0)
    other.inputs[1].default_value = 0.88
    path = nodes.new("ShaderNodeLightPath")
    mix = nodes.new("ShaderNodeMixShader")
    links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    links.new(other.outputs[0], mix.inputs[1])
    links.new(sky.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], nodes["World Output"].inputs[0])
    xyz = nodes.new("ShaderNodeSeparateXYZ")
    geo = nodes.new("ShaderNodeTexCoord")
    links.new(geo.outputs["Normal"], xyz.inputs[0])
    m = nodes.new("ShaderNodeMath")
    m.operation = "MULTIPLY"
    m.inputs[1].default_value = -2.1
    links.new(xyz.outputs[2], m.inputs[0])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.65, 0.89, 1.0, 1.0)
    ramp.color_ramp.elements[1].color = (0.044, 0.333, 0.96, 1.0)
    links.new(m.outputs[0], ramp.inputs[0])
    # Broad sunlit banks high above the harbor. Use direction so there is no sky seam.
    stretch = nodes.new("ShaderNodeVectorMath")
    stretch.operation = "MULTIPLY"
    stretch.inputs[1].default_value = (1.0, 1.0, 3.1)
    links.new(geo.outputs["Normal"], stretch.inputs[0])
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 4.2
    noise.inputs["Detail"].default_value = 4.5
    links.new(stretch.outputs[0], noise.inputs["Vector"])
    clouds = nodes.new("ShaderNodeValToRGB")
    clouds.color_ramp.elements[0].position = 0.53
    clouds.color_ramp.elements[1].position = 0.592
    links.new(noise.outputs[0], clouds.inputs[0])
    blend = nodes.new("ShaderNodeMixRGB")
    blend.inputs[2].default_value = (0.96, 0.989, 1.0, 1.0)
    links.new(clouds.outputs[0], blend.inputs[0])
    links.new(ramp.outputs[0], blend.inputs[1])
    links.new(blend.outputs[0], sky.inputs[0])
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 32
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = -0.17
    scene.render.resolution_percentage = 100
    # Blender can write the absolute project path to metadata even without a visible stamp.
    for prop in scene.render.bl_rna.properties:
        if (
            prop.identifier.startswith("use_stamp")
            and prop.type == "BOOLEAN"
            and not prop.is_readonly
        ):
            setattr(scene.render, prop.identifier, False)
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"


def create(settings, out, broken):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "SunnyQuay"
    scene.unit_settings.system = "METRIC"
    folder = out / "Textures"
    folder.mkdir()
    for name, texture, mat in [
        ("BC_Quay.png", paint.sheet(settings["seed"], settings["shops"]), "M_Quay"),
        ("BC_Asphalt.png", paint.road(settings["seed"], broken), "M_Asphalt"),
    ]:
        paint.png(folder / name, texture)
        image_material(mat, folder / name)
    # Publish the exact island rectangles for this build. Coordinates refer to the PNG.
    layout = {
        "image": "Textures/BC_Quay.png",
        "size_px": [paint.SIZE, paint.SIZE],
        "padding_px": paint.PAD,
        "coordinates": "Top-left X, Y, width, height in pixels. Padding is excluded.",
        "regions": paint.CELLS,
    }
    (out / "atlas.json").write_text(json.dumps(layout, indent=2) + "\n", encoding="utf-8")
    district_group = district.make(settings, broken)
    occlusion.bake(district_group, folder, settings.get("ao_strength", 0.94))
    review = layer("Review")
    lighting(review, scene)
    cameras = dict(settings["cameras"])
    cameras.setdefault(
        "Paint", json.loads((HERE / "scene.json").read_text("utf-8"))["cameras"]["Paint"]
    )
    cameras.setdefault("Bay", ((1.12, -6.85, 3.19), (3.12, -3.71, 0.46), 30))
    for name, (pos, target, lens) in cameras.items():
        cam = bpy.data.cameras.new("Lens_" + name)
        obj = instance(review, "Cam_" + name, cam, pos)
        obj.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        cam.clip_start = 0.016
        cam.lens = lens
        if name in ("Plan", "Seam"):
            cam.type = "ORTHO"
            cam.ortho_scale = lens
    scene.camera = bpy.data.objects["Cam_Street"]
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene["build_seed"] = settings["seed"]
    scene["fault_injection"] = broken
    bpy.context.view_layer.update()
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
                area.spaces.active.overlay.show_overlays = False
                area.spaces.active.shading.color_type = "TEXTURE"
    # Avoid Blender desktop thumbnail writes outside the requested output.
    bpy.context.preferences.filepaths.file_preview_type = "NONE"
    bpy.ops.wm.save_as_mainfile(
        filepath=str(out / "SunnyQuay.blend"), relative_remap=False, compress=True
    )
    return scene


AO_VIEWS = {"Occlusion": "Shop", "VanAO": "Bay", "EmptyBay": "Bay"}


@contextmanager
def inspect_view(scene, name):
    """Preview raw masks on unlit geometry. Keep non-receivers white."""
    if name not in AO_VIEWS:
        yield
        return
    van = scene.objects["Market_DeliveryVan_01"]
    hidden = van.hide_render
    exposure = scene.view_settings.exposure
    world = scene.world
    neutral = bpy.data.worlds.new("MaskBackdrop")
    neutral.node_tree.nodes["Background"].inputs[0].default_value = (0.32, 0.37, 0.42, 1)
    emitters, previous = [], []
    try:
        scene.world = neutral
        scene.view_settings.exposure = 0
        van.hide_render = name == "EmptyBay"
        for mat in bpy.data.materials:
            graph = mat.node_tree
            emit = graph.nodes.new("ShaderNodeEmission")
            emitters.append((graph, emit))
            tex = graph.nodes.get("AO linear")
            if tex:
                graph.links.new(tex.outputs["Color"], emit.inputs["Color"])
            else:
                emit.inputs[0].default_value = (1, 1, 1, 1)
            for node in graph.nodes:
                if node.type == "OUTPUT_MATERIAL":
                    socket = node.inputs["Surface"]
                    previous.append((graph, socket.links[0].from_socket, socket))
                    graph.links.new(emit.outputs[0], socket)
        yield
    finally:
        for graph, emit in emitters:
            graph.nodes.remove(emit)
        for graph, source, dest in previous:
            graph.links.new(source, dest)
        van.hide_render = hidden
        scene.view_settings.exposure = exposure
        scene.world = world
        bpy.data.worlds.remove(neutral)


def render(scene, views, width, folder):
    scene.render.resolution_x = width
    scene.render.resolution_y = round(width * 9 / 16)
    scene.render.use_persistent_data = True
    for name in views:
        if name == "BaseColor":
            sys.path.insert(0, str(HERE.parent / "tools"))
            from paint_checks import unlit

            unlit(scene)
        camera = "Paint" if name == "BaseColor" else AO_VIEWS.get(name, name)
        scene.camera = bpy.data.objects["Cam_" + camera]
        scene.render.filepath = str(folder / (name + ".png"))
        with inspect_view(scene, name):
            bpy.ops.render.render(write_still=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--settings", type=Path, default=HERE / "scene.json")
    p.add_argument("--faults", action="store_true")
    p.add_argument("--views", default="")
    p.add_argument("--width", type=int, default=1600)
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    if not bpy.app.background or bpy.data.filepath:
        raise RuntimeError("Use a new background Blender session without an input file")
    settings = json.loads(args.settings.read_text(encoding="utf-8-sig"))
    views = [v for v in args.views.split(",") if v]
    if not set(views) <= (set(settings["cameras"]) | set(AO_VIEWS) | {"Paint", "BaseColor", "Bay"}):
        p.error("Unknown view")
    if "BaseColor" in views and (views[-1] != "BaseColor" or views.count("BaseColor") > 1):
        p.error("Render BaseColor once, at the end")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    scene = create(settings, out, args.faults)
    if views:
        render(scene, views, args.width, out)
    print("BUILD OK", len(scene.objects), "objects", len(bpy.data.meshes), "prototypes")


if __name__ == "__main__":
    main()
