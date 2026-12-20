"""Exercise the complete surface repair loop on generated local data."""

import argparse
import hashlib
import json
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read(p):
    return json.loads(Path(p).read_text("utf8"))


def exercise(base, blender):
    def demo(name):
        return read(ROOT / ("example/" + name + ".json"))

    def call(req, expected, status=0):
        p = subprocess.run(
            [
                sys.executable,
                "-B",
                "-S",
                str(ROOT / "tools/agent.py"),
                "textures",
                "-",
                "--blender",
                blender,
            ],
            input=json.dumps(req).encode(),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            cwd=base,
        )
        doc = json.loads(p.stdout)
        if p.returncode != status or doc["code"] != expected:
            raise AssertionError((expected, p.returncode, doc))
        print(expected, flush=True)
        return doc["data"]

    subprocess.run(
        [sys.executable, "-B", "-S", str(ROOT / "example/daylight_demo.py"), "--blender", blender],
        cwd=base,
        check=True,
    )
    trace = demo("texture-trace")
    result = call(trace, "TEXTURES_TRACED")
    points = read(result["report"])["points"]
    assert len(points) == result["ao_samples"] == result["base_samples"] == 2
    assert all(s["object"] == "Bays" and s["ao"]["visibility"] == 1 for s in points)
    assert [s["base"]["pixel"][0] // 128 for s in points] == [0, 1]
    wrong = dict(trace["points"][0], expect="Landing", range_visibility=[0, 0.5])
    data = call(dict(trace, out="build/wrong-hit", points=[wrong]), "TRACE_CONFLICT", 3)
    assert read(data["report"])["points"][0]["failed"] == ["object", "visibility"]
    miss = dict(id="Miss", camera="Front", xy=[0.02, 0.03])
    call(dict(trace, out="build/missing-hit", points=[miss]), "TRACE_INCOMPLETE", 5)
    issue = demo("texture-inspect")
    source = base / issue["scene"]
    initial = sha(source)
    check = call(issue, "FACADE_CONFLICT", 3)
    defects = check["before"]
    assert defects["mismatches"] == defects["wear"] == defects["warps"] == 1, defects
    assert check["source_sha256"] == initial
    broken = demo("texture-contacts")
    exposure = call(broken, "CONTACT_RESIDUE", 3)
    assert exposure["before"][0] > 0.7
    assert exposure["levels"][0]["before"]["dark_m2"] == exposure["before"][0]
    shared = dict(broken, receivers=[dict(object="ServicePad", z_m=0)], out="build/no-policy")
    call(shared, "INVALID_REQUEST", 2)
    shared = dict(
        shared, base_sha256=initial, shared_self_only=True, repair=True, out="build/linked"
    )
    shared_preview = call(shared, "CONTACTS_PREVIEW")
    receiver = read(shared_preview["report"])["receivers"][0]
    assert receiver["self_only"] and receiver["casters"] == ["ServicePad"]
    assert receiver["linked"] == ["ServicePad", "ServicePad_B"]
    assert receiver["scale_ratios"]["ServicePad_B"] == [1.25] * 3
    call(
        dict(
            shared,
            out="build/linked-copy",
            apply=True,
            preview_sha256=shared_preview["report_sha256"],
        ),
        "CONTACTS_REPAIRED",
    )
    guard = dict(broken, out="build/missing", repair=True, apply=True)
    call(guard, "INVALID_REQUEST", 2)
    raw = base / "build/daylight-demo/Panels.png"
    recolor = dict(
        kind="fit",
        scene=str(source),
        base_sha256=initial,
        out="build/paint-stage",
        pages=[
            dict(
                image="Panels.png",
                sha256=sha(raw),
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
    p = call(recolor, "TEXTURES_PREVIEW")
    unknown = dict(recolor, out="build/stale", preview_sha256="0" * 64, apply=True)
    call(unknown, "STALE_PREVIEW", 3)
    assert not (base / "build/stale/Scene.blend").exists()
    painted = call(
        dict(unknown, out="build/painted", preview_sha256=p["pages_sha256"]), "TEXTURES_FITTED"
    )
    assert painted["changed"] == ["packed"]
    check = dict(
        issue, scene=painted["scene"], base_sha256=painted["scene_sha256"], out="build/diagnosis"
    )
    remaining = call(check, "FACADE_CONFLICT", 3)
    assert (
        remaining["before"]["warps"] == 1
        and remaining["before"]["wear"] == 0
        and remaining["before"]["mismatches"] == 0
    )
    preview = call(dict(check, out="build/panel-preview", straighten=True), "FACADES_PREVIEW")
    call(
        dict(
            check,
            out="build/missing-member",
            straighten=True,
            buildings=[dict(id="Terminal", meshes=["Bays", "Missing"])],
        ),
        "FACADES_INCOMPLETE",
        5,
    )
    call(
        dict(
            check, out="build/bad-panel-pin", straighten=True, apply=True, preview_sha256="0" * 64
        ),
        "STALE_PREVIEW",
        3,
    )
    assert not (base / "build/bad-panel-pin/Scene.blend").exists()
    assert preview["changed_loops"] == 4
    result = call(
        dict(
            check,
            out="build/projection",
            straighten=True,
            apply=True,
            preview_sha256=preview["report_sha256"],
        ),
        "FACADES_STRAIGHTENED",
    )
    assert (
        result["changed"] == ["uv"]
        and result["secondary_uv_sha256"] == painted["secondary_uv_sha256"]
    )
    ao = dict(
        broken,
        base_sha256=result["scene_sha256"],
        scene=result["scene"],
        out="build/ao-preview",
        repair=True,
        free_space=True,
    )
    receipt = call(ao, "CONTACTS_PREVIEW")
    witness = read(receipt["report"])["receivers"][0]
    assert "Mobile_Car" in witness["excluded"] and witness["after"]["dark_m2"] == 0
    call(dict(ao, out="build/stale-ao", apply=True, preview_sha256="0" * 64), "STALE_PREVIEW", 3)
    finish = call(
        dict(ao, out="build/repaired", apply=True, preview_sha256=receipt["report_sha256"]),
        "CONTACTS_REPAIRED",
    )
    final = finish["scene"]
    assert finish["changed"] == ["packed", "uv"] and sha(final) == finish["scene_sha256"]
    reread = call(dict(issue, scene=final, out="build/reread"), "FACADES_CHECKED")
    assert reread["selected_rectangles"] == reread["measured_rectangles"] == 3
    assert reread["unmeasured_rectangles"] == reread["unused_rectangles"] == 0
    for name, uses, unused in (("Landing", 1, 2), ("Bays", 8, 0)):
        rule = dict(
            kind="trim",
            image="Panels.png",
            mesh=name,
            grid=[3, 1],
            min_uses=uses,
            require_all_charts=True,
        )
        check = dict(issue, scene=final, out="build/scope-" + name, surfaces=[rule])
        response = call(check, "FACADES_INCOMPLETE", 5)
        assert response["unmatched"] == [0]
        assert response["unused_rectangles"] == unused
        assert response["unmeasured_rectangles"] == 2 - unused
        assert response["measured_rectangles"] == 1
    broad = dict(check, out="build/broad", surfaces=[dict(rule, require_all_charts=False)])
    assert call(broad, "FACADES_CHECKED")["unmeasured_rectangles"] == 2
    call(dict(broken, scene=final, out="build/rays"), "CONTACTS_CHECKED")
    again = call(dict(trace, scene=final, out="build/retrace"), "TEXTURES_TRACED")
    each = read(again["report"])["points"]
    assert points[0]["base"]["pixel"] != each[0]["base"]["pixel"]
    assert points[0]["ao"]["uv"] == each[0]["ao"]["uv"]
    assert sha(source) == initial
    # A pinned individual page is also accepted. The AO texture cannot be mistaken for paint.
    external = read(p["pages"])["pages"]["Panels.png"]
    path = Path(p["pages"]).parent / external["file"]
    page = dict(
        image="Panels.png", sha256=sha(raw), replacement=str(path), replacement_sha256=sha(path)
    )
    job = dict(recolor, pages=[page], out="build/reuse")
    assert call(job, "TEXTURES_PREVIEW")["count"] == 1
    call(
        dict(job, out="build/wrong", pages=[dict(page, replacement_sha256="0" * 64)]),
        "STALE_INPUT",
        3,
    )
    other = raw.with_name("Occlusion.png")
    call(
        dict(
            job,
            out="build/other",
            pages=[dict(page, replacement=str(other), replacement_sha256=sha(other))],
        ),
        "INVALID_REQUEST",
        2,
    )
    print("Daylight workflow verified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--blender", default=os.environ.get("BLENDER_BIN", "blender"))
    binary = shutil.which(parser.parse_args().blender)
    if not binary:
        parser.error("Set BLENDER_BIN or pass --blender")
    with tempfile.TemporaryDirectory(prefix="daylight test ") as folder:
        exercise(Path(folder), binary)
