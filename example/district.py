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
    GOLD,
)
import paint
from finishes import CROSSWALK
import props
import harbor


def service_wall(m):
    """Keep the air handlers on brackets, with a short return to the meter bank."""
    for i in range(3):
        y = 1.16 + i * 0.822
        m.box(
            2.097,
            y,
            0.195,
            0.256,
            0.701,
            0.551,
            "Sill",
            top="Vent",
            sides={0: "Vent", 1: "Fan", 2: "Vent"},
        )
        for side in (-1, 1):
            a = y + side * 0.24
            m.box(2.091, a, 0.158, 0.249, 0.053, 0.037, "Frame")
            m.box(1.992, a, 0.045, 0.045, 0.053, 0.114, "InkPost")
            m.rod((1.997, a, 0.061), (2.154, a, 0.161), 0.018, "Steel", 5)
        a = y + 0.206
        z = 1.46 + 0.126 * i
        feed = 0.625 - i * 0.097
        m.pole(2.046, a, 0.734, 0.025, z - 0.734, "Steel", 6)
        m.pole(2.046, a, 0.841, 0.031, 0.064, "Copper", 6)
        m.rod((2.046, a, z), (2.046, a - 0.083, z + 0.095), 0.025, "Steel", 6)
        m.rod((2.046, a - 0.083, z + 0.095), (2.046, feed, z + 0.095), 0.025, "Steel", 6)
        m.rod((2.046, feed, z + 0.095), (2.046, feed, 1.33), 0.025, "Steel", 6)
        for collar in (0.936, 1.306):
            m.box(2.02, a, collar, 0.092, 0.062, 0.021, "Frame")
    m.box(2.015, 0.525, 0.801, 0.138, 0.344, 0.553, "WhitePost", sides={1: "Meter"})
    m.rod((2.038, 0.52, 0.801), (2.038, 0.52, 0.31), 0.021, "InkPost", 6)
    m.rod((2.038, 0.52, 0.31), (1.97, 0.52, 0.227), 0.021, "InkPost", 6)
    m.box(2.012, 0.52, 0.217, 0.076, 0.058, 0.05, "Foot")


def rear(m, sign):
    # Inset loading shutter and a parcel left on the landing.
    m.box(0, 3.53, 0, 1.48, 0.107, 1.632, "InkPost", sides={2: "Rollup"}, bottom=False)
    m.box(0, 3.665, 1.632, 1.573, 0.367, 0.072, "Sill")
    m.box(0.93, 3.536, 0.92, 0.272, 0.138, 0.473, "Steel", sides={2: "Meter"})
    m.rod((0.923, 3.537, 1.37), (0.923, 3.537, 1.861), 0.018, "Steel", 6)
    m.rod((0.923, 3.537, 1.861), (0.923, 3.462, 1.912), 0.018, "Steel", 6)
    if sign == "Cafe":
        m.box(
            -1.132,
            3.64,
            0,
            0.487,
            0.266,
            0.33,
            "BenchOak",
            top="BenchAsh",
            sides={1: "Parcel", 2: "Parcel", 3: "Parcel"},
            bottom=False,
        )


