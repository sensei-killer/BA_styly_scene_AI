"""Assemble a single art-direction test block from repeatable prototypes."""
import math
import random
from kit import (
    Mesh,
    instance,
    layer,
    TAU,
    IVORY,
    PALE,
    EDGE,
    INK,
    METAL,
    DARK,
    MINT,
    BLUE,
    RED,
    GOLD,
    WOOD,
    SKY,
)
import props
import harbor


def shop(sign, color, wall, floors):
    m = Mesh()
    h = 2.42 + floors * 1.49
    m.box(0, 1.905, 0, 3.95, 3.75, h, wall, bottom=False)
    for sx in (-1, 1):
        m.box(1.86 * sx, 0, 0, 0.17, 0.232, 2.46, IVORY)
        m.box(1.86 * sx, -0.021, 0, 0.207, 0.245, 0.126, METAL)
    m.box(-0.84, -0.031, 0, 1.8, 0.161, 0.29, INK)
    m.box(-0.84, -0.03, 0.29, 1.8, 0.147, 1.129, INK, "Bakery" if sign == "Cafe" else "Retail")
    for x in (-1.71, -0.84, 0.032):
        m.box(x, -0.121, 0.282, 0.046, 0.065, 1.145, IVORY)
    m.box(-0.84, -0.11, 0.24, 1.859, 0.213, 0.06, PALE)
    # The front door opens directly onto the sidewalk.
    m.box(0.956, 0.003, 0, 1.29, 0.121, 1.439, INK, "Door", bottom=False)
    for x in (0.289, 1.623):
        m.box(x, -0.087, 0, 0.067, 0.134, 1.545, IVORY)
    # Metal handrail and the short balcony slab change the upper silhouette.
    if sign in ("Mint", "Post"):
        for x0 in (-0.884, 0.884):
            m.box(x0, -0.206, 2.526, 1.525, 0.53, 0.071, PALE)
            m.box(x0, -0.428, 2.597, 1.48, 0.042, 0.316, "86b5ce")
            for a in (-0.738, 0, 0.738):
                m.box(x0 + a, -0.428, 2.597, 0.035, 0.052, 0.395, INK)
            m.box(x0, -0.428, 2.983, 1.53, 0.055, 0.03, INK)
    m.box(0, -0.043, 1.42, 3.67, 0.125, 0.26, INK, "Glass")
    m.box(0, -0.13, 1.87, 3.78, 0.32, 0.494, IVORY)
    m.box(0, -0.31, 1.889, 3.68, 0.055, 0.449, color)
    for sign_x in (-1, 1):
        for y0 in (1.991, 2.219):
            m.box(1.216 * sign_x, -0.343, y0, 0.753, 0.02, 0.014, "fff9e0")
    m.box(0, -0.354, 1.891, 1.337, 0.054, 0.44, color, sign)
    for i in range(16):
        x = -1.795 + i * 0.224375
        tint = color if i % 2 == 0 else IVORY
        m.face(
            [
                (x, -0.801, 1.57),
                (x + 0.224375, -0.801, 1.57),
                (x + 0.224375, -0.118, 1.858),
                (x, -0.118, 1.858),
            ],
            tint,
        )
        m.box(x + 0.1121875, -0.798, 1.461, 0.224375, 0.049, 0.109, tint)
    for s in (-1, 1):
        x = s * 1.796
        m.face([(x, -0.801, 1.57), (x, -0.118, 1.858), (x, -0.118, 1.57)], color)
        m.rod((s * 1.73, -0.115, 1.398), (s * 1.73, -0.772, 1.552), 0.016, METAL)
    for j in range(floors):
        z = 2.42 + j * 1.49
        for x in (-0.884, 0.884):
            m.box(x, 0.014, z + 0.209, 1.398, 0.072, 0.884, METAL, "Hotel")
            m.box(x, -0.038, z + 0.136, 1.538, 0.184, 0.075, IVORY)
            m.box(x, -0.039, z + 1.096, 1.48, 0.184, 0.053, PALE)
        m.box(0, 0.006, z - 0.061, 3.984, 0.204, 0.12, IVORY)
        for y in (1.0, 2.766):
            m.box(1.983, y, z + 0.24, 0.042, 1.199, 0.81, INK)
            m.face(
                [
                    (2.006, y - 0.574, z + 0.265),
                    (2.006, y + 0.574, z + 0.265),
                    (2.006, y + 0.574, z + 1.023),
                    (2.006, y - 0.574, z + 1.023),
                ],
                "Hotel",
            )
    m.box(0, 1.87, h, 4.003, 3.962, 0.124, IVORY)
    m.box(0, 0.014, h + 0.124, 3.957, 0.135, 0.231, wall)
    m.box(0, 0.014, h + 0.355, 3.978, 0.168, 0.058, IVORY)
    for x in (-1.89, 1.89):
        m.box(x, 1.945, h + 0.124, 0.14, 3.745, 0.23, wall)
    m.box(-0.833, 2.14, h + 0.124, 1.196, 1.317, 0.749, EDGE, "Blinds")
    m.box(0.816, 1.55, h + 0.124, 0.976, 0.76, 0.303, PALE, "Blinds")
    m.rod((1.686, -0.124, 0.004), (1.686, -0.124, h + 0.197), 0.038, METAL)
    for z in (1.434, 3.128, 4.695):
        m.pole(1.686, -0.124, z, 0.053, 0.045, EDGE)
    m.box(1.74, -0.328, 3.088, 0.074, 0.641, 0.081, INK)
    m.box(1.74, -0.657, 2.396, 0.409, 0.115, 0.725, INK, sign)
    m.box(-0.017, -0.175, 2.336, 4.01, 0.613, 0.102, PALE)
    if sign == "Mint":
        for i in range(3):
            m.box(2.097, 1.16 + i * 0.822, 0.195, 0.256, 0.701, 0.551, "c0cfe0")
            m.face(
                [
                    (2.226, y, 0.257 + z)
                    for y, z in [
                        (i * 0.822 + 0.869, 0),
                        (i * 0.822 + 1.45, 0),
                        (i * 0.822 + 1.45, 0.423),
                        (i * 0.822 + 0.869, 0.423),
                    ]
                ],
                "Blinds",
            )
        for y in (1.09, 2.415):
            m.pole(2.066, y, 0.713, 0.042, 1.527, METAL)
    return m.make("Shop_" + sign)


