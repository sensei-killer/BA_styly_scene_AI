"""Shared street prototypes, including a trunk with layered, notched leaf sprays."""
import math
import random
import paint
from mathutils import Vector
from kit import Mesh, TAU, IVORY, INK, METAL, DARK, RED, GOLD, WOOD


def tree(seed, variant):
    m = Mesh()
    r = random.Random(seed + variant)
    wood = "Branch"
    m.pole(0, 0, 0, 0.13, 1.53, wood, 7, 0.076)
    tones = [
        ["CanopyD", "CanopyB", "CanopyA", "CanopyE", "CanopyC"],
        ["CanopyD", "CanopyD", "CanopyB", "CanopyA", "CanopyE"],
    ][variant]
    up = Vector((0, 0, 1))
    for j in range(12):
        a = j * 2.4
        radius = r.uniform(0.56, 1.0) * (1 - j * 0.053)
        tip = Vector(
            (radius * math.cos(a), radius * math.sin(a), 1.94 + j * 0.119 + r.uniform(-0.2, 0.2))
        )
        for sprig in range(4):
            mid = tip + Vector(
                (r.uniform(-0.34, 0.34), r.uniform(-0.34, 0.34), r.uniform(-0.2, 0.23))
            )
            if not sprig:
                mid = tip
                m.rod((0, 0, 1.14 + j * 0.028), mid, 0.046, wood, 5, 0.017)
            width = r.uniform(0.32, 0.57)
            points = []
            for k in range(10):
                d = a + k * TAU / 10
                rad = width * r.uniform(0.65, 1.21)
                points.append(
                    mid + Vector((math.cos(d) * rad, math.sin(d) * rad, r.uniform(-0.18, 0.12)))
                )
            crown = mid + up * (width * 0.46)
            low = mid - up * width * 0.49
            tint = min(4, int((mid.z - 1.1) * 1.75) + r.choice([0, 1]))
            for k, pt in enumerate(points):
                q = points[(k + 1) % 10]
                norms = [((v - mid) * 0.64 + up).normalized() for v in (pt, q, crown)]
                # Project each spray once to keep the leaf scale continuous across the fan.
                def foliage(face, color, normals):
                    uvs = [
                        paint.uv(
                            color,
                            0.5 + (p.x - mid.x) / width * 0.40,
                            0.5 + (p.y - mid.y) / width * 0.40,
                        )
                        for p in face
                    ]
                    m.face(face, color, normals, uvs)

                foliage([pt, q, crown], tones[tint], norms)
                foliage([q, pt, low], tones[max(0, tint - 1)], [norms[1], norms[0], up])
                if k % 2:
                    base = (pt + q) * 0.5
                    end = base + (base - mid) * 0.46
                    m.face([pt, end, q], tones[min(4, tint + 1)], [up] * 3)
    return m.make("StreetTree_%02d" % variant)


def bench():
    m = Mesh()
    for x in (-0.55, 0.55):
        for y in (-0.154, 0.154):
            m.box(x, y, 0, 0.067, 0.067, 0.33, "InkPost")
        m.box(x, 0.167, 0.33, 0.067, 0.064, 0.32, "InkPost")
    for j in range(4):
        oak = ("BenchElm", "BenchAsh", "BenchOak", "BenchAsh")[j]
        m.box(0, -0.154 + j * 0.103, 0.33, 1.48, 0.093, 0.045, WOOD, oak, oak)
    for j, z in enumerate((0.45, 0.56)):
        oak = "BenchAsh" if j else "BenchOak"
        m.box(0, 0.128, z, 1.48, 0.053, 0.1, WOOD, oak, oak, sides={2: oak})
    return m.make("Bench")


