"""Validate files and limits before starting a disposable Blender worker."""
import copy
import math
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from contract import read, unique
from discovery import ROOT, resolve_blender
from evidence import digest, save


class Changed(ValueError):
    pass


def check_ray(test):
    if "direction" in test and math.hypot(*test["direction"]) < 1e-8:
        raise ValueError("Use a nonzero contact direction")
    if test.get("reach_m", 0.5) <= test.get("tolerance_m", 0.005):
        raise ValueError("The reach must exceed the contact tolerance")
    if test.get("object") in test["hosts"]:
        raise ValueError("Contact needs a distinct host")
    if set(test["hosts"]) & set(test.get("obstacles", [])):
        raise ValueError("Keep intended supports separate from competing hosts")
    if "points" in test:
        unique(map(tuple, test["points"]), "contact point")


def check_tests(tests, pin):
    unique((t["id"] for t in tests), "test ID")
    for t in tests:
        k = t["kind"]
        for field in ("objects", "hosts", "obstacles", "roots"):
            unique(t.get(field, []), field)
        if k in ("flight", "edge"):
            from ground_sections import flight_spec, edge_spec

            (flight_spec if k == "flight" else edge_spec)(t)
        if k in ("contact", "footing"):
            check_ray(t)
        if k == "front" and "local" in t and math.hypot(*t["local"][:2]) < 1e-8:
            raise ValueError("Local front needs a horizontal component")
        if k in ("path", "portal"):
            if k == "portal":
                if math.hypot(*t["front"][:2]) < 1e-8:
                    raise ValueError("Use a horizontal local portal front")
                lengths = [t["depth_m"]]
            else:
                segment_keys = set(t) & {"start_m", "end_m", "segments"}
                if segment_keys not in ({"segments"}, {"start_m", "end_m"}):
                    raise ValueError("Provide start_m and end_m, or a list of world segments")
                segments = t["segments"] if "segments" in t else [(t["start_m"], t["end_m"])]
                lengths = [math.dist(a[:2], b[:2]) for a, b in segments]
            spacing = t.get("spacing_m", 0.1)
            if (
                min(lengths) <= 2 * t.get("inset_m", 0) + 1e-4
                or t.get("floor_margin_m", 0.02) + 1e-5 >= t["height_m"]
            ):
                raise ValueError(
                    "Use horizontal travel beyond both insets and a floor margin below head height"
                )
            budget = sum((d / spacing + 3) * (t["width_m"] / spacing + 4) for d in lengths)
            if spacing < 0.002 or budget > 500000:
                raise ValueError(
                    "Split long paths or increase spacing to stay below 500000 floor probes"
                )
        if k == "overlap" and t.get("mode", "between") == "between" and len(t["objects"]) < 2:
            raise ValueError("Between-object checks need at least two subjects")
        if k == "assembly" and not set(t["roots"]) < set(t["objects"]):
            raise ValueError("Include every root and at least one other member in objects")
        if k == "color":
            if ("role" in t) == ("hex" in t) or (
                "role" not in t and ("profile" in t or "profile_sha256" in t)
            ):
                raise ValueError("Choose hex or a role with an optional profile")
            if "cutoff" in t and t["alpha"] != "cutout":
                raise ValueError("Only cutouts use cutoff")
            if abs(math.hypot(*t["normal"]) - 1) > 1e-4:
                raise ValueError("Use a unit surface normal")
            if "role" in t:
                from palette import load_profile

                path = pin(
                    t.get("profile", ROOT / "example/palette.json"),
                    ".json",
                    t.get("profile_sha256"),
                )
                profile = load_profile(path)
                swatches = {s["role"]: s["hex"] for s in profile["swatches"]}
                if t["role"] not in swatches:
                    raise ValueError("Role not found in profile: " + t["role"])
                t["hex"] = swatches[t["role"]]
                t["profile_sha256"] = digest(path)


