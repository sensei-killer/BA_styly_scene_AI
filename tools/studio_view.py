"""Render the same saved camera in daylight and unlit base color."""
from pathlib import Path
import bpy
from mathutils import Vector

from studio_scene import object_named

from evidence import digest
from check_release import without_comments
from paint_checks import unlit


def capture(r):
    scene = bpy.context.scene
    camera = scene.objects.get(r["camera"]) if "camera" in r else scene.camera
    if not camera or camera.type != "CAMERA":
        raise ValueError("Choose a saved scene camera from catalog")
    scene.camera = camera
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = r.get("samples", 12)
    scene.cycles.use_denoising = True
    render = scene.render
    ratio = render.resolution_y / render.resolution_x
    render.resolution_x = r.get("width", 1024)
    render.resolution_y = round(render.resolution_x * ratio)
    if render.resolution_y < 16 or render.resolution_y > 4096:
        raise ValueError("Use a smaller width or a different camera aspect ratio")
    render.resolution_percentage = 100
    render.use_compositing = False
    render.use_sequencer = False
    # Blender may include source filenames in metadata even without a visible stamp.
    for key in dir(render):
        if key.startswith("use_stamp"):
            setattr(render, key, False)
    render.use_border = False
    render.use_multiview = False
    if r.get("frame_objects"):
        if (
            camera.constraints
            or camera.parent
            or camera.animation_data
            or camera.data.type != "ORTHO"
        ):
            raise ValueError("Automatic framing expects a static orthographic camera")
        # A camera-space box sets the same scale in both passes.
        matrix = camera.matrix_world.copy()
        inv = matrix.inverted()
        points = [
            inv @ (object_named(key).matrix_world @ Vector(v))
            for key in r["frame_objects"]
            for v in object_named(key).bound_box
        ]
        low = Vector(tuple(map(min, zip(*points))))
        high = Vector(tuple(map(max, zip(*points))))
        center = (low + high) * 0.5
        delta = high - low
        aspect = (
            render.resolution_y
            * render.pixel_aspect_y
            / (render.resolution_x * render.pixel_aspect_x)
        )
        fit = max(delta.x, delta.y / aspect) * 1.12
        if fit < 1e-6:
            raise ValueError("Choose objects with nonzero projected area")
        camera.data.sensor_fit = "HORIZONTAL"
        camera.data.shift_x = camera.data.shift_y = 0
        camera.data.ortho_scale = fit
        camera.data.clip_start = max(fit * 0.00001, 0.0001)
        camera.data.clip_end = max(10, fit * 10 + delta.z * 2)
        camera.location = matrix @ Vector((center.x, center.y, high.z + fit * 2))
        bpy.context.view_layer.update()
    render.image_settings.file_format = r.get("format", "PNG")
    render.image_settings.quality = 94
    render.image_settings.color_mode = "RGB"
    render.image_settings.color_depth = "8"
    data = {
        "camera": camera.name,
        "frame": scene.frame_current,
        "size": [render.resolution_x, render.resolution_y],
        "images": {},
    }
    for name in ["lit", "base_color"] if r.get("base_color") else ["lit"]:
        if name == "base_color":
            try:
                unlit(scene)
            except ValueError as exc:
                data["reason"] = str(exc)
                return dict(
                    code="BASE_COLOR_UNAVAILABLE",
                    status="needs_review",
                    data=data,
                    next="Inspect the lit view. Capture custom shaders separately or provide a direct UV0 material.",
                )
        path = Path(r["out"]) / (name + (".jpg" if r.get("format") == "JPEG" else ".png"))
        render.filepath = str(path)
        if bpy.ops.render.render(write_still=True) != {"FINISHED"} or not path.is_file():
            raise RuntimeError("Camera render failed")
        if path.suffix == ".jpg":
            # Cycles timing comments can contain the name of a private view layer.
            path.write_bytes(without_comments(path.read_bytes()))
        data["images"][name] = {"path": str(path), "sha256": digest(path)}
    return dict(
        code="VIEWS_RENDERED",
        status="ok",
        data=data,
        next="Inspect the rendered views. Visual approval is still open.",
    )
