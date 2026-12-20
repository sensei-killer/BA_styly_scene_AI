"""Read-only Blender scene audit. Scope, sample counts and blind spots are explicit."""
import argparse
import csv
import json
import math
from pathlib import Path
import re
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
import ao_checks
import paint_checks
from scene_metrics import contact, seam_levels
from contract import check_config, read


def image_rgb(image):
    w, h = image.size
    if not w or not h or image.channels != 4:
        raise ValueError("Expected an available RGBA pixel buffer")
    rgba = np.empty(w * h * 4, dtype="f")
    image.pixels.foreach_get(rgba)
    rgb = rgba.reshape(h, w, 4)[:, :, :3]
    if not np.isfinite(rgb).all():
        raise ValueError("Non-finite pixels")
    # Blender 5.3 exposes an 8-bit PNG's channel values divided by 255 here.
    # Applying an sRGB transfer a second time under-reports the step.
    if image.is_float or image.colorspace_settings.name not in ("sRGB", "Non-Color"):
        raise ValueError("Use an 8-bit sRGB or Non-Color tile")
    return np.rint(np.clip(rgb, 0, 1) * 255).astype(np.uint8)


def audit(config, brief=None):
    check_config(config)
    scene = bpy.context.scene
    root = scene.collection
    children = {c.name: c for c in root.children_recursive}
    if config and scene.get("planning_guide_only"):
        raise ValueError(
            "This file only contains planning guides. Use the authored production scene."
        )
    if config.get("root"):
        if config["root"] not in children:
            raise ValueError("Unknown root collection: " + config["root"])
        root = children[config["root"]]
    scope = {c.name: c for c in root.children_recursive}
    excluded = set()
    for n in config.get("exclude_collections", []):
        if n not in scope:
            raise ValueError("Unknown child collection to exclude: " + n)
        excluded.add(scope[n])
        excluded.update(scope[n].children_recursive)
    skipped = {o.name for c in excluded for o in c.all_objects if o.type == "MESH"}
    objects = {o.name: o for o in root.all_objects if o.type == "MESH" and o.name not in skipped}
    if not objects:
        raise ValueError("No mesh objects in audit scope")
    meshes = {o.data.name: o.data for o in objects.values()}
    materials = {m.name: m for me in meshes.values() for m in me.materials if m}
    errors = []

    def fail(code, name, detail):
        errors.append({"code": code, "item": name, "detail": detail})

    if config.get("require_english_ids"):
        groups = [
            scene,
            *[c for c in root.children_recursive if c not in excluded],
            *objects.values(),
            *meshes.values(),
            *materials.values(),
        ]
        if root != scene.collection:
            groups.append(root)
        for block in groups:
            if not re.fullmatch("(?=.{1,63}$)(?:[0-9]+_)?[A-Za-z][A-Za-z0-9_]*", block.name):
                fail("ID_FORMAT", block.name, "Check the ASCII name format and 63-character limit")
    for camera in config.get("required_cameras", []):
        if camera not in scene.objects or scene.objects[camera].type != "CAMERA":
            fail("CAMERA", camera, "Required camera missing")
    for name, m in meshes.items():
        if not len(m.polygons):
            fail("EMPTY", name, "No faces")
        if config.get("require_uv0") and (
            not m.uv_layers or m.uv_layers[0].name != "UVMap" or not m.uv_layers[0].active_render
        ):
            fail("UV0", name, "Expected UVMap first and render-active")
        if config.get("require_custom_normals") and not m.has_custom_normals:
            fail("NORMALS", name, "No custom split normals")
        if any(mat is None for mat in m.materials):
            fail("SLOT", name, "Unassigned material slot")
        for uv in m.uv_layers:
            coords = np.empty(2 * len(uv.uv), dtype="f")
            uv.uv.foreach_get("vector", coords)
            if not np.isfinite(coords).all():
                fail("UV_FINITE", name, "Non-finite " + uv.name)
    for name in config.get("ao_meshes", []):
        m = meshes.get(name)
        if m is None or len(m.uv_layers) < 2 or m.uv_layers[1].name != "AO":
            fail("AO_UV", name, "Expected AO in UV1")
            continue
        arr = np.empty(len(m.uv_layers[1].uv) * 2, dtype="f")
        m.uv_layers[1].uv.foreach_get("vector", arr)
        if not arr.size or (arr < -1e-6).any() or (arr > 1.000001).any():
            fail("AO_RANGE", name, "AO UV outside [0,1]")
        elif np.ptp(arr.reshape((-1, 2)), axis=0).min() < 1e-6:
            fail("AO_RANGE", name, "AO layer collapsed")
    images = {}
    for name, mat in materials.items():
        if not mat.node_tree:
            continue
        for node in mat.node_tree.nodes:
            if node.type != "TEX_IMAGE":
                continue
            if not node.image:
                fail("IMAGE", name, "Empty image node")
                continue
            im = node.image
            images[im.name] = im
            if (
                im.source == "FILE"
                and not im.packed_file
                and not Path(bpy.path.abspath(im.filepath, library=im.library)).is_file()
            ):
                fail("IMAGE", im.name, "Missing external file")
    probes = ao_checks.measure(config.get("ao_probes", []), objects, fail)
    tiles = []
    for rule in config.get("tiles", []):
        if rule["image"] not in images:
            fail("MISSING_TILE", rule["image"], "Use a direct image node in the selected scope.")
            continue
        image = images[rule["image"]]
        levels = seam_levels(image_rgb(image), **{k: v for k, v in rule.items() if k != "image"})
        tiles.append({"image": image.name, "measurements": levels})
        if any(not n["pass"] for n in levels):
            fail("TILE_SEAM", image.name, "Inspect the flagged axes at the reported scales")
    paint_rows = paint_checks.inspect(config.get("surfaces", []), objects, image_rgb, fail)
    paint_camera = config.get("paint_camera")
    if paint_camera and (
        paint_camera not in scene.objects or scene.objects[paint_camera].type != "CAMERA"
    ):
        fail("CAMERA", paint_camera, "Missing paint close-up camera")
    scale = scene.unit_settings.scale_length
    deps = bpy.context.evaluated_depsgraph_get()
    trees = {}

    def support_tree(name):
        if name not in trees:
            ob = objects[name].evaluated_get(deps)
            me = ob.to_mesh()
            try:
                vertices = [ob.matrix_world @ v.co for v in me.vertices]
                faces = [f.vertices[:] for f in me.polygons]
                if ob.matrix_world.to_3x3().determinant() < 0:
                    faces = [f[::-1] for f in faces]
                trees[name] = BVHTree.FromPolygons(vertices, faces)
            finally:
                ob.to_mesh_clear()
        return trees[name]

    checks = []
    for rule in config.get("contacts", []):
        if rule["object"] not in objects:
            fail("MISSING_SUBJECT", rule["object"], "The contact object is missing or excluded.")
            continue
        obj = objects[rule["object"]]
        missing = [name for name in rule["supports"] if name not in objects]
        if missing:
            fail(
                "MISSING_SUPPORT",
                rule.get("id", obj.name),
                "Missing or excluded supports: " + ", ".join(missing),
            )
            continue
        surfaces = [support_tree(key) for key in rule["supports"]]
        span = rule.get("range_m", 0.5) / scale
        if not math.isfinite(span) or span <= rule["tolerance_m"] / scale:
            raise ValueError("range_m must exceed tolerance_m")
        matrix = obj.evaluated_get(deps).matrix_world.copy()
        if abs(matrix.to_3x3().determinant()) < 1e-12:
            raise ValueError("Singular transform: " + obj.name)

        def gap(point):
            p = matrix @ Vector(point)
            start = p + Vector((0, 0, span))
            values = []
            for tree in surfaces:
                hit, n, _, _ = tree.ray_cast(start, Vector((0, 0, -1)), 2 * span)
                if hit is not None and n.z > 0.5:
                    values.append(hit.z)
            return (p.z - max(values)) * scale if values else None

        entry = contact(rule, gap)
        checks.append({**rule, "requested_samples": rule["samples"], **entry})
        if not entry["pass"]:
            code = "SILL_GAP" if rule["kind"] == "sill" else "PARTIAL_SUPPORT"
            fail(code, rule.get("id", obj.name), "Inspect missing, high or buried samples")
    block = None
    if brief is not None:
        from building_checks import measure_block

        block = measure_block(brief, config, objects, root, excluded, deps, scale, fail)
    counts = {
        "objects": len(objects),
        "excluded_mesh_objects": len(skipped),
        "unique_meshes": len(meshes),
        "unique_triangles": sum(len(me.loop_triangles) for me in meshes.values()),
        "instance_triangles": sum(len(o.data.loop_triangles) for o in objects.values()),
        "materials": len(materials),
        "direct_images": len(images),
        "custom_normal_meshes": sum(me.has_custom_normals for me in meshes.values()),
        "named_contacts": len(checks),
        "named_tiles": len(tiles),
        "named_ao_probes": len(probes),
        "named_surfaces": len(paint_rows),
    }
    report = {
        "scene": scene.name,
        "root": root.name,
        "excluded_collections": sorted(c.name for c in excluded),
        "meters_per_unit": scale,
        "counts": counts,
        "contacts": checks,
        "tiles": tiles,
        "ao_probes": probes,
        "surfaces": paint_rows,
        "paint_camera": paint_camera,
        "errors": errors,
        "pass": not errors,
    }
    if block is not None:
        report["block"] = block
        report["external_files"] = sorted(
            {
                str(Path(bpy.path.abspath(im.filepath, library=im.library)).resolve())
                for im in images.values()
                if im.source == "FILE" and not im.packed_file
            }
            | {
                str(Path(bpy.path.abspath(lib.filepath, library=lib.parent)).resolve())
                for lib in bpy.data.libraries
            }
        )
    return report, objects


