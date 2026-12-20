"""Build a small, intentionally flawed diagnostic scene on a trusted Blender install."""

import argparse
from pathlib import Path
import os
import shutil
import subprocess
import sys


def build(folder):
    import bpy
    import numpy as np

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from paint import png

    bpy.ops.wm.read_factory_settings(use_empty=True)
    folder = folder.resolve()
    scene = bpy.context.scene
    db = bpy.data
    image = np.zeros((128, 384, 3), np.uint8)
    column = np.arange(128)[:, None, None]
    image[:, :128] = [48, 71, 123] + column // 2
    image[:, 128:256] = [32, 156, 183] + column // 3
    image[:, 256:] = [222, 235, 250]
    for i in (0, 128):
        image[:, i + 62 : i + 65] = [174, 194, 215]
        image[62:65, i : i + 128] = [174, 194, 215]
    image[0:4, 303:314] = [80, 66, 61]
    png(folder / "Panels.png", image)
    visibility = np.full((256, 256, 3), 255, np.uint8)
    visibility[212:, 30:96] = 81
    png(folder / "Occlusion.png", visibility)
    mat = db.materials.new("Cladding")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    p = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")

    def texture(name, uv):
        t = nodes.new("ShaderNodeTexImage")
        file = (folder / name).resolve(strict=True)
        t.image = db.images.load(str(file), check_existing=False)
        t.image.pack()
        t.image.filepath_raw = "//" + name
        layer = nodes.new("ShaderNodeUVMap")
        layer.uv_map = uv
        links.new(layer.outputs["UV"], t.inputs["Vector"])
        return t

    paint = texture("Panels.png", "UVMap")
    links.new(paint.outputs[0], p.inputs["Base Color"])
    ao = texture("Occlusion.png", "AO")
    ao.image.colorspace_settings.name = "Non-Color"
    ao.label = "Separate visibility for export"
    nodes.active = paint

    def surface(name, plates):
        me = db.meshes.new(name)
        me.from_pydata(
            [v for _, pts in plates for v in pts],
            [],
            [tuple(range(4 * i, 4 * i + 4)) for i in range(len(plates))],
        )
        obj = db.objects.new(name, me)
        scene.collection.objects.link(obj)
        me.materials.append(mat)
        me.uv_layers.new(name="UVMap")
        me.uv_layers.new(name="AO")
        me.uv_layers[0].active_render = True
        for i, (k, _) in enumerate(plates):
            for j, (u, v) in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
                me.uv_layers[0].uv[i * 4 + j].vector = (
                    (k * 128 + 1 + u * 126) / 384,
                    (1 + v * 126) / 128,
                )
                me.uv_layers[1].uv[i * 4 + j].vector = (
                    ((121 + 12 * i + u * 8) / 256 if name == "Bays" else (5 + 109 * u) / 256),
                    (5 + v * 36) / 256,
                )
        return obj

    panes = [
        (0, [(-2, 0, 0.2), (0, 0, 0.2), (-0.48, 0.2, 2), (-1.52, 0.2, 2)]),
        (1, [(0, 0, 0.2), (2, 0, 0.2), (2, 0, 2), (0, 0, 2)]),
    ]
    for i in range(8):
        x = -2 + i * 0.5
        panes.append((2, [(x, 0, 0), (x + 0.5, 0, 0), (x + 0.5, 0, 0.2), (x, 0, 0.2)]))
    surface("Bays", panes)
    surface("Landing", [(2, [(-2, -1, 0), (2, -1, 0), (2, 0, 0), (-2, 0, 0)])])
    # A second, linked receiver has its own island and no neighboring casters.
    pad = surface("ServicePad", [(2, [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)])])
    for loop in pad.data.uv_layers[1].uv:
        loop.vector.y += 0.35
    pad.location.x = 5
    peer = pad.copy()
    peer.name = "ServicePad_B"
    peer.location.x = 9
    peer.scale = (1.25, 1.25, 1.25)
    scene.collection.objects.link(peer)
    bpy.ops.mesh.primitive_cube_add(size=0.35, location=(0.5, -0.5, 0.175))
    bpy.context.object.name = "Mobile_Car"
    cam = db.objects.new("Front", db.cameras.new("Front"))
    scene.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 4.8
    cam.location = (0, -5, 1)
    cam.rotation_euler.x = 1.5707963267948966
    scene.camera = cam
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    bpy.context.view_layer.update()
    bpy.context.preferences.filepaths.file_preview_type = "NONE"
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / "GlassHall.blend"), relative_remap=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", default=os.environ.get("BLENDER_BIN", "blender"))
    args = parser.parse_args()
    exe = shutil.which(args.blender)
    if not exe:
        parser.error("Pass --blender or set BLENDER_BIN")
    folder = Path("build/daylight-demo").absolute().resolve()
    folder.mkdir(parents=True)
    subprocess.run(
        [
            exe,
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "--python-exit-code",
            "7",
            "-P",
            str(Path(__file__).resolve()),
            "--",
            str(folder),
        ],
        check=True,
    )


if __name__ == "__main__":
    if "bpy" in sys.modules and "--" in sys.argv:
        build(Path(sys.argv[-1]))
    else:
        main()