def awning(m, sign):
    """Contrast a scalloped valance with the post office hood and a narrow shop canopy."""
    count, reach, lip = {
        "Cafe": (14, 0.801, 1.595),
        "Post": (6, 0.51, 1.686),
        "Mint": (10, 0.716, 1.64),
        "Soda": (12, 0.66, 1.595),
    }[sign]
    step = 3.59 / count
    for i in range(count):
        x = -1.795 + i * step
        shade = sign if sign == "Post" or (i % (3 if sign == "Mint" else 2)) == 0 else "White"
        m.face(
            [
                (x, -reach, lip),
                (x + step, -reach, lip),
                (x + step, -0.118, 1.858),
                (x, -0.118, 1.858),
            ],
            "Canvas" + shade,
        )
        hem = "Hem" + shade
        if sign == "Cafe":
            # Only the scallops need geometry. The stitches are painted.
            points = [
                (0, 0.6),
                (0.14, 0.26),
                (0.34, 0.093),
                (0.65, 0.093),
                (0.86, 0.26),
                (1, 0.6),
                (1, 1),
                (0, 1),
            ]
            m.face(
                [(x + u * step, -reach, lip - 0.137 + v * 0.137) for u, v in points],
                hem,
                uvs=[paint.uv(hem, u, v) for u, v in points],
            )
        elif sign == "Soda":
            m.face(
                [(x, -reach, lip), (x + 0.5 * step, -reach, lip - 0.138), (x + step, -reach, lip)],
                hem,
                uvs=[paint.uv(hem, u, v) for u, v in ((0, 1), (0.5, 0), (1, 1))],
            )
        else:
            m.box(
                x + 0.5 * step,
                -reach + 0.019,
                lip - 0.096,
                step,
                0.039,
                0.096,
                "Trim" if sign == "Post" else hem,
            )
    if sign in ("Soda", "Cafe"):
        m.box(0, -reach + 0.024, lip - 0.041, 3.59, 0.044, 0.047, "Frame")
    for side in (-1, 1):
        x = side * 1.795
        triangle = [(x, -reach, lip), (x, -0.118, 1.858), (x, -0.118, lip)]
        m.face(triangle if side < 0 else triangle[::-1], "Canvas" + sign)
        m.rod(
            (side * 1.73, -0.115, 1.398),
            (side * 1.73, -reach + 0.03, lip - 0.018),
            0.016,
            "Steel",
            6,
        )


def shop(sign, floors):
    m = Mesh()
    h = 2.42 + floors * 1.49
    m.box(0, 1.765, 0, 3.95, 3.47, h, paint.WALLS[sign], top="WallSeal", bottom=False)
    for sx in (-1, 1):
        m.box(1.86 * sx, 0, 0, 0.17, 0.232, 2.46, "WhitePost")
        m.box(1.86 * sx, -0.021, 0, 0.207, 0.245, 0.126, "Foot")
    base = "Brick" if sign == "Soda" else "Charcoal"
    m.box(-0.84, -0.031, 0, 1.8, 0.161, 0.29, base)
    m.box(-0.84, -0.03, 0.29, 1.8, 0.147, 1.129, INK, paint.DISPLAYS[sign])
    for x in (-1.71, -0.84, 0.032):
        m.box(x, -0.121, 0.282, 0.046, 0.065, 1.145, "WhitePost")
    m.box(-0.84, -0.11, 0.24, 1.859, 0.213, 0.06, "Sill")
    # The front door opens directly onto the sidewalk.
    m.box(0.956, 0.003, 0, 1.29, 0.121, 1.439, INK, "Door" + sign, bottom=False)
    for x in (0.289, 1.623):
        m.box(x, -0.087, 0, 0.067, 0.134, 1.545, "WhitePost")
    # A thin rolled plate needs more texels than the surrounding door glass.
    for i in range(2):
        face = "Kick" + "ABCD"[(list(paint.WALLS).index(sign) + i) % 4]
        x = 0.6335 + 0.645 * i
        m.box(x, -0.060, 0.052, 0.562, 0.012, 0.168, "Frame", face)
    # Metal handrail and the short balcony slab change the upper silhouette.
    if sign in ("Mint", "Post"):
        for x0 in (-0.884, 0.884):
            m.box(x0, -0.206, 2.526, 1.525, 0.53, 0.071, "Sill")
            m.box(x0, -0.428, 2.597, 1.48, 0.042, 0.316, "86b5ce", "RailGlass")
            for a in (-0.738, 0, 0.738):
                m.box(x0 + a, -0.428, 2.597, 0.035, 0.052, 0.395, "InkPost")
            m.box(x0, -0.428, 2.983, 1.53, 0.055, 0.03, "Frame")
    m.box(0, -0.043, 1.42, 3.67, 0.125, 0.26, "Frame", "Transom")
    m.box(0, -0.13, 1.87, 3.78, 0.32, 0.494, "Trim")
    m.box(0, -0.31, 1.889, 3.68, 0.055, 0.449, "Frame", "Sign" + sign)
    awning(m, sign)
    for j in range(floors):
        z = 2.42 + j * 1.49
        for x in (-0.884, 0.884):
            m.box(
                x,
                0.014,
                z + 0.209,
                1.398,
                0.072,
                0.884,
                "Frame",
                "Hotel" + str((j * 2 + (x > 0) + list(paint.WALLS).index(sign)) % 5),
            )
            m.box(x, -0.038, z + 0.136, 1.538, 0.184, 0.075, "Sill")
            m.box(x, -0.039, z + 1.096, 1.48, 0.184, 0.053, "Trim")
        m.box(0, 0.006, z - 0.061, 3.984, 0.204, 0.12, "Trim")
        for y in (1.0, 2.766):
            m.box(1.981, y, z + 0.24, 0.028, 1.199, 0.81, INK)
            m.face(
                [
                    (1.997, y - 0.574, z + 0.265),
                    (1.997, y + 0.574, z + 0.265),
                    (1.997, y + 0.574, z + 1.023),
                    (1.997, y - 0.574, z + 1.023),
                ],
                "Hotel" + str((j * 2 + (y > 1) + 3) % 5),
            )
    m.box(0, 1.87, h, 3.99, 3.962, 0.124, "Trim", top="WallSeal", repeat=(2, 2))
    m.box(0, 0.014, h + 0.124, 3.957, 0.135, 0.231, "Trim", "TileLip")
    m.box(0, 0.014, h + 0.355, 3.978, 0.168, 0.058, "Trim")
    for x in (-1.89, 1.89):
        m.box(x, 1.945, h + 0.124, 0.14, 3.745, 0.23, "Trim", sides={1: "TileLip", 3: "TileLip"})
    m.box(
        -0.833,
        2.14,
        h + 0.124,
        1.196,
        1.317,
        0.749,
        "Sill",
        "Fan",
        top="Vent",
        sides={1: "Vent", 3: "Vent"},
    )
    m.box(0.816, 1.55, h + 0.124, 0.976, 0.76, 0.303, "Sill", "Vent", top="Fan")
    m.rod((1.686, -0.124, 0.004), (1.686, -0.124, h + 0.197), 0.038, "Steel")
    for z in (1.434, 3.128, 4.695):
        m.pole(1.686, -0.124, z, 0.053, 0.045, "Frame")
    m.box(1.74, -0.328, 3.088, 0.074, 0.641, 0.081, "Frame")
    m.box(
        1.74,
        -0.657,
        2.396,
        0.409,
        0.115,
        0.725,
        "InkPost",
        "Blade" + sign,
        sides={2: "Blade" + sign},
    )
    m.box(0, -0.175, 2.336, 3.99, 0.613, 0.102, "Trim")
    if sign == "Mint":
        service_wall(m)
    rear(m, sign)
    return m.make("Shop_" + sign)


