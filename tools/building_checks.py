"""Blender measurements for an authored block. All comparisons use world meters."""
import math
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.kdtree import KDTree

from architecture import bind_entries, plan, site_point


UP = Vector((0, 0, 1))


def clipping_test(points, bounds):
    """Clip a triangle to an open rectangular prism, allowing contact at its faces."""
    for axis, (low, high) in enumerate(bounds):
        for bound, sign in ((low + 1e-5, 1), (high - 1e-5, -1)):
            if not points:
                return False
            result = []
            prev = points[-1]
            for point in points:
                a = sign * (prev[axis] - bound)
                b = sign * (point[axis] - bound)
                if (a < 0) != (b < 0):
                    result.append(prev.lerp(point, a / (a - b)))
                if b >= 0:
                    result.append(point)
                prev = point
            points = result
    return bool(points)


def world_points(obj, scale):
    matrix = obj.matrix_world
    return [(matrix @ v.co) * scale for v in obj.data.vertices]


def blocked(obj, start, width_axis, out_axis, bounds, scale):
    def project(point):
        v = point * scale - start
        return Vector((v.dot(width_axis), v.dot(out_axis), v.z))

    matrix = obj.matrix_world
    box = [project(matrix @ Vector(c)) for c in obj.bound_box]
    if any(
        max(p[k] for p in box) <= lo or min(p[k] for p in box) >= hi
        for k, (lo, hi) in enumerate(bounds)
    ):
        return False
    pts = [project(matrix @ v.co) for v in obj.data.vertices]
    return any(
        clipping_test([pts[i] for i in tri.vertices], bounds) for tri in obj.data.loop_triangles
    )


def measure_entry(e, rule, object_eval, tree, obstacles, limits, scale, fail):
    key = e["id"]
    h = limits["body_height_m"]
    tol = limits["anchor_tolerance_m"]

    def world(xyz):
        return (object_eval.matrix_world @ Vector(xyz)) * scale

    left, right = world(e["left"]), world(e["right"])
    top = [world([*p[:2], e["head_z"]]) for p in (e["left"], e["right"])]
    span = right - left
    height = top[0] - left
    if span.length < 1e-6 or abs(span.z) > tol or height.z <= 0 or (height.xy).length > tol:
        fail("ENTRY_AXES", key, "Check the transformed jambs, local up axis and threshold slope.")
        return {"id": key, "datum": e["datum"], "measured": False}
    width = span.xy.length
    if width < 1e-6:
        fail("ENTRY_AXES", key, "The opening has no horizontal extent.")
        return {"id": key, "datum": e["datum"], "measured": False}
    tangent = Vector((span.x, span.y, 0)).normalized()
    outward = tangent.cross(UP)
    miss = max(tree.find(p)[2] for p in (left, right, *top))
    if miss > tol:
        fail(
            "FRAME_ANCHOR",
            key,
            f"Nearest vertex differs by up to {miss:.5f} m. Recheck the four frame corners.",
        )
    for name, value in [("door_width_h", width / h), ("door_height_h", height.z / h)]:
        low, high = limits[name]
        if value < low - 1e-6 or value > high + 1e-6:
            fail("DOOR_SCALE", key, f"{name} is {value:.4f}, expected {low} to {high}.")
    a, b = world(rule["left"]), world(rule["right"])
    run = limits["clear_depth_m"]
    distances = [(p - left).dot(outward) for p in (a, b)]
    along = [(p - left).dot(tangent) for p in (a, b)]
    rises = [left.z - p.z for p in (a, b)]
    if (
        min(distances) < -tol
        or max(distances) > run + tol
        or min(along) < -tol
        or max(along) > width + tol
        or abs(along[1] - along[0]) < 0.8 * width
    ):
        fail(
            "PROBE_SPAN",
            key,
            "Place the support line across at least 80% of the opening in the approach zone.",
        )
    if e["datum"] == "flush":
        if max(abs(v) for v in rises) > tol:
            fail("ENTRY_DATUM", key, "Flush probes must line up with the door bottom.")
    elif min(rises) <= tol:
        fail("ENTRY_DATUM", key, "A raised entry needs a support line below the door bottom.")
    bounds = [(0, width), (0, run), (-max(0, *rises), h * limits["clear_height_h"])]
    hits = [
        ob.name
        for ob in obstacles
        if ob.name != object_eval.name and blocked(ob, left, tangent, outward, bounds, scale)
    ]
    for item in hits:
        fail(
            "BLOCKED_ENTRY",
            key,
            f"{item} crosses the reserved approach. Inspect both from sidewalk level.",
        )
    return {
        "id": key,
        "datum": e["datum"],
        "measured": True,
        "width_h": round(width / h, 5),
        "height_h": round(height.z / h, 5),
        "corner_error_m": round(miss, 6),
        "rise_m": [round(v, 6) for v in rises],
        "left_world_m": [round(n, 6) for n in left],
        "outward_xy": [round(n, 6) for n in outward.xy],
        "blocking_objects": hits,
    }