def hardscape(ground):
    m = Mesh()
    m.box(-6.5, -1.25, -0.89, 27, 2.5, 1.01, "d5dfe8")
    instance(ground, "Market_Walk_01", m.make("Sidewalk"), (0, 0, 0))
    m = Mesh()
    m.box(-6.5, 8, -0.89, 27, 16, 1.01, "c6d3e1")
    m.box(28, 39, -0.89, 95, 36, 1.01, "86b5ce")
    m.box(-29, 12, -0.89, 18, 9, 1.01, "86b5ce")
    m.box(-6.5, -8.9, -0.89, 27, 2.2, 1.01, "d5dfe8")
    m.box(6.5, -5.15, -0.89, 1, 5.3, 1.01, PALE)
    m.box(-7, -5.15, -0.89, 26, 5.3, 0.88, INK)
    for j in range(45):
        x = -19.7 + j * 0.60
        m.box(x, -2.426, 0.12, 0.588, 0.142, 0.011, "fffdf5", bottom=False)
        m.box(x, -1.833, 0.12, 0.586, 0.263, 0.006, "fbce92", bottom=False)
        for a in range(3):
            m.box(x, -1.91 + a * 0.077, 0.126, 0.526, 0.024, 0.007, GOLD, bottom=False)
        m.box(x, -1.2, 0.12, 0.008, 2.224, 0.002, "b7c4d4", bottom=False)
    for y in (-0.65, -1.296, -8.57, -9.31):
        m.box(-6.5, y, 0.12, 27, 0.01, 0.0016, "b7c4d4", bottom=False)
    for j in range(21):
        m.box(-19.35 + j * 1.286, -9.76, 0.12, 0.068, 0.074, 0.768, INK)
    for z in (0.337, 0.562, 0.893):
        m.rod((-19.35, -9.76, z), (6.37, -9.76, z), 0.022, PALE)
    instance(ground, "Market_Curb_01", m.make("Curb"), (0, 0, 0))
    m = Mesh()
    pts = [(-20, -7.8, 0), (6, -7.8, 0), (6, -2.5, 0), (-20, -2.5, 0)]
    m.face(pts, None, uvs=[(x / 5.2, y / 5.2) for x, y, z in pts])
    instance(ground, "Market_Road_01", m.make("Road", "M_Asphalt"), (0, 0, 0))
    m = Mesh()
    for j in range(10):
        m.box(-3.5, -7.32 + j * 0.481, 0, 2.31, 0.255, 0.003, IVORY, bottom=False)
    for y in (-2.789, -7.533):
        for x, w in [(-12.49, 14.98), (1.953, 7.842)]:
            m.box(x, y, 0, w, 0.068, 0.003, IVORY, bottom=False)
    for x in (-18, -14.4, -10.8, -7.2, -0.51, 3.09):
        m.box(x, -5.15, 0, 1.708, 0.072, 0.004, "fbce92", bottom=False)
    for x in (-5.148, -1.847):
        m.box(x, -4.106, 0, 0.133, 1.761, 0.004, IVORY, bottom=False)
    instance(ground, "Market_Crossing_01", m.make("Crossing"), (0, 0, 0.001))


