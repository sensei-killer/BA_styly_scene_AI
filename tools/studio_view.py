"""Render the same saved camera in daylight and unlit base color."""
from pathlib import Path
import math
import bpy
from mathutils import Vector

from studio_scene import object_named

from evidence import digest
from check_release import without_comments
from paint_checks import unlit
from view_preview import previews


def place_guides(r):
    """Append one static guide in the disposable render process and share its mesh."""
    from check_release import SCENES, SD_GUIDE
    from studio_checks import verify
    from studio_scene import edit

    guides = r["scale_guides"]
    first = guides[0]
    src = r["scale_library"]
    scale = bpy.context.scene.unit_settings.scale_length
    for spec in guides:
        if bpy.data.objects.get(spec["id"]):
            raise ValueError("Scale guide name already in use: " + spec["id"])
    edit(
        dict(
            kind="append",
            library=src,
            sha256=SCENES[SD_GUIDE],
            object="SD_A",
            name=first["id"],
            at_m=first["at_m"],
        )
    )
    model = object_named(first["id"])
    height, eye = model["body_height_m"], model["eye_height_m"]
    rows, tests = [], []
    for i, spec in enumerate(guides):
        ob = model
        if i:
            ob = model.copy()
            ob.name = spec["id"]
            bpy.context.scene.collection.objects.link(ob)
        if ob.name != spec["id"]:
            raise ValueError("Blender renamed a scale guide")
        factor = spec.get("height_m", height) / height
        ob.scale = (factor / scale,) * 3
        ob.location = Vector(spec["at_m"]) / scale
        ob.rotation_euler.z = math.radians(spec.get("yaw_deg", 0))
        if "hosts" in spec:
            tests.append(dict(id=ob.name, kind="footing", object=ob.name, hosts=spec["hosts"]))
        rows.append(
            dict(
                id=ob.name,
                height_m=height * factor,
                eye_z_m=spec["at_m"][2] + eye * factor,
                at_m=spec["at_m"],
                yaw_deg=spec.get("yaw_deg", 0),
                support_requested="hosts" in spec,
            )
        )
    bpy.context.view_layer.update()
    for row in rows:
        ob = object_named(row["id"])
        size = ob.dimensions * scale
        if not math.isclose(size.z, row["height_m"], rel_tol=1e-5):
            raise ValueError("Could not reproduce the requested guide height")
        row.update(pose_width_m=size.x, depth_m=size.y)
    return dict(
        library_sha256=SCENES[SD_GUIDE],
        guides=rows,
        temporary=True,
        checks=verify(tests, None)
        if tests
        else dict(count=0, failed=0, rows=[], scope="No supports requested."),
    )


def capture(r):
    scene = bpy.context.scene
    camera = scene.objects.get(r["camera"]) if "camera" in r else scene.camera
    if not camera or camera.type != "CAMERA":
        raise ValueError("Choose a saved scene camera from catalog")
    scene.camera = camera
    guide_data = place_guides(r) if r.get("scale_guides") else None
    if guide_data and guide_data["checks"]["failed"]:
        return dict(
            code="CHECK_FAILED",
            status="failed",
            data=guide_data,
            next="Review the SD sole contacts and support names. No image was rendered.",
        )
    render = scene.render
    saved_engine = render.engine
    engine = r.get("engine", "SCENE")
    if engine != "SCENE" and engine != saved_engine:
        render.engine = engine
    if render.engine == "BLENDER_EEVEE":
        scene.eevee.taa_render_samples = r.get("samples", 12)
        samples = scene.eevee.taa_render_samples
    elif render.engine == "CYCLES":
        scene.cycles.samples = r.get("samples", 12)
        samples = scene.cycles.samples
        if engine == "CYCLES":
            scene.cycles.device = "CPU"
            scene.cycles.use_denoising = True
    else:
        if "samples" in r:
            raise ValueError("Omit samples for this saved engine or select BLENDER_EEVEE or CYCLES")
        samples = None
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
        "saved_engine": saved_engine,
        "engine": render.engine,
        "samples": samples,
        "frame": scene.frame_current,
        "size": [render.resolution_x, render.resolution_y],
        "previews": {},
        "images": {},
    }
    if guide_data:
        data.update(guide_data)
    for name in ["lit", "base_color"] if r.get("base_color") else ["lit"]:
        if name == "base_color":
            try:
                if render.engine not in ("BLENDER_EEVEE", "CYCLES"):
                    raise ValueError("Unlit UV0 requires BLENDER_EEVEE or CYCLES")
                unlit(scene)
            except ValueError as exc:
                data["reason"] = str(exc)
                break
        path = Path(r["out"]) / (name + (".jpg" if r.get("format") == "JPEG" else ".png"))
        render.filepath = str(path)
        if bpy.ops.render.render(write_still=True) != {"FINISHED"} or not path.is_file():
            raise RuntimeError("Camera render failed")
        if path.suffix == ".jpg":
            # Cycles timing comments can contain the name of a private view layer.
            path.write_bytes(without_comments(path.read_bytes()))
        data["images"][name] = dict(path=str(path), sha256=digest(path), bytes=path.stat().st_size)
    data["previews"] = previews({k: v["path"] for k, v in data["images"].items()}, r)
    if "reason" in data:
        return dict(
            code="BASE_COLOR_UNAVAILABLE",
            status="needs_review",
            data=data,
            next="Inspect the lit preview if present. Check the engine and direct UV0 material before retrying.",
        )
    return dict(
        code="VIEWS_RENDERED",
        status="ok",
        data=data,
        next=(
            "Inspect data.previews first. Keep full renders local for detail checks. Visual review is open."
            if data["previews"]
            else "Inspect the local renders. Visual review is open."
        ),
    )
