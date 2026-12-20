"""Reproduce the daylight diagnosis and repair with only a trusted Blender installation.

Run from any directory. All generated artifacts are kept inside a fresh output folder.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return Path(path).read_text("utf8")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def demo(name):
    return json.loads(read(ROOT / "example" / (name + ".json")))


def paint_request(scene, revision, image):
    return dict(
        kind="fit",
        scene=scene,
        base_sha256=revision,
        pages=[
            dict(
                image="Panels.png",
                sha256=sha(image),
                retouch=[
                    dict(charts=[[0, 0, 128, 128], [128, 0, 128, 128]], paint="Sea"),
                    dict(charts=[[256, 0, 128, 128]], paint="Lip"),
                ],
            )
        ],
        paints=[
            dict(
                id="Sea",
                finish="skyglass",
                mask="all",
                ramp="172446 314974 5488B6 98C9E2 EEF9FF".split(),
                variation=0.3,
            ),
            dict(
                id="Lip", finish="clean", ramp="000000 404040 808080 C0C0C0 FFFFFF".split(), mix=0
            ),
        ],
    )


def run(base, blender, study=False):
    def call(label, request, expected, exit_code=0):
        req = dict(request, out="build/" + label)
        path = base / (label + ".json")
        path.write_text(json.dumps(req, indent=2) + "\n", encoding="utf8")
        tool = "palette" if req["kind"] == "study" else "textures"
        # Only the PNG color study needs Pillow in the host Python installation.
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(ROOT / "tools/agent.py"),
                tool,
                path.name,
                "--blender",
                blender,
            ],
            cwd=base,
            capture_output=True,
        )
        if not result.stdout:
            raise RuntimeError(result.stderr.decode("utf8", "replace"))
        doc = json.loads(result.stdout)
        if result.returncode != exit_code or doc["code"] != expected:
            raise RuntimeError(json.dumps(doc))
        (base / (label + "-reply.json")).write_bytes(result.stdout)
        print(label, expected, file=sys.stderr, flush=True)
        return doc["data"]

    base.mkdir(parents=True)
    with (base / "demo.log").open("xb") as log:
        subprocess.run(
            [sys.executable, "-B", str(ROOT / "example/daylight_demo.py"), "--blender", blender],
            cwd=base,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )
    if study:
        call("study", demo("palette-study"), "PALETTE_STUDIED")
    trace = demo("texture-trace")
    inspect = demo("texture-inspect")
    contacts = demo("texture-contacts")
    source = base / inspect["scene"]
    initial = sha(source)
    call("original-hit", trace, "TEXTURES_TRACED")
    issues = call("original-bays", inspect, "FACADE_CONFLICT", 3)
    landing = call("original-landing", contacts, "CONTACT_RESIDUE", 3)
    if not (
        issues["before"]["mismatches"]
        and issues["before"]["wear"]
        and issues["before"]["warps"]
        and landing["before"][0] > 0
    ):
        raise RuntimeError("The diagnostic fixture did not reproduce every expected fault")

    def pin(request, result):
        return dict(request, scene=result["scene"], base_sha256=result["scene_sha256"])

    def repair(label, request, preview_code, final_code, key="report_sha256"):
        preview = call(label + "-preview", request, preview_code)
        # Automatic approval is limited to this synthetic fixture.
        return call(label, dict(request, apply=True, preview_sha256=preview[key]), final_code)

    color = paint_request(inspect["scene"], initial, source.with_name("Panels.png"))
    painted = repair("paint", color, "TEXTURES_PREVIEW", "TEXTURES_FITTED", "pages_sha256")
    panels = repair(
        "uv",
        dict(pin(inspect, painted), straighten=True),
        "FACADES_PREVIEW",
        "FACADES_STRAIGHTENED",
    )
    ao = repair(
        "ao",
        dict(pin(contacts, panels), repair=True, free_space=True),
        "CONTACTS_PREVIEW",
        "CONTACTS_REPAIRED",
    )
    bays = call("final-bays", pin(inspect, ao), "FACADES_CHECKED")
    levels = call("final-landing", pin(contacts, ao), "CONTACTS_CHECKED")
    samples = call("final-hit", pin(trace, ao), "TEXTURES_TRACED")
    if sha(source) != initial or sha(ao["scene"]) != ao["scene_sha256"]:
        raise RuntimeError("Unexpected file revision")
    return dict(
        scene=ao["scene"],
        sha256=ao["scene_sha256"],
        source_sha256=initial,
        facades=bays["report"],
        contacts=levels["report"],
        trace=samples["report"],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", default=os.environ.get("BLENDER_BIN", "blender"))
    parser.add_argument("--out", type=Path, default=Path("build/daylight-run"))
    parser.add_argument(
        "--study", action="store_true", help="Also measure the synthetic reference with Pillow"
    )
    args = parser.parse_args()
    exe = shutil.which(args.blender)
    if not exe:
        parser.error("Select a trusted Blender executable")
    if args.out.exists() or args.out.is_symlink():
        parser.error("Choose a fresh --out")
    print(json.dumps(run(args.out.absolute().resolve(), str(Path(exe).resolve()), args.study)))


if __name__ == "__main__":
    main()
