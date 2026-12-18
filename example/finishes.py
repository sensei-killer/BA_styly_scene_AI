"""Paint substrate, joints and local wear. Keep directional light and AO separate."""
import math
import numpy as np
from brush import ink, tone


def chips(p, x, y, length, depth, edge=0, amount=1, steel="cedbe1", under="46506a"):
    """A few groups of flaking paint along an exposed edge, never a perfect outline."""

    def point(u, v):
        return [(x + u, y + v), (x - v, y + u), (x - u, y - v), (x + v, y - u)][edge]

    r = p.rng
    for _ in range(amount):
        u = r.uniform(0.015, 0.91) * length
        w = min(length * 0.12, r.uniform(2.2, 5.3) * depth)
        d = depth * r.uniform(0.35, 1.28)
        profile = [(0, 0), (0.19, 0.58), (0.43, 0.35), (0.46, 0.78), (0.72, 1), (0.8, 0.54), (1, 0)]
        for shift, c in ((0.9, under), (0, steel)):
            p.poly([point(u + s * w, t * d + shift) for s, t in profile], c, 0.9)
        a, b = point(u - w * 0.25, 0.4), point(u + w * 0.7, 0.5)
        p.line(*a, *b, 0.9, steel, 0.8)
        for j in range(int(r.integers(2, 6))):
            a, b = point(u + r.uniform(-w * 0.6, w * 1.8), r.uniform(1.4 * d, 3.1 * d))
            p.oval(a, b, r.uniform(0.45, 1.8), r.uniform(0.4, 1), steel if j % 2 else under, 0.58)


def scuff(p, x, y, width, kind=0):
    """Pair the cut with a short broken lip. Vary the stroke length and direction."""
    for _ in range(4):
        dx = p.rng.uniform(-0.28, 0.28) * width
        dy = p.rng.uniform(-0.12, 0.12) * width
        w = p.rng.uniform(0.15, 0.68) * width
        tip = dy - w * (0.28 if kind == 0 else -0.52)
        p.line(x + dx, y + dy, x + dx + w, y + tip, 1.2, "372e44", 0.4)
        p.line(x + dx, y + dy + 1, x + dx + w * 0.8, y + tip + 1, 0.85, "fff4d1", 0.63)


def enamel(p, color, amount=1, base=False):
    """Paint buildup at folds and a broken reveal where a hard coat meets metal."""
    w, h = p.w, p.h
    dist = np.minimum.reduce([p.x, p.y, w - p.x, h - p.y])
    base_tone = ink(color)
    p.fill(base_tone)
    p.dust(0.73)
    p.data += (p.grain(1.5, 1.5, 11) + p.grain(2, 64, 20))[..., None]
    p.mix("2b2448", (0.04 + 0.08 * p.v**3))
    p.mix("343750", 0.35 * np.exp(-dist / 3.7))
    p.mix("fff3cf", 0.32 * np.exp(-(((dist - 2.3) / 1.15) ** 2)))
    if base:
        splash = p.grain(0.035, 7) + p.grain(0.05)
        p.mix("40374b", np.maximum(0, p.v - 0.78) * (0.32 + splash * 2))
        p.mix("ae785f", np.exp(-(h - p.y) / 9) * (0.28 + splash))
    if amount:
        chips(p, w, h - 1, w, 2.2, 2, amount)
        chips(p, 1, h, h, 1.5, 3, amount)
        chips(p, w - 1, 0, h, 2.0, 1, amount)
        scuff(p, w * 0.08, h * 0.84, min(w, h) * 0.15)


def alloy(p, color, along=True):
    """A narrow rolled strip with a light bevel, recessed groove and worn ends."""
    w, h = p.w, p.h
    t = p.v if along else p.u
    d = p.y if along else p.x
    size = h if along else w
    c = ink(color)
    p.wash(
        tone(c, -38), tone(c, 10), tone(c, 22), c, tone(c, -9), tone(c, 5), tone(c, -32), along=t
    )
    p.mix("fff3ce", 0.65 * np.exp(-(((d - 1.7) / 0.88) ** 2)))
    p.mix("19283e", 0.42 * np.exp(-(((d - size + 4) / 1.5) ** 2)))
    p.data += p.grain(2.3, 14 if along else 1, 1 if along else 14)[..., None]
    p.dust(0.57)
    if along:
        chips(p, 0, 1, w, 1.7, 0, 4)
        chips(p, w, h - 2, w, 2, 2, 3)
    else:
        chips(p, w - 2, 0, h, 1.65, 1, 3)
        chips(p, 2, h, h, 1.8, 3, 4)
        p.mix("554359", 0.22 * p.v**5)


