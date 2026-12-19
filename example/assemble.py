"""An example agent client. All authoring and measurement go through the JSON interface."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(Path(path).read_text("utf-8"))


def run(out, blender=None, render=True):
    out = Path(out).absolute().resolve()
    out.mkdir(parents=True)

    def call(label, tool, request, expected):
        # Retain the exact request and machine response for the next agent.
        path = out / (label + ".json")
        path.write_text(json.dumps(request, indent=2) + "\n", "utf-8")
        command = [sys.executable, "-B", str(ROOT / "tools/agent.py"), tool, str(path)]
        if blender:
            command += ["--blender", blender]
        proc = subprocess.run(command, stdout=subprocess.PIPE, check=False)
        answer = json.loads(proc.stdout)
        (out / (label + "-result.json")).write_bytes(proc.stdout)
        print(label, answer["code"], flush=True)
        if (answer["code"], proc.returncode) != (expected, 3 if expected == "CHECK_FAILED" else 0):
            raise RuntimeError("See " + str(out / (label + "-result.json")))
        return answer["data"]

    gate = out / "gate"
    call("start", "practice", {"out": str(gate)}, "PRACTICE_READY")
    failed = call("diagnose", "check", read(gate / "broken.json"), "CHECK_FAILED")
    if {r["id"] for r in failed["checks"]["rows"] if not r["pass"]} != {"Walk", "RightSole"}:
        raise RuntimeError("Unexpected practice fault")
    call("repair-preview", "edit", read(gate / "preview.json"), "EDIT_PREVIEW")
    repaired = call("repair", "edit", read(gate / "apply.json"), "EDIT_SAVED")
    call("repair-check", "check", read(gate / "recheck.json"), "CHECK_PASSED")
    group = "Arcade"
    ops = [{"kind": "collection", "name": group}, {"kind": "remove", "object": "Ticket_B"}]
    tests = [
        t
        for t in read(gate / "recheck.json")["tests"]
        if t["id"] in ("LeftSole", "Fasteners", "ServiceTab")
    ]
    additions = []
    for key, location in (
        ("shop-wall", [0, 1.10, 0]),
        ("shop-case", [1.22, 0.14, 0]),
        ("shop-rail", [-0.61, -0.83, 0]),
    ):
        recipe = read(ROOT / "example" / (key + ".json"))
        recipe["out"] = str(out / key)
        part = call("create-" + key, "prototype", recipe, "PROTOTYPE_BUILT")
        op = dict(part["append_op"], at_m=location, collection=group)
        ops.append(op)
        additions.append(op["name"])
        tests.extend(read(part["check_request"])["tests"])
    wall, locker, rail = additions
    ops.append({"kind": "instance", "object": rail, "name": "EastRail", "at_m": [0.61, -0.83, 0]})
    names = ["Plaza", "Ticket_A", "PierBoard", "WestPost", "EastPost", *additions, "EastRail"]
    for i, subject in enumerate([*additions, "EastRail"]):
        tests.append(
            dict(kind="joint", id="Floor_" + str(i), objects=["Plaza", subject], min_area_m2=0.0001)
        )
    tests.extend(
        [
            dict(
                kind="portal",
                id="Door",
                object=wall,
                point=[0, 0.12, 0],
                front=[0, -1, 0],
                width_m=1.10,
                height_m=1.65,
                depth_m=0.58,
                hosts=["Plaza"],
                obstacles=names[1:],
            ),
            dict(
                kind="path",
                id="Aisle",
                start_m=[0, -1.4, 0],
                end_m=[0, 1.5, 0],
                width_m=1,
                height_m=1.32,
                hosts=["Plaza"],
                obstacles=names[1:],
            ),
            dict(kind="overlap", id="Seating", objects=names, mode="all"),
        ]
    )
    # A finish name can repeat in different assets. Test IDs must be unique in a batch.
    for i, t in enumerate(tests):
        if t["kind"] == "color":
            t["id"] = "Paint_" + str(i)
    request = dict(
        scene=repaired["scene"], base_sha256=repaired["scene_sha256"], ops=ops, tests=tests
    )
    call("preview", "edit", request, "EDIT_PREVIEW")
    result = call("apply", "edit", dict(request, apply=True, out=str(out / "joined")), "EDIT_SAVED")
    base = dict(scene=result["scene"], base_sha256=result["scene_sha256"])
    call("recheck", "check", dict(base, tests=tests), "CHECK_PASSED")
    measurement = read(ROOT / "example/texture-measure.json")
    measurement.update(
        source=base["scene"],
        source_sha256=base["base_sha256"],
        out=str(out / "density"),
        reference=str(ROOT / measurement["reference"]),
    )
    call("measure", "textures", measurement, "TEXTURES_MEASURED")
    if render:
        call(
            "view",
            "view",
            dict(
                base,
                camera="GateView",
                frame_objects=names,
                width=1280,
                samples=24,
                base_color=True,
                format="JPEG",
                out=str(out / "views"),
            ),
            "VIEWS_RENDERED",
        )
    print("Open", result["scene"])
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", default="build/arcade")
    p.add_argument("--blender")
    p.add_argument("--no-render", action="store_true")
    args = p.parse_args()
    run(args.out, args.blender, not args.no_render)
