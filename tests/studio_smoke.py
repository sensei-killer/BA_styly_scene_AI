"""Rehearse the full editing workflow in a fresh path with spaces. Requires Blender 5.3."""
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
sys.path.insert(0, str(ROOT / "example"))
from assemble import run, read

# All corruption is confined to a disposable practice file.
CONTROLS = """
import bpy,sys,numpy as np
from pathlib import Path
folder=Path(sys.argv[-2])
sys.path.insert(0,sys.argv[-1])
from paint import png
s=bpy.context.scene
img=bpy.data.images["CoralGate.png"]
raw=np.empty(len(img.pixels),np.float32)
img.pixels.foreach_get(raw)
rgb=raw.reshape(img.size[1],img.size[0],4)[::-1,:,:3]
png(folder/"Swap.png",np.rint(rgb[:,:,::-1]*255).astype(np.uint8))

def test_mesh(name,pts,faces):
    m=bpy.data.meshes.new(name)
    m.from_pydata(pts,[],faces)
    obj=bpy.data.objects.new(name,m)
    s.collection.objects.link(obj)
    return obj
test_mesh("Banked",[(5,-1,0),(7,-1,0),(7,1,0.2),(5,1,0.2)],[(0,1,2,3)])
test_mesh("Lip",[(5.3,.113,1.14),(6.7,.113,1.14),(6.7,.113,1.26),(5.3,.113,1.26)],[(0,1,2,3)])
test_mesh("Repeated",[(0,0,0),(1,0,0),(0,1,0)]*3,[(0,2,1),(3,5,4),(6,8,7)])
machine=s.objects["Ticket_A"]
machine.data.uv_layers[1].uv.foreach_set("vector",np.zeros(len(machine.data.loops)*2,np.float32))
bpy.ops.wm.save_as_mainfile(filepath=str(folder/"Controls.blend"),copy=True)
s.unit_settings.scale_length=0.01
bpy.ops.wm.save_as_mainfile(filepath=str(folder/"Centimeters.blend"),copy=True)
"""


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(condition, detail):
    if not condition:
        raise AssertionError(detail)


