"""A little breakwater, beacon and fishing boats. All models are original."""
import math
import random
from kit import (
    Mesh,
    instance,
    TAU,
    IVORY,
    PALE,
    INK,
    METAL,
    BLUE,
    RED,
)


def beacon():
    m = Mesh()
    for z, h, r, end, col in [
        (0, 0.27, 0.82, 0.77, METAL),
        (0.27, 0.9, 0.7, 0.65, IVORY),
        (1.17, 0.67, 0.65, 0.61, RED),
        (1.84, 0.83, 0.61, 0.56, IVORY),
        (2.67, 0.67, 0.56, 0.52, RED),
        (3.34, 0.79, 0.52, 0.46, IVORY),
        (4.13, 0.18, 0.46, 0.77, INK),
        (4.31, 0.11, 0.82, 0.82, IVORY),
        (4.42, 0.71, 0.39, 0.39, "f9ec83"),
        (5.13, 0.06, 0.56, 0.56, INK),
        (5.19, 0.38, 0.57, 0.08, RED),
        (5.57, 0.32, 0.028, 0.017, INK),
    ]:
        m.rod(
            (0, 0, z),
            (0, 0, z + h),
            r,
            {RED: "TowerRed", IVORY: "TowerWhite", METAL: "Frame", INK: "Foot"}.get(col, col),
            12,
            end,
            cap_color=col,
            caps=(z == 0 or z >= 4.13),
            base=z > 0,
        )
    # This beacon has an intentionally raised sill and two actual treads.
    m.box(0, -0.86, 0, 0.75, 0.38, 0.135, "Sill", top="TileLip", bottom=False)
    m.box(0, -0.765, 0.135, 0.72, 0.19, 0.135, "Sill", top="TileLip", bottom=False)
    m.box(0, -0.615, 0.27, 0.51, 0.21, 0.79, "InkPost", "TowerDoor")
    m.box(0, -0.636, 1.06, 0.58, 0.27, 0.045, "Sill")
    for yaw in (0, math.pi / 2, math.pi, math.pi * 1.5):
        for k, z in enumerate((1.95, 3.43)):
            r = 0.61 - 0.09 * k
            x, y = r * math.sin(yaw), -r * math.cos(yaw)
            if yaw in (0, math.pi):
                m.box(x, y, z, 0.27, 0.13, 0.37, PALE)
                m.box(x, y * 1.07, z + 0.027, 0.21, 0.085, 0.31, "Glass")
            else:
                m.box(x, y, z, 0.13, 0.27, 0.37, PALE)
                m.box(x * 1.07, y, z + 0.027, 0.085, 0.21, 0.31, "15548a")
    for i in range(12):
        a, b = TAU * i / 12, TAU * (i + 1) / 12
        for r, h in ((0.397, 0.71), (0.73, 0.37)):
            m.pole(r * math.cos(a), r * math.sin(a), 4.42, 0.016, h, INK, 5)
        m.rod(
            (0.73 * math.cos(a), 0.73 * math.sin(a), 4.79),
            (0.73 * math.cos(b), 0.73 * math.sin(b), 4.79),
            0.017,
            INK,
            5,
        )
    return m.make("Beacon")


def boat():
    m = Mesh()
    m.box(0, 0, 0, 2.52, 0.87, 0.18, "RedPanel")
    m.box(0, 0, 0.18, 2.66, 0.91, 0.22, "Trim")
    m.box(0.2, 0, 0.4, 1.05, 0.78, 0.42, PALE, "Cabin", sides={1: "Cabin", 2: "Cabin", 3: "Cabin"})
    m.box(0.2, 0, 0.82, 1.14, 0.85, 0.08, BLUE)
    m.pole(-0.48, 0, 0.35, 0.023, 2.53, INK)
    m.face([(-0.45, 0, 1), (0.93, 0, 1), (-0.45, 0, 2.8)], "f5b55c")
    m.face([(-0.53, 0, 1), (-0.53, 0, 2.21), (-1.17, 0, 1)], IVORY)
    return m.make("Sailboat")


def build(group, seed, broken):
    rng = random.Random(seed)
    m = Mesh()
    # Start at the quay edge. The deck top is 0.12 m in world space.
    m.box(0, 0, -0.95, 6, 2.44, 0.87, "Masonry", side_repeat={0: 2, 2: 2})
    m.box(0, 0, -0.08, 6, 2.44, 0.08, "Sill", top="Planks", bottom=False)
    for sign in (-1, 1):
        m.box(0, 1.18 * sign, 0, 6, 0.08, 0.05, "Trim")
        for x in (-2.7, -1.5, -0.3, 0.9, 2.76):
            m.pole(x, 1.075 * sign, 0, 0.058, 0.28, "InkPost")
            m.pole(x, 1.075 * sign, 0.28, 0.069, 0.069, "Sill")
    instance(group, "Port_Pier_01", m.make("Pier"), (10, -1.22, 0.12))
    instance(
        group, "Port_Beacon_01", beacon(), (12.96 if broken else 11.72, -1.22, 0.12), -math.pi / 2
    )
    hull = boat()
    for i, (x, y) in enumerate([(15, 3), (17, -5), (21, 6), (10, 4), (27, -2), (20, 13)]):
        instance(
            group,
            "Port_Sailboat_%02d" % (i + 1),
            hull,
            (x, y, -0.54),
            rng.uniform(-1, 1),
            rng.uniform(0.7, 1.16),
        )
    sea = Mesh()
    sea.face([(-130, -140, 0), (130, -140, 0), (130, 90, 0), (-130, 90, 0)], "Sea")
    for i in range(760):
        x, y = rng.uniform(-25, 52), rng.uniform(-26, 33)
        if -25 < x < 7 and -10 < y < 16:
            continue
        w, d = rng.uniform(0.06, 0.62), rng.uniform(0.014, 0.068)
        sea.face(
            [
                (x, y, 0.008),
                (x + w, y, 0.008),
                (x + w + 0.11, y + d, 0.008),
                (x + 0.08, y + d, 0.008),
            ],
            rng.choice(["9aebfc", "60c4ef", "9aebfc", IVORY]),
        )
    instance(group, "Port_Sea_01", sea.make("Sea"), (0, 0, -0.47))