def measure_block(brief, checks, objects, root, excluded, deps, scale, fail):
    layout = plan(brief)
    if layout["stage"] != "block":
        raise ValueError("Massing studies have no entrance, density or camera checks.")
    for item in layout["errors"]:
        fail(item["code"], item["item"], item["detail"])
    rules = bind_entries(brief, checks)
    limits = brief["limits"]
    groups = {c.name: c for c in [root, *root.children_recursive] if c not in excluded}
    obstacle_names = set()
    for group in brief["obstacle_collections"]:
        if group not in groups:
            raise ValueError("Unknown obstacle collection: " + group)
        selected = {o.name for o in groups[group].all_objects if o.name in objects}
        if not selected:
            raise ValueError("No in-scope mesh obstacles in " + group)
        obstacle_names.update(selected)
    obstacles = [objects[name].evaluated_get(deps) for name in sorted(obstacle_names)]
    for group in brief["activity_groups"]:
        for name in group["objects"]:
            if name not in obstacle_names:
                fail(
                    "GROUP_MEMBER", group["id"], name + " is missing from the obstacle collections."
                )
    measured = []
    for lot in brief["lots"]:
        name = lot["object"]
        if name not in objects:
            fail(
                "MISSING_BUILDING", name, "The scheduled building is outside the audit or missing."
            )
            continue
        if objects[name].data.name != lot["mesh"]:
            fail("PROTOTYPE", name, "Expected mesh " + lot["mesh"])
        ob = objects[name].evaluated_get(deps)
        placement_error = None
        if "frame" in lot:
            # Compare the transformed origin and unit axes, including scale, yaw and tilt.
            placement_error = max(
                ((ob.matrix_world @ Vector(p)) * scale - Vector(site_point(lot, p))).length
                for p in ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))
            )
            if placement_error > limits["anchor_tolerance_m"]:
                fail(
                    "PLACEMENT",
                    name,
                    f"Planned transform differs by up to {placement_error:.5f} m at the origin or unit axes.",
                )
        vertices = world_points(ob, scale)
        if not vertices:
            fail("EMPTY_BUILDING", name, "The evaluated mesh has no vertices.")
            continue
        height = max(p.z for p in vertices) - min(p.z for p in vertices)
        lower, upper = lot["height_m"]
        if height < lower - 1e-5 or height > upper + 1e-5:
            fail("HEIGHT_RANGE", name, f"Height {height:.4f} m, expected {lower} to {upper} m.")
        angle = math.radians(lot["yaw_deg"])
        c, s = math.cos(angle), math.sin(angle)
        center = Vector((*lot["center_m"], 0))
        overflow = max(
            max(abs((p - center).dot(axis)) for p in vertices) - span / 2
            for axis, span in zip((Vector((c, s, 0)), Vector((-s, c, 0))), lot["size_m"])
        )
        if overflow > limits["trim_allowance_m"] + 1e-5:
            fail(
                "LOT_OVERFLOW",
                name,
                f"Mesh extends {overflow:.4f} m beyond its lot. Check overhangs and orientation.",
            )
        tree = KDTree(len(vertices))
        for i, v in enumerate(vertices):
            tree.insert(v, i)
        tree.balance()
        entries = [
            measure_entry(e, rules[e["id"]], ob, tree, obstacles, limits, scale, fail)
            for e in lot["entries"]
        ]
        measured.append(
            {
                "object": name,
                "height_m": round(height, 5),
                "placement_error_m": round(placement_error, 6)
                if placement_error is not None
                else None,
                "overflow_m": round(max(0.0, overflow), 5),
                "entries": entries,
            }
        )
    cameras = {}
    scene = bpy.context.scene
    for role, name in brief["cameras"].items():
        cam = scene.objects.get(name)
        if not cam or cam.type != "CAMERA":
            fail("CAMERA", name, "Missing camera for " + role)
            continue
        cam = cam.evaluated_get(deps)
        vector = cam.matrix_world.to_quaternion() @ Vector((0, 0, -1))
        if role == "plan" and (cam.data.type != "ORTHO" or vector.z > -0.99999):
            fail("PLAN_CAMERA", name, "Use a straight-down orthographic view.")
        cameras[role] = {
            "name": name,
            "type": cam.data.type,
            "matrix_world": [list(row) for row in cam.matrix_world],
            "lens_mm": cam.data.lens,
            "ortho_scale": cam.data.ortho_scale,
        }
    return {
        "plan": layout,
        "buildings": measured,
        "obstacle_objects": len(obstacles),
        "cameras": cameras,
    }


def capture(cameras, directory, width, paint_camera=None):
    """Render fixed views in memory in this process. Never save the input .blend."""
    from view_preview import previews

    scene = bpy.context.scene
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 32
    scene.render.use_compositing = False
    scene.render.use_sequencer = False
    scene.render.use_multiview = False
    scene.render.use_border = False
    scene.render.resolution_x = width
    scene.render.resolution_y = round(width * 9 / 16)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    for prop in scene.render.bl_rna.properties:
        if (
            prop.identifier.startswith("use_stamp")
            and prop.type == "BOOLEAN"
            and not prop.is_readonly
        ):
            setattr(scene.render, prop.identifier, False)
    views = dict(cameras)
    rendered = {}
    if paint_camera:
        views["paint"] = views["base_color"] = {"name": paint_camera}
    for role, record in views.items():
        if role == "base_color":
            from paint_checks import unlit

            unlit(scene)
        scene.camera = scene.objects[record["name"]]
        output = directory / (role + ".png")
        scene.render.filepath = str(output)
        if bpy.ops.render.render(write_still=True) != {"FINISHED"} or not output.is_file():
            raise RuntimeError("Could not render " + role)
        rendered[role] = output
    return previews(rendered, {})
