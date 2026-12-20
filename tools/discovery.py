"""Small, actionable replies for a caller that has never seen the tool suite."""
from importlib.util import find_spec
import os
from pathlib import Path
import platform
import shutil
import sys

from contract import TOOLS, read

ROOT = Path(__file__).resolve().parents[1]
CLI = "python tools/agent.py "
SCENE_CHECKS = ("arcade-check", "book-return-check")
SAMPLES = {
    "plan": ("brief", "PLAN_CHECKED"),
    "blockout": ("blockout", "BLOCKOUT_BUILT"),
    "entry": ("entry", "OFFSET_COMPUTED"),
    "build": ("build", "DEMO_BUILT"),
    "audit": ("audit", "BLOCK_MEASURED"),
    "verify": ("verify", "REVIEW_PENDING"),
    "practice": ("practice", "PRACTICE_READY"),
    "check": (SCENE_CHECKS[0], "CHECK_PASSED"),
    "view": ("arcade-scale", "VIEWS_RENDERED"),
    "prototype": ("shop-wall", "PROTOTYPE_BUILT"),
    "palette": ("palette-demo", "PALETTE_READY"),
    "textures": ("texture-measure", "TEXTURES_MEASURED"),
}
PRACTICE = {
    "catalog": ("catalog", "CATALOG_READ"),
    "edit": ("preview", "EDIT_PREVIEW"),
    "ao": ("ao", "AO_BAKED"),
    "tones": ("tones", "TONES_MEASURED"),
    "inventory": ("inventory", "INVENTORY_ONLY"),
    "survey": ("survey", "SURVEY_COMPLETE"),
}
PYTHON_ONLY = {"plan", "entry", "verify", "start", "doctor", "palette"}
DOCS = {
    "palette": "docs/palette.md",
    "textures": "docs/textures.md",
    "tones": "docs/tones.md",
    "prototype": "docs/prototypes.md",
    **{k: "docs/scene-tools.md" for k in ("practice", "catalog", "edit", "check", "ao", "view")},
}


def start():
    return {
        "from": "Repository root. Other working directories work with absolute paths.",
        "try": [
            CLI + "doctor",
            CLI + "plan example/brief.json",
            CLI + "palette example/palette-demo.json",
        ],
        "included_scenes": [CLI + "check example/" + name + ".json" for name in SCENE_CHECKS],
        "routes": {
            "new street": ["plan", "blockout", "catalog", "edit", "check", "audit", "verify"],
            "make a reusable prop": ["prototype", "view", "edit", "check", "ao"],
            "repair a saved scene": ["catalog", "check", "edit", "check", "view"],
            "entrance height": ["inventory", "entry", "check"],
            "compare SD body and eye height": ["catalog", "view", "check"],
            "sample reference paint": ["survey", "tones", "palette", "check"],
            "match texture scale and color": ["textures", "view"],
            "trace a stain or broken pane": ["textures", "view"],
            "rehearse a repair": ["practice", "check", "edit", "check", "ao", "view"],
            "build Sunny Quay": ["build", "audit", "verify"],
        },
        "learn": [
            CLI + "describe TOOL",
            CLI + "describe check path",
            CLI + "describe edit instance",
            CLI + "describe prototype wall",
            CLI + "describe textures measure",
            CLI + "describe textures fit",
            CLI + "describe textures contacts",
            CLI + "describe textures inspect",
            CLI + "describe textures trace",
            CLI + "describe palette study",
        ],
        "send": CLI + "TOOL REQUEST.json or TOOL - for one UTF-8 JSON object on stdin",
        "scale": CLI + "view example/arcade-scale.json",
        "daylight": "python example/repair_daylight.py",
        "practice": CLI + "practice example/practice.json",
        "practice_result": "Follow data.steps. The first check should find two faults and exit 3.",
        "rules": "Use trusted inputs, meters and fresh outputs. Read status, code, data and next. A visual review stays open until inspected.",
        "docs": [
            "AGENTS.md",
            "docs/agent-workflow.md",
            "docs/scene-tools.md",
            "docs/prototypes.md",
            "docs/tones.md",
            "docs/textures.md",
            "docs/daylight.md",
            "docs/sd-scale.md",
        ],
    }


def resolve_blender(override=None):
    for key, raw in (
        ("flag", override),
        ("BLENDER_BIN", os.environ.get("BLENDER_BIN")),
        ("PATH", "blender"),
    ):
        if not raw:
            continue
        binary = shutil.which(raw)
        return (str(Path(binary).resolve()) if binary else None), key