def mosaic(p, color, cols, rows, stagger=0, plaza=False):
    """Glazed ceramic tile, pale precast panels or staggered sidewalk pavers."""
    w, h = p.w, p.h
    dx, dy = w / cols, h / rows
    x = p.x + stagger * dx * (np.floor(p.y / dy) % 2)
    y = p.y
    i, j = (x / dx).astype(int) % cols, (y / dy).astype(int) % rows
    u, v = x % dx, y % dy
    tint = ink(color)
    p.fill(tint)
    p.data += p.rng.normal(0, 6 if plaza else 8, (rows, cols, 1))[j, i]
    p.data += p.rng.normal(0, 2.9, (rows, cols, 3))[j, i]
    p.data += ((0.5 - v / dy) * 8 + p.grain(2.5, 15) + p.grain(2.6, 4) + p.grain(2.7))[..., None]
    dist = np.minimum.reduce([u, dx - u, v, dy - v])
    joint = 0.69 if color in ("354761", "a56551", "78899d") else (0.47 if plaza else 0.36)
    p.mix(
        "546079" if color != "354761" else "131f31",
        np.clip(1.32 - dist, 0, 1) * joint + 0.105 * np.exp(-dist / 2.4),
    )
    lip = np.minimum(u, v)
    p.mix("fffbec", ((dist > 1.15) & (lip < 2.2)) * (0.54 if plaza else 0.36))
    p.mix("f9fff2", np.exp(-dist / 4) * 0.10)
    for _ in range(max(1, rows * cols // 38)):
        x0 = p.rng.uniform(0.07, 0.91) * w
        y0 = dy * int(p.rng.integers(1, rows)) if rows > 1 else h * 0.52
        route = [(x0, y0)]
        for a in range(5):
            route.append(
                (route[-1][0] + p.rng.uniform(-5.3, 4.1), route[-1][1] - p.rng.uniform(1.0, 4.1))
            )
        p.path(route, 1.08, "4d4963", 0.4)
        p.path([(a + 1, b) for a, b in route[:4]], 0.84, "fff5da", 0.81)
    for _ in range(42 if plaza else 23):
        x0, y0 = p.rng.uniform(0, w), p.rng.uniform(0, h)
        p.oval(x0, y0, p.rng.uniform(0.42, 1.7), p.rng.uniform(0.34, 1.4), "655963", 0.22)


def timber(p, base):
    # Follow individual boards with long broken bends. Keep iron marks at the cleats.
    w, h = p.w, p.h
    x, y = p.x, p.y
    warp = y + 1.5 * np.sin(x * 0.036 + y * 0.023) + 2.1 * np.cos(x * 0.016 - y * 0.081)
    grain = np.sin(warp * 0.95) + 0.58 * np.cos(warp * 0.18)
    p.fill(base)
    p.data += (grain * 5 + p.grain(3, 23, 2) + p.grain(1.8))[..., None]
    for _ in range(max(14, h // 2)):
        a, b = p.rng.uniform(0, w), p.rng.uniform(0, h)
        p.path(
            [
                (a + u, b + 1.25 * math.sin((a + u) * 0.033))
                for u in range(0, int(p.rng.integers(15, 98)), 8)
            ],
            p.rng.uniform(0.35, 1.25),
            p.rng.choice(["f9da96", "916453", "6e4741"]),
            0.48,
        )
    for xc, yc in [
        (w * p.rng.uniform(0.18, 0.43), h * 0.63),
        (w * p.rng.uniform(0.59, 0.82), h * 0.47),
    ]:
        p.oval(xc, yc, 6, 2.5, "714644", 0.6)
        p.arc(xc, yc, 12, 4.5, 140, 340, 1.35, "805446", 0.64)
        p.arc(xc, yc, 17, 5.5, 3, 194, 1.2, "f1cb9f", 0.6)
    if h > 100:
        for u in range(0, h, 17):
            p.box(0, u, w, 1.2, "795849")
            p.box(0, u + 1, w, 1.1, "ead1a5")
            for x0 in (5, w - 5, w * 0.53):
                p.dot(x0, u + 6, 1.2, "7c5142")
    else:
        p.box(0, 0, w, 1.8, "fee4af")
        p.box(0, h - 3, w, 3, "73473d")
        for x0 in (w * 0.128, w * 0.872):
            p.screw(x0, h * 0.5, 3.1)
        chips(p, w, h - 4, w, 2.2, 2, 3, "efcb95", "8c614d")


def leaves(p, name):
    w, h = p.w, p.h
    tint = {
        "CanopyA": "5fac4e",
        "CanopyB": "328850",
        "CanopyC": "96ca50",
        "CanopyD": "286b57",
        "CanopyE": "71b648",
    }[name]
    p.wash(tone(tint, 23), tint, tone(tint, -21))
    for i in range(70):
        x, y = p.rng.uniform(0, w), p.rng.uniform(0, h)
        a = p.rng.uniform(0, 6.28)
        r = p.rng.uniform(6, 18)
        c = tone(tint, p.rng.uniform(-23, 26))

        def v(u, t):
            return (
                x + r * (u * math.cos(a) - t * math.sin(a)),
                y + r * (u * math.sin(a) + t * math.cos(a)),
            )

        outline = [
            v(u, t)
            for u, t in [
                (-1, 0),
                (-0.31, 0.45),
                (0.42, 0.38),
                (1, 0),
                (0.38, -0.32),
                (-0.26, -0.38),
            ]
        ]
        p.poly(outline, c, 0.72)
        p.poly(outline[:4], tone(c, 13), 0.55)
        if i % 3 == 1:
            p.line(*v(-0.4, 0), *v(0.48, 0), 1, "f5f5b5", 0.37)


# Read from the water toward the shops. Several stripes only lose paint at the edges.
# A fracture is (start across the stripe, drift in pixels, fraction of its depth).
CROSSWALK = {
    "Crossing": ((0.23, -10, 1), (0.71, 8, 0.8)),
    "CrossingB": ((0.37, 15, 0.55),),
    "CrossingC": (),
    "CrossingD": ((0.66, -12, 1),),
    "CrossingE": ((0.53, -17, 0.68), (0.87, 8, 0.38)),
    "CrossingF": (),
    "CrossingG": ((0.14, 9, 0.38), (0.42, 15, 1)),
    "CrossingH": ((0.93, -11, 0.64),),
    "CrossingI": (),
    "CrossingJ": ((0.76, 10, 1),),
}


def pavement(p, name):
    """Broken road paint. Keep crisp lane edges and vary the worn stripes independently."""
    w, h = p.w, p.h
    p.fill("efa446" if name.startswith("CenterLine") else "eeeade")
    p.data += (p.grain(3, 3) + p.grain(2.8) + p.grain(5, 23))[..., None]
    edge = np.minimum.reduce([p.y, h - p.y, p.x, w - p.x])
    if name == "EdgeLine":
        # Adjacent sections meet at both short ends. Do not paint a seam there.
        edge = np.minimum(p.y, h - p.y)
    width = 2.2 if name in CROSSWALK else 0.94
    erosion = width * (1 + p.grain(0.53, 3) + p.grain(0.4))
    p.mix("757993", 0.76 * np.clip(erosion - edge, 0, 1))
    if name in ("EdgeLine", "CenterLineB", "StopLine"):
        return
    for _ in range(3 if name in CROSSWALK else 1):
        along, across = p.rng.uniform(0.08, 0.92), p.rng.choice([0.16, 0.82])
        for _ in range(28):
            u = along + p.rng.normal(0, 0.023)
            v = across + p.rng.normal(0, 0.115)
            if name == "StopLine":
                u, v = v, u
            p.oval(w * u, h * v, p.rng.uniform(0.4, 1.9), p.rng.uniform(0.36, 1.2), "737c96", 0.6)
    for start, drift, depth in CROSSWALK.get(name, ()):
        points = [(w * start, 0)]
        for j in range(1, 10):
            points.append((points[-1][0] + drift / 9 + p.rng.uniform(-3, 3), h * depth * j / 9))
        p.path(points, 1.47, "727792", 0.84)
        mid = points[3]
        p.line(*mid, mid[0] + 8, mid[1] + 3, 1.1, "797f93")
        for _ in range(23):
            x, y = points[int(p.rng.integers(0, len(points)))]
            p.dot(
                x + p.rng.normal(0, 4),
                y + p.rng.normal(0, 3),
                p.rng.uniform(0.25, 1.2),
                "767c98",
                0.7,
            )


def stripe(p, color, hem):
    c = ink(color)
    p.wash(tone(c, -35), tone(c, -5), tone(c, 4), tone(c, -8), tone(c, -24), along=p.u)
    fold = np.sin(p.u * 36 + p.v) * 1.8 + np.cos(p.u * 10) * 3
    p.data += (fold + p.grain(2, 2, 18) + p.grain(1.65))[..., None]
    for x in (2, p.w - 2):
        p.box(x, 0, 1, p.h, "f8ecdd", a=0.43)
    h = p.h
    p.box(0, h - 6, p.w, 1.7, "482c43", a=0.42)
    p.box(0, h - 4, p.w, 1.5, "fff6d8", a=0.8)
    if hem:
        for i in range(2, p.w, 5):
            p.line(i, h - 9, i + 1.6, h - 9, 0.8, "fff2dd", 0.8)
    else:
        p.mix("5b3e40", np.clip(p.v - 0.92, 0, 0.08) * 1.2)
        for x in (3, p.w - 4):
            for j in range(4, h - 8, 6):
                p.line(x, j, x, j + 2, 0.75, "773643", 0.42)


def fan(p):
    enamel(p, "c5c9ca", 1, True)
    w, h = p.w, p.h
    x, y, r = 0.36 * w, 0.5 * h, 0.42 * h
    p.box(6, 6, w - 12, h - 12, "838b98", 4)
    p.box(8, 9, w - 16, h - 17, "d9dbd8", 3)
    p.dot(x, y, r + 1.8, "feffec")
    p.dot(x, y - 1, r, "666977")
    p.dot(x, y, r * 0.96, "394459")
    for i in range(5):
        a = i * math.tau / 5
        pts = [
            (x + r * rad * math.cos(a + t), y + r * rad * math.sin(a + t))
            for t, rad in [
                (0, 0.12),
                (0.13, 0.51),
                (0.4, 0.78),
                (0.8, 0.92),
                (1.28, 0.84),
                (1.18, 0.54),
                (0.38, 0.09),
            ]
        ]
        p.poly(pts, "87909b")
    for j in range(1, 8):
        p.arc(x, y, r * j / 8, r * j / 8, 0, 360, 1.6, "b5bbc1", 0.9)
    for j in range(8):
        a = j * math.tau / 8
        p.line(x, y, x + r * math.cos(a), y + r * math.sin(a), 1.45, "e0e3df")
    p.dot(x, y, r * 0.19, "dde2db")
    p.dot(x, y, r * 0.12, "9da3a7")
    p.box(w * 0.68, 9, 1.7, h - 18, "91939b")
    p.box(w * 0.73, h * 0.22, w * 0.19, 15, "3788a4", 1)
    p.text("AC", w * 0.82, h * 0.22 + 3, 8, "f4fffe")
    p.box(w * 0.73, h * 0.42, w * 0.19, 9, "e9a54c", 1)
    for i in range(5):
        p.box(w * 0.74, h * 0.63 + 4 * i, w * 0.155, 2, "788798", 1)
    for i in (13, w - 14):
        for j in (14, h - 14):
            p.screw(i, j)


def beacon(p, red):
    w, h = p.w, p.h
    p.fill("d54a4e" if red else "ece9db")
    p.dust(1.8)
    for x in range(0, w, 64):
        p.box(x, 0, 1, h, "423447", a=0.37)
        p.box(x + 1.5, 0, 1, h, "fffae8", a=0.51)
        for y in (5, h - 6):
            p.screw(x + 6, y, 1.6)
        if x % 128 == 0:
            p.poly([(x + 3, 5), (x + 9, 5), (x + 7, 27), (x + 4, 14)], "7e433b", 0.24)
    chips(p, w, h - 2, w, 3, 2, 5)
    p.mix("493547", np.exp(-np.minimum(p.y, h - p.y) / 4) * 0.25)


def finish(p, name):
    w, h = p.w, p.h
    if name in (
        "Stucco",
        "BayTile",
        "MintTile",
        "Porcelain",
        "Charcoal",
        "Brick",
        "Paving",
        "WallSeal",
    ):
        specs = {
            "Stucco": ("e4d1ba", 5, 6, 0),
            "BayTile": ("b0c3d3", 12, 23, 0.5),
            "MintTile": ("b1d0c9", 16, 26, 0),
            "Porcelain": ("eed5c3", 14, 22, 0),
            "Charcoal": ("354761", 12, 5, 0),
            "Brick": ("a56551", 6, 12, 0.5),
            "Paving": ("d3d1d3", 7, 12, 0.5),
            "WallSeal": ("b6bcca", 4, 3, 0),
        }
        mosaic(p, *specs[name], name == "Paving")
    elif name.startswith("Canopy"):
        leaves(p, name)
    elif name == "Branch":
        p.wash("694643", "ae774d", "885945", "664945", along=p.u)
        p.data += (p.grain(9, 4, 48) + p.grain(2, 2, 7))[..., None]
        for i in range(24):
            x = p.rng.uniform(0, w)
            y = p.rng.uniform(0, h)
            p.path(
                [(x, y), (x + 2, y + 10), (x + 1, y + 22), (x + 6, y + 42)],
                p.rng.uniform(0.7, 3.2),
                "532f34",
                0.57,
            )
            p.line(x + 1, y, x + 3, y + 8, 1.45, "dfac68", 0.82)
    elif name in CROSSWALK or name in ("EdgeLine", "StopLine") or name.startswith("CenterLine"):
        pavement(p, name)
    elif name in ("Planks", "BenchOak"):
        timber(p, "c89765")
    elif name == "Fan":
        fan(p)
    elif name in ("TowerRed", "TowerWhite"):
        beacon(p, name == "TowerRed")
    elif name == "TileLip":
        mosaic(p, "dce0e5", 16, 1, 0)
    elif name in ("Guide", "GuideNew"):
        p.wash("c6802d", "f9be43", "e9a339")
        for j in (9, 24, 39):
            p.box(4, j - 5, w - 8, 12, "ae6d24", 5)
            p.box(6, j - 4, w - 11, 9, "f5b542", 4)
            p.box(9, j - 3, w - 20, 2, "ffea89", 1)
        p.dust(0.9)
        if name == "Guide":
            scuff(p, w * 0.33, h * 0.5, 19)
    elif name == "CurbSide":
        p.wash("e7e1d6", "afb1be", "837c87", along=np.minimum(p.v * 6, 1))
        p.dust(1.38)
        p.mix("4d4f69", np.exp(-np.minimum(p.x, w - p.x) / 1.64) * 0.51)
        p.box(2, 2, w - 4, 1.1, "fffcea", a=0.81)
        p.box(2, 4, w - 4, 1.1, "898895", a=0.77)
        p.mix("715a5a", np.exp(-abs(p.y - 23) / 5) * (0.31 + p.grain(0.13, 4)))
    elif name in ("Curb", "CurbB"):
        p.wash("dde1e3", "ebe6db", "bfc6c9")
        p.dust(1.4)
        chips(p, 0, 1, w, 3, 0, 2, "c3baa7", "817b80")
        chips(p, w, h - 2, w, 3, 2, 2, "cbc5bc", "9195a4")
        p.line(0, h - 3, w, h - 3, 1.25, "9099a3")
        p.line(0, h - 5, w, h - 5, 0.9, "ffffeb")
    elif name == "Planter":
        p.wash("865749", "de9661", "c37955", "a7624a")
        p.data += (p.grain(3.2, 6, 20) + p.grain(2.5))[..., None]
        p.box(0, 6, w, 4, "f1c88c")
        p.box(0, 13, w, 1.25, "84413a")
        for x in range(4, w, 28):
            p.poly([(x, 24), (x + 6, 21), (x + 11, 24), (x + 6, 30)], "f2c985")
    elif name == "Leaf":
        p.wash("bbe579", "6da841", "337652")
        p.mix("e9f5b2", 0.68 * np.exp(-abs(p.u - 0.5) * 23))
        for i in range(4):
            for d in (-1, 1):
                p.line(w * 0.5, 25 + i * 12, w * 0.5 + d * w * 0.39, 14 + i * 12, 1, "d9f6a8", 0.56)
    elif name == "Sea":
        p.wash("77e2df", "278ece", "2271b4")
        for _ in range(480):
            p.oval(
                p.rng.uniform(0, w),
                p.rng.uniform(0, h),
                p.rng.uniform(0.8, 9),
                0.43,
                "beffff",
                0.65,
            )
    elif name == "Masonry":
        mosaic(p, "78899d", 9, 4, 0.5)
        p.mix("373d5a", p.v**3 * 0.58)
        p.mix("3b6562", np.maximum(0, p.v - 0.62) * (0.7 + p.grain(0.2, 5)))
        for i in range(18):
            x = p.rng.uniform(0, w)
            p.line(
                x,
                0,
                x + p.rng.uniform(-3, 3),
                p.rng.uniform(6, h * 0.5),
                p.rng.uniform(1, 6),
                "725846",
                0.16,
            )
    else:
        return False
    return True