def backdrop(group, rng):
    for k in range(3):
        m = Mesh()
        height = 7 + k * 3.075
        m.box(0, 0, 0, 4.54, 4.33, height, ["bcdff2", "d5dfe8", "d6b8ac"][k])
        for j in range(1, 4 + 2 * k):
            m.box(0, -2.18, j * 1.48, 4.16, 0.068, 0.883, METAL, "Hotel")
            m.box(0, 0, j * 1.48 - 0.081, 4.588, 4.499, 0.072, PALE)
        m.box(-0.962, 0.185, height, 1.577, 1.326, 0.855, EDGE)
        prototype = m.make("Distant_%02d" % k)
        for j in range(7):
            x = -30 + (3 * j + k) * 5.3
            y = 10 + rng.uniform(0, 3) if x < 4 else 24 + rng.uniform(2, 8)
            instance(
                group,
                "Hill_Row%02d_Tower_%02d" % (k, j),
                prototype,
                (x, y, 0.12),
                scale=rng.uniform(0.62, 1.07),
            )
    for j in range(2):
        m = Mesh()
        for i in range(30):
            x = -67 + 4.6 * i
            z = rng.uniform(2, 7) + math.sin(i) * 1.9 + j * 1.8
            m.pole(x, 46 + j * 14, -1, rng.uniform(6, 10), z, "80bddf" if j else "86b5ce", 9, 1.937)
        instance(group, "Hill_Ridge_%02d" % j, m.make("Ridge_%02d" % j), (0, 0, 0))


def make(settings, broken):
    rng = random.Random(settings["seed"])
    root = layer("SunnyQuay")
    ground = layer("01_PublicRealm", root)
    market = layer("02_Market", root)
    shops = layer("Market_B04_Architecture", market)
    street = layer("Market_B04_Furniture", market)
    planting = layer("Market_B04_Greenery", market)
    port = layer("03_Harbor", root)
    hill = layer("04_Skyline", root)
    hardscape(ground)
    harbor.build(port, settings["seed"], broken)
    buildings = [shop(*row) for row in settings["shops"]]
    for i, prototype in enumerate(buildings):
        instance(
            shops,
            "Market_B04_Shop_%02d" % (i + 1),
            prototype,
            (-10 + 4 * i, 0, 0.23 if broken and i == 2 else 0.12),
        )
    types = {
        "Bench": (props.bench(), [(-7.07, -1.28, 0), (-1.16, -8.67, math.pi)]),
        "Planter": (
            props.planter(),
            [
                (x, y, 0)
                for x, y in [
                    (-8.29, -0.45),
                    (-6, -0.44),
                    (-3.356, -0.5),
                    (-0.323, -0.44),
                    (0.73, -0.39),
                    (3.77, -0.52),
                    (4.24, -0.74),
                    (-8.29, -1.28),
                    (-0.07, -8.67),
                ]
            ],
        ),
        "Menu": (props.board(), [(-2.57, -0.73, 0.17), (1.536, -0.74, -0.16)]),
        "Lamp": (props.lamp(), [(-5.422, -2.235, 0), (4.117, -2.235, 0), (-11.521, -2.235, 0)]),
        "Stop": (props.busstop(), [(-0.45, -2.238, 0.125)]),
        "Soda": (props.machine(), [(-4.069, -0.51, 0), (4.961, -0.545, -0.25)]),
    }
    for kind, (prototype, places) in types.items():
        for j, (x, y, a) in enumerate(places):
            instance(street, "Market_B04_%s_%02d" % (kind, j + 1), prototype, (x, y, 0.12), a)
    instance(street, "Market_DeliveryVan_01", props.van(), (3.08, -3.71, 0), 0)
    trees = [props.tree(settings["seed"], j) for j in range(2)]
    for i, (x, y) in enumerate(
        [
            (-9.5, -1.26),
            (-5.965, -1.04),
            (5.823, -1.02),
            (-7.86, -8.83),
            (-12.97, -8.8),
            (4.936, -8.84),
        ]
        + [(6.21, 1.536 + i * 2.472) for i in range(6)]
    ):
        instance(
            planting,
            "Market_B04_Tree_%02d" % (i + 1),
            trees[i % 2],
            (x, y, 0.12),
            rng.uniform(0, TAU),
            rng.uniform(0.89, 1.22),
        )
    backdrop(hill, rng)
    return root
