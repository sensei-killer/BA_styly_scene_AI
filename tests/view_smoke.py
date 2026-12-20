"""Exercise engine selection and bounded local previews with synthetic materials."""

import argparse
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from check_release import jpeg_check
from evidence import digest

# Make engine selection visible in the pixels. A metadata-only check would miss
# switching the engine back after capture or reading a stale preview.
SETUP = """
import bpy, sys
from pathlib import Path
root = Path(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.view_settings.view_transform = "Standard"
s.render.resolution_x = 400
s.render.resolution_y = 600
s.render.use_stamp = True
s.render.use_stamp_note = True
s.render.stamp_note_text = "PrivateTestStamp"
bpy.ops.object.camera_add(location=(0, 0, 4))
s.camera = bpy.context.object
s.camera.data.type = "ORTHO"
s.camera.data.ortho_scale = 1
bpy.ops.mesh.primitive_plane_add()
m = bpy.data.materials.new("Swatch")
bpy.context.object.data.materials.append(m)
tree = m.node_tree
tree.nodes.clear()
for target, color in (("ALL", (.04, .18, .72, 1)), ("EEVEE", (.72, .18, .04, 1))):
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    out.target = target
    out.is_active_output = True
    emitter = tree.nodes.new("ShaderNodeEmission")
    emitter.inputs["Color"].default_value = color
    tree.links.new(emitter.outputs[0], out.inputs[0])
bpy.context.preferences.filepaths.file_preview_type = "NONE"
for engine in ("BLENDER_EEVEE", "CYCLES", "BLENDER_WORKBENCH"):
    s.render.engine = engine
    bpy.ops.wm.save_as_mainfile(filepath=str(root / (engine + ".blend")), copy=True)
"""

READBACK = """
import bpy, sys, json
from pathlib import Path
for source, thumb, size, red in json.loads(Path(sys.argv[-1]).read_text("utf8")):
    def pixel(path, expected):
        im = bpy.data.images.load(path, check_existing=False)
        w, h = im.size
        assert [w, h] == expected, (w, h, expected)
        pos = 4 * ((h // 2) * w + w // 2)
        return list(im.pixels[pos:pos+3])
    rgb = pixel(source, [400, 600])
    assert rgb[0 if red else 2] > rgb[2 if red else 0] + .3, rgb
    if thumb:
        preview = pixel(thumb, size)
        assert max(abs(a - b) for a, b in zip(rgb, preview)) < .025, (rgb, preview)
"""


def exercise(root, blender):
    def script(name, code, arg):
        path = root / (name + ".py")
        path.write_text(code, "utf8")
        subprocess.run(
            [
                blender,
                "-b",
                "--factory-startup",
                "--disable-autoexec",
                "--python-exit-code",
                "12",
                "-P",
                path,
                "--",
                arg,
            ],
            check=True,
            cwd=root,
        )

    script("create", SETUP, root)
    samples = []

    def call(tool, req, code="VIEWS_RENDERED", rc=0):
        proc = subprocess.run(
            [
                sys.executable,
                "-B",
                "-S",
                str(ROOT / "tools/agent.py"),
                tool,
                "-",
                "--blender",
                blender,
            ],
            input=json.dumps(req).encode(),
            cwd=root,
            capture_output=True,
        )
        assert not proc.stderr, proc.stderr
        assert b"data:image/" not in proc.stdout and len(proc.stdout) < 8192
        reply = json.loads(proc.stdout)
        assert (proc.returncode, reply["code"]) == (rc, code), reply
        return reply["data"]

    eevee, cycles = "BLENDER_EEVEE", "CYCLES"
    for idx, (saved, opts) in enumerate(
        (
            (eevee, {}),
            (
                eevee,
                dict(engine=cycles, format="JPEG", preview_max_edge=128, preview_max_bytes=8192),
            ),
            (cycles, dict(engine="SCENE", preview=False)),
            (cycles, dict(engine=eevee, base_color=True)),
        )
    ):
        path = root / (saved + ".blend")
        before = digest(path)
        out = root / str(idx)
        req = dict(scene=str(path), out=str(out), base_sha256=before, width=400, samples=2, **opts)
        if not idx:
            catalog = call("catalog", dict(scene=str(path)), "CATALOG_READ")
            assert catalog["engine"] == saved
        if opts.get("base_color"):
            data = call("view", req, "BASE_COLOR_UNAVAILABLE", 5)
            assert data["reason"]
        else:
            data = call("view", req)
        engine = saved if opts.get("engine", "SCENE") == "SCENE" else opts["engine"]
        assert (data["saved_engine"], data["engine"], data["samples"]) == (saved, engine, 2)
        assert data["source_sha256"] == digest(path) == before
        assert data["size"] == [400, 600] and set(data["images"]) == {"lit"}
        assert set(data["previews"]) == ({"lit"} if opts.get("preview", True) else set())
        assert len(list(out.glob("*.preview.jpg"))) == len(data["previews"])
        original = data["images"]["lit"]
        preview = data["previews"].get("lit", {})
        for item in (original, preview):
            if item:
                p = Path(item["path"])
                assert p.parent == out and p.stat().st_size == item["bytes"]
                assert digest(p) == item["sha256"]
                assert b"PrivateTestStamp" not in p.read_bytes()
                if p.suffix == ".jpg":
                    jpeg_check(p.read_bytes())
        if preview:
            assert preview["bytes"] <= opts.get("preview_max_bytes", 98304)
            assert preview["size"] == ([85, 128] if idx == 1 else [400, 600])
        samples.append(
            [original["path"], preview.get("path"), preview.get("size"), engine == eevee]
        )

    # Workbench cannot provide a UV0 proof or accept Cycles/EEVEE samples.
    wb = dict(scene="BLENDER_WORKBENCH.blend", width=400, base_color=True)
    data = call("view", dict(wb, out="solid"), "BASE_COLOR_UNAVAILABLE", 5)
    assert data["engine"] == "BLENDER_WORKBENCH" and data["samples"] is None
    assert set(data["previews"]) == set(data["images"]) == {"lit"}
    call("view", dict(wb, samples=2, out="bad-samples"), "INVALID_REQUEST", 2)
    call(
        "view",
        dict(wb, preview=False, preview_max_edge=128, out="bad-limits"),
        "INVALID_REQUEST",
        2,
    )
    assert not (root / "bad-limits").exists()
    check = root / "pixels.json"
    check.write_text(json.dumps(samples), "utf8")
    script("compare", READBACK, check)
    print("Saved engines, explicit overrides, preview budgets and colors verified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", default=os.environ.get("BLENDER_BIN", "blender"))
    binary = shutil.which(parser.parse_args().blender)
    if not binary:
        parser.error("Set BLENDER_BIN or pass --blender")
    with tempfile.TemporaryDirectory(prefix="Camera previews ") as folder:
        exercise(Path(folder), str(Path(binary).resolve()))