def machine():
    m = Mesh()
    m.box(0, 0, 0, 0.762, 0.424, 0.087, "Foot")
    m.box(
        0,
        0,
        0.087,
        0.844,
        0.532,
        1.34,
        "RedPanel",
        "CaseFront",
        sides={1: "CaseSide", 3: "CaseSide"},
    )
    m.box(0, -0.275, 0.78, 0.77, 0.056, 0.58, "Sill", "Machine")
    m.box(-0.095, -0.274, 0.502, 0.551, 0.03, 0.211, "Frame", "Advert")
    m.box(0.289, -0.29, 0.47, 0.114, 0.066, 0.239, "InkPost", "Coin")
    m.box(0, -0.288, 0.175, 0.59, 0.056, 0.163, "Foot", "Pickup")
    m.box(0, -0.316, 0.175, 0.602, 0.04, 0.024, "Sill")
    m.box(0, -0.24, 1.40, 0.878, 0.23, 0.052, "Trim", top="Sill")
    return m.make("SodaMachine")


def busstop():
    m = Mesh()
    m.pole(0, 0, 0, 0.151, 0.079, "Foot")
    m.pole(0, 0, 0.079, 0.033, 1.81, "BluePost")
    m.box(0, 0, 1.53, 0.59, 0.11, 0.74, "InkPost", "BusStop", sides={2: "BusStop"})
    m.box(0, 0, 0.753, 0.347, 0.096, 0.53, "WhitePost", "Schedule", sides={2: "Schedule"})
    return m.make("BusStop")


def lamp():
    m = Mesh()
    m.pole(0, 0, 0, 0.106, 0.244, "Foot")
    m.pole(0, 0, 0.236, 0.061, 3.15, "Steel", 8, 0.044)
    m.box(0, -0.057, 0.46, 0.096, 0.023, 0.172, "InkPost", "LampTag", sides={2: "LampTag"})
    m.pole(0, 0, 0.256, 0.071, 0.036, "Frame", 8)
    m.pole(0, 0, 1.083, 0.061, 0.038, "Copper", 8)
    m.rod((0, 0, 3.06), (0, -0.42, 3.4), 0.032, "Steel")
    m.rod((0, 0, 3.38), (0, -0.87, 3.38), 0.043, "Steel")
    m.box(0, -0.83, 3.369, 0.225, 0.62, 0.077, "Frame")
    m.box(0, -0.83, 3.321, 0.192, 0.528, 0.048, IVORY)
    return m.make("Streetlight")


def planter():
    m = Mesh()
    m.pole(0, 0, 0, 0.163, 0.263, "Planter", 9, 0.214)
    m.pole(0, 0, 0.246, 0.231, 0.064, "Copper", 9)
    m.rod((0, 0, 0.308), (0, 0, 0.314), 0.196, "Foot", 9, cap_color="Soil")
    for i in range(14):
        a = i * 2.4
        x, y = 0.24 * math.cos(a), 0.24 * math.sin(a)
        z = 0.43 + i % 4 * 0.052
        m.face(
            [
                (0, 0, 0.29),
                (x * 0.55 - y * 0.28, y * 0.55 + x * 0.28, z),
                (x * 1.12, y * 1.12, z - 0.02),
                (x * 0.55 + y * 0.28, y * 0.55 - x * 0.28, z + 0.016),
            ],
            "Leaf",
            uvs=[paint.uv("Leaf", u, v) for u, v in ((0.5, 0), (0, 0.48), (0.5, 1), (1, 0.48))],
        )
    return m.make("Planter")


def board():
    m = Mesh()
    m.box(0, 0, 0.104, 0.49, 0.06, 0.651, WOOD, "Menu", top="BenchOak", sides={2: "Produce"})
    for x in (-0.229, 0.229):
        for sign in (-1, 1):
            m.rod((x, 0, 0.75), (x, sign * 0.175, 0.013), 0.025, "Branch", 5)
    return m.make("MenuBoard")


