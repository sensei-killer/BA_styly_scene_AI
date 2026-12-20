"""Local agent interface. One JSON request in, one JSON object on stdout."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from architecture import bind_entries, entry, plan
import discovery
from palette_schema import profile_schema
from contract import (
    BRIEF,
    STUDY,
    CHECKS,
    SETTINGS,
    TOOLS,
    STUDIO,
    check_config,
    check_settings,
    parse,
    read,
    validate,
)
from evidence import check_run, inputs, record, digest

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = "1.0"
EXIT = {"ok": 0, "invalid": 2, "failed": 3, "error": 4, "needs_review": 5}
FIXES = {
    "LOT_OUTSIDE": "Return to the site plan and check the approved shoreline.",
    "RESERVED_AREA": "Move the lot clear of the named street, path or protected zone.",
    "LOT_OVERLAP": "Return to the blockout and separate the lot envelopes.",
    "LOW_DENSITY": "Revisit frontage length and visible, distinct activity groups.",
    "SILL_GAP": "Measure the unpatched section and run entry before choosing a repair.",
    "PARTIAL_SUPPORT": "Check the entire base, rim and steps against the intended deck.",
    "AO_SOURCE": "Check the local point, normal, material slot and direct Non-Color texture on UV1.",
    "AO_VISIBILITY": "Inspect contact and open patches with movable objects removed. Check the caster list and rebake.",
    "AO_UV": "Keep UVMap active for base color and add the AO layer in the second slot.",
    "AO_RANGE": "Pack AO inside the image and check for collapsed or overlapping islands.",
    "PAINT_TARGET": "Find a unique quad at the local center and normal. Check the named object and scope.",
    "PAINT_SOURCE": "Trace the active export surface to an sRGB base color image on UV0.",
    "PAINT_SPAN": "Unfold the UVs and assign a full chart to the visible face.",
    "PAINT_FLAT": "Inspect the base color close-up. Paint construction, markings and localized wear.",
    "TILE_SEAM": "Inspect the failing wrap axis and its smaller mip levels.",
    "BLOCKED_ENTRY": "Move the offending street prop and recheck the entire approach.",
    "LOT_OVERFLOW": "Check the prototype, eaves and placement against the approved lot.",
    "FRAME_ANCHOR": "Reidentify the actual four corners on the door mesh.",
    "DOOR_OUTSIDE": "Place the frame inside the approved lot and confirm its local anchors.",
    "DOOR_SCALE": "Compare the transformed opening with the approved height guide.",
    "ENTRY_DATUM": "Check the slab top, bottom and first riser separately.",
    "PROBE_SPAN": "Reposition the probes just outside the jambs, across the door width.",
    "PLACEMENT": "Compare the planned origin, scale and orientation with the actual object transform.",
    "MISSING_SUBJECT": "Check the exact object ID and root collection against the inventory.",
    "MISSING_SUPPORT": "Identify the intended support in the object index. Never substitute the entire scene.",
    "MISSING_TILE": "Check the image data name and the material's direct image node.",
    "FAILED_AUDIT": "Run a fresh audit after fixing all failed measurements.",
    "PLAN_CAMERA": "Set the plan camera to orthographic and point it down world -Z.",
    "STALE_EVIDENCE": "Rerun audit in a fresh folder using the current inputs.",
    "REVIEW_PENDING": "Inspect the actual images. Record each decision and observation in review.json.",
    "VIEWS_REQUIRED": "Rerun the block audit with capture enabled.",
    "REVIEW_REJECTED": "Fix the rejected views and remeasure the block.",
}


class RequestParser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def result(code, data=None, status="ok", next_step=None):
    return {
        "status": status,
        "code": code,
        "data": data or {},
        "next": next_step or FIXES.get(code, "Review the reported scope before proceeding."),
    }


def describe():
    spec = {
        "tools": [
            {"name": key, "description": desc, "inputSchema": schema}
            for key, (desc, schema) in TOOLS.items()
        ],
        "file_schemas": {
            "study": STUDY,
            "brief": BRIEF,
            "checks": CHECKS,
            "settings": SETTINGS,
            "palette": profile_schema(),
        },
        "schema_dialect": "JSON Schema 2020-12",
        "transport": "python tools/agent.py TOOL REQUEST.json [--blender EXECUTABLE]. Use - for UTF-8 JSON on stdin.",
        "paths": "Resolve request paths from the caller's working directory. Use new output directories.",
        "response_fields": ["version", "tool", "status", "code", "data", "next"],
        "exit_codes": EXIT,
        "repairs": FIXES,
    }
    return result(
        "TOOL_CATALOG",
        spec,
        next_step="Start with survey, plan, or inventory for an existing file.",
    )


def check_file(name, ext=None):
    p = Path(name).resolve()
    if not p.is_file() or (ext and p.suffix.lower() != ext):
        raise ValueError(f"Expected a readable {ext or 'input'} file at {name}")
    return p


def executable(name):
    binary = shutil.which(name)
    if not binary:
        raise ValueError("Set --blender to the installed Blender executable or set BLENDER_BIN.")
    return str(Path(binary).resolve())


def run_process(command, log):
    # Only the listed entry points run. JSON never supplies a script or shell command.
    with log.open("xb") as f:
        return subprocess.run(
            [str(v) for v in command],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            check=False,
        ).returncode


def blender(exe):
    return [exe, "-b", "--factory-startup", "--disable-autoexec", "--python-exit-code", "12"]


def run_error(out, log, code):
    return result(
        "PROCESS_ERROR",
        {"out": str(out), "log": str(log), "returncode": code},
        "error",
        "Inspect the local log. Correct the input or runtime and retry in a fresh directory.",
    )


def blockout(r, exe, out):
    path = check_file(r["brief"], ".json")
    before = digest(path)
    layout = plan(read(path))
    if layout["errors"]:
        return result("PLAN_FAILED", layout, "failed", "Fix the plan before launching Blender.")
    params = ["--brief", path, "--out", out]
    if r.get("capture"):
        params += ["--capture", "--width", r.get("width", 1280)]
    elif "width" in r:
        raise ValueError("Enable capture to use width")
    out.mkdir(parents=True)
    log = out / "blockout.log"
    code = run_process([*blender(exe), "-P", ROOT / "tools/blockout.py", "--", *params], log)
    if code or not (out / "layout.json").is_file() or not (out / "Blockout.blend").is_file():
        return run_error(out, log, code)
    if digest(path) != before:
        return result("STALE_EVIDENCE", {"out": str(out)}, "failed", "Rebuild from a stable brief.")
    study = read(out / "layout.json")
    return result(
        "BLOCKOUT_BUILT",
        {
            "previews": study["previews"],
            "engine": study["engine"],
            "scene": str(out / "Blockout.blend"),
            "layout": str(out / "layout.json"),
            "scope": layout,
            "out": str(out),
            "views_captured": r.get("capture", False),
        },
        next_step=(
            ("Start with data.previews. " if study["previews"] else "")
            + "Inspect lots, reserves, heights and approaches. Build a separate production scene."
        ),
    )


def build(r, exe, out):
    # run.py owns the build subdirectory. Keep its console diagnostics separate.
    options = ["--blender", exe, "--out", out / "scene", "--width", r.get("width", 1600)]
    if r.get("render", False):
        options.append("--render")
    if r.get("self_test", True):
        options.append("--self-test")
    if not r.get("fbx", True):
        options.append("--no-fbx")
    if "settings" in r:
        path = check_file(r["settings"], ".json")
        check_settings(read(path))
        options += ["--settings", path]
    else:
        check_settings(read(ROOT / "example/scene.json"))
    out.mkdir(parents=True)
    log = out / "build.log"
    ret = run_process([sys.executable, ROOT / "tools/run.py", *options], log)
    if ret:
        return run_error(out, log, ret)
    clean = out / "scene/clean"
    report = read(clean / "report.json")
    data = {
        "out": str(out),
        "scene": str(clean / "SunnyQuay.blend"),
        "atlas": str(clean / "atlas.json"),
        "ao": str(clean / "ao.json"),
        "counts": report["counts"],
        "rendered": r.get("render", False),
        "self_test": r.get("self_test", True),
        "fbx_checked": r.get("fbx", True),
    }
    if data["self_test"]:
        faults = read(out / "scene/faults/report.json")
        data["movement"] = str(out / "scene/faults/movement.json")
        data["expected_failures"] = sorted(e["code"] for e in faults["errors"])
    if data["fbx_checked"]:
        data["fbx_warnings"] = (
            (out / "scene/fbx.log").read_text("utf-8", errors="replace").count("WARNING:")
        )
        data["normal_delta_deg"] = read(clean / "roundtrip.json")["max_normal_degrees"]
    return result(
        "DEMO_BUILT", data, next_step="Run audit on the generated clean scene with a block brief."
    )


def survey(r, exe, out):
    source = Path(r["source"]).resolve()
    if not source.is_dir():
        check_file(source, ".blend")
    if source == out or source in out.parents:
        raise ValueError("Keep survey output outside the input library")
    out.mkdir(parents=True)
    target = out / "survey.json"
    log = out / "survey.log"
    code = run_process(
        [*blender(exe), "-P", ROOT / "tools/survey.py", "--", "--source", source, "--out", target],
        log,
    )
    if code or not target.is_file():
        return run_error(out, log, code)
    stats = read(target)
    return result(
        "SURVEY_COMPLETE",
        {"out": str(out), "files": stats["files"], "totals": stats["totals"]},
        next_step="Inspect representative assets and measure body-relative ratios.",
    )


def preflight(r):
    checks = check_config(read(check_file(r["checks"], ".json")))
    if not any(checks.get(k) for k in ("contacts", "tiles", "surfaces", "ao_probes")):
        raise ValueError(
            "An audit needs a named contact, AO probe, repeating tile or painted quad. Use inventory for counts only."
        )
    if r.get("capture") and "brief" not in r:
        raise ValueError("Capture requires a block brief with named cameras")
    if "width" in r and not r.get("capture"):
        raise ValueError("Enable capture to use width")
    if "brief" in r:
        brief = read(check_file(r["brief"], ".json"))
        layout = plan(brief)
        if layout["stage"] == "massing":
            raise ValueError(
                "A massing plan cannot certify a block. Provide the full brief and measured anchors."
            )
        if layout["errors"]:
            return result("PLAN_FAILED", layout, "failed", "Fix the plan before launching Blender.")
        bind_entries(brief, checks)
        if not all(checks.get(k) is True for k in ("require_uv0", "require_custom_normals")):
            raise ValueError("Block audits require UV0 and custom normal checks")
    return None


def scan(r, exe, out, inventory):
    model = check_file(r["scene"], ".blend")
    sources = inputs(r)
    target = out / "report.json"
    log = out / "blender.log"
    diagnostic = out / "invalid.json"
    params = ["--report", target, "--index", out / "objects.csv", "--diagnostic", diagnostic]
    if r.get("face_objects"):
        if len(set(r["face_objects"])) != len(r["face_objects"]):
            raise ValueError("Do not repeat an object in face_objects")
        params += [
            "--face-objects",
            json.dumps(r["face_objects"], ensure_ascii=True),
            "--faces",
            out / "faces.json",
        ]
    for key in ("checks", "brief"):
        if key in r:
            params.extend(["--config" if key == "checks" else "--brief", sources[key]["path"]])
    if r.get("capture"):
        params.extend(["--views", out / "views", "--width", r.get("width", 1280)])
    out.mkdir(parents=True)
    code = run_process([*blender(exe), model, "-P", ROOT / "tools/review.py", "--", *params], log)
    if code == 12 and diagnostic.is_file():
        return result(
            "INVALID_REQUEST",
            {"out": str(out), "log": str(log), **read(diagnostic)},
            "invalid",
            "Correct the named scope or data in the request. Use a fresh output directory.",
        )
    if code not in (0, 12) or not target.is_file() or not (out / "objects.csv").is_file():
        return run_error(out, log, code)
    report = read(target)
    if (code == 0) != report["pass"] or report["pass"] == bool(report["errors"]):
        return run_error(out, log, code)
    if sources != inputs(r):
        return result("STALE_EVIDENCE", {"out": str(out)}, "failed")
    errors = report["errors"]
    counts = report["counts"]
    data = {
        "out": str(out),
        "report": str(target),
        "index": str(out / "objects.csv"),
        "counts": counts,
        "error_count": len(errors),
        "errors": errors[:20],
    }
    if r.get("face_objects"):
        data["faces"] = str(out / "faces.json")
        data["quad_counts"] = report["quad_counts"]
    if "previews" in report:
        data["previews"] = report["previews"]
        data["engine"] = report["capture_engine"]
    if "block" in report:
        data["scope"] = report["block"]["plan"]
        data["obstacle_objects"] = report["block"]["obstacle_objects"]
    if errors:
        data["repairs"] = {e["code"]: FIXES.get(e["code"], e["detail"]) for e in errors[:20]}
        return result(
            "AUDIT_FAILED", data, "failed", "Fix the reported scope and rerun in a new directory."
        )
    if inventory:
        return result(
            "INVENTORY_ONLY",
            data,
            next_step="Mark doors, supports, tiles, AO probes and painted faces. No named tests ran.",
        )
    if "block" not in report:
        return result(
            "TARGETS_CHECKED",
            data,
            next_step="Only named targets passed. Add a brief for block checks.",
        )
    record(out, sources, report, r.get("capture", False))
    data["review"] = str(out / "review.json")
    data["manifest"] = str(out / "manifest.json")
    data["views_captured"] = r.get("capture", False)
    return result(
        "BLOCK_MEASURED",
        data,
        next_step=(
            ("Start with data.previews. " if data.get("previews") else "")
            + FIXES["REVIEW_PENDING" if r.get("capture") else "VIEWS_REQUIRED"]
        ),
    )


def call(tool, request, blender_path=None, native=False):
    if tool == "describe":
        if request:
            if (
                not isinstance(request, dict)
                or "name" not in request
                or set(request) - {"name", "variant"}
            ):
                raise ValueError("Use describe, describe TOOL, or describe TOOL VARIANT.")
            info = discovery.describe_one(request["name"], request.get("variant"))
            return result(
                "TOOL_DESCRIPTION",
                info,
                next_step="Check prerequisites and use a fresh output directory.",
            )
        if request != {}:
            raise ValueError("Expected an empty object or an operation name.")
        return describe()
    if tool not in TOOLS:
        raise ValueError("Unknown tool. Run describe for the catalog.")
    r = validate(request, TOOLS[tool][1])
    if native and tool not in ("check", "edit"):
        raise ValueError("--native is available for overlap checks in check or edit")
    if tool == "start":
        return result(
            "START_HERE",
            discovery.start(),
            next_step="Run doctor, then describe the operation for your task.",
        )
    if tool == "doctor":
        facts = discovery.doctor(blender_path)
        return result(
            "RUNTIME_INVENTORY",
            facts,
            next_step="Use a trusted Blender executable for scene work."
            if not facts["blender"]["path"]
            else "Run practice or inspect a trusted scene with catalog.",
        )
    if tool == "palette":
        from palette import run

        return run(r)
    if tool in STUDIO:
        from studio_launch import launch

        return launch(tool, r, blender_path, native, run_process, blender, run_error, result)
    if tool == "entry":
        data = entry(r)
        step = data.pop("next")
        if data["offset_m"] is None:
            return result("MEASURE_SECTION", data, "needs_review", step)
        return result("OFFSET_COMPUTED", data, next_step=step)
    if tool == "plan":
        data = plan(r)
        if data["errors"]:
            return result(
                "PLAN_FAILED",
                data,
                "failed",
                "Resolve layout and density conflicts before building.",
            )
        if data["stage"] == "massing":
            return result(
                "MASSING_CHECKED",
                data,
                next_step="Inspect a blockout. Add measured doors and street activity in a full brief before auditing.",
            )
        return result(
            "PLAN_CHECKED",
            data,
            next_step="Call blockout to check massing, then build one corner and inspect the saved scene with audit.",
        )
    if tool == "verify":
        code, data = check_run(r["run"])
        if code == "BLOCK_REVIEWED":
            return result(
                code,
                data,
                next_step="Carry the measured block forward. Test the export and other districts separately.",
            )
        return result(
            code, data, "needs_review" if code in ("REVIEW_PENDING", "VIEWS_REQUIRED") else "failed"
        )
    # Some Windows Python versions leave nonexistent paths relative after resolve().
    # Our Blender subprocess runs from the repository, not necessarily this directory.
    out = Path(r["out"]).absolute().resolve()
    if out.exists():
        raise ValueError("Output already exists. Choose a new folder.")
    if tool == "audit":
        stop = preflight(r)
        if stop:
            return stop
    if tool == "inventory":
        check_file(r["scene"], ".blend")
    exe = executable(blender_path or os.environ.get("BLENDER_BIN") or "blender")
    if tool == "blockout":
        return blockout(r, exe, out)
    if tool == "build":
        return build(r, exe, out)
    if tool == "survey":
        return survey(r, exe, out)
    return scan(r, exe, out, tool == "inventory")


def main():
    tool = None
    try:
        parser = RequestParser(add_help=False, allow_abbrev=False)
        parser.add_argument("tool", nargs="?", default="start")
        parser.add_argument("request", nargs="?")
        parser.add_argument("variant", nargs="?")
        parser.add_argument("--blender")
        parser.add_argument("--native", action="store_true")
        args = parser.parse_args(["start"] if sys.argv[1:] in (["--help"], ["-h"]) else None)
        tool = args.tool
        if args.variant and (tool != "describe" or args.request in ("-", None)):
            raise ValueError("A variant follows describe TOOL only.")
        if tool in ("describe", "start", "doctor") and args.request is None:
            data = {}
        elif (
            tool == "describe"
            and args.request != "-"
            and not args.request.lower().endswith(".json")
        ):
            data = {"name": args.request}
            if args.variant:
                data["variant"] = args.variant
        elif args.request == "-":
            data = parse(sys.stdin.buffer.read().decode("utf-8-sig"))
        elif args.request:
            data = read(args.request)
        else:
            raise ValueError("Pass a JSON file or - for stdin.")
        answer = call(tool, data, args.blender, args.native)
        reply = json.dumps(
            {"version": PROTOCOL, "tool": tool, **answer}, ensure_ascii=True, allow_nan=False
        )
    except (
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        OverflowError,
        FileNotFoundError,
        FileExistsError,
    ) as exc:
        answer = result(
            "INVALID_REQUEST",
            {"message": str(exc)},
            "invalid",
            f"Check the arguments with python tools/agent.py describe {tool}."
            if tool in TOOLS
            else "Run python tools/agent.py start.",
        )
        reply = json.dumps({"version": PROTOCOL, "tool": tool, **answer})
    except Exception as exc:
        answer = result(
            "RUNTIME_ERROR",
            {"message": str(exc)},
            "error",
            "Inspect the local runtime and retry on a copy.",
        )
        reply = json.dumps({"version": PROTOCOL, "tool": tool, **answer})
    print(reply)
    return EXIT[answer["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