def candidates():
    # Suggestions only. Never execute a program discovered on a mounted volume.
    if sys.platform == "win32":
        import ctypes

        drives = ctypes.windll.kernel32.GetLogicalDrives()
        roots = (
            [Path(os.environ["ProgramFiles"]) / "Blender Foundation"]
            if os.environ.get("ProgramFiles")
            else []
        )
        for i in range(26):
            if drives & 1 << i:
                root = chr(65 + i) + ":/"
                if ctypes.windll.kernel32.GetDriveTypeW(root) == 3:
                    roots.append(Path(root) / "Blender")
        return sorted(
            {
                str(p.resolve())
                for d in roots
                for p in d.glob("Blender */blender.exe")
                if p.is_file()
            },
            reverse=True,
        )[:8]
    if sys.platform == "darwin":
        p = Path("/Applications/Blender.app/Contents/MacOS/Blender")
        return [str(p)] if p.is_file() else []
    return []


def doctor(override):
    exe, origin = resolve_blender(override)
    alternatives = [] if exe else candidates()
    pillow = find_spec("PIL") is not None
    return {
        "python": platform.python_version(),
        "blender": {
            "path": exe,
            "selection": origin,
            "suggestions": alternatives,
            "tested_version": "5.3",
            "probed": False,
            "setup": 'Pass --blender "path/to/blender" or set BLENDER_BIN to a trusted executable.',
        },
        "optional": {
            "pillow": pillow,
            "pillow_for": "PNG study, extract, check and map",
            "compiler": shutil.which("g++") or shutil.which("clang++"),
            "compiler_for": "Optional --native overlap checks only",
        },
        "without_blender": sorted(PYTHON_ONLY),
        "require_blender": sorted(TOOLS.keys() - PYTHON_ONLY),
        "sample_files": {
            k: (ROOT / "example" / (f + ".json")).is_file() for k, (f, _) in SAMPLES.items()
        },
    }


