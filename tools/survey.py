"""Summarize trusted .blend references without exporting meshes, images or names."""
import argparse
import collections
import json
from pathlib import Path
import sys

import bpy
import numpy as np


def vector_array(items, property_name):
    target = np.empty(len(items) * 3, dtype="f")
    items.foreach_get(property_name, target)
    return target.reshape(-1, 3)


def describe(mesh):
    normals = vector_array(mesh.corner_normals, "vector")
    faces = vector_array(mesh.polygons, "normal")
    counts = np.empty(len(mesh.polygons), dtype="i")
    mesh.polygons.foreach_get("loop_total", counts)
    flags = np.empty(len(mesh.polygons), dtype="?")
    mesh.polygons.foreach_get("use_smooth", flags)
    cosines = (np.repeat(faces, counts, axis=0) * normals).sum(1)
    lengths = np.linalg.norm(normals, axis=1)
    return dict(
        objects=1,
        custom_normals=int(mesh.has_custom_normals),
        faces=len(faces),
        smooth_faces=int(flags.sum()),
        corners=len(normals),
        over_10_degrees=int((cosines < 0.98480775).sum()),
        near_zero_normals=int((lengths < 0.01).sum()),
        nonfinite_normals=int((~np.isfinite(lengths)).sum()),
        second_uv=int(len(mesh.uv_layers) >= 2),
        triangles=len(mesh.loop_triangles),
    )


def measure(skip):
    result = collections.Counter()
    meshes = {}
    for ob in bpy.context.scene.objects:
        if ob.type != "MESH" or (skip and skip in ob.name):
            continue
        mesh = ob.data
        if not mesh.uv_layers or not mesh.polygons or not mesh.loop_triangles:
            continue
        if mesh not in meshes:
            meshes[mesh] = describe(mesh)
        result.update(meshes[mesh])
    result["distinct_meshes_in_file"] = len(meshes)
    return dict(result)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--skip-substring", default="Cloud")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    if not bpy.app.background or bpy.data.filepath:
        p.error("Use a new background process without an input file")
    root = args.source.resolve()
    files = sorted(root.rglob("*.blend")) if root.is_dir() else [root]
    if not files or not all(f.is_file() and f.suffix.lower() == ".blend" for f in files):
        p.error("No Blender scenes found")
    if args.out.exists():
        p.error("Output exists. Choose a new file.")
    totals = collections.Counter()
    samples = []
    for i, path in enumerate(files):
        result = bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
        if result != {"FINISHED"}:
            raise RuntimeError("Cannot read scene " + str(i + 1))
        row = measure(args.skip_substring)
        samples.append({"index": i + 1, **row})
        totals.update(row)
        print("SURVEY", i + 1, len(files), row.get("objects", 0), flush=True)
    args.out.parent.mkdir(exist_ok=True, parents=True)
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(
            {
                "skip_substring": args.skip_substring,
                "files": len(files),
                "totals": dict(totals),
                "samples": samples,
            },
            stream,
            indent=2,
        )
    print("SURVEY OK", dict(totals), flush=True)


if __name__ == "__main__":
    main()
