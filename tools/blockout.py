"""Create an editable planning model with no input .blend and no imported artwork."""
import argparse
import math
from pathlib import Path
import sys

import bpy
from mathutils import Quaternion, Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from architecture import approach, plan, rectangle
from contract import read
from evidence import save
from view_preview import previews


def collection(parent, name):
    layer = bpy.data.collections.new(name)
    parent.children.link(layer)
    return layer


def material(code, color):
    mat = bpy.data.materials.new(code)
    mat.diffuse_color = (*color, 1)
    node = mat.node_tree.nodes["Principled BSDF"]
    node.inputs["Base Color"].default_value = mat.diffuse_color
    node.inputs["Roughness"].default_value = 0.9
    return mat


def link(group, name, data, mat=None):
    obj = bpy.data.objects.new(name, data)
    group.objects.link(obj)
    if mat:
        data.materials.append(mat)
    return obj


def polygon(group, name, points, z, mat, height=0):
    verts = [(x, y, z) for x, y in points]
    count = len(points)
    area = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]))
    order = list(range(count))
    if area < 0:
        order.reverse()
    faces = [order]
    if height:
        verts.extend((x, y, z + height) for x, y in points)
        faces = [order[::-1], [n + count for n in order]]
        faces.extend((a, b, b + count, a + count) for a, b in zip(order, order[1:] + order[:1]))
    me = bpy.data.meshes.new("SM_" + name)
    me.from_pydata(verts, [], faces)
    me.update()
    return link(group, name, me, mat)


def outline(group, name, points, z, weight, mat):
    data = bpy.data.curves.new("Line_" + name, "CURVE")
    data.dimensions = "3D"
    data.bevel_depth = weight
    data.bevel_resolution = 1
    spline = data.splines.new("POLY")
    spline.points.add(len(points) - 1)
    spline.use_cyclic_u = True
    for pt, (x, y) in zip(spline.points, points):
        pt.co = (x, y, z, 1)
    return link(group, name, data, mat)


def camera(group, name, center, direction, points):
    """Fit the site and all masses in a 16:9 orthographic view with a margin."""
    data = bpy.data.cameras.new("Lens_" + name)
    data.type = "ORTHO"
    obj = link(group, name, data)
    unit = Vector(direction).normalized()
    # Straight down has no unique roll. Keep world north at the top.
    rotation = Quaternion() if unit.z == 1 else (-unit).to_track_quat("-Z", "Y")
    obj.rotation_euler = rotation.to_euler()
    local = [rotation.inverted() @ (Vector(p) - center) for p in points]
    lo, hi = [Vector([op(p[k] for p in local) for k in range(3)]) for op in (min, max)]
    span = hi - lo
    data.ortho_scale = max(span.x, span.y * 16 / 9, 0.1) * 1.16
    distance = max(5, span.length * 1.6)
    obj.location = center + rotation @ ((lo + hi) * 0.5) + unit * distance
    data.clip_start = max(0.001, distance * 0.001)
    data.clip_end = distance * 3
    return obj