def hardscape(ground):
    m = Mesh()
    m.box(
        -6.5,
        -1.25,
        -0.89,
        27,
        2.5,
        1.01,
        "CurbSide",
        top="Paving",
        repeat=(10, 1),
        side_repeat={0: 45},
    )
    instance(ground, "Market_Walk_01", m.make("Sidewalk"), (0, 0, 0))
    m = Mesh()
    m.box(-6.5, 8, -0.89, 27, 16, 1.01, "Masonry", top="WallSeal", repeat=(8, 6))
    m.box(28, 39, -0.89, 95, 36, 1.01, "86b5ce")
    m.box(-29, 12, -0.89, 18, 9, 1.01, "86b5ce")
    m.box(
        -6.5,
        -8.9,
        -0.89,
        27,
        2.2,
        1.01,
        "CurbSide",
        top="Paving",
        repeat=(11, 1),
        side_repeat={2: 45},
    )
    m.box(6.5, -5.15, -0.89, 1, 5.3, 1.01, "Masonry", top="Paving", repeat=(1, 5))
    m.box(-7, -5.15, -0.89, 26, 5.3, 0.88, INK)
    for j in range(45):
        x = -19.7 + j * 0.60
        m.box(
            x,
            -2.426,
            0.12,
            0.588,
            0.142,
            0.011,
            "CurbB" if j % 7 in (0, 3, 5) else "Curb",
            bottom=False,
        )
        m.box(
            x,
            -1.833,
            0.12,
            0.586,
            0.263,
            0.013,
            GOLD,
            top="Guide" if j % 11 in (1, 5, 8) else "GuideNew",
            bottom=False,
        )
    for j in range(21):
        m.box(-19.35 + j * 1.286, -9.76, 0.12, 0.068, 0.074, 0.768, "InkPost")
    for z in (0.337, 0.562, 0.893):
        m.rod((-19.35, -9.76, z), (6.37, -9.76, z), 0.022, "Sill")
    instance(ground, "Market_Curb_01", m.make("Curb"), (0, 0, 0))
    m = Mesh()
    pts = [(-20, -7.8, 0), (6, -7.8, 0), (6, -2.5, 0), (-20, -2.5, 0)]
    m.face(pts, None, uvs=[(x / 5.2, y / 5.2) for x, y, z in pts])
    instance(ground, "Market_Road_01", m.make("Road", "M_Asphalt"), (0, 0, 0))
    m = Mesh()
    for j, stripe in enumerate(CROSSWALK):
        m.box(
            -3.5,
            -7.32 + j * 0.481,
            0,
            2.31,
            0.255,
            0.003,
            IVORY,
            top=stripe,
            bottom=False,
        )
    for y in (-2.789, -7.533):
        for x, w in [(-12.49, 14.98), (1.953, 7.842)]:
            m.box(
                x,
                y,
                0,
                w,
                0.068,
                0.003,
                IVORY,
                top="EdgeLine",
                repeat=(round(w / 1.3), 1),
                bottom=False,
            )
    for i, x in enumerate((-18, -14.4, -10.8, -7.2, -0.51, 3.09)):
        paint_key = ("CenterLine", "CenterLineB", "CenterLineC")[i % 3]
        m.box(x, -5.15, 0, 1.708, 0.072, 0.004, "fbce92", top=paint_key, bottom=False)
    for x in (-5.148, -1.847):
        m.box(x, -4.106, 0, 0.133, 1.761, 0.004, IVORY, top="StopLine", bottom=False)
    for x in (-16.74, -11.59, -6.645, -0.842, 4.7):
        # The road starts at z=0. Keep drain slots out of the crosswalk and curb stripe.
        m.box(x, -2.625, 0, 0.36, 0.206, 0.003, "Frame", top="Drain", bottom=False)
    for x, y in ((-7.28, -3.64), (-0.4, -4.22), (4.61, -6.64)):
        m.rod((x, y, 0), (x, y, 0.004), 0.319, "Foot", 16, base=False, cap_color="Hatch")
    instance(ground, "Market_Crossing_01", m.make("Crossing"), (0, 0, 0.001))


