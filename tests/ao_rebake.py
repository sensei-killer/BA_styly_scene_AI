"""Move the van and rebake. Deliberately contaminate the road in memory as a control."""
import json
import sys
from pathlib import Path
import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "example")]
sys.dont_write_bytecode = True
import occlusion
import ao_checks


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def pixels(image):
    w, h = image.size
    arr = np.empty(w * h * 4, "f")
    image.pixels.foreach_get(arr)
    return np.rint(arr.reshape(h, w, 4)[:, :, 0] * 255).astype("i")


def main(out, width=0):
    source = Path(bpy.data.filepath)
    require(
        bpy.app.background and source.name == "SunnyQuay.blend",
        "Use a generated sample in background mode",
    )
    require(not out.exists(), "Use a fresh path for the control report")
    group = bpy.data.collections["SunnyQuay"]
    scene = bpy.context.scene
    van = scene.objects["Market_DeliveryVan_01"]
    start = van.matrix_world.copy()
    van.location.x -= 4.4
    van.rotation_euler.z += 0.11
    bpy.context.view_layer.update()
    require(abs(start.translation.x - van.matrix_world.translation.x) > 4, "Van did not move")
    objects = occlusion.gather(group)
    manifest = json.loads((source.parent / "ao.json").read_text("utf8"))
    report = {"shift_m": -4.4, "turn_rad": 0.11, "pages": {}}
    for page in occlusion.PAGES:
        name = "AO_" + page + ".png"
        before = manifest["pages"][name]
        desc = {"padding_px": before["padding_px"]}
        result = occlusion.trace(page, objects, desc)
        require(desc["contributors"] == before["contributors"], "Caster list changed on " + page)
        diff = np.abs(pixels(bpy.data.images[name]) - np.rint(255 * result).astype("i"))
        stats = dict(
            max_delta=int(diff.max()), changed=int(np.count_nonzero(diff)), pixels=diff.size
        )
        report["pages"][name] = stats
        print("VAN MOVE", name, stats, flush=True)
        # A different CPU can round a borderline pixel differently.
        require(
            stats["max_delta"] <= 1 and stats["changed"] <= diff.size * 0.0001, "Inspect " + name
        )
    van.matrix_world = start
    bpy.context.view_layer.update()
    name = "AO_Fronts.png"
    desc = {"padding_px": manifest["pages"][name]["padding_px"]}
    require("DeliveryVan" not in occlusion.STATIC, "Van entered the static bake")
    try:
        occlusion.STATIC.add("DeliveryVan")
        blocked = occlusion.trace("Fronts", objects, desc)
    finally:
        occlusion.STATIC.remove("DeliveryVan")
    require(van.name in desc["contributors"], "Invalid contamination control")
    image = bpy.data.images[name]
    rgba = np.ones((*blocked.shape, 4), "f")
    rgba[:, :, :3] = blocked[:, :, None]
    image.pixels.foreach_set(rgba.ravel())
    image.update()
    config = json.loads((ROOT / "example/checks.json").read_text("utf8"))
    rules = [r for r in config["ao_probes"] if r["id"].startswith("Bay")]
    errors = []
    rows = ao_checks.measure(
        rules, scene.objects, lambda code, key, msg: errors.append((code, key))
    )
    report["contaminated"] = {r["id"]: r.get("visibility") for r in rows}
    print("VAN CONTAMINATION", report["contaminated"], flush=True)
    require(len(rules) == 3 and errors == [("AO_VISIBILITY", r["id"]) for r in rules], errors)
    require(len(bpy.data.scenes) == 1 and not van.hide_render, "Leaked temporary state")
    if width:
        from build import inspect_view

        path = out.with_name("Contaminated.png")
        require(not path.exists() and 320 <= width <= 4096, "Check output path and width")
        scene.render.resolution_x = width
        scene.render.resolution_y = round(width * 9 / 16)
        scene.render.filepath = str(path)
        scene.camera = scene.objects["Cam_Bay"]
        with inspect_view(scene, "EmptyBay"):
            bpy.ops.render.render(write_still=True)
        require(path.is_file() and path.stat().st_size > 1024, "Missing contaminated proof")
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :]
    main(Path(args[0]), int(args[1]) if len(args) > 1 else 0)