def prepare(tool, r, pins):
    def pin(raw, suffix, expected=None):
        p = Path(raw).resolve()
        if not p.is_file() or p.suffix.lower() != suffix:
            raise ValueError("Expected a trusted " + suffix + " file at " + str(raw))
        if p not in pins:
            pins[p] = digest(p)
        if expected and expected != pins[p]:
            raise Changed("SHA-256 mismatch for " + str(p))
        return str(p)

    if "out" in r:
        out = Path(r["out"]).absolute().resolve()
        if out.exists():
            raise ValueError("Output already exists. Choose a fresh directory.")
        r["out"] = str(out)
    if (
        tool == "view"
        and not r.get("preview", True)
        and ("preview_max_edge" in r or "preview_max_bytes" in r)
    ):
        raise ValueError("Omit preview limits when preview is false")
    if tool == "view" and r.get("scale_guides"):
        from check_release import SD_GUIDE, SCENES

        guide_ids = [g["id"] for g in r["scale_guides"]]
        unique(guide_ids, "scale guide ID")
        for spec in r["scale_guides"]:
            hosts = spec.get("hosts", [])
            unique(hosts, "guide support")
            if set(hosts).intersection(guide_ids):
                raise ValueError("Choose existing support meshes outside the scale guides")
        r["scale_library"] = pin(ROOT / SD_GUIDE, ".blend", SCENES[SD_GUIDE])
    if tool == "edit":
        apply = r.get("apply", False)
        if apply and not (r.get("base_sha256") and "out" in r):
            raise ValueError("Saving a copy requires base_sha256 from catalog and a fresh out")
        if not apply and "out" in r:
            raise ValueError("Omit out for a dry run or set apply with a source digest")
        for op in r["ops"]:
            k = op["kind"]
            if "at_m" in op and "delta_m" in op:
                raise ValueError("Choose at_m or delta_m")
            if k == "move" and not set(op) & {"delta_m", "at_m", "yaw_deg"}:
                raise ValueError("A move needs a translation or rotation")
            if k == "append":
                op["library"] = pin(op["library"], ".blend", op["sha256"])
            if k == "texture":
                op["image"] = pin(op["image"], ".png", op["sha256"])
            if k == "mark":
                unique((a["id"] for a in op["anchors"]), "anchor ID")
                for a in op["anchors"]:
                    check_ray(dict(a, object=op["object"]))
                if "front" in op and math.hypot(*op["front"][:2]) < 1e-8:
                    raise ValueError("The front needs a horizontal component")
    if tool == "prototype":
        from palette import load_profile
        from prototype_mesh import design

        p = pin(r.get("profile", ROOT / "example/palette.json"), ".json", r.get("profile_sha256"))
        r["profile"] = p
        r["profile_sha256"] = pins[Path(p)]
        colors = {s["role"]: s["hex"] for s in load_profile(p)["swatches"]}
        unique((s["id"] for s in r["finishes"]), "finish")
        for item in r["finishes"]:
            for key in ("role", "edge", "ink", "accent"):
                if key in item and item[key] not in colors:
                    raise ValueError("Unknown profile role " + item[key])
            if item["style"] == "sign" and not item.get("label", "").strip():
                raise ValueError("A sign requires a short label")
            if "label" in item and item["style"] not in ("access", "sign"):
                raise ValueError("Labels belong to signs and access covers")
        design(r)
    if tool == "ao":
        for key in ("casters", "mobile"):
            unique(r.get(key, []), key)
        if r["object"] in r["casters"]:
            raise ValueError("The receiver is already included. List other casters only.")
        if not set(r.get("mobile", [])) <= set(r["casters"] + [r["object"]]):
            raise ValueError("Identify movable objects among the receiver and named casters")
    if tool == "textures" and r["kind"] == "trace":
        unique((s["id"] for s in r["points"]), "camera sample")
        for s in r["points"]:
            lo, hi = s.get("range_visibility", (0, 1))
            if lo > hi:
                raise ValueError("Use ascending visibility bounds")
    if tool == "textures" and r["kind"] == "inspect":
        if r.get("apply") and not (
            r.get("straighten") and r.get("preview_sha256") and r.get("base_sha256")
        ):
            raise ValueError("Pin the scene and preview before straightening any panels")
        if r.get("preview_sha256") and not r.get("straighten"):
            raise ValueError("Use a preview digest with straighten")
        unique((g["id"] for g in r.get("buildings", [])), "building")
        for g in r.get("buildings", []):
            unique(g["meshes"], "building mesh")
        for rule in r["surfaces"]:
            unique(rule.get("tiles", []), "tile")
            if "grid" in rule and any(t >= math.prod(rule["grid"]) for t in rule.get("tiles", [])):
                raise ValueError("Tile outside the declared grid")
            for rect in rule.get("charts", []):
                if min(rect[2:]) < 2:
                    raise ValueError("Use nonempty rectangles at least two pixels wide")
            if "charts" in rule and ("grid" in rule or "tiles" in rule):
                raise ValueError("Choose rectangles or a tile grid")
    if tool == "textures" and r["kind"] == "contacts":
        unique(r.get("mobile", []), "mobile")
        if r.get("preview_sha256") and not r.get("repair"):
            raise ValueError("Only repair requests have a preview digest")
        if r.get("bias_m", 0.006) >= r.get("radius_m", 0.61):
            raise ValueError("The bias must be smaller than the radius")
        unique(((s["object"], s["z_m"]) for s in r["receivers"]), "receiver level")
        if r.get("apply") and not (
            r.get("repair") and r.get("base_sha256") and r.get("preview_sha256")
        ):
            raise ValueError("A rebake needs repair, base_sha256 and a pinned preview_sha256")
    if tool == "textures" and r["kind"] == "fit":
        from texture_schema import check_fit

        check_fit(r)
        for page in r["pages"]:
            if "replacement" in page:
                page["replacement"] = pin(page["replacement"], ".png", page["replacement_sha256"])
    if tool == "tones" or (tool == "textures" and r["kind"] == "measure"):
        source = Path(r["source"]).resolve()
        if source in out.parents:
            raise ValueError("Keep results outside the reference directory")
        if "cutoff" in r and r["alpha"] != "cutout":
            raise ValueError("Only cutouts use cutoff")
        pattern = r.get("filter", "*.blend")
        if "/" in pattern or "\\" in pattern or not pattern.lower().endswith(".blend"):
            raise ValueError("Use a filename pattern such as *_day.blend")
        if not source.is_dir() and "filter" in r:
            raise ValueError("Use filter with a directory")
        files = sorted(source.rglob(pattern)) if source.is_dir() else [source]
        if not files:
            raise ValueError("No matching Blender files")
        if tool == "tones":
            unique((s["role"].lower() for s in r["roles"]), "tone role")
        else:
            from texture_schema import check_measure, targets

            check_measure(r)
            if "source_sha256" in r:
                if source.is_dir():
                    raise ValueError("Use source_sha256 with one scene")
                pin(source, ".blend", r["source_sha256"])
            if "reference" in r:
                profile = pin(r["reference"], ".json", r["reference_sha256"])
                r["targets"] = targets(r, read(profile))
        if tool == "tones" and any(len(s["role"]) > 54 for s in r["roles"]):
            raise ValueError("Leave room for tone suffixes in role names")
        r["sources"] = [{"path": pin(f, ".blend"), "sha256": pins[f.resolve()]} for f in files]
    if "scene" in r:
        r["scene"] = pin(r["scene"], ".blend", r.get("base_sha256"))
        r["base_sha256"] = pins[Path(r["scene"])]
    unique(r.get("objects", []), "catalog object")
    if tool == "catalog" and (("near_m" in r) != ("radius_m" in r)):
        raise ValueError("Use near_m and radius_m together")
    if tool == "catalog" and "objects" in r and ("find" in r or "near_m" in r):
        raise ValueError("Choose a search term or exact object names")
    check_tests(r.get("tests", []), pin)