def describe_one(tool, variant=None):
    if tool not in TOOLS:
        raise ValueError("Unknown operation. Choose one of: " + ", ".join(sorted(TOOLS)))
    desc, schema = TOOLS[tool]
    row = {
        "name": tool,
        "description": desc,
        "runtime": "Python 3.9+" if tool in PYTHON_ONLY else "Python 3.9+ and trusted Blender 5.3",
        "guide": DOCS.get(tool, "docs/agent-workflow.md"),
    }
    if tool == "palette":
        row["optional"] = "PNG operations also require Pillow."
    if tool in SAMPLES or tool in PRACTICE:
        sample, expected = (SAMPLES if tool in SAMPLES else PRACTICE)[tool]
        folder = "example/" if tool in SAMPLES else "build/practice/"
        row.update(example=CLI + tool + " " + folder + sample + ".json", expected=expected)
        if tool in PRACTICE:
            row["prepare"] = CLI + "practice example/practice.json"
        if tool == "view":
            row.update(
                guide="docs/sd-scale.md",
                reference="scenes/SD_A.blend",
                scope="Use data.previews first. Keep the saved engine by default. Specify hosts to check temporary SD_A soles.",
                rendering="docs/scene-tools.md#capture-the-result",
            )
        if tool == "ao":
            row["prepare"] += " and apply the generated repair first"
        if tool in ("audit", "verify"):
            row["prepare"] = "Build Sunny Quay first. Verification also requires a block audit."
    if tool in ("check", "edit", "palette", "prototype", "textures"):
        field = {"edit": "ops", "check": "tests"}.get(tool)
        union = schema["properties"][field]["items"] if field else schema
        variants = {v["properties"]["kind"]["enum"][0]: v for v in union["oneOf"]}
        row["variants"] = list(variants)
        if variant:
            if variant not in variants:
                raise ValueError("Choose a variant from " + ", ".join(variants))
            row["variant"] = variant
            if field:
                fields = schema["properties"].copy()
                fields[field] = {**fields[field], "items": variants[variant]}
                if tool == "edit":
                    fields.pop("tests")
                schema = {**schema, "properties": fields}
                row["scope"] = (
                    "Focused request subset. Use describe " + tool + " for mixed batches."
                )
            else:
                schema = variants[variant]
            row.pop("example", None)
            row.pop("expected", None)
            if tool == "textures":
                row.update(
                    example=CLI + "textures example/texture-" + variant + ".json",
                    expected={
                        "measure": "TEXTURES_MEASURED",
                        "fit": "TEXTURES_PREVIEW",
                        "contacts": "CONTACT_RESIDUE",
                        "inspect": "FACADE_CONFLICT",
                        "trace": "TEXTURES_TRACED",
                    }[variant],
                )
                if variant == "trace":
                    row.update(guide="docs/daylight.md", prepare="python example/daylight_demo.py")
                if variant in ("inspect", "contacts"):
                    row.update(
                        guide="docs/daylight.md",
                        prepare="python example/daylight_demo.py",
                        expected_exit=3,
                    )
            if tool == "prototype":
                file = {"wall": "shop-wall", "shell": "shop-case", "sweep": "shop-rail"}[variant]
                row.update(
                    example=CLI + "prototype example/" + file + ".json", expected="PROTOTYPE_BUILT"
                )
            if tool == "palette":
                file = "demo" if variant == "starter" else variant
                row.update(
                    example=CLI + "palette example/palette-" + file + ".json",
                    expected={
                        "starter": "PALETTE_READY",
                        "study": "PALETTE_STUDIED",
                        "map": "PALETTE_MAPPED",
                        "extract": "PALETTE_EXTRACTED",
                        "check": "PALETTE_MISMATCH",
                    }[variant],
                )
                if file == "study":
                    row["runtime"] = "Python 3.9+ and Pillow"
                    row["guide"] = "docs/daylight.md"
                    row["prepare"] = "python example/daylight_demo.py"
                elif file != "demo":
                    row[
                        "prepare"
                    ] = "Follow docs/palette.md to create the tiny chart and sample profile before checking or mapping."
            if tool == "edit" and variant == "append":
                row.update(
                    guide="docs/sd-scale.md",
                    example=CLI + "edit example/sd-append.json",
                    expected="EDIT_PREVIEW",
                    scope="This example also creates a collection and checks both soles. Use describe edit for the full batch schema.",
                )
            if tool == "edit" and variant == "instance":
                row["request"] = {
                    "scene": "build/practice/CoralGate.blend",
                    "ops": [
                        {
                            "kind": "instance",
                            "object": "Ticket_A",
                            "name": "Ticket_C",
                            "at_m": [-1.22, 1, 0],
                        }
                    ],
                }
            if tool == "check" and variant in ("flight", "edge"):
                row.update(
                    guide="docs/ground.md",
                    prepare="python example/ground_demo.py",
                    expected="CHECK_PASSED",
                    request={
                        "scene": "build/ground/Sections.blend",
                        "tests": [
                            {
                                "kind": "flight",
                                "id": "Entrance",
                                "object": "Stairs",
                                "hosts": ["Walk"],
                                "toe_m": [0, 0, 0],
                                "sill_m": [0, 0.5, 0.12],
                                "width_m": 1.4,
                                "runs_m": [0.2, 0.3],
                                "threshold": "StairsSill",
                            }
                            if variant == "flight"
                            else {
                                "kind": "edge",
                                "id": "Pier",
                                "object": "Curb",
                                "deck": "Deck",
                                "boundary_m": [[-0.8, 2, 0], [2, 2, 0], [2, 3.8, 0]],
                                "inside": "left",
                                "width_m": 0.1,
                                "height_m": 0.08,
                                "inset_m": 0.09,
                            }
                        ],
                    },
                )
            elif tool == "check" and variant == "path":
                row["prepare"] = CLI + "practice example/practice.json"
                row["request"] = {
                    "scene": "build/practice/CoralGate.blend",
                    "tests": [
                        {
                            "kind": "path",
                            "id": "Walk",
                            "start_m": [0, -1.2, 0],
                            "end_m": [0, 1.2, 0],
                            "width_m": 0.92,
                            "height_m": 1.32,
                            "hosts": ["Plaza"],
                            "obstacles": ["PierBoard"],
                        }
                    ],
                }
                row["expected"] = "CHECK_FAILED"
            elif tool == "check":
                for name in SCENE_CHECKS:
                    path = ROOT / "example" / (name + ".json")
                    if not path.is_file():
                        continue
                    sample = read(path)
                    test = next((t for t in sample["tests"] if t["kind"] == variant), None)
                    if test:
                        row["request"] = {**sample, "tests": [test]}
                        row["expected"] = "CHECK_PASSED"
                        break
    elif variant:
        raise ValueError("This operation has no tagged variants.")
    row["inputSchema"] = schema
    return row