def write_index(path, objects):
    def field(s):
        return "'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s

    with path.open("x", encoding="utf-8-sig", newline="") as stream:
        out = csv.writer(stream)
        out.writerow(
            [
                "Object",
                "Mesh",
                "Collections",
                "OriginX",
                "OriginY",
                "OriginZ",
                "Triangles",
                "Materials",
            ]
        )
        for name, o in sorted(objects.items()):
            out.writerow(
                [
                    field(name),
                    field(o.data.name),
                    field("|".join(sorted(c.name for c in o.users_collection))),
                    *[round(x, 6) for x in o.matrix_world.translation],
                    len(o.data.loop_triangles),
                    field("|".join(slot.name for slot in o.material_slots)),
                ]
            )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", type=Path)
    p.add_argument("--diagnostic", type=Path)
    p.add_argument("--brief", type=Path)
    p.add_argument("--views", type=Path)
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--report", type=Path, required=True)
    p.add_argument("--index", type=Path)
    p.add_argument("--face-objects")
    p.add_argument("--faces", type=Path)
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    if bool(args.face_objects) != bool(args.faces):
        p.error("Provide --face-objects and --faces together")
    if args.views and (not args.brief or not 320 <= args.width <= 4096):
        p.error("Capturing views requires a block brief and width between 320 and 4096")
    if any(
        path and path.exists()
        for path in (args.report, args.index, args.views, args.diagnostic, args.faces)
    ):
        p.error("Use new paths for the report, index and views")
    cfg = read(args.config) if args.config else {}
    try:
        report, objects = audit(cfg, read(args.brief) if args.brief else None)
        if args.faces:
            names = json.loads(args.face_objects)
            if (
                not isinstance(names, list)
                or not names
                or any(not isinstance(n, str) or n not in objects for n in names)
            ):
                raise ValueError("Use exact in-scope mesh names for face_objects")
            records = {name: paint_checks.inventory(objects[name]) for name in names}
            report["quad_counts"] = {name: len(r["quads"]) for name, r in records.items()}
            args.faces.parent.mkdir(parents=True, exist_ok=True)
            with args.faces.open("x", encoding="utf-8") as stream:
                json.dump(records, stream, ensure_ascii=True, indent=2, allow_nan=False)
    except ValueError as exc:
        if args.diagnostic:
            with args.diagnostic.open("x", encoding="utf-8") as f:
                json.dump({"message": str(exc)}, f)
        raise
    if args.views and not any(e["code"] == "CAMERA" for e in report["errors"]):
        from building_checks import capture

        try:
            report["previews"] = capture(
                report["block"]["cameras"], args.views, args.width, report["paint_camera"]
            )
            report["capture_engine"] = bpy.context.scene.render.engine
        except ValueError as exc:
            report["errors"].append(
                {"code": "PAINT_SOURCE", "item": "BaseColorProof", "detail": str(exc)}
            )
            report["pass"] = False
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open("x", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2, allow_nan=False)
    if args.index:
        args.index.parent.mkdir(parents=True, exist_ok=True)
        write_index(args.index, objects)
    print("COVERAGE", report["counts"], flush=True)
    if not report["pass"]:
        raise RuntimeError("Review failed: " + str(report["errors"][:5]))
    print("REVIEW OK")


if __name__ == "__main__":
    main()
