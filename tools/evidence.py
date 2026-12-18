"""Local review records for one measured block. Evidence never leaves the machine."""
import hashlib
import json
from pathlib import Path

from contract import read

QUESTIONS = {
    "plan": "Verify lot edges, street connections, setbacks and the approved boundary.",
    "overview": "Compare the skyline, landmark order, roof variation and open space with the brief.",
    "street": "Inspect the storefront layers, signs, prop groups, trees, glass and walking path.",
    "low": "Check the original threshold section, risers, grass edges, support and flicker.",
}
PAINT_QUESTION = (
    "Compare paint.png and base_color.png. Identify a functional detail, a contact mark "
    "and a quiet area that still read without light. Check scale, repetition and stretching."
)
VERSION = 1


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def save(path, obj):
    with Path(path).open("x", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=True, allow_nan=False, indent=2)
        f.write("\n")


def inputs(request):
    return {
        key: {"path": str(Path(request[key]).resolve()), "sha256": digest(request[key])}
        for key in ("scene", "brief", "checks")
        if key in request
    }


def files(captured, paint=False):
    names = ["report.json", "objects.csv"]
    if captured:
        names.extend("views/" + key + ".png" for key in QUESTIONS)
        if paint:
            names.extend(("views/paint.png", "views/base_color.png"))
    return names


def record(folder, sources, report, captured):
    layout = report["block"]["plan"]
    camera = report.get("paint_camera")
    manifest = {
        "version": VERSION,
        "project": layout["project"],
        "revision": layout["revision"],
        "inputs": sources,
        "external": [{"path": name, "sha256": digest(name)} for name in report["external_files"]],
        "captured": captured,
        "paint_camera": camera,
        "files": {name: digest(folder / name) for name in files(captured, camera)},
    }
    save(folder / "manifest.json", manifest)
    review = {
        "manifest_sha256": digest(folder / "manifest.json"),
        "reviewer": "",
        "views": {
            k: {
                "camera": report["block"]["cameras"][k]["name"],
                "question": q,
                "status": "PENDING",
                "observation": "",
            }
            for k, q in QUESTIONS.items()
        },
    }
    if camera:
        review["views"]["paint"] = {
            "camera": camera,
            "question": PAINT_QUESTION,
            "status": "PENDING",
            "observation": "",
        }
    save(folder / "review.json", review)
    return review


def check_run(folder):
    """Detect stale inputs and incomplete checks. This is not a digital signature."""
    folder = Path(folder)
    manifest = read(folder / "manifest.json")
    review = read(folder / "review.json")
    camera = manifest.get("paint_camera") if isinstance(manifest, dict) else None
    questions = dict(QUESTIONS)
    if camera:
        questions["paint"] = PAINT_QUESTION
    if (
        not isinstance(manifest, dict)
        or (camera is not None and (not isinstance(camera, str) or not camera.strip()))
        or not isinstance(review, dict)
        or type(manifest.get("version")) is not int
        or manifest["version"] != VERSION
        or not isinstance(manifest["inputs"], dict)
        or not isinstance(manifest["files"], dict)
        or not isinstance(manifest["external"], list)
        or not isinstance(review["views"], dict)
        or set(manifest["inputs"]) != {"scene", "brief", "checks"}
        or type(manifest["captured"]) is not bool
        or set(manifest["files"]) != set(files(manifest["captured"], camera))
        or set(review["views"]) != set(questions)
    ):
        raise ValueError("Incomplete evidence. Rerun the block audit.")
    changed = []
    if review["manifest_sha256"] != digest(folder / "manifest.json"):
        changed.append("manifest.json")
    for name, record in list(manifest["inputs"].items()) + [
        ("external_" + str(i), row) for i, row in enumerate(manifest["external"])
    ]:
        path = Path(record["path"])
        if not path.is_file() or digest(path) != record["sha256"]:
            changed.append(name)
    for name, fingerprint in manifest["files"].items():
        path = folder / name
        if not path.is_file() or digest(path) != fingerprint:
            changed.append(name)
    result = {
        "project": manifest["project"],
        "revision": manifest["revision"],
        "changed": changed,
        "pending": [],
        "rejected": [],
    }
    if changed:
        return "STALE_EVIDENCE", result
    report = read(folder / "report.json")
    if (
        report["pass"] is not True
        or camera != report.get("paint_camera")
        or (camera and not report.get("surfaces"))
        or any(r.get("pass") is not True for r in report.get("surfaces", []))
        or report["errors"] != []
        or not report["block"]["buildings"]
        or report["block"]["plan"]["project"] != manifest["project"]
        or report["block"]["plan"]["revision"] != manifest["revision"]
        or report["block"]["plan"]["lots"] != len(report["block"]["buildings"])
        or set(report["block"]["cameras"]) != set(QUESTIONS)
        or sorted(e["path"] for e in manifest["external"]) != sorted(report["external_files"])
    ):
        return "FAILED_AUDIT", result
    if not manifest["captured"]:
        result["pending"] = list(questions)
        return "VIEWS_REQUIRED", result
    if not isinstance(review["reviewer"], str):
        raise ValueError("Enter a reviewer name or handle")
    for role, text in questions.items():
        row = review["views"][role]
        expected = camera if role == "paint" else report["block"]["cameras"][role]["name"]
        if row["camera"] != expected or row["question"] != text:
            raise ValueError("Keep the view role and question unchanged for " + role)
        if row["status"] not in ("PENDING", "PASS", "FAIL") or not isinstance(
            row["observation"], str
        ):
            raise ValueError("Use PENDING, PASS or FAIL and a text observation for " + role)
        if row["status"] == "FAIL":
            result["rejected"].append(role)
        elif (
            row["status"] == "PENDING"
            or not row["observation"].strip()
            or not review["reviewer"].strip()
        ):
            result["pending"].append(role)
    if result["rejected"]:
        return "REVIEW_REJECTED", result
    if result["pending"]:
        return "REVIEW_PENDING", result
    return "BLOCK_REVIEWED", result