def van():
    m = Mesh()
    body = GOLD
    m.box(
        0,
        0,
        0.19,
        2.63,
        1.19,
        0.482,
        body,
        "VanSide",
        sides={1: "VanRear", 2: "VanFar", 3: "VanEnd"},
    )
    m.box(
        0.075,
        0,
        0.672,
        2.086,
        1.165,
        0.664,
        "WhitePost",
        "VanTrim",
        top=IVORY,
        sides={2: "VanTrim"},
    )
    m.box(0.075, 0, 1.336, 2.173, 1.222, 0.085, "Copper", top="Roof")
    # The windshield and the darker seal share a slope. Side glass uses another cell.
    for s in (-1, 1):
        x = -0.965 if s < 0 else 1.121
        run = 0.255 if s < 0 else 0.166
        mid = x + s * run

        def plane(u, v):
            return (mid - s * (run - 0.001) * v, u * 0.557, 0.67 + 0.66 * v)

        a, b, c, d = plane(-s, 0.0), plane(s, 0.0), plane(s, 1), plane(-s, 1)
        rim = [Vector(i) for i in [a, b, c, d]]
        inner = [
            Vector(plane(u * s, v))
            for u, v in [(-0.94, 0.075), (0.94, 0.075), (0.94, 0.94), (-0.94, 0.94)]
        ]
        for j in range(4):
            k = (j + 1) % 4
            m.face([rim[j], rim[k], inner[k], inner[j]], INK)
        m.face(inner, "Windshield" if s < 0 else "RearGlass")
        for u in (-1, 1):
            # Mirroring both end pillars with the same winding bakes the inside of two panels.
            pillar = [plane(u, 0.0), plane(u, 1), (x, u * 0.557, 0.67)]
            m.face(pillar[::-1] if s == u else pillar, IVORY)
        for x0, w in [(-0.585, 0.65), (0.083, 0.52), (0.735, 0.606)]:
            m.box(x0, s * 0.591, 0.768, w, 0.022, 0.479, INK)
            window = "Cab" if x0 < 0 else "Glass"
            m.box(
                x0,
                s * 0.606,
                0.788,
                w - 0.046,
                0.021,
                0.434,
                "15548a",
                sides={0 if s < 0 else 2: window},
            )
            m.box(x0 + 0.19, s * 0.613, 0.682, 0.121, 0.032, 0.024, "Frame")
        m.box(s * 1.321, 0, 0.219, 0.085, 1.20, 0.11, "Sill")
        for y in (-0.423, 0.423):
            light = "Beam" if s < 0 else "Tail"
            if s * y > 0:
                light += "Right"
            m.box(
                s * 1.329,
                y,
                0.424,
                0.052,
                0.192,
                0.117,
                IVORY if s < 0 else RED,
                sides={3 if s < 0 else 1: light},
            )
        m.box(s * 1.327, 0, 0.339, 0.038, 0.297, 0.112, "Foot")
        m.box(s * 1.351, 0, 0.352, 0.023, 0.232, 0.086, IVORY, sides={3 if s < 0 else 1: "Plate"})
        m.rod((-0.785, s * 0.565, 0.886), (-0.821, s * 0.719, 1.035), 0.022, INK, 6)
        m.box(
            -0.823,
            s * 0.738,
            1.01,
            0.087,
            0.151,
            0.132,
            "Foot",
            sides={1: "Mirror", 3: "MirrorCase"},
        )
        for x0 in (-0.816, 0.838):
            m.rod((x0, s * 0.498, 0.246), (x0, s * 0.654, 0.246), 0.246, "Tire", 16, cap_color=DARK)
            m.rod(
                (x0, s * 0.654, 0.246), (x0, s * 0.672, 0.246), 0.151, "Frame", 12, cap_color="Hub"
            )
            m.rod((x0, s * 0.672, 0.246), (x0, s * 0.689, 0.246), 0.071, METAL, 10)
    for y in (-0.26, 0.21):
        m.rod((-1.19, y - 0.136, 0.766), (-1.167, y + 0.164, 0.846), 0.011, INK, 5)
    return m.make("DeliveryVan")