def create(brief, folder, width, capture):
    scope = plan(brief)
    if scope["errors"]:
        raise ValueError("Resolve the plan before creating the blockout")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Blockout"
    scene.unit_settings.system = "METRIC"
    scene["planning_guide_only"] = True
    scene["project"] = brief["project"]
    scene["revision"] = brief["revision"]
    root = collection(scene.collection, "PlanningGuides")
    site = collection(root, "01_Site")
    lines = collection(root, "02_Plan")
    masses = collection(root, "03_Envelopes")
    views = collection(root, "04_StudyCameras")
    land = material("Site", (0.87, 0.92, 0.94))
    edge = material("Boundary", (0.015, 0.052, 0.11))
    reserve = material("Approach", (0.99, 0.37, 0.066))
    colors = [
        material(f"Lot_{i:02d}", c)
        for i, c in enumerate(
            [(0.18, 0.52, 0.82), (0.37, 0.74, 0.75), (0.38, 0.57, 0.89), (0.27, 0.72, 0.59)]
        )
    ]
    ring = brief["boundary_m"]
    h = brief.get("limits", {}).get("body_height_m")
    depth = brief.get("limits", {}).get("clear_depth_m")
    base = [(x, y, 0.0) for x, y in ring]
    center = sum((Vector(p) for p in base), Vector()) / len(base)
    span = max((Vector(p) - center).length for p in base)
    weight = min(h * 0.04, span * 0.0035) if h else min(span * 0.002, 0.12)
    polygon(site, "Site", ring, -weight * 2, land)
    outline(site, "SiteEdge", ring, 0.0, weight, edge)
    plan_points = base.copy()
    volume_points = base.copy()
    reserves = []
    if brief.get("reserves"):
        routes = collection(root, "05_Reservations")
        ink = material("Protected", (0.25, 0.36, 0.48))
        for i, row in enumerate(brief["reserves"], 1):
            ring_xy = rectangle(row)
            # Grade offsets keep crossing routes separate from the site plane.
            plane = polygon(routes, f"Reserve_{i:02d}", ring_xy, -weight / (i + 1), ink)
            plane["target"] = row["object"]
            plane["use"] = row["use"]
            plan_points.extend((x, y, 0.0) for x, y in ring_xy)
            volume_points.extend((x, y, 0.0) for x, y in ring_xy)
            reserves.append({"object": row["object"], "use": row["use"], "boundary_m": ring_xy})
    lots = []
    for i, lot in enumerate(brief["lots"], 1):
        label = f"{i:02d}"
        rect = rectangle(lot)
        color = colors[(i - 1) % len(colors)]
        height = sum(lot["height_m"]) * 0.5
        volume_points.extend((x, y, height) for x, y in rect)
        solid = polygon(masses, "Envelope_" + label, rect, 0.0, color, height)
        solid["target"] = lot["object"]
        if "mesh" in lot:
            solid["prototype"] = lot["mesh"]
        solid["use"] = lot["use"]
        # Center the editable object's pivot at grade without changing its world bounds.
        pivot = Vector((*lot["center_m"], 0))
        for vertex in solid.data.vertices:
            vertex.co -= pivot
        solid.location = pivot
        solid.data.update()
        polygon(lines, "Lot_" + label, rect, weight, color)
        outline(lines, "Edge_" + label, rect, weight * 2, weight * 0.66, edge)
        text = bpy.data.curves.new("Number_" + label, "FONT")
        text.body = label
        text.align_x = "CENTER"
        text.align_y = "CENTER"
        text.size = min(lot["size_m"]) * 0.27
        number = link(lines, "Index_" + label, text, edge)
        number.location = (lot["center_m"][0], lot["center_m"][1] + text.size * 0.1, weight * 4)
        datum = text.copy()
        datum.name = "Height_" + label
        datum.body = f"{height:.2f} m"
        datum.size = text.size * 0.38
        ht = link(lines, "MidHeight_" + label, datum)
        ht.location = (lot["center_m"][0], lot["center_m"][1] - text.size * 0.48, weight * 4)
        row = {
            "index": label,
            "target": lot["object"],
            "height_m": height,
            "guides": [],
            "unplaced_entries": [],
        }
        for j, e in enumerate(lot.get("entries", []), 1):
            if "frame" not in lot:
                row["unplaced_entries"].append(e["id"])
                continue
            corners = approach(lot, e, depth)
            xy = [p[:2] for p in corners]
            plan_points.extend((x, y, 0.0) for x, y in xy)
            guide = polygon(lines, f"Approach_{label}_{j:02d}", xy, weight * 3.5, reserve)
            guide["entry"] = e["id"]
            guide["datum"] = e["datum"]
            row["guides"].append({"entry": e["id"], "world_m": corners})
        lots.append(row)
    top = camera(views, "Study_Plan", center, (0, 0, 1), plan_points)
    overview = camera(views, "Study_Overview", center, (0.72, -1.5, 0.96), volume_points)
    light = bpy.data.lights.new("Sun", "SUN")
    light.energy = 2
    light.angle = math.radians(9)
    sun = link(views, "Study_Sun", light)
    sun.rotation_euler = Vector((0.45, 0.28, -1)).to_track_quat("-Z", "Y").to_euler()
    scene.world = bpy.data.worlds.new("StudySky")
    sky = scene.world.node_tree.nodes["Background"]
    sky.inputs["Color"].default_value = (0.82, 0.90, 0.97, 1.0)
    sky.inputs["Strength"].default_value = 1.0
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 24
    scene.render.resolution_x = width
    scene.render.resolution_y = round(width * 9 / 16)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.view_settings.view_transform = "Standard"
    for prop in scene.render.bl_rna.properties:
        if (
            prop.identifier.startswith("use_stamp")
            and prop.type == "BOOLEAN"
            and not prop.is_readonly
        ):
            setattr(scene.render, prop.identifier, False)
    scene.camera = overview
    lines.hide_render = True
    lines.hide_viewport = True
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.shading.color_type = "MATERIAL"
                space.region_3d.view_perspective = "CAMERA"
                space.overlay.show_overlays = False
    bpy.context.view_layer.update()
    # Avoid Blender desktop thumbnail writes outside the requested output.
    bpy.context.preferences.filepaths.file_preview_type = "NONE"
    if bpy.ops.wm.save_as_mainfile(filepath=str(folder / "Blockout.blend"), compress=True) != {
        "FINISHED"
    }:
        raise RuntimeError("Could not save the planning model")
    rendered = {}
    if capture:
        for role, cam in (("overview", overview), ("plan", top)):
            scene.camera = cam
            lines.hide_render = lines.hide_viewport = role != "plan"
            masses.hide_render = masses.hide_viewport = role == "plan"
            target = folder / (role + ".png")
            scene.render.filepath = str(target)
            if bpy.ops.render.render(write_still=True) != {"FINISHED"} or not target.is_file():
                raise RuntimeError("Could not render " + role)
            rendered[role] = target
    save(
        folder / "layout.json",
        dict(
            scope=scope,
            lots=lots,
            reserves=reserves,
            capture=capture,
            engine=scene.render.engine,
            previews=previews(rendered, {}),
        ),
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--brief", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--capture", action="store_true")
    p.add_argument("--width", type=int, default=1280)
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    if not bpy.app.background or bpy.data.filepath or not 320 <= args.width <= 4096:
        p.error("Start in a new Blender background process. Width must be 320 to 4096.")
    if any(
        (args.out / name).exists()
        for name in ("Blockout.blend", "layout.json", "overview.png", "plan.png")
    ):
        p.error("Choose a new output path")
    create(read(args.brief), args.out, args.width, args.capture)


if __name__ == "__main__":
    main()
