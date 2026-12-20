"""Blender background worker for fixed public operations. No project scripts are loaded."""
from pathlib import Path
import sys

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from contract import read
from evidence import save


def open_scene(path):
    if bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False) != {
        "FINISHED"
    }:
        raise RuntimeError("Blender could not open this file")
    bpy.context.view_layer.update()


def run(job):
    tool, r = job["tool"], job["request"]
    if tool == "prototype":
        from prototype_build import build

        return build(r, open_scene)
    if tool == "practice":
        from studio_practice import practice

        return practice(Path(r["out"]))
    if tool == "textures":
        if r["kind"] == "trace":
            from studio_trace import trace

            open_scene(r["scene"])
            return trace(r)
        if r["kind"] == "inspect":
            from studio_facades import inspect

            open_scene(r["scene"])
            return inspect(r, open_scene)
        if r["kind"] == "contacts":
            from studio_contacts import contacts

            open_scene(r["scene"])
            return contacts(r, open_scene)
        if r["kind"] == "fit":
            from studio_fit import fit

            open_scene(r["scene"])
            return fit(r, open_scene)
        from studio_textures import measure

        return measure(r, open_scene)
    if tool == "tones":
        from studio_color import study

        return study(r, open_scene)
    open_scene(r["scene"])
    if tool == "view":
        from studio_view import capture

        return capture(r)
    if tool == "ao":
        from studio_ao import bake

        return bake(r)
    from studio_scene import execute

    return execute(tool, r, open_scene, job.get("native"))


if __name__ == "__main__":
    if not bpy.app.background or bpy.data.filepath:
        raise RuntimeError("Use a fresh background process")
    packet = Path(sys.argv[-1])
    try:
        answer = run(read(packet))
    except ValueError as exc:
        answer = {
            "status": "invalid",
            "code": "INVALID_REQUEST",
            "data": {"message": str(exc)},
            "next": "Check the named inputs and supported scene types with catalog and describe.",
        }
    save(packet.parent / "reply.json", answer)
