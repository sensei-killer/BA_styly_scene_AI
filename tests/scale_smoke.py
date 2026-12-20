"""Check the released SD mesh, temporary comparison views and explicit append workflow."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from check_release import SCENES, SD_GUIDE, jpeg_check

BLENDER_CHECK = """
import bpy,sys,math,json
d=bpy.data
assert len(d.scenes)==len(d.meshes)==len(d.objects)==len(d.images)==len(d.materials)==1
assert not (d.armatures or d.actions or d.texts or d.libraries or d.shape_keys)
o=d.objects["SD_A"]
m=o.data
assert o.type=="MESH" and not (o.parent or o.constraints or o.modifiers or o.vertex_groups)
assert not any(t.animation_data for t in [o,m,d.scenes[0],d.materials[0],d.materials[0].node_tree])
assert all(not a.name.startswith("sd_") for a in m.attributes)
assert len(m.vertices)==1855 and len(m.loop_triangles)==3572
assert list(m.uv_layers.keys())==["UV0","UV_Paint"] and m.uv_layers[0].active_render
assert tuple(o.location)==(0,0,0) and tuple(o.scale)==(1,1,1) and min(v.co.z for v in m.vertices)==0
assert math.dist(o.dimensions,[.6668631,.2708792,.9303073])<1e-6
assert abs(o["body_height_m"]-o.dimensions.z)<1e-6 and abs(o["eye_height_m"]-.7474142)<1e-6
assert json.loads(m["scene_asset_v1"])["mobile"] and o["studio_meters_per_unit"]==1
assert d.images[0].packed_file and tuple(d.images[0].size)==(512,512)
assert all(p.startswith("//Textures") for p in bpy.utils.blend_paths(absolute=False,packed=True))
# Convert a test copy of the station to centimeters. Keep world heights fixed.
bpy.ops.wm.open_mainfile(filepath=sys.argv[-2],load_ui=False,use_scripts=False)
s=bpy.context.scene
s.unit_settings.scale_length=.01
for ob in s.objects:
    assert not ob.parent
    ob.location*=100
    if ob.type=="MESH":ob.scale*=100
    if ob.type=="CAMERA":
        ob.data.ortho_scale*=100
        ob.data.clip_end*=100
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1],copy=True)
"""


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def exercise(base, blender):
    def sample(name):
        req = json.loads((ROOT / "example" / (name + ".json")).read_text("utf8"))
        req["scene"] = str(ROOT / req["scene"])
        return req

    def call(tool, req, code="VIEWS_RENDERED", rc=0):
        p = subprocess.run(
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
            cwd=base,
            capture_output=True,
        )
        assert not p.stderr, p.stderr
        answer = json.loads(p.stdout)
        assert (p.returncode, answer["code"]) == (rc, code), answer
        print(code, flush=True)
        return answer["data"]

    lib = ROOT / SD_GUIDE
    assert digest(lib) == SCENES[SD_GUIDE]
    cm = base / "Centimeters.blend"
    check = base / "verify.py"
    check.write_text(BLENDER_CHECK, "utf8")
    original = sample("arcade-scale")
    subprocess.run(
        [
            blender,
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            str(lib),
            "--python-exit-code",
            "7",
            "-P",
            str(check),
            "--",
            original["scene"],
            str(cm),
        ],
        cwd=base,
        check=True,
    )
    for slug in ("arcade", "book-return"):
        req = sample(slug + "-scale")
        data = call("view", dict(req, width=768, samples=2, preview_max_bytes=8192))
        assert data["temporary"] and data["library_sha256"] == SCENES[SD_GUIDE]
        assert data["engine"] == data["saved_engine"]
        assert set(data["images"]) == set(data["previews"]) == {"lit", "base_color"}
        assert sum(p["bytes"] for p in data["previews"].values()) <= 8192
        for role, img in data["images"].items():
            path = Path(img["path"])
            assert digest(path) == img["sha256"] and path.stat().st_size == img["bytes"]
            thumb = data["previews"][role]
            small = Path(thumb["path"])
            assert small != path and small.parent == path.parent
            assert digest(small) == thumb["sha256"]
            assert small.stat().st_size == thumb["bytes"] <= 4096
            assert max(thumb["size"]) <= 640
            jpeg_check(small.read_bytes())
        row = data["checks"]["rows"][0]
        assert row["pass"] and row["sole_faces"] == 36 and row["gap_range_m"] == [0, 0]
        assert math.isclose(data["guides"][0]["eye_z_m"], 0.74741423, abs_tol=1e-6)
        assert not list((base / req["out"]).glob("*.blend*"))
        assert digest(req["scene"]) == req["base_sha256"]

    spec = original["scale_guides"][0]
    for z, reason in ((0.025, "GAP"), (-0.015, "BURIED")):
        req = dict(original, scale_guides=[dict(spec, at_m=[0, 0, z])], out=reason)
        failed = call("view", req, "CHECK_FAILED", 3)
        assert failed["checks"]["rows"][0]["failures"][reason] > 0
        assert not list((base / reason).glob("*.png"))
        assert not list((base / reason).glob("*.preview.jpg"))
    bad = dict(original, out="collision", scale_guides=[dict(spec, id="Plaza", hosts=["Ticket_A"])])
    call("view", bad, "INVALID_REQUEST", 2)
    spec2 = dict(id="Second", at_m=[0.2, -0.95, 0.3], height_m=0.8, yaw_deg=90)
    view = dict(
        original,
        scene=str(cm),
        base_sha256=digest(cm),
        out="pair",
        width=384,
        samples=2,
        frame_objects=["SD_Entrance", "Second"],
        scale_guides=[spec, spec2],
    )
    result = call("view", view)
    a, b = result["guides"]
    assert math.isclose(a["height_m"], 0.93030733, abs_tol=1e-6)
    assert math.isclose(b["eye_z_m"], 0.3 + 0.8 * 0.8034057, abs_tol=1e-6)
    assert math.isclose(b["pose_width_m"], 0.8 * 0.6668631 / 0.9303073, abs_tol=1e-6)
    assert not b["support_requested"] and result["checks"]["count"] == 1
    assert digest(cm) == view["base_sha256"]
    batch = sample("sd-append")
    batch["ops"][1]["library"] = str(lib)
    assert not call("edit", batch, "EDIT_PREVIEW")["saved"]
    saved = call("edit", dict(batch, out="copy", apply=True), "EDIT_SAVED")
    assert saved["checks"]["failed"] == 0
    item = call("catalog", dict(scene=saved["scene"], objects=["SD_Entrance"]), "CATALOG_READ")[
        "items"
    ][0]
    assert not item["edit_blockers"] and item["profile"]["mobile"]
    assert item["collections"] == ["ScaleReview"]
    bake = dict(object="Plaza", size=128, samples=8)
    clean = call(
        "ao", dict(bake, scene=batch["scene"], casters=["Ticket_A"], out="clean-ao"), "AO_BAKED"
    )
    with_model = call(
        "ao",
        dict(bake, scene=saved["scene"], casters=["Ticket_A", "SD_Entrance"], out="reference-ao"),
        "AO_BAKED",
    )
    assert with_model["excluded"] == ["SD_Entrance"] and with_model["casters"] == ["Ticket_A"]
    assert clean["sha256"] == with_model["sha256"] and clean["min"] < clean["max"]
    assert digest(lib) == SCENES[SD_GUIDE] and digest(batch["scene"]) == batch["base_sha256"]
    print("Static SD guide and placement checks passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", default=os.environ.get("BLENDER_BIN", "blender"))
    exe = shutil.which(parser.parse_args().blender)
    if not exe:
        parser.error("Set BLENDER_BIN or pass --blender")
    with tempfile.TemporaryDirectory(prefix="SD guide ") as folder:
        exercise(Path(folder), str(Path(exe).resolve()))