def backdrop(group, rng):
    for k in range(3):
        m = Mesh()
        height = 7 + k * 3.075
        m.box(0, 0, 0, 4.54, 4.33, height, ["bcdff2", "d5dfe8", "d6b8ac"][k])
        for j in range(1, 4 + 2 * k):
            m.box(0, -2.18, j * 1.48, 4.16, 0.068, 0.883, METAL, "Skyline")
            m.box(0, 0, j * 1.48 - 0.081, 4.588, 4.499, 0.072, PALE)
        m.box(-0.962, 0.185, height, 1.577, 1.326, 0.855, EDGE, "Vent")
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
    buildings = [shop(row[0], row[3]) for row in settings["shops"]]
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
                    (-8.07, -0.45),
                    (-6, -0.44),
                    (-3.14, -0.5),
                    (-0.058, -0.44),
                    (0.73, -0.39),
                    (3.93, -0.45),
                    (4.11, -1.1),
                    (-8.29, -1.28),
                    (-0.07, -8.67),
                ]
            ],
        ),
        "Menu": (props.board(), [(-2.57, -0.73, 0.17), (1.536, -0.74, math.pi - 0.16)]),
        "Lamp": (props.lamp(), [(-5.422, -2.235, 0), (4.117, -2.235, 0), (-11.521, -2.235, 0)]),
        "Stop": (props.busstop(), [(-0.45, -2.238, 0.125)]),
        "Soda": (props.machine(), [(-3.914, -0.51, 0), (4.961, -0.545, -0.25)]),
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
