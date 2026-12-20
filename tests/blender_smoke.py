"""End-to-end CLI test. All generated scenes and test edits stay in a temp directory."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools" / "agent.py"
EXAMPLE = ROOT / "example"

# Reconstruct the earlier four blocked approaches and overhanging fascia on a copy.
OBSTRUCTIONS = """
import bpy
from pathlib import Path
import sys
scene=bpy.context.scene
for key,x,y in [
    ("Planter_01",-8.29,-.45),("Soda_01",-4.069,-.51),
    ("Planter_04",-.323,-.44),("Planter_06",3.77,-.52)
]:
    scene.objects["Market_B04_"+key].location.xy=(x,y)
for i in range(1,5):
    me=scene.objects["Market_B04_Shop_%02d"%i].data
    found=0
    for v in me.vertices:
        if abs(v.co.x+1.995)<.0001 and 2.335<v.co.z<2.439:
            v.co.x=-2.022
            found+=1
    if not found:
        raise RuntimeError("Fascia control no longer matches the prototype")
    me.update()
target=Path(sys.argv[-1])
if target.exists():
    raise FileExistsError(target)
bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
"""


# Corrupt a second copy. Keep the original image on the machine but collapse the bank UVs.
BAD_PAINT = """
import bpy
import sys
import json
from pathlib import Path
from mathutils import Vector
scene=bpy.context.scene
root=Path(sys.argv[-1]).parent
config=json.loads((root/'example/checks.json').read_text(encoding='utf-8'))
def subject(key):
    rule=next(r for r in config['surfaces'] if r['id']==key)
    me=scene.objects[rule['object']].data
    face,=[poly for poly in me.polygons if (poly.center-Vector(rule['center'])).length<.0001]
    return me,face
# A different, highly detailed region of the same atlas will pass the numeric checks.
me,gate=subject('Tailgate')
van,front=subject('Grille')
for i,j in zip(gate.loop_indices,front.loop_indices):
    me.uv_layers[0].uv[i].vector=van.uv_layers[0].uv[j].vector.copy()
me,face=subject('BottleBank')
for i in face.loop_indices:
    me.uv_layers[0].uv[i].vector=(0.2,0.2)

# Assign the hatch an independent, completely flat 8-bit file with a full-sized chart.
me,face=subject('Hatch')
mat=me.materials[0].copy()
me.materials.append(mat)
face.material_index=len(me.materials)-1
tex=mat.node_tree.nodes["Base Color"]
flat=bpy.data.images.new("ControlOnly",width=256,height=256)
flat.generated_color=(.3,.42,.52,1.)
flat.filepath_raw=str(root/'Blank.png')
flat.file_format='PNG'
flat.save()
tex.image=bpy.data.images.load(flat.filepath_raw)
tex.image.pack()
for i,uv in zip(face.loop_indices,((0,0),(1,0),(1,1),(0,1))):
    me.uv_layers[0].uv[i].vector=uv
target=Path(sys.argv[-1])
if target.exists():
    raise FileExistsError(target)
bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
"""


def check(condition, detail):
    if not condition:
        raise AssertionError(detail)


def read(file):
    return json.loads(Path(file).read_text("utf-8"))


def wrong_charts(layout, surfaces):
    """Protect the meaning and orientation of each chart even after repacking."""
    charts = {
        "BottleBank": "Machine",
        "ServicePanel": "CaseSide",
        "CardReader": "Coin",
        "Hatch": "Pickup",
        "DoorGlass": "DoorCafe",
        "KickPlate": "KickA",
        "GlazedBase": "Charcoal",
        "ShopSign": "SignCafe",
        "Display01": "DrinkWindow",
        "Display02": "PostWindow",
        "Display03": "Bakery",
        "Display04": "Retail",
        "Menu": "Menu",
        "StopMap": "BusStop",
        "BenchSlat": "BenchOak",
        "SideGraphic": "VanSide",
        "OppositeGraphic": "VanFar",
        "Grille": "VanEnd",
        "Tailgate": "VanRear",
        "ReadingNook": "Hotel3",
        "Windshield": "Windshield",
        "Pavers": "Paving",
        "Stripe": "Crossing",
        "StormDrain": "Drain",
    }
    mismatches = []
    for row in surfaces:
        name = charts[row["id"]]
        x, y, w, h = layout["regions"][name]
        right, bottom = x + w - 1, y + h - 1
        expected = [[x, bottom], [right, bottom], [right, y], [x, y]]
        if row["corners_px"] != expected:
            mismatches.append(row["id"])
    return mismatches


def run(root, blender):
    def call(tool, request, code, exitcode=0):
        cmd = [sys.executable, str(CLI), tool, "-", "--blender", blender]
        result = subprocess.run(
            cmd, input=json.dumps(request).encode("utf-8"), capture_output=True, cwd=root
        )
        check(len(result.stdout.splitlines()) == 1, (result.stdout, result.stderr))
        response = json.loads(result.stdout)
        if response["code"] != code and "log" in response["data"]:
            log = root / response["data"]["log"]
            if log.is_file():
                print(log.read_text("utf-8", errors="replace")[-2500:])
        check(
            (response["tool"], response["code"], result.returncode) == (tool, code, exitcode),
            response,
        )
        print("OK", tool, code, flush=True)
        return response["data"]

    # Relative paths resolve against root, including when it contains spaces.
    shutil.copytree(EXAMPLE, root / "example")
    brief = read(root / "example/brief.json")
    checks = read(root / "example/checks.json")
    call("plan", read(root / "example/study.json"), "MASSING_CHECKED")
    early = call("blockout", read(root / "example/study-build.json"), "BLOCKOUT_BUILT")
    layout = read(early["layout"])
    check(len(layout["lots"]) == 10 and len(layout["reserves"]) == 4, layout["scope"])
    check(not any(row["guides"] for row in layout["lots"]), "Invented an entry during massing")
    call("plan", brief, "PLAN_CHECKED")
    call("entry", {"datum": "stairs"}, "MEASURE_SECTION", 5)
    mass = call("blockout", read(root / "example/blockout.json"), "BLOCKOUT_BUILT")
    lots = read(mass["layout"])["lots"]
    check(len(lots) == 4 and all(len(lot["guides"]) == 1 for lot in lots), lots)
    check(Path(mass["scene"]).is_file(), mass)
    check(set(mass["previews"]) == {"plan", "overview"}, mass)
    check(sum(v["bytes"] for v in mass["previews"].values()) <= 98304, mass)
    for view in ("plan", "overview"):
        check((Path(mass["out"]) / (view + ".png")).stat().st_size > 1024, view)
    changed = read(root / "example/brief.json")
    del changed["lots"][1]["frame"]
    changed["lots"][0]["center_m"][0] -= 30
    (root / "changed.json").write_text(json.dumps(changed), encoding="utf-8")
    call("blockout", {"brief": "changed.json", "out": "declined"}, "PLAN_FAILED", 3)
    check(not (root / "declined").exists(), "Rejected plan created files")
    data = call("build", dict(read(root / "example/build.json"), width=640), "DEMO_BUILT")
    check(data["expected_failures"] == ["PARTIAL_SUPPORT", "SILL_GAP", "TILE_SEAM"], data)
    check(data["fbx_checked"] and data["normal_delta_deg"] < 0.1, data)
    layout = read(data["atlas"])
    check(layout["regions"]["CaseSide"][2:] == [180, 428] and layout["padding_px"] == 8, layout)
    clean = Path(data["scene"])
    check((clean.parent / layout["image"]).is_file(), "Missing atlas image")
    manifest = read(data["ao"])
    pages = manifest["pages"]
    check(manifest["preview_strength"] == 0.94, manifest)
    check(sum(len(v["receivers"]) for v in pages.values()) == 18, manifest)
    check(len(pages) == 4 and data["counts"]["named_ao_probes"] == 10, data)
    check(set(read(clean.parent / "roundtrip.json")["separate_ao"].values()) == set(pages), pages)
    for key in ("Occlusion", "VanAO", "EmptyBay", "Bay"):
        check((clean.parent / (key + ".png")).stat().st_size > 1024, key)
    check(
        (clean.parent / "VanAO.png").read_bytes() != (clean.parent / "EmptyBay.png").read_bytes(),
        "Van visible in both controls",
    )
    original = hashlib.sha256(clean.read_bytes()).digest()
    control = Path(data["movement"])
    bad_bay = control.with_name("Contaminated.png")
    check(
        bad_bay.stat().st_size > 1024
        and bad_bay.read_bytes() != (clean.parent / "EmptyBay.png").read_bytes(),
        "Missing control bake",
    )
    movement = read(control)
    check(set(movement["pages"]) == set(pages), movement)
    check(max(movement["contaminated"].values()) < 0.5, movement)
    # A named probe works by itself. A wrong atlas or a false limit must fail.
    path = root / "probes.json"

    def probe_run(key, rules, code, rc):
        path.write_text(json.dumps({"ao_probes": rules}), encoding="utf-8")
        return call("audit", dict(scene=str(clean), checks=str(path), out=key), code, rc)

    probe_run("probe-only", checks["ao_probes"], "TARGETS_CHECKED", 0)
    probes = checks["ao_probes"]
    failures = probe_run(
        "probe-wrong",
        [
            dict(probes[0], image="AO_Van.png"),
            dict(probes[1], range=[0, 0.5]),
            dict(probes[2], point=[3.9, -3.26, 0.3]),
        ],
        "AUDIT_FAILED",
        3,
    )
    check(
        {e["item"]: e["code"] for e in failures["errors"]}
        == {"BayCenter": "AO_SOURCE", "BayLeft": "AO_VISIBILITY", "BayRight": "AO_SOURCE"},
        failures,
    )
    call("build", {"out": "build/pilot"}, "INVALID_REQUEST", 2)
    settings = read(root / "example/scene.json")
    settings["ao_strength"] = 0.0
    (root / "separate.json").write_text(json.dumps(settings), encoding="utf-8")
    independent = call(
        "build",
        {
            "out": "build/alternate",
            "settings": "separate.json",
            "fbx": False,
            "self_test": False,
        },
        "DEMO_BUILT",
    )
    check(not independent["fbx_checked"] and "expected_failures" not in independent, independent)
    check(read(independent["ao"])["preview_strength"] == 0, independent)
    for name in [*pages, "BC_Quay.png", "BC_Asphalt.png"]:
        first = clean.parent / "Textures" / name
        second = Path(independent["scene"]).parent / "Textures" / name
        check(first.read_bytes() == second.read_bytes(), "Preview strength changed " + name)
    survey = call("survey", dict(source=str(clean), out="survey"), "SURVEY_COMPLETE")
    check(survey["files"] == 1 and survey["totals"]["objects"] == 72, survey)
    inv = call("inventory", dict(scene=str(clean), out="index"), "INVENTORY_ONLY")
    check(inv["counts"]["named_contacts"] == 0 and inv["counts"]["objects"] == 72, inv)
    check(len(Path(inv["index"]).read_text("utf-8-sig").splitlines()) == 73, "Index size")
    machine = "Market_B04_Soda_01"
    chart = call(
        "inventory", dict(scene=str(clean), out="quads", face_objects=[machine]), "INVENTORY_ONLY"
    )
    info = read(chart["faces"])[machine]
    check(info["non_quads"] == 0 and chart["quad_counts"][machine] == len(info["quads"]), info)
    panel = next(r for r in info["quads"] if r["normal"] == [1, 0, 0])
    check(panel["image"] == "BC_Quay.png" and panel["span_px"] == 179, panel)
    call(
        "inventory",
        dict(scene=str(clean), out="unknown", face_objects=["NotHere"]),
        "INVALID_REQUEST",
        2,
    )
    target = dict(scene=str(clean), checks="example/checks.json", out="targets")
    call("audit", target, "TARGETS_CHECKED")
    call(
        "audit", dict(target, brief="example/study.json", out="study-review"), "INVALID_REQUEST", 2
    )
    check(not (root / "targets/review.json").exists(), "Unscoped review created")
    (root / "empty.json").write_text("{}", encoding="utf-8")
    call("audit", dict(target, checks="empty.json", out="empty"), "INVALID_REQUEST", 2)
    (root / "no-root.json").write_text(json.dumps(dict(checks, root="Missing")), encoding="utf-8")
    bad_root = call(
        "audit", dict(target, checks="no-root.json", out="wrong-scope"), "INVALID_REQUEST", 2
    )
    check("Missing" in bad_root["message"], bad_root)
    call("audit", dict(target, scene=mass["scene"], out="guide-only"), "INVALID_REQUEST", 2)
    faulty = clean.parents[1] / "faults/SunnyQuay.blend"
    bad = call("audit", dict(target, scene=str(faulty), out="fault-result"), "AUDIT_FAILED", 3)
    check(sorted(e["code"] for e in bad["errors"]) == data["expected_failures"], bad)
    request = read(root / "example/audit.json")
    measured = call("audit", request, "BLOCK_MEASURED")
    report = read(measured["report"])
    check(measured["obstacle_objects"] == 32 and measured["scope"]["entries"] == 4, measured)
    check(
        all(
            r["overflow_m"] == 0 and not r["entries"][0]["blocking_objects"]
            for r in report["block"]["buildings"]
        ),
        report["block"],
    )
    check(
        len(report["contacts"]) == 5 and report["contacts"][-1]["samples"] == 1313, report["counts"]
    )
    check(
        len(report["surfaces"]) == 24 and all(r["pass"] for r in report["surfaces"]),
        report["counts"],
    )
    mismatches = wrong_charts(layout, report["surfaces"])
    check(not mismatches, mismatches)
    check(report["paint_camera"] == "Cam_Paint", report["paint_camera"])
    for role in [*brief["cameras"], "paint", "base_color"]:
        path = Path(measured["out"]) / "views" / (role + ".png")
        check(path.stat().st_size > 1024 and path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", role)
    verify = read(root / "example/verify.json")
    pending = call("verify", verify, "REVIEW_PENDING", 5)
    check(set(pending["pending"]) == set(brief["cameras"]) | {"paint"}, pending)
    call("audit", dict(target, brief="example/brief.json", out="no-views"), "BLOCK_MEASURED")
    call("verify", {"run": "no-views"}, "VIEWS_REQUIRED", 5)
    pair = Path(measured["out"]) / "views"
    thumbs = measured["previews"]
    check(set(thumbs) == {"plan", "overview", "street", "low", "paint", "base_color"}, thumbs)
    check(sum(Path(v["path"]).stat().st_size for v in thumbs.values()) <= 98304, thumbs)
    check(measured["engine"] == "BLENDER_EEVEE", measured)
    check(
        (pair / "paint.png").read_bytes() != (pair / "base_color.png").read_bytes(),
        "Duplicate proofs",
    )
    paint_copy = root / "paint.blend"
    paint_script = root / "spoil.py"
    paint_script.write_text(BAD_PAINT, encoding="utf-8")
    subprocess.run(
        [
            blender,
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "--python-exit-code",
            "12",
            str(clean),
            "-P",
            str(paint_script),
            "--",
            str(paint_copy),
        ],
        check=True,
        cwd=root,
    )
    wanted = ("Hatch", "BottleBank", "ServicePanel", "CardReader", "Tailgate")
    subset = {rule["id"]: dict(rule) for rule in checks["surfaces"] if rule["id"] in wanted}
    subset["Hatch"]["image"] = "Blank.png"
    subset["ServicePanel"]["image"] = "Unrelated.png"
    subset["CardReader"]["center"] = [0, 0, 99]
    (root / "paint.json").write_text(
        json.dumps({"surfaces": list(subset.values())}), encoding="utf-8"
    )
    paint_failure = call(
        "audit",
        dict(target, scene=str(paint_copy), checks="paint.json", out="repaint"),
        "AUDIT_FAILED",
        3,
    )
    check(
        {e["item"]: e["code"] for e in paint_failure["errors"]}
        == {
            "BottleBank": "PAINT_SPAN",
            "Hatch": "PAINT_FLAT",
            "ServicePanel": "PAINT_SOURCE",
            "CardReader": "PAINT_TARGET",
        },
        paint_failure,
    )
    rows = read(root / "repaint/report.json")["surfaces"]
    gate = next(row for row in rows if row["id"] == "Tailgate")
    check(gate["pass"] and wrong_charts(layout, [gate]) == ["Tailgate"], gate)
    check(not (root / "repaint/review.json").exists(), "Failed paint check offered review")
    copy = root / "obstructions.blend"
    inject = root / "obstructions.py"
    inject.write_text(OBSTRUCTIONS, encoding="utf-8")
    subprocess.run(
        [
            blender,
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "--python-exit-code",
            "12",
            str(clean),
            "-P",
            str(inject),
            "--",
            str(copy),
        ],
        check=True,
        cwd=root,
    )
    failed = call(
        "audit",
        dict(target, scene=str(copy), brief="example/brief.json", out="old-row"),
        "AUDIT_FAILED",
        3,
    )
    check(
        Counter(e["code"] for e in failed["errors"]) == {"BLOCKED_ENTRY": 4, "LOT_OVERFLOW": 4},
        failed,
    )
    check(all(row["pass"] for row in read(failed["report"])["contacts"]), "Ground contacts changed")
    check(not (root / "old-row/manifest.json").exists(), "Failed review should not be signable")
    check(hashlib.sha256(clean.read_bytes()).digest() == original, "An input scene changed")
    with (root / "example/brief.json").open("ab") as stream:
        stream.write(b" ")
    stale = call("verify", verify, "STALE_EVIDENCE", 3)
    check(stale["changed"] == ["brief"], stale)
    print("PASS. Tested the eight operations, positive and negative controls, and review gates.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--blender", default=os.environ.get("BLENDER_BIN") or "blender")
    path = shutil.which(p.parse_args().blender)
    if not path:
        p.error("Supply the Blender executable using --blender or BLENDER_BIN")
    with tempfile.TemporaryDirectory(prefix="Sunny Quay ") as temp:
        run(Path(temp), str(Path(path).resolve()))


if __name__ == "__main__":
    main()