def build_native(folder):
    """Compile only the bundled scanner in a private temporary directory."""
    compiler = shutil.which("g++") or shutil.which("clang++")
    if not compiler:
        raise ValueError("Install a trusted C++17 compiler on PATH or omit --native")
    target = folder / ("sections.dll" if os.name == "nt" else "sections.so")
    flags = ["-static", "-static-libgcc", "-static-libstdc++"] if os.name == "nt" else ["-fPIC"]
    command = [
        compiler,
        "-std=c++17",
        "-O3",
        "-shared",
        *flags,
        str(ROOT / "tools/native/sections.cpp"),
        "-o",
        str(target),
    ]
    run = subprocess.run(
        command, cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120
    )
    if run.returncode:
        raise RuntimeError("C++ build failed: " + run.stdout.decode("utf8", "replace")[-1500:])
    return str(target)


def launch(tool, request, blender_path, native, run_process, blender, run_error, result):
    r = copy.deepcopy(request)
    pins = {}
    try:
        prepare(tool, r, pins)
    except Changed as exc:
        return result(
            "STALE_INPUT",
            {"message": str(exc)},
            "failed",
            "Inspect the current source and regenerate the request.",
        )
    if native and not any(t["kind"] in ("overlap", "joint") for t in r.get("tests", [])):
        raise ValueError("--native requires an overlap or joint test")
    exe, _ = resolve_blender(blender_path)
    if not exe:
        return result(
            "BLENDER_REQUIRED",
            {},
            "invalid",
            "Run doctor and pass --blender with a trusted executable, or set BLENDER_BIN.",
        )
    with TemporaryDirectory(prefix="scene-job-") as temp:
        scratch = Path(temp)
        job = {"tool": tool, "request": r}
        if native:
            job["native"] = build_native(scratch)
        folder = Path(r["out"]) if "out" in r else scratch
        if "out" in r:
            folder.mkdir(parents=True)
        params = scratch / "job.json"
        save(params, job)
        log = folder / "blender.log"
        cmd = [*blender(exe), "-P", ROOT / "tools/studio_worker.py", "--", params]
        ret = run_process(cmd, log)
        report = scratch / "reply.json"
        if ret or not report.is_file():
            if "out" in r:
                return run_error(folder, log, ret)
            return result(
                "PROCESS_ERROR",
                {"returncode": ret, "tail": log.read_text("utf-8", errors="replace")[-1800:]},
                "error",
                "Inspect the Blender log excerpt and check the installed version.",
            )
        answer = read(report)
        data = answer["data"]
        if "scene" in r:
            data["source_sha256"] = r["base_sha256"]
        if any(not f.is_file() or digest(f) != h for f, h in pins.items()):
            return result(
                "STALE_INPUT",
                {},
                "failed",
                "Inputs changed during the job. Discard this run and inspect the new revision.",
            )
        if "out" in r:
            data["out"] = str(folder)
            if (tool == "edit" or (tool == "textures" and data.get("saved"))) and answer[
                "status"
            ] == "ok":
                target = folder / "Scene.blend"
                stage = folder / "Pending.blend"
                if target.exists() or not data.get("readback"):
                    raise RuntimeError("Unverified or conflicting output")
                stage.rename(target)
                data["scene"] = str(target)
                data["scene_sha256"] = digest(target)
            save(folder / "result.json", answer)
        return answer
