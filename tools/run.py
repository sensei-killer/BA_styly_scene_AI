"""Build the practice block in independent Blender processes, from any cwd."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
from contract import check_settings, read

ROOT = Path(__file__).resolve().parents[1]


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--blender", default="blender", help="path to Blender, or an executable on PATH")
    p.add_argument(
        "--out", default=Path("build/session-01"), type=Path, help="a new output directory"
    )
    p.add_argument("--settings", type=Path, help="compatible four-shop scene configuration")
    p.add_argument("--render", action="store_true", help="render fixed EEVEE cameras")
    p.add_argument("--width", type=int, default=1600)
    p.add_argument(
        "--self-test",
        action="store_true",
        help="also build three scene faults and test a temporary contaminated bake",
    )
    p.add_argument("--no-fbx", action="store_true", help="skip example FBX verification")
    args = p.parse_args()
    exe = shutil.which(args.blender)
    if not exe:
        p.error("Blender not found. Set --blender to its executable path.")
    if args.width < 320 or args.width > 4096:
        p.error("--width must be between 320 and 4096")
    try:
        check_settings(read(args.settings or ROOT / "example/scene.json"))
    except (ValueError, OSError) as exc:
        p.error(str(exc))
    out = args.out.absolute().resolve()
    if out.exists():
        p.error("Output exists. Choose a new --out path. No files changed.")
    out.mkdir(parents=True)
    common = [
        str(Path(exe).resolve()),
        "-b",
        "--factory-startup",
        "--disable-autoexec",
        "--python-exit-code",
        "12",
    ]

    def stage(tag, script, *params, source=None, expected=0):
        command = common + ([str(source)] if source else []) + ["-P", str(ROOT / script)]
        if params:
            command += ["--", *map(str, params)]
        log = out / (tag + ".log")
        print("Running", tag, flush=True)
        with log.open("xb") as stream:
            result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, cwd=ROOT)
        info = log.read_text("utf-8", errors="replace")
        if result.returncode != expected:
            print(info[-2200:], file=sys.stderr)
            raise RuntimeError("Check " + str(log))
        if "WARNING:" in info:
            print("  Export diagnostics retained:", info.count("WARNING:"), "in", log.name)

    def build(case, broken):
        folder = out / case
        views = (
            "Sill,Pier,Seam"
            if broken
            else "Street,Shop,Plan,Sill,Pier,Seam,Paint,Bay,Occlusion,VanAO,EmptyBay,BaseColor"
        )
        options = ["--faults"] if broken else []
        if args.settings:
            options += ["--settings", args.settings.resolve()]
        if args.render:
            options += ["--views", views, "--width", args.width]
        stage(case + "_build", "example/build.py", "--out", folder, *options)
        model = folder / "SunnyQuay.blend"
        stage(
            case + "_review",
            "tools/review.py",
            "--config",
            ROOT / "example/checks.json",
            "--report",
            folder / "report.json",
            "--index",
            folder / "objects.csv",
            source=model,
            expected=12 if broken else 0,
        )
        if args.render:
            for v in views.split(","):
                check((folder / (v + ".png")).stat().st_size > 1024, "Empty view " + v)
        return load(folder / "report.json")

    clean = build("clean", False)
    check(clean["pass"] and not clean["errors"], "The clean fixture failed")
    check(all(c["support_fraction"] == 1 for c in clean["contacts"]), "Incomplete contact")
    check(len(clean["contacts"]) == 5 and len(clean["tiles"]) == 1, "Review coverage changed")
    check(
        len(clean["surfaces"]) == len(read(ROOT / "example/checks.json")["surfaces"]) > 0,
        "Missing painted faces",
    )
    check(
        len(clean["ao_probes"]) == len(read(ROOT / "example/checks.json")["ao_probes"]) > 0,
        "Missing AO probe results",
    )
    print("  Clean:", clean["counts"], flush=True)
    if not args.no_fbx:
        stage("fbx", "example/roundtrip.py", source=out / "clean/SunnyQuay.blend")
        result = load(out / "clean/roundtrip.json")
        check(result["pass"] and result["objects"] == clean["counts"]["objects"], "FBX drift")
        print("  FBX OK. Max normal angle in degrees:", round(result["max_normal_degrees"], 5))
    if args.self_test:
        bad = build("faults", True)
        codes = sorted(e["code"] for e in bad["errors"])
        check(
            not bad["pass"] and codes == ["PARTIAL_SUPPORT", "SILL_GAP", "TILE_SEAM"],
            "The requested faults were not detected: " + str(codes),
        )
        failed = [entry for entry in bad["contacts"] if not entry["pass"]]
        check(
            {x["object"] for x in failed} == {"Port_Beacon_01", "Market_B04_Shop_03"},
            "A control object failed",
        )
        by_kind = {entry["kind"]: entry for entry in failed}
        fraction = by_kind["disk"]["support_fraction"]
        check(0.49 < fraction < 0.55, "The partial-support control failed")
        check(abs(by_kind["sill"]["max_gap_m"] - 0.11) < 1e-5, "Sill height differs from control")
        axes = {x["axis"] for t in bad["tiles"] for x in t["measurements"] if not x["pass"]}
        check(axes == {"U"}, "Incorrect seam axis")
        print("  Fault control OK:", ", ".join(codes))
        move = out / "faults/movement.json"
        stage(
            "move_van",
            "tests/ao_rebake.py",
            move,
            args.width if args.render else 0,
            source=out / "clean/SunnyQuay.blend",
        )
        movement = load(move)
        check(len(movement["contaminated"]) == 3, "Expected all three bay controls")
        print(
            "  Van move OK. Changed texels:", sum(r["changed"] for r in movement["pages"].values())
        )
    print("DONE", out)


if __name__ == "__main__":
    main()
