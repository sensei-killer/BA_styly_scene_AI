"""Make a deterministic placement exercise without a private asset library."""
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

from evidence import digest, save
from studio_scene import ASSET_KEY, save_copy
from studio_worker import open_scene

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "example"))
from gate_art import atlas, case, BLUE, INK, IVORY, STEEL
from kit import instance, layer
from ao_layout import unwrap, check_charts


def environment(group):
    scene = bpy.context.scene
    scene.name = "CoralGate"
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 850
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("Sky")
    scene.world = world
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.64, 0.8, 1.0, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.78
    sun = bpy.data.lights.new("Daylight", "SUN")
    sun.energy = 2.0
    sun.angle = math.radians(7)
    light = bpy.data.objects.new("Daylight", sun)
    group.objects.link(light)
    light.rotation_euler = (math.radians(28), math.radians(-24), math.radians(-18))
    camera = bpy.data.cameras.new("GateView")
    camera.type = "ORTHO"
    camera.ortho_scale = 4.98
    ob = bpy.data.objects.new("GateView", camera)
    group.objects.link(ob)
    ob.location = (2.7, -7.1, 3.6)
    ob.rotation_euler = (Vector((0, 0, 0.55)) - ob.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = ob


def practice(folder):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    structure = layer("Gate")
    equipment = layer("Machines")
    environment(layer("Review"))
    charts = atlas(folder / "Textures")
    ground = case(charts, "Paving", 3.4, 3.2, 0.16, 0.045, STEEL, STEEL, "paving", "94A7BF")
    machines = case(charts, "Ticket", 0.52, 0.4, 1.02, 0.03, "ticket", "side", "E0E9F6", IVORY)
    posts = case(charts, "Post", 0.07, 0.095, 1.68, 0.008, "94A7BF", STEEL, IVORY, "E0E9F6")
    sign = case(charts, "Board", 1.64, 0.018, 0.225, 0.003, "board", INK, BLUE, STEEL)
    for me in (ground, machines, posts, sign):
        unwrap({me.name: me}, 512)
        check_charts([me], 512, 2)
    markers = {
        "anchors": [
            {
                "kind": "ground",
                "id": "Feet",
                "points": [[x, y, 0] for x in (-0.2, 0.2) for y in (-0.15, 0.15)],
                "direction": [0, 0, -1],
                "hosts": ["Plaza"],
                "tolerance_m": 0.002,
            }
        ],
        "front": [0, -1, 0],
        "mobile": False,
    }
    machines[ASSET_KEY] = json.dumps(markers)
    instance(structure, "Plaza", ground, (0, 0, -0.16))
    instance(structure, "WestPost", posts, (-0.855, 0.093, 0))
    instance(structure, "EastPost", posts, (0.855, 0.093, 0))
    instance(structure, "PierBoard", sign, (0, 0.093, 1.10))
    instance(equipment, "Ticket_A", machines, (-1.22, 0.14, 0))
    instance(equipment, "Ticket_B", machines, (1.22, 0.14, 0.011))
    bpy.context.view_layer.update()
    path = folder / "CoralGate.blend"
    readback = save_copy(path, open_scene)
    base = {"scene": str(path), "base_sha256": digest(path)}
    tests = [
        {"id": "LeftSole", "kind": "footing", "object": "Ticket_A", "hosts": ["Plaza"]},
        {"id": "RightSole", "kind": "marked", "object": "Ticket_B"},
        {
            "id": "StreetFront",
            "kind": "front",
            "object": "Ticket_B",
            "toward_m": [1.22, -1, 0],
            "max_deg": 10,
        },
        {
            "id": "Walk",
            "kind": "path",
            "start_m": [0, -1.2, 0],
            "end_m": [0, 1.2, 0],
            "width_m": 0.92,
            "height_m": 1.32,
            "spacing_m": 0.2,
            "hosts": ["Plaza"],
            "obstacles": ["PierBoard", "WestPost", "EastPost", "Ticket_A", "Ticket_B"],
        },
        {
            "id": "Fasteners",
            "kind": "assembly",
            "objects": ["WestPost", "EastPost", "PierBoard"],
            "roots": ["WestPost", "EastPost"],
        },
        {
            "id": "Panels",
            "kind": "overlap",
            "objects": ["Plaza", "WestPost", "EastPost", "PierBoard", "Ticket_A", "Ticket_B"],
        },
        {
            "id": "ServiceTab",
            "kind": "color",
            "object": "Ticket_A",
            "image": "CoralGate.png",
            "point": [-0.1, -0.2, 0.17],
            "normal": [0, -1, 0],
            "role": "CafeOrange",
            "alpha": "opaque",
        },
    ]
    ops = [
        {"kind": "move", "object": "Ticket_B", "delta_m": [0, 0, -0.011]},
        {"kind": "move", "object": "PierBoard", "delta_m": [0, 0, 0.31]},
    ]
    repair = {**base, "tests": tests, "ops": ops}
    fixed = folder / "fixed"
    recipe = {
        "catalog": base,
        "broken": {**base, "tests": tests},
        "preview": repair,
        "apply": {**repair, "apply": True, "out": str(fixed)},
        "recheck": {"scene": str(fixed / "Scene.blend"), "tests": tests},
        "ao": {
            "scene": str(fixed / "Scene.blend"),
            "object": "Plaza",
            "casters": ["Ticket_A", "Ticket_B", "WestPost", "EastPost", "PierBoard"],
            "out": str(folder / "mask"),
            "samples": 16,
            "size": 512,
            "radius_m": 0.7,
            "power": 1.4,
            "margin": 2,
        },
        "view": {
            "scene": str(fixed / "Scene.blend"),
            "camera": "GateView",
            "width": 960,
            "base_color": True,
            "out": str(folder / "views"),
        },
        "inventory": {
            "scene": str(path),
            "out": str(folder / "faces"),
            "face_objects": ["Ticket_A"],
        },
        "survey": {"source": str(path), "out": str(folder / "survey")},
        "tones": {
            "source": str(path),
            "alpha": "opaque",
            "roles": [
                {"object": "Ticket_*", "role": "Kiosk", "surface": "wall"},
                {"object": "Plaza", "role": "Paving", "surface": "top"},
            ],
            "out": str(folder / "tones"),
        },
    }
    for name, request in recipe.items():
        save(folder / (name + ".json"), request)
    steps = [
        {
            "tool": k,
            "request": str(folder / (name + ".json")),
            "expected": expect,
            "exit": 3 if name == "broken" else 0,
        }
        for k, name, expect in (
            ("catalog", "catalog", "CATALOG_READ"),
            ("check", "broken", "CHECK_FAILED"),
            ("edit", "preview", "EDIT_PREVIEW"),
            ("edit", "apply", "EDIT_SAVED"),
            ("check", "recheck", "CHECK_PASSED"),
            ("ao", "ao", "AO_BAKED"),
            ("tones", "tones", "TONES_MEASURED"),
            ("view", "view", "VIEWS_RENDERED"),
        )
    ]
    return dict(
        code="PRACTICE_READY",
        status="ok",
        data={**base, "readback": readback, "steps": steps},
        next="Run the steps in order. Expect RightSole and Walk to fail only on the broken scene.",
    )
