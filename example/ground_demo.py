"""Build a small, independent stair and pier inspection in an empty Blender session."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def build(folder):
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.scale_length = 1.0

    def solid(name, ring, start, end, plane="XY"):
        # CCW outline viewed from the positive extrusion axis.
        def at(x, y, z):
            return (x, y, z) if plane == "XY" else (z, x, y)

        count = len(ring)
        points = [at(x, y, z) for z in (start, end) for x, y in ring]
        faces = [tuple(reversed(range(count))), tuple(range(count, 2 * count))]
        for i in range(count):
            j = (i + 1) % count
            faces.append((i, j, j + count, i + count))
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(points, [], faces)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(obj)
        return obj

    def box(name, a, b):
        x, y, z = a
        u, v, w = b
        return solid(name, [(x, y), (u, y), (u, v), (x, v)], z, w)

    box("Walk", (-1, -0.5, -0.12), (3, 0.7, 0))
    for label, x, foot in (("Stairs", 0, 0), ("Floating", 2, 0.0595)):
        # Identical upper levels and front line. Only the underside changes.
        profile = [(0, foot), (0.5, foot), (0.5, 0.12), (0.2, 0.12), (0.2, 0.06), (0, 0.06)]
        solid(label, profile, x - 0.75, x + 0.75, "YZ")
        box(label + "Sill", (x - 0.75, 0.50, 0.12), (x + 0.75, 0.65, 0.15))

    # The outer corner changes direction from east to north.
    box("Deck", (-1, 2, -0.45), (2, 4, 0))
    solid(
        "Curb",
        [(-0.8, 2.04), (1.96, 2.04), (1.96, 3.8), (1.86, 3.8), (1.86, 2.14), (-0.8, 2.14)],
        0,
        0.08,
    )
    # Two disjoint runs leave a visible gap without intersecting each other.
    box("ShortRail", (-0.8, 2.04, 0.0), (1.77, 2.14, 0.08))
    box("ReturnRail", (1.86, 2.21, 0), (1.96, 3.8, 0.08))
    # Keep both alternatives on separate decks in the same file.
    box("OtherDeck", (3, 2, -0.45), (6, 4, 0))
    for key in ("ShortRail", "ReturnRail"):
        bpy.data.objects[key].location.x = 4
        bpy.data.objects[key].select_set(True)
    bpy.context.view_layer.objects.active = bpy.data.objects["ShortRail"]
    if bpy.ops.object.join() != {"FINISHED"}:
        raise RuntimeError("Could not join the two disconnected test runs")
    bpy.context.view_layer.update()
    if bpy.ops.wm.save_as_mainfile(filepath=str(folder / "Sections.blend")) != {"FINISHED"}:
        raise RuntimeError("Could not save the practice scene")


def request(broken=False):
    x = 2 if broken else 0
    name = "Floating" if broken else "Stairs"
    offset = 4 if broken else 0
    tests = [
        dict(
            id="Entrance",
            kind="flight",
            object=name,
            hosts=["Walk"],
            toe_m=[x, 0, 0],
            sill_m=[x, 0.5, 0.12],
            width_m=1.4,
            runs_m=[0.2, 0.3],
            threshold=name + "Sill",
        ),
        dict(
            id="Pier",
            kind="edge",
            object="ShortRail" if broken else "Curb",
            deck="OtherDeck" if broken else "Deck",
            boundary_m=[[-0.8 + offset, 2, 0], [2 + offset, 2, 0], [2 + offset, 3.8, 0]],
            inside="left",
            width_m=0.1,
            height_m=0.08,
            inset_m=0.09,
        ),
    ]
    return dict(scene="build/ground/Sections.blend", tests=tests)


def main():
    sys.path.insert(0, str(ROOT / "tools"))
    from discovery import resolve_blender

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", default=os.environ.get("BLENDER_BIN"))
    parser.add_argument("--out", type=Path, default=ROOT / "build/ground")
    args = parser.parse_args()
    exe, _ = resolve_blender(args.blender)
    if not exe:
        parser.error("Set BLENDER_BIN or use --blender with a trusted Blender installation")
    folder = args.out.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    subprocess.run(
        [
            exe,
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "--python-exit-code",
            "1",
            "-P",
            str(Path(__file__).resolve()),
            "--",
            "make",
            str(folder),
        ],
        check=True,
    )
    for name, broken in (("good", False), ("bad", True)):
        spec = request(broken)
        spec["scene"] = str(folder / "Sections.blend")
        (folder / (name + ".json")).write_text(json.dumps(spec, indent=2), encoding="utf8")
    print("Saved practice scene and two check requests in", folder)


if __name__ == "__main__":
    if sys.argv[-3:-1] == ["--", "make"]:
        build(Path(sys.argv[-1]))
    else:
        main()