def exercise(folder, blender, native, render):
    def call(tool, request, expected, exit_code=0, accelerate=False):
        cmd = [sys.executable, "-B", str(ROOT / "tools/agent.py"), tool, "-", "--blender", blender]
        if accelerate:
            cmd.append("--native")
        run = subprocess.run(
            cmd, cwd=folder, input=json.dumps(request).encode("utf-8"), capture_output=True
        )
        require(len(run.stdout.splitlines()) == 1 and not run.stderr, run.stderr)
        row = json.loads(run.stdout)
        require((row["code"], run.returncode) == (expected, exit_code), row)
        print(tool, row["code"], flush=True)
        return row["data"]

    for name in ("arcade", "book-return"):
        scene = read(ROOT / "example" / (name + "-check.json"))
        scene["scene"] = str(ROOT / scene["scene"])
        result = call("check", scene, "CHECK_PASSED", accelerate=native)
        require(len(result["checks"]["rows"]) == len(scene["tests"]), result)
        require(sha(scene["scene"]) == scene["base_sha256"], "Showcase file changed")
    recipe = read(ROOT / "example/book-return.json")
    recipe["profile"] = str(ROOT / recipe["profile"])
    cabinet = call("prototype", recipe, "PROTOTYPE_BUILT")
    call("check", read(cabinet["check_request"]), "CHECK_PASSED")
    require(cabinet["texture_size"] == [256, 512], cabinet)
    density = call("textures", read(cabinet["measure_request"]), "TEXTURES_MEASURED")
    require(
        abs(density["roles"]["Prototype"]["px_m"][1] - cabinet["coverage"]["px_m"][1]) < 0.01,
        "UV density readback",
    )
    require(
        all("coverage" in c for c in read(cabinet["charts"])["charts"].values()), "Missing coverage"
    )

    demo = folder / "demo"
    assembled = run(demo, blender, render)
    gate = demo / "gate"
    original = read(gate / "catalog.json")
    fixed = read(gate / "recheck.json")
    fixed["base_sha256"] = sha(fixed["scene"])
    result = read(demo / "diagnose-result.json")["data"]["checks"]["rows"]
    ticket = next(t for t in result if t["id"] == "RightSole")
    require(ticket["anchors"][0]["gap_range_m"] == [0.011, 0.011], ticket)
    walk = next(t for t in result if t["id"] == "Walk")
    require(walk["unsupported"] == 0 and set(walk["blockers"]) == {"PierBoard"}, walk)
    repair = read(demo / "repair-result.json")["data"]
    before = read(demo / "start-result.json")["data"]["readback"]
    changed = {k for k in before if before[k] != repair["readback"][k]}
    require(changed == {"layout"}, changed)
    require(repair["ao_stale"], repair)
    require(sha(original["scene"]) == original["base_sha256"], "Source changed")
    rejected = dict(read(gate / "apply.json"), scene=fixed["scene"], out="stale")
    call("edit", rejected, "STALE_INPUT", 3)
    require(not (folder / "stale").exists(), "Stale write created an output")
    call("check", fixed, "CHECK_PASSED", accelerate=native)
    catalog = call(
        "catalog", dict(original, near_m=[1.22, 0.15, 0.3], radius_m=0.05), "CATALOG_READ"
    )
    require(catalog["matches"] == 1 and catalog["items"][0]["shared_by"] == 2, catalog)
    request = read(demo / "recheck.json")
    require(sha(assembled["scene"]) == request["base_sha256"], "Assembly hash mismatch")
    if native:
        call("check", request, "CHECK_PASSED", accelerate=True)
    portal = next(t for t in request["tests"] if t["kind"] == "portal")
    for x in (0, 2.1, 1.08):
        test = dict(portal, point=[x, 0.12, 0], obstacles=[])
        op = {"kind": "move", "object": portal["object"], "at_m": [0, 0, 0], "yaw_deg": 90}
        probe = dict(request, ops=[op], tests=[test])
        row = call("edit", probe, "EDIT_PREVIEW" if not x else "CHECK_FAILED", 3 if x else 0)
        if x:
            require(row["checks"]["rows"][0]["code"] in ("PORTAL_UNMATCHED", "BLOCKED_PATH"), row)
    report = call("tones", read(gate / "tones.json"), "TONES_MEASURED")
    require(read(report["profile"])["evidence_sha256"] == sha(report["evidence"]), report)
    for source in ("profile", "bands"):
        call("palette", {"kind": "starter", "profile": report[source]}, "PALETTE_READY")
    extra = dict(
        read(gate / "tones.json"),
        out="partial",
        roles=[{"role": "Missing", "object": "NoSuchPart"}],
    )
    call("tones", extra, "TONES_INCOMPLETE", 5)
    inject = folder / "controls.py"
    inject.write_text(CONTROLS, "utf8")
    subprocess.run(
        [
            blender,
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "--python-exit-code",
            "12",
            str(fixed["scene"]),
            "-P",
            str(inject),
            "--",
            str(folder),
            str(ROOT / "example"),
        ],
        cwd=folder,
        check=True,
    )
    path = dict(
        id="Ramp",
        kind="path",
        start_m=[6, -0.7, 0.03],
        end_m=[6, 0.7, 0.17],
        width_m=0.7,
        height_m=1.1,
        spacing_m=0.25,
        hosts=["Banked"],
        obstacles=["Lip"],
    )
    controls = dict(
        scene="Controls.blend",
        tests=[
            path,
            dict(path, id="NoLip", obstacles=["Ticket_A"]),
            {"id": "Copies", "kind": "joint", "objects": ["Plaza", "Repeated"], "min_area_m2": 0.8},
        ],
    )
    rows = call("check", controls, "CHECK_FAILED", 3)["checks"]["rows"]
    require(rows[0]["code"] == "BLOCKED_PATH" and rows[0]["unsupported"] == 0, rows)
    require(rows[1]["pass"] and rows[2]["code"] == "INTERSECTION", rows)
    invalid = dict(scene="Controls.blend", out="uv-error", object="Ticket_A", casters=[])
    call("ao", invalid, "INVALID_REQUEST", 2)
    base = {k: v for k, v in fixed.items() if k != "tests"}
    check = next(test for test in fixed["tests"] if test["kind"] == "color")
    op = dict(
        kind="texture",
        object="Ticket_A",
        slot=0,
        node="Base Color",
        image="Swap.png",
        sha256=sha(folder / "Swap.png"),
    )
    r = call(
        "edit",
        dict(base, ops=[op], tests=[dict(check, image="Swap.png")], apply=True, out="blocked"),
        "CHECK_FAILED",
        3,
    )
    require(r["checks"]["rows"][0]["code"] == "WRONG_COLOR", r)
    require(not list((folder / "blocked").glob("*.blend")), "Failed tests wrote a blend")
    r = call("edit", dict(base, ops=[op], apply=True, out="overridden"), "EDIT_SAVED")
    target = dict(scene=r["scene"], objects=["Ticket_A", "Ticket_B"])
    rows = call("catalog", target, "CATALOG_READ")["items"]
    require([t["images"][0]["image"] for t in rows] == ["Swap.png", "CoralGate.png"], rows)
    require(rows[0]["mesh"] == rows[1]["mesh"], rows)
    mark = dict(kind="mark", object="Ticket_B", anchors=[], front=[0, -1, 0], mobile=True)
    call("edit", dict(base, ops=[mark]), "INVALID_REQUEST", 2)
    moves = [
        dict(kind="unique", object="Ticket_B"),
        mark,
        dict(kind="collection", name="Group_B"),
        dict(kind="relink", object="Ticket_B", collection="Group_B"),
        dict(kind="rename", object="Ticket_B", name="Other"),
    ]
    change = call("edit", dict(base, ops=moves, apply=True, out="unique"), "EDIT_SAVED")
    items = call(
        "catalog", dict(scene=change["scene"], objects=["Other", "Ticket_A"]), "CATALOG_READ"
    )["items"]
    require(items[0]["collections"] == ["Group_B"] and items[0]["mesh"] != items[1]["mesh"], items)
    require(items[0]["profile"]["mobile"] and not items[1]["profile"]["mobile"], items)
    wrong = dict(
        kind="contact",
        id="Wrong",
        object="Ticket_A",
        points=[[0, 0, 0]],
        direction=[0, 0, -1],
        hosts=["EastPost"],
        obstacles=["Plaza"],
    )
    row = call("check", dict(base, tests=[wrong]), "CHECK_FAILED", 3)["checks"]["rows"][0]
    require(row["failures"] == {"WRONG_HOST": 1}, row)
    fail = dict(
        base,
        ops=[dict(kind="move", object="PierBoard", delta_m=[0, 0.3, 0])],
        tests=[t for t in fixed["tests"] if t["kind"] == "assembly"],
    )
    result = call("edit", fail, "CHECK_FAILED", 3)
    require(result["checks"]["rows"][0]["code"] == "LOOSE_PART", result)

    # Append a meter prototype into a centimeter project, link another copy and reopen.
    source = dict(read(demo / "shop-case/append-op.json"), at_m=[3, 0, 0])
    ops = [source, dict(kind="instance", object=source["name"], name="OtherLocker", at_m=[4, 0, 0])]
    centimeter = dict(scene="Centimeters.blend", base_sha256=sha(folder / "Centimeters.blend"))
    tests = read(demo / "shop-case/check.json")["tests"]
    rows = call(
        "edit",
        dict(centimeter, ops=ops, apply=True, out="unit-roundtrip", tests=tests),
        "EDIT_SAVED",
    )
    items = call(
        "catalog",
        dict(scene=rows["scene"], objects=[source["name"], "OtherLocker"]),
        "CATALOG_READ",
    )["items"]
    require(items[0]["mesh"] == items[1]["mesh"], items)
    for index, item in enumerate(items):
        require(
            math.dist(item["at_m"], [3 + index, 0, 0]) < 1e-5
            and math.dist(item["size_m"], [0.63, 0.43, 1.155]) < 1e-5,
            item,
        )
    ao = read(gate / "ao.json")
    included = call("ao", ao, "AO_BAKED")
    excluded = call("ao", dict(ao, mobile=["Ticket_B"], out="excluded"), "AO_BAKED")
    moved = call(
        "edit",
        dict(
            base,
            ops=[dict(kind="move", object="Ticket_B", delta_m=[0, 0.6, 0])],
            apply=True,
            out="moved",
        ),
        "EDIT_SAVED",
    )
    empty = call(
        "ao", dict(ao, scene=moved["scene"], mobile=["Ticket_B"], out="rebake"), "AO_BAKED"
    )
    require(
        included["sha256"] != excluded["sha256"] == empty["sha256"], [included, excluded, empty]
    )
    require(excluded["excluded"] == ["Ticket_B"] and excluded["readback"], excluded)
    require(sha(fixed["scene"]) == fixed["base_sha256"], "A source changed during the tests")
    print(
        "PASS. Prototypes, placement, color, AO, stale sources, units and Blender readback.",
        flush=True,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--blender", default=os.environ.get("BLENDER_BIN", "blender"))
    p.add_argument("--native", action="store_true")
    p.add_argument("--no-render", action="store_true")
    args = p.parse_args()
    exe = shutil.which(args.blender)
    if not exe:
        p.error("Specify a trusted --blender executable")
    with tempfile.TemporaryDirectory(prefix="Scene workflow ") as target:
        exercise(Path(target), str(Path(exe).resolve()), args.native, not args.no_render)


if __name__ == "__main__":
    main()
