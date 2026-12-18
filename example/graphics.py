"""Original signs, illustrated labels, shop interiors and mechanical details."""
import math
import numpy as np
from brush import tone
from finishes import chips, scuff, enamel

WHITE = "fff7df"
NAVY = "21374d"
GOLD = "ffd683"
BRANDS = {
    "Cafe": ("SALT CAFE", "BREAD  +  COFFEE", "SALT", "CAFE"),
    "Post": ("PORT POST", "MAIL  /  PARCELS", "PORT", "POST"),
    "Mint": ("MINT MARKET", "FRESH  +  DAILY", "MINT", "MART"),
    "Soda": ("SODA CLUB", "COLD  DRINKS", "SODA", "CLUB"),
}


def emblem(p, kind, x, y, r):
    """A sleepy gull, winged letter, mint sprout or sparkling orange."""

    def point(a, b):
        return (x + r * a, y + r * b)

    def stroke(pts, w, c):
        p.path([point(a, b) for a, b in pts], r * w, c)

    def poly(pts, c):
        p.poly([point(a, b) for a, b in pts], c)

    def dot(a, b, t, c):
        p.dot(*point(a, b), r * t, c)

    if kind == "Cafe":
        dot(0, 0, 1, NAVY)
        dot(0, 0, 0.92, "8ddada")
        p.oval(x, y + r * 0.48, 0.73 * r, 0.47 * r, "4e92a6")
        poly(
            [
                (-0.73, 0.65),
                (-0.57, 0.14),
                (-0.18, -0.06),
                (0.47, 0.18),
                (0.69, 0.68),
                (0.14, 0.92),
                (-0.36, 0.88),
            ],
            WHITE,
        )
        dot(0.01, -0.03, 0.62, NAVY)
        dot(0.01, -0.01, 0.56, WHITE)
        poly([(-0.52, 0.11), (-0.39, 0.35), (-0.27, 0.46), (0.07, 0.52), (-0.39, 0.51)], "e2cdae")
        stroke([(-0.39, -0.02), (-0.34, -0.09), (-0.26, -0.08), (-0.23, -0.02)], 0.06, NAVY)
        stroke([(0.15, -0.04), (0.21, -0.12), (0.28, -0.1), (0.31, -0.04)], 0.06, NAVY)
        p.oval(*point(-0.38, 0.13), 0.08 * r, 0.047 * r, "f59b77")
        p.oval(*point(0.29, 0.12), 0.08 * r, 0.049 * r, "f59b77")
        poly([(-0.21, 0.09), (-0.06, 0.01), (0.18, 0.11), (-0.03, 0.28)], "994e3a")
        poly([(-0.17, 0.09), (-0.04, 0.05), (0.12, 0.11), (-0.04, 0.17)], "fbb94a")
        # Beret and knotted neckerchief.
        p.oval(*point(-0.14, -0.53), 0.49 * r, 0.20 * r, NAVY)
        p.oval(*point(-0.19, -0.60), 0.43 * r, 0.17 * r, "375379")
        stroke([(-0.26, -0.7), (-0.2, -0.82)], 0.092, NAVY)
        p.oval(*point(-0.24, -0.59), 0.13 * r, 0.055 * r, GOLD)
        stroke([(-0.48, 0.4), (-0.22, 0.57), (0.27, 0.48), (0.5, 0.31)], 0.155, "b6453d")
        stroke([(-0.46, 0.38), (-0.19, 0.5), (0.28, 0.43), (0.49, 0.29)], 0.09, "fa7a50")
        poly([(0.12, 0.45), (0.7, 0.42), (0.55, 0.58), (0.63, 0.76), (0.26, 0.61)], "ed6849")
        p.star(*point(0.65, -0.44), r * 0.14, "fffbc6")
    elif kind == "Post":
        dot(0, 0, 0.97, "143c62")
        for n in range(3):
            stroke([(-0.86 + n * 0.05, -0.3 + n * 0.21), (-0.49, -0.3 + n * 0.21)], 0.088, GOLD)
        p.box(x - 0.45 * r, y - 0.38 * r, 1.12 * r, 0.82 * r, WHITE, 0.1 * r)
        stroke([(-0.45, -0.33), (0.10, 0.06), (0.67, -0.33)], 0.08, "ce5a47")
        stroke([(-0.38, 0.34), (-0.02, -0.01)], 0.04, "c49179")
        stroke([(0.57, 0.34), (0.22, 0)], 0.04, "c49179")
        dot(0.10, 0.07, 0.12, "e65e43")
        p.star(*point(0.33, -0.64), r * 0.16, WHITE)
    elif kind == "Mint":
        dot(0, 0, 0.97, "105468")
        poly([(-0.57, 0.07), (0.56, 0.07), (0.37, 0.58), (-0.37, 0.58)], WHITE)
        for n in range(3):
            stroke([(-0.26 + 0.26 * n, 0.2), (-0.23 + 0.23 * n, 0.47)], 0.073, "0b877c")
        stroke([(-0.63, 0.04), (0.62, 0.04)], 0.16, GOLD)
        poly([(0, 0.0), (-0.45, -0.1), (-0.62, -0.48), (-0.22, -0.45), (-0.03, -0.31)], "bbde5f")
        poly([(-0.03, 0.0), (0.18, -0.55), (0.64, -0.66), (0.51, -0.19)], "86d8a4")
        stroke([(0, 0), (0.41, -0.41)], 0.044, WHITE)
    else:
        dot(0, 0, 0.98, "b7353f")
        dot(0, 0.08, 0.72, WHITE)
        for i in range(7):
            a = i * math.tau / 7
            poly(
                [(0.08 * math.cos(a), 0.08 + 0.08 * math.sin(a))]
                + [
                    (0.62 * math.cos(a + t), 0.08 + 0.62 * math.sin(a + t))
                    for t in (0.04, 0.29, 0.53, 0.78)
                ],
                "ffae32",
            )
        p.star(*point(0.49, -0.45), r * 0.33, WHITE)
        poly([(-0.04, -0.49), (-0.36, -0.84), (-0.68, -0.73), (-0.48, -0.52)], "96d980")


def sign(p, kind, color, blade=False):
    w, h = p.w, p.h
    label, sub, short, tail = BRANDS[kind]
    enamel(p, color, 1)
    p.box(2, 2, w - 4, h - 4, NAVY, 7)
    p.box(4, 4, w - 8, h - 8, WHITE, 6)
    p.box(6, 6, w - 12, h - 12, tone(color, -17), 5)
    p.box(7, 8, w - 14, h - 16, color, 4)
    if blade:
        emblem(p, kind, w * 0.5, h * 0.31, min(w * 0.35, h * 0.25))
        p.text(short, w * 0.5, h * 0.58, h * 0.111, WHITE, 0.215, 0.94)
        p.text(tail, w * 0.5, h * 0.76, h * 0.072, GOLD, 0.18, 0.98)
        for x in (12, w - 12):
            p.screw(x, 13, 1.8)
            p.screw(x, h - 12, 1.8)
    else:
        emblem(p, kind, 68, h * 0.5, h * 0.395)
        for j in (-1, 1):
            x = w * 0.52 + j * 196
            p.line(x - 22, 34, x + 22, 34, 1.55, WHITE, 0.94)
            p.line(x - 17, 40, x + 17, 40, 1.2, WHITE, 0.72)
        t = 28 if kind != "Mint" else 25
        p.text(label, w * 0.52, 19.5, t, tone(color, -59), 0.228, 1.12, 0.12)
        p.text(label, w * 0.52, 17, t, WHITE, 0.213, 1.12, 0.12)
        p.text(sub, w * 0.52, 55, 8.5, GOLD, 0.18, 1.24, 0, 3.6)
        p.star(w - 59, 35, 12, WHITE)
        p.star(w - 43, 24, 5, GOLD)
        p.star(w - 43, 46, 3.7, GOLD)
        for x in (12, w - 12):
            for y in (12, h - 12):
                p.screw(x, y, 1.65)
    if not blade and kind == "Post":
        for i, x in enumerate(range(162, 482, 14)):
            p.poly([(x, 8), (x + 6, 8), (x + 2, 12), (x - 4, 12)], WHITE if i % 2 else "f15149")
    if not blade and kind == "Mint":
        p.box(161, 10, 338, 3, "bde172", 1)
        p.box(161, h - 13, 338, 3, "bde172", 1)
    p.mix("561f43", 0.13 * p.v**3)
    chips(p, w - 13, h - 8, w - 30, 1.45, 2, 4)
    p.dust(0.63)


def poster(p, kind, x, y, w, h):
    """Paper lips, tape and distinct graphic hierarchy for each announcement."""
    accent = {"Cafe": "df613b", "Post": "246b93", "Mint": "218779", "Soda": "de5250"}[kind]
    p.poly([(x + 1, y), (x + w + 2, y + 2), (x + w, y + h + 3), (x + 2, y + h)], "172239", 0.68)
    p.box(x, y, w, h, WHITE, 1)
    p.box(x + w * 0.055, y + 3, w * 0.89, h * 0.68, accent)
    emblem(p, kind, x + w * 0.5, y + h * 0.32, min(w * 0.34, h * 0.25))
    title = {"Cafe": "BUNS", "Post": "POST", "Mint": "FRESH", "Soda": "ICE"}[kind]
    p.text(title, x + w * 0.5, y + h * 0.59, h * 0.078, WHITE, 0.2, 0.94)
    p.text(
        "AIR" if kind == "Post" else "2 / 5",
        x + w * 0.5,
        y + h * 0.77,
        h * 0.102,
        accent,
        0.18,
        0.87,
    )
    p.box(x + w * 0.22, y + h * 0.932, w * 0.56, 0.85, NAVY)
    p.poly(
        [
            (x + w * 0.23, y - 3),
            (x + w * 0.78, y - 2),
            (x + w * 0.82, y + 4),
            (x + w * 0.26, y + 3),
        ],
        "fff4c9",
        0.66,
    )
    p.poly([(x + w * 0.82, y + h), (x + w, y + h * 0.84), (x + w, y + h)], "bdb4a7")


def pastry(p, x, y, r, variation):
    p.oval(x, y + 1, r * 1.21, r * 0.195, "1e2338", 0.7)
    p.oval(x, y, r * 1.14, r * 0.16, "f6e3ba")
    if variation == 0:
        # A slice of layered strawberry cake.
        p.box(x - r * 0.8, y - r * 1.28, r * 1.6, r * 1.14, "b86d43", r * 0.15)
        for i in range(3):
            p.box(x - r * 0.76, y - r * (1.21 - 0.36 * i), r * 1.54, r * 0.25, "ffdf96", 1)
            p.box(x - r * 0.76, y - r * (1.28 - 0.36 * i), r * 1.54, r * 0.13, "fff7de", 1)
        p.oval(x, y - r * 1.3, 0.83 * r, 0.16 * r, "f8f7da")
        for i in (-1, 0, 1):
            p.dot(x + i * 0.5 * r, y - r * 1.42, 0.17 * r, WHITE)
        p.dot(x, y - 1.57 * r, 0.32 * r, "b33c40")
        p.dot(x - r * 0.05, y - r * 1.66, 0.24 * r, "f2423b")
        p.dot(x - r * 0.13, y - r * 1.71, 0.087 * r, "ffdac1")
        p.poly(
            [(x, y - r * 1.75), (x - r * 0.18, y - r * 2.01), (x + r * 0.35, y - r * 1.93)],
            "89bc49",
        )
    elif variation == 1:
        p.oval(x, y - r * 0.58, r * 0.9, r * 0.56, "ae5432")
        p.oval(x, y - r * 0.65, r * 0.84, r * 0.47, "ef984a")
        p.oval(x - r * 0.09, y - r * 0.8, r * 0.68, r * 0.35, "ffcb67")
        for t in (-0.39, 0, 0.39):
            p.path(
                [
                    (x + r * (t + 0.03), y - r * 1.1),
                    (x + r * (t - 0.1), y - r * 0.9),
                    (x + r * (t - 0.12), y - r * 0.65),
                ],
                r * 0.124,
                WHITE,
            )
    elif variation == 2:
        for j in (-2, -1, 0, 1, 2):
            dy = -r * (0.8 - 0.095 * j * j)
            p.oval(x + j * 0.37 * r, y + dy, 0.35 * r, 0.62 * r - abs(j) * 0.14 * r, "a35e36")
            p.oval(
                x + j * 0.37 * r,
                y + dy - 0.07 * r,
                0.30 * r,
                0.55 * r - abs(j) * 0.15 * r,
                "f0a042",
            )
            p.arc(
                x + j * 0.37 * r,
                y + dy,
                r * 0.22,
                r * (0.45 - abs(j) * 0.09),
                215,
                299,
                r * 0.093,
                "fff5a6",
            )
    else:
        p.oval(x, y - r * 0.61, r * 0.83, r * 0.56, "9a4a35")
        p.oval(x, y - r * 0.74, r * 0.86, r * 0.47, "ffcb7d")
        p.oval(x, y - r * 0.85, r * 0.81, r * 0.4, "e7748e")
        p.oval(x, y - r * 0.84, r * 0.36, r * 0.17, "823b42")
        for t in (0, 1, 2, 3, 4, 5):
            p.dot(
                x + 0.61 * r * math.cos(t), y - r * 0.84 + 0.26 * r * math.sin(t), 0.067 * r, WHITE
            )


def drink(p, x, y, s, k, mode):
    """Bottle or can with a cap, a keyline, a wrap label and a product mark."""
    c = ["ff7647", "5fcabd", "76aef1", "f8c936", "f47690", "fbfbde", "8bc761", "ae94e3"][k % 8]
    cap = ["ee5247", "fffce4", "2b81bc", "dfefe5"][k % 4]
    w = s * 0.43 if mode else s * 0.57
    a = x - w / 2
    b = y - s
    p.oval(x, y + 1, w * 0.62, s * 0.063, "0e213b", 0.7)
    if mode:
        p.box(x - w * 0.242, b, w * 0.49, s * 0.25, "cce6ee", 2)
        p.box(x - w * 0.28, b, w * 0.56, s * 0.098, cap, 1.1)
        p.box(a, b + s * 0.174, w, s * 0.82, tone(c, -24), w * 0.29)
        p.box(a + 0.68, b + s * 0.19, w - 0.99, s * 0.72, c, w * 0.2)
    else:
        p.box(a, b, w, s, tone(c, -43), 1.8)
        p.box(a + 1, b + 1, w - 2, s - 3, c, 2)
        p.box(a + 1, b, w - 2, 1.9, "d8e7ef", 0.8)
    t = y - s * 0.64
    p.box(a + 0.5, t, w - 1, s * 0.415, NAVY if k % 4 == 1 else WHITE, 1.2)
    if k % 3 == 1:
        p.dot(x, t + 0.205 * s, w * 0.28, "ec743f")
        p.dot(x - 0.06 * w, t + 0.158 * s, w * 0.12, "ffe560")
        p.line(x, t + 0.1 * s, x + w * 0.18, t + 0.062 * s, 1.2, "367f51")
    else:
        p.text(["M", "T", "O", "S"][k % 4], x, t + 0.088 * s, 0.211 * s, tone(c, -69), 0.24)
    p.box(a + 0.13 * w, b + 0.27 * s, 0.105 * w, s * 0.6, "fffcef", 1, 0.65)
    p.box(a + w * 0.82, b + 0.294 * s, 0.09 * w, s * 0.52, "19264b", 1, 0.26)
    p.line(x - w * 0.27, y - 2, x + w * 0.27, y - 2, 0.78, WHITE, 0.66)


def glints(p, a=0.16):
    """Flat strokes of sky color. Keep a clear zone for the shop's message."""
    w, h = p.w, p.h
    for x, width, alpha in (
        (0.18, 0.12, 0.55),
        (0.34, 0.024, 0.45),
        (0.81, 0.17, 0.95),
        (0.76, 0.022, 0.95),
    ):
        p.poly(
            [
                (w * x, 0),
                (w * (x + width), 0),
                (w * (x + width) - h * 0.48, h),
                (w * x - h * 0.48, h),
            ],
            "a9f3ff",
            a * alpha,
        )
    p.mix("65badd", 0.07 * (1.0 - p.v))
    p.box(0, 0, w, h * 0.022, "15324c", a=0.68)
    p.box(0, h * 0.967, w, h * 0.03, "192540", a=0.77)


def rim(p, x, y, w, h, outer=NAVY, inside="bed6dc", size=3.5):
    for t, c in ((0, outer), (1.1, "f4f2de"), (2, inside), (3, outer)):
        d = t * size / 3
        p.path(
            [
                (x + d, y + d),
                (x + w - d, y + d),
                (x + w - d, y + h - d),
                (x + d, y + h - d),
                (x + d, y + d),
            ],
            size * 0.43,
            c,
        )


def badge(p, x, y, w, h):
    p.box(x, y, w, h, "f4ebd3", 1)
    p.box(x + 1, y + 1, w - 2, h * 0.21, "d36643")
    p.poly([(x + 2, y + h * 0.65), (x + 5, y + h * 0.32), (x + 8, y + h * 0.65)], "e4ac3c")
    p.line(x + 5, y + h * 0.42, x + 5, y + h * 0.61, 1.4, NAVY)
    for i in range(4):
        p.box(x + 10, y + h * (0.36 + 0.14 * i), w - 12 - i % 3 * 2, 0.9, NAVY)
    for i in range(1, int(w * 0.29)):
        p.box(x + 2 + i * 1.3, y + h * 0.76, 0.5 + i % 2 * 0.35, h * 0.16, NAVY)


def machine(p):
    """The cooler has three banks of drinks and one button for every slot."""
    w, h = p.w, p.h
    p.wash("dcddd7", "ebead9", "abbcd2")
    for row in range(3):
        y = 11 + row * 79
        p.box(8, y - 2, w - 16, 80, "788799", 3)
        p.box(10, y, w - 20, 59, "173555", 3)
        p.box(12, y + 4, w - 24, 52, "5d8197", 1)
        p.box(13, y + 8, w - 26, 44, "a4cddd", 1)
        p.box(15, y + 6, w - 30, 2, "f7ffff", 1)
        for i in range(8):
            x = 33.25 + 38.5 * i
            k = [[5, 2, 2, 4, 3, 1, 0, 0], [6, 6, 1, 1, 7, 3, 3, 4], [0, 3, 5, 1, 1, 6, 5, 7]][row][
                i
            ]
            bottle = row == 0 or (row == 1 and i in (1, 2, 3, 6))
            drink(p, x, y + 53, 42 if bottle else (29 + i % 2 * 5), k, bottle)
        p.box(11, y + 53, w - 22, 12, "e9f5ef", 1)
        p.box(12, y + 63, w - 24, 12, "243d55", 1)
        for i in range(8):
            x = 33.25 + 38.5 * i
            hot = row == 2 and i > 4
            col = "cc4449" if hot else "226dac"
            p.box(x - 16, y + 54, 15, 8, col, 1.2)
            p.text("HOT" if hot else "ICE", x - 8.5, y + 56, 4.1, WHITE, 0.18, 0.83)
            p.text(["1.50", "2.00", "1.25"][row], x + 8, y + 55.7, 4.45, NAVY, 0.18, 0.9)
            p.box(x - 13, y + 64, 26, 9, "0d213c", 4)
            p.box(x - 11, y + 65.3, 22, 6, "7e92a6", 3)
            p.box(x - 9, y + 66, 18, 3.3, "ffe77f" if hot else "78f9ef", 1.5)
            p.dot(x - 5, y + 67, 1.1, "f3fff8")
    glints(p, 0.24)
    rim(p, 1, 1, w - 2, h - 2, "b9c6c7", "f8f7e1", 6)
    for x in (5, w - 5):
        for y in (5, h - 5):
            p.screw(x, y, 1.7)


def louvers(p, x, y, w, h, n):
    p.box(x, y, w, h, "13253d", 3, 0.42)
    p.box(x + 1.5, y + 2, w - 3, h - 3, "c7c4c2", 2, 0.55)
    for j in range(n):
        yy = y + h * (j + 0.5) / n
        p.line(x + 5, yy + 1.2, x + w - 5, yy + 1.2, h / n * 0.59, "e8e6d2", 0.8)
        p.line(x + 5, yy, x + w - 5, yy, h / n * 0.54, "4e4350")
        p.line(x + 5, yy - 1, x + w - 5, yy - 1, h / n * 0.25, "2a3345")


def fizz(p):
    """A painted wrap curves around the citrus emblem on the service panel."""
    w, h = p.w, p.h
    for x, y, r in (
        (0.76, 0.48, 13),
        (0.33, 0.15, 7),
        (0.19, 0.4, 8),
        (0.67, 0.17, 10),
        (0.73, 0.22, 4),
        (0.21, 0.18, 3),
    ):
        p.arc(x * w, y * h, r, r, 0, 360, 1.7, WHITE, 0.79)
        p.dot(x * w - 0.32 * r, y * h - 0.34 * r, 0.21 * r, WHITE)
    for t, c in ((0.029, "903346"), (0.016, GOLD), (0, WHITE), (-0.018, "febf55")):
        p.path(
            [
                (x * w, h * (t + 0.674 - 0.079 * x + 0.025 * math.sin(x * 5.8)))
                for x in np.linspace(0.052, 0.94, 30)
            ],
            4,
            c,
        )
    emblem(p, "Soda", w * 0.51, h * 0.31, w * 0.31)
    p.text("POP", w * 0.48, h * 0.417, 29, "7e3142", 0.27, 1.33, 0.27)
    p.text("POP", w * 0.48, h * 0.408, 29, WHITE, 0.236, 1.33, 0.27)
    p.text("ORANGE", w * 0.47, h * 0.535, 10, WHITE, 0.20, 1.28, 0.18)


def casing(p, side):
    w, h = p.w, p.h
    enamel(p, "ec4d39", 6, True)
    for x in (w - 11, 8):
        p.box(x, 3, 1.3, h - 6, "762f3c")
        p.box(x + 1.5, 3, 0.97, h - 6, "ffbb83")
    if side:
        fizz(p)
        p.box(w - 22, 7, 2, h - 11, "7e3440")
        p.box(w - 20, 12, 1.1, h - 25, "ffb57e")
        p.box(22, h - 128, 36, 9, "93283a", 3)
        p.box(24, h - 126, 32, 6, "492d42", 2)
        p.box(23, h - 119, 33, 1.7, "ffa47b")
        badge(p, w - 64, h - 127, 35, 21)
        louvers(p, 22, h - 85, w - 56, 57, 9)
        for a in (17, w - 28):
            for b in (14, h - 19, h - 93, 117):
                p.screw(a, b, 2.3)
        for y in (42, 218, 291):
            p.box(w - 13, y, 9, 21, "a3363c", 2)
            p.box(w - 13, y + 2, 7, 17, "ffc19b", 2)
            p.box(w - 11, y + 3, 5, 16, "a2a3ab", 2)
        scuff(p, w * 0.26, h * 0.73, 26)
        scuff(p, w * 0.68, h * 0.935, 28)
        chips(p, w - 22, h * 0.63, 71, 2.1, 1, 3)
    else:
        p.box(11, h * 0.10, w - 22, h * 0.405, "872e37", 3)
        p.box(13, h * 0.11, w - 26, h * 0.39, "dd403b", 3)
        for y in (15, h - 13, h * 0.515, h * 0.764):
            for x in (15, w - 16):
                p.screw(x, y, 2)
        # The hatch, ad panel and reader are separate pieces of geometry.
        badge(p, 37, h * 0.714, 40, 18)
        p.text("PUSH", w * 0.5, h * 0.76, 7, WHITE, 0.19, 1.12, 0.0, 3.5)
        for x in (w * 0.39, w * 0.61):
            p.poly([(x - 4, h * 0.765), (x + 4, h * 0.765), (x, h * 0.778)], WHITE)
        p.box(w * 0.81, h * 0.727, 37, 10, "9a2e39", 2)
        p.box(w * 0.822, h * 0.73, 28, 4, GOLD, 1)
        for i in range(12):
            x = w * 0.19 + i * w * 0.055
            p.box(x, h - 19, 8, 5, "7e3039", 2)
            p.box(x, h - 14, 7, 0.95, "fba476")
        scuff(p, 29, h * 0.81, 21)
        chips(p, w * 0.85, h * 0.815, 66, 2.5, 1, 3)
    for _ in range(160):
        x = p.rng.uniform(2, w - 2)
        y = h - abs(p.rng.normal(0, 14))
        p.dot(
            x,
            y,
            p.rng.uniform(0.4, 2.1),
            p.rng.choice(["59414e", "fbb58d", "7d4554"]),
            p.rng.uniform(0.21, 0.61),
        )


def advert(p):
    w, h = p.w, p.h
    p.wash("173f71", "289fba", "5bcfc7")
    for x in range(5, 220, 20):
        p.line(x, 58, x + 16, 42, 10, "b0e6bc", 0.18)
    p.poly([(7, h * 0.51), (w - 7, h * 0.78), (w - 7, h - 6), (7, h - 6)], "fcc255")
    p.box(51, 11, w - 103, 46, "ce3c41", 21)
    emblem(p, "Soda", 32, 40, 23)
    p.text("SEA POP", w * 0.51, 20, 16, WHITE, 0.206, 0.9, 0.21)
    p.text("FRESH FIZZ", w * 0.50, 44, 6.3, GOLD, 0.19, 1.06, 0.14)
    drink(p, w - 34, h - 12, 55, 3, 1)
    drink(p, w - 19, h - 11, 38, 0, 0)
    for x, y in [(56, 14), (159, 17), (68, 63), (144, 59)]:
        p.star(x, y, 5, WHITE)
    rim(p, 2, 2, w - 4, h - 4, size=3)
    scuff(p, w * 0.55, h * 0.83, 16)


def reader(p):
    w, h = p.w, p.h
    enamel(p, "31465b", 2)
    p.box(5, 5, w - 10, h - 10, "162138", 6)
    p.box(7, 7, w - 14, h - 14, "485770", 5)
    p.box(9, 11, w - 18, 22, "182434", 3)
    p.box(11, 13, w - 22, 18, "92d88d", 2)
    p.text("1.50", w * 0.5, 17, 9.2, "24474d", 0.187)
    p.box(10, 36, w - 20, 6, "2f3747", 2)
    p.box(12, 37, 9, 3, "f3ce59", 1)
    p.box(24, 37, 9, 3, "62e5cc", 1)
    p.dot(w * 0.43, 58, 15, "262d3f")
    p.dot(w * 0.43, 58, 13, "b6c4c9")
    p.arc(w * 0.43, 58, 11, 11, 170, 295, 1.8, "faffff")
    p.box(w * 0.43 - 1.6, 49, 3.2, 18, "132232", 1)
    p.box(w - 20, 46, 10, 24, "222c43", 4)
    p.box(w - 19, 47, 8, 13, "e65a3c", 3)
    p.box(10, 75, w - 20, 11, NAVY, 2)
    p.box(12, 77, w - 24, 3, GOLD, 1)
    p.box(10, 90, w - 20, 23, "1d283b", 3)
    p.box(12, 92, w - 24, 12, "516379", 2)
    p.text("CARD", w * 0.5, 95, 6.3, WHITE, 0.17, 0.99)
    p.box(13, 106, w - 26, 2, "46dbdb", 1)
    for x in (5, w - 5):
        for y in (6, h - 7):
            p.screw(x, y, 1.7)
    chips(p, w - 9, 84, 30, 1.6, 1, 3)


def hatch(p):
    w, h = p.w, p.h
    enamel(p, "4c5261", 5, True)
    p.box(5, 4, w - 10, h - 8, "172032", 6)
    p.box(11, 7, w - 22, h - 16, "708594", 4)
    p.box(12, 10, w - 24, h - 24, "2a3b4a", 4)
    p.box(17, 15, w - 34, h - 32, "475d72", 3)
    p.box(19, 18, w - 38, h - 40, "314759", 3)
    p.line(21, h - 21, w - 23, h - 21, 1.2, "93b2bb")
    p.text("PICK UP", w * 0.5, 23, 7.8, "e8e4d6", 0.16, 1.14, 0, 2.6)
    for x in (32, w - 32):
        p.poly([(x - 5, 30), (x, 24), (x + 5, 30)], GOLD)
    for x in (8, w - 8):
        p.screw(x, h * 0.5)
    chips(p, w - 12, h - 10, w - 22, 2, 2, 7)
    scuff(p, w * 0.62, h * 0.65, 22)


def parcel(p, x, y, w, h, n):
    c = ["dd995b", "ffdb87", "ab6953", "d9c199", "8dbacc"][n % 5]
    p.box(x, y - h, w, h, tone(c, -49), 1)
    p.box(x + 1, y - h + 1, w - 2, h - 3, c, 1)
    p.box(x + w * 0.43, y - h, w * 0.15, h - 2, "f9e7ac", 1, 0.69)
    p.box(x, y - h + 3, w, 1.4, "723f38", a=0.49)
    p.box(x + w * 0.62, y - h * 0.63, w * 0.29, h * 0.4, WHITE, 1)
    for i in range(3):
        p.box(x + w * 0.65, y - h * 0.58 + 2.2 * i, w * 0.2, 0.9, NAVY)
    for i in (4, 8):
        p.line(x + i, y - 5, x + i, y - 9, 1, "6b413b")
        p.poly([(x + i - 2, y - 8), (x + i, y - 11), (x + i + 2, y - 8)], "6b413b")


def basket(p, x, y, k):
    for row in range(2):
        for i in range(4 - row):
            a = x - 21 + 14 * i + row * 7
            b = y - 18 - 11 * row + p.rng.uniform(-3, 2)
            c = ["ed543b", "b8d94b", "ffad2c", "b45976"][k % 4]
            p.dot(a, b, 8, tone(c, -49))
            p.dot(a, b - 2, 7, c)
            p.dot(a - 2, b - 5, 2, WHITE, 0.8)
            p.path([(a - 1, b - 7), (a + 3, b - 10), (a + 6, b - 10)], 2.6, "47904e")
    for i in range(2):
        p.box(x - 30, y - 16 + i * 8, 60, 7, "d99b63", 1)
        p.line(x - 28, y - 15 + i * 8, x + 28, y - 15 + i * 8, 1, "f9cf86")
    for a in (x - 26, x + 24):
        p.box(a - 1, y - 18, 4, 18, "ffcd78")


def pendant(p, x, y):
    p.line(x, 0, x, y, 1.7, "201f36")
    p.box(x - 3, y - 8, 6, 10, "796249", 2)
    p.dot(x, y + 7, 7, "ffec9d")
    p.dot(x, y + 8, 4, "fffddc")
    p.poly([(x - 14, y + 7), (x - 6, y - 4), (x + 6, y - 4), (x + 14, y + 7)], "eb8951")
    p.poly([(x - 9, y + 5), (x - 5, y - 3), (x - 2, y - 3), (x - 5, y + 5)], "ffc866")
    p.line(x - 13, y + 7, x + 13, y + 7, 1.9, "fbd784")


def display(p, kind):
    """Show a different business through each window, with the center post kept clear."""
    w, h = p.w, p.h
    wall, top, bottom = {
        "Cafe": ("373248", "a86d52", "663437"),
        "Post": ("213451", "457498", "324365"),
        "Mint": ("21394f", "549792", "244d57"),
        "Soda": ("29354d", "699dbc", "305978"),
    }[kind]
    p.wash(wall, top, bottom)
    # Far shelves, the back counter and hanging lights form three separate planes.
    for x in range(0, w, 15):
        p.box(x, 21, 1.3, 194, NAVY, a=0.37)
    for x in (21, 198):
        p.box(x, 27, 139, 61, NAVY, 2, 0.49)
        for j in range(2):
            for i in range(11):
                ht = p.rng.uniform(10, 21)
                c = p.rng.choice(["827063", "d19f64", "ffcb78", "5697a2", "a69776"])
                p.box(x + 4 + i * 12, 55 + j * 26 - ht, 9, ht, c, 1, 0.68)
                p.box(x + 5 + i * 12, 49 + j * 26, 7, 2.4, WHITE, a=0.58)
            p.box(x, 55 + j * 26, 139, 3, "172e47")
    p.mix(wall, 0.28)
    if kind == "Cafe":
        for x, y in ((43, 24), (125, 15), (221, 29), (319, 21)):
            pendant(p, x, y)
        p.box(11, 77, w - 23, 138, "392f40", 5)
        p.box(14, 79, w - 29, 135, "6c524f", 4)
        for k in range(2):
            y = 134 + k * 62
            for i, x in enumerate((37, 91, 142, 217, 270, 322)):
                pastry(p, x, y - 2, 21 + (i % 2), [0, 3, 2, 1, 0, 3, 1, 2, 1, 2, 3, 1][i + 6 * k])
            p.box(9, y, w - 18, 13, "9d6552", 2)
            p.box(11, y, w - 22, 4, "ffdb9c", 1)
            p.box(14, y + 6, w - 28, 1.5, "ffe4bf")
            for i, x in enumerate((64, 137, 244, 312)):
                p.box(x - 14, y - 2, 28, 14, "fef3d8", 0.8)
                p.text(
                    ["2.50", "3.00", "2.00", "4.50"][(i + k) % 4], x, y + 2, 6, "9c4035", 0.17, 0.89
                )
        p.box(8, 76, w - 16, 4, "f1b067", 1)
        p.box(11, 80, w - 22, 1.7, "ffeba4")
        p.box(59, 42, 54, 25, "fbecbf", 9)
        p.text("BAKED", 86, 48, 7.8, "a83b2c", 0.23, 0.95)
        p.text("TODAY", 86, 59, 5, "743842", 0.17, 0.96)
    elif kind == "Post":
        p.box(87, 17, 188, 31, "faf6df", 3)
        p.text("PARCEL PICKUP", 181, 26, 12, "285883", 0.18, 0.91)
        p.box(29, 57, 130, 132, "29455d", 2)
        for j in range(5):
            for i in range(4):
                x, y = 34 + 30 * i, 62 + j * 24
                p.box(x, y, 28, 22, "93acae" if (i + j) % 5 != 1 else "d58956", 1)
                p.box(x + 6, y + 4, 15, 5, "f4f3db")
                p.box(x + 4, y + 13, 20, 3, "273f4c")
                p.dot(x + 24, y + 18, 1.3, "c5d4d8")
        for j in range(3):
            for i in range(3):
                parcel(p, 199 + i * 45, 102 + j * 41, 42, 30 + (3 * i + j) % 9, i + j)
            p.box(193, 102 + j * 41, 149, 4, "85b8c2")
        p.box(10, 187, w - 20, 32, "244269")
        p.box(10, 186, w - 20, 6, "b2d7dd")
        p.box(10, 201, w - 20, 3, "d05949")
    elif kind == "Mint":
        for x in (30, 133, 304):
            pendant(p, x, 16)
        for j in range(3):
            y = 101 + j * 48
            for i, x in enumerate((48, 124, 229, 306)):
                if j == 1:
                    basket(p, x, y, i)
                else:
                    for z in range(3):
                        drink(
                            p, x - 21 + z * 21, y, 31 + ((i + j) % 2) * 6, (i * 3 + j) % 8, j == 0
                        )
            p.box(13, y, w - 26, 9, "295059")
            p.box(14, y, w - 28, 4, "fad4a6")
            for i, x in enumerate((48, 124, 229, 306)):
                p.box(x - 11, y - 2, 22, 10, "fff1ae", 1)
                p.text(["2.50", "3.25", "4.00", "1.50"][i], x, y, 5, "a13c32", 0.21, 0.94)
    else:
        for x in (32, 197):
            p.box(x, 21, 131, 180, "153552", 5)
            p.box(x + 4, 26, 123, 169, "a4e1f1", 4)
            p.box(x + 6, 24, 119, 5, "fffee5", 2)
            for j in range(3):
                for i in range(5):
                    drink(
                        p,
                        x + 20 + 23 * i,
                        77 + j * 55,
                        38 - (6 if j == 1 else 0),
                        (i // 2 + 2 * j + x) % 8,
                        j != 1,
                    )
                p.box(x + 6, 77 + j * 55, 119, 7, "476087")
                p.box(x + 7, 78 + j * 55, 116, 1.6, "badeda")
        p.text("STAY COOL", w * 0.5, 203, 9, WHITE, 0.18, 1, 0, 4)
    glints(p, 0.22)
    rim(p, 2, 2, w - 4, h - 4, size=5)
    if kind == "Cafe":
        poster(p, "Cafe", 262, 22, 48, 64)
    elif kind == "Post":
        poster(p, "Post", 8, 120, 46, 64)
    elif kind == "Mint":
        poster(p, "Mint", 245, 14, 52, 68)
    else:
        poster(p, "Soda", 65, 114, 55, 77)
    p.dust(0.36)


def door(p, kind):
    w, h = p.w, p.h
    accent = {"Cafe": "c85432", "Post": "296694", "Mint": "0f7a73", "Soda": "bf3b48"}[kind]
    p.wash("142843", "355977", "5a92ab", "37688c")
    for x in (14, 118):
        p.box(x, 33, 60, 124, "20324b", a=0.45)
        for i in range(5):
            for j in range(4):
                off = p.rng.integers(8, 17)
                p.box(
                    x + j * 14 + 3,
                    53 + 22 * i - off,
                    10,
                    off,
                    p.rng.choice(["488997", "cc926e", "ada995"]),
                    a=0.54,
                )
            p.box(x, 53 + 22 * i, 60, 4, "233751")
        p.box(x + 4, 20, 54, 3, "fff1d8", 1, 0.56)
    p.box(0, 134, w, 39, "1b3444", a=0.65)
    p.box(0, 135, w, 3, "91bec4", a=0.85)
    p.box(0, 174, w, 34, "86a3aa", a=0.35)
    p.mix("2f6083", 0.23)
    glints(p, 0.24)
    for i in range(2):
        x = i * w * 0.5
        rim(p, x + 1, 2, w * 0.5 - 3, h - 5, "17243a", "9fbec7", 6)
        p.box(x + 5, 193, w * 0.5 - 11, 27, "304157", 1)
        p.box(x + 6, 88, w * 0.5 - 13, 5, WHITE, a=0.65)
        p.box(x + 6, 93, w * 0.5 - 13, 3, accent)
        for j in range(7):
            p.dot(x + 11 + 12 * j, 90.5, 1.6, accent)
    # Two brushed door pulls with escutcheons, and a small hanging sign.
    for x in (83, 117):
        for y in (102, 151):
            p.box(x - 6, y - 5, 13, 10, NAVY, 3)
            p.box(x - 5, y - 5, 10, 8, "a1b5b9", 3)
        p.line(x + 1, 103, x + 1, 151, 8, "172b43")
        p.line(x, 102, x, 151, 6, "7c9faf")
        p.line(x - 1.2, 102, x - 1.2, 149, 2.4, "fff5e5")
        p.dot(x, 163, 3.3, "172d41")
        p.dot(x, 162, 1.9, "d9d7bb")
        p.line(x, 161, x, 163, 1, NAVY)
    p.path([(29, 59), (51, 40), (69, 59)], 1.1, "ddbd8a")
    p.screw(51, 40)
    p.box(22, 56, 57, 24, NAVY, 2)
    p.box(21, 54, 57, 24, WHITE, 2)
    p.box(23, 56, 53, 20, accent, 1)
    p.text("OPEN", 49, 61, 10, WHITE, 0.18, 1.02, 0.05)
    emblem(p, kind, 148, 57, 20)
    p.box(135, 115, 38, 34, "ece4ca", 1)
    p.box(137, 117, 34, 9, accent)
    p.text("HOURS", 154, 119, 4.8, WHITE, 0.2, 0.97)
    p.text(
        {"Post": "9-5", "Mint": "7-9", "Cafe": "8-6", "Soda": "9-9"}[kind],
        154,
        130,
        7.5,
        NAVY,
        0.17,
        0.96,
    )
    p.text("MON-SAT" if kind in ("Cafe", "Post") else "DAILY", 154, 141, 3.9, NAVY, 0.17, 1)
    for i, c in enumerate(["3879af", "df5245", "f9c44d"]):
        p.box(16 + i * 14, 172, 12, 9, c, 1)
        p.box(17 + i * 14, 174, 8, 1.6, WHITE)
    p.dust(0.38)


def upper(p, k):
    w, h = p.w, p.h
    p.wash("2d486c", "5287a9", "85c4d4", "446e94")
    for x in (16, 98, 162):
        p.box(x, 17, 35, 2.3, "a9cdd4")
    for i in range(7):
        ht = p.rng.integers(16, 66)
        p.box(i * w / 7, h - ht, w / 7, ht, "4d73a3", a=0.56)
        p.box(i * w / 7 + 3, h - ht + 3, 15, 2, "cae5d8", a=0.43)
    if k == 0:
        for x in (9, 158):
            p.box(x, 9, 54, h - 15, "b1c4c9")
            for i in range(6):
                p.box(x + i * 9, 10, 4, h - 18, "7596ad", 2)
            p.box(x, h * 0.56, 51, 4, "ecd0a5")
    elif k == 1:
        for y in range(9, 72, 5):
            p.box(6, y, w - 12, 3, "adbdc4")
            p.box(6, y + 3, w - 12, 1, "263f60")
        for x in (23, w - 30):
            p.box(x, 9, 2, 62, "69889b")
    elif k == 2:
        for x in (31, 57, 171):
            for i in range(6):
                a = math.pi * i / 6
                p.line(x, 113, x + 19 * math.cos(a), 113 - 21 * math.sin(a), 4, "387076")
            p.box(x - 9, 112, 18, 16, "d79062", 2)
        p.box(10, 128, w - 20, 6, "273755")
    elif k == 3:
        # A reading nook. Keep the furniture behind the glass and the mullions.
        for x in (11, 81):
            p.box(x, 109, 57, 20, "344f69")
            p.box(x, 110, 57, 3, "799294")
            for j in range(6):
                book = ("bf7664", "6d9693", "dab277", "567190", "929ab1")[j % 5]
                height = p.rng.integers(13, 26)
                p.box(x + 4 + 7 * j, 109 - height, 6, height, book, 1)
                p.box(x + 5 + 7 * j, 104, 4, 1.5, "dcd6b8")
        p.box(149, 111, 59, 18, "48657a")
        p.box(175, 84, 4, 28, "475773")
        p.oval(177, 110, 14, 3, "2d465c")
        p.oval(177, 88, 10, 5, "e8c387")
        p.poly([(168, 68), (186, 68), (195, 87), (158, 87)], "df9977")
        p.box(159, 85, 35, 3, "f8da9c")
    else:
        # A single curtain at half draw and laundry hung on an indoor rail.
        p.line(12, 55, 202, 55, 2, "354b69")
        for x, c in [(36, "91bfa6"), (96, "e8dcc5"), (127, "cd9083")]:
            p.path([(x, 55), (x, 60), (x - 9, 66), (x + 9, 66), (x, 60)], 1.7, "324c64")
            p.poly(
                [
                    (x - 11, 65),
                    (x + 11, 65),
                    (x + 16, 76),
                    (x + 10, 79),
                    (x + 9, 75),
                    (x + 9, 102),
                    (x - 9, 102),
                    (x - 9, 75),
                    (x - 10, 79),
                    (x - 16, 76),
                ],
                c,
            )
            p.arc(x, 65, 5, 4, 0, 180, 1.8, "6588a0")
            p.box(x - 8, 98, 16, 1.9, "f4e7cc", a=0.72)
        for j in range(7):
            x = 160 + 7 * j
            p.box(x, 9, 8, 119, "99b8c6", 2)
            p.box(x + 2, 9, 4, 119, "ccdcda", 1)
        p.box(160, 81, 49, 4, "dda37a")
    glints(p, 0.27)
    rim(p, 2, 2, w - 4, h - 4, size=5)
    for x in (w * 0.333, w * 0.666):
        p.box(x - 3, 5, 7, h - 10, "344961")
        p.box(x - 2, 5, 4.6, h - 10, "d6e2e5")
    p.box(5, 39, w - 10, 5, "365570")
    p.box(6, 40, w - 12, 3, "deeeee")


def glass(p, name):
    w, h = p.w, p.h
    if name.startswith("Hotel"):
        upper(p, int(name[-1]))
        return
    p.wash("162e52", "33678a", "73bacc", "86cbe0", "395b80")
    if name in ("Windshield", "RearGlass", "Cab"):
        p.box(4, 9, w - 8, h * 0.63, "457290", 3)
        head = [0.258, 0.73] if name != "Cab" else [0.58]
        for u in head:
            x = w * u
            p.box(x - 32, h * 0.464, 64, h * 0.46, "284769", 11)
            p.box(x - 29, h * 0.482, 58, h * 0.46, "345478", 9)
            p.box(x - 17, h * 0.30, 34, 28, "1a3556", 7)
            p.box(x - 17, h * 0.31, 32, 20, "375e7a", 6)
            p.line(x - 10, h * 0.333, x + 8, h * 0.333, 1.45, "61839a")
        if name == "Windshield":
            p.arc(w * 0.246, h * 0.842, 28, 21, 176, 380, 6, "13233d")
            p.path(
                [(w * 0.23, h * 0.86), (w * 0.244, h * 0.77), (w * 0.308, h * 0.749)], 6, "182e49"
            )
            p.box(w * 0.47, 0, 7, 22, NAVY)
            p.box(w * 0.395, 16, 44, 12, "162f4c", 4)
            p.box(w * 0.397, 16, 40, 2, "5d82a1", 1)
            p.line(w * 0.49, 26, w * 0.49, 48, 1, "efd7ab")
            p.star(w * 0.49, 48, 7, "fad279")
        if name == "RearGlass":
            for yy in range(18, h - 12, 12):
                p.box(7, yy, w - 14, 0.9, "15345c", a=0.65)
        p.box(0, h * 0.794, w, h * 0.21, "152442")
        p.box(0, h * 0.784, w, 3, "8eabb1")
        p.box(0, h * 0.86, w, 2, "325a7b")
        p.dot(w - 21, 19, 6, "f9c450")
        p.dot(w - 21, 19, 4, "67adca")
    elif name in ("Transom", "Skyline", "Cabin"):
        step = {"Transom": 55, "Skyline": 32, "Cabin": 60}[name]
        for x in range(12, w, step):
            p.box(x, 9, step * 0.55, h * 0.05, "b9dbea", a=0.83)
            p.box(x - 4, h * 0.56, step * 0.72, h * 0.4, "416995", a=0.69)
        for x in range(0, w, step):
            p.box(x, 0, 5, h, "2e465f")
            p.box(x + 1, 0, 2, h, "d5dee2")
        p.box(0, h * 0.61, w, 2, "7cb1c5")
    elif name == "RailGlass":
        p.wash("7eafbd", "98cad3", "6a96ab")
        for x in (8, w * 0.45, w * 0.5 + 8, w - 15):
            for y in (8, h - 10):
                p.screw(x, y, 1.7)
    else:
        p.box(w * 0.24, h * 0.22, w * 0.69, h * 0.51, "426e94", 5)
        p.box(4, h * 0.32, w * 0.29, h * 0.41, "30567e", 5)
        p.box(0, h * 0.78, w, h * 0.24, "1e4666")
    glints(p, 0.30)
    rim(p, 1, 1, w - 2, h - 2, "142643", "9eb6c1", 4.3 if h > 96 else 2.7)


def van(p, name):
    w, h = p.w, p.h
    enamel(p, "ffb945", 2, True)
    if name in ("VanSide", "VanFar"):
        # Align the cab door with the driver. The lettering must read on both sides.
        p.box(0, 5, w, 6, WHITE)
        p.box(0, 12, w, 2, "b94839")
        p.box(0, 76, w, 17, "ce702f")
        p.box(0, 80, w, 3, GOLD)
        for x in (73, 212, 329, 455):
            p.line(x, 0, x, 88, 2, "824a40")
            p.line(x + 2, 0, x + 2, 88, 1.5, "ffde8d")
        for x in (17, 513):
            p.box(x - 14, 18, 25, 8, "662d35", 3)
            p.box(x - 12, 19, 21, 6, "f6753c", 2)
            p.line(x - 11, 20, x + 4, 20, 1.5, WHITE)
        for x in (99, 431):
            p.arc(x, 88, 62, 58, 180, 360, 6, "b96535")
            p.arc(x, 88, 63, 60, 180, 360, 2, "fff4cb")
            p.oval(x, 89, 54, 52, "4c3942")
            p.box(x - 53, 84, 106, 20, "43323d")
        p.box(157, 23, 46, 19, "ac5234", 7)
        p.box(159, 25, 42, 15, "d27435", 6)
        p.line(163, 30, 197, 30, 4, "fcebcb")
        for x in range(339, 365, 6):
            p.box(x, 18, 3, 14, "9c5032", 1)
        scuff(p, 343, 75, 23)
        scuff(p, 28, 57, 21)
        if name == "VanFar":
            p.data[:] = p.data[:, ::-1].copy()
        emblem(p, "Cafe", 264, 44, 27)
        p.box(221, 71, 89, 19, "8e3e33", 6)
        p.text("SALT CAFE", 265, 76, 8.3, WHITE, 0.2, 1)
        for x in (222, 304):
            p.star(x, 47, 7, WHITE)
    elif name == "VanRear":
        # Leave space for two raised lamps and the license plate below the latch.
        p.box(0, 5, w, 6, WHITE)
        p.line(0, 14, w, 14, 1.6, "af5734")
        p.path([(65, 0), (65, 60), (71, 67), (169, 67), (175, 60), (175, 0)], 2, "934533")
        p.path([(68, 0), (68, 59), (72, 64), (168, 64), (172, 59), (172, 0)], 1.25, "ffd682")
        for x in (65, 175):
            for y in (18, 49):
                p.box(x - 8, y, 16, 8, "8c553d", 2)
                p.box(x - 7, y, 14, 6, "f2b663", 2)
                p.line(x, y + 1, x, y + 6, 2, "ad613d")
                for off in (-4, 4):
                    p.screw(x + off, y + 3, 1.3)
        p.box(95, 24, 50, 18, "ab633c", 7)
        p.box(97, 25, 46, 14, NAVY, 6)
        p.box(99, 26, 42, 6, "d0dada", 3)
        p.box(100, 26, 40, 2, WHITE, 1)
        p.dot(151, 32, 5, "9d5b43")
        p.dot(151, 32, 4, "dfe4d9")
        p.box(150, 29, 2, 6, NAVY, 1)
        p.box(80, 45, 80, 5, "eb8837", 2)
        p.box(81, 49, 78, 2, "ffdb81", 1)
        for x in (21, 219):
            p.box(x - 9, 57, 18, 6, "904140", 2)
            p.box(x - 8, 58, 16, 3, "ed4c36", 2)
            p.box(x - 6, 58, 7, 1, "ffcd9a")
        scuff(p, 103, 41, 13)
        chips(p, 169, 65, 98, 1.8, 2, 2)
    elif name == "MirrorCase":
        p.wash("30485e", "557384", "344962", "233649")
        rim(p, 1, 1, w - 2, h - 2, "182c45", "53607a", 3)
        p.box(8, 24, w - 16, 9, "172e4b", 4)
        p.box(10, 25, w - 20, 6, "f6a94a", 3)
        p.box(12, 26, w - 26, 2, "ffe3a4", 1)
    elif name == "Mirror":
        p.wash("74a9c3", "afd5dc", "7e9fa8", "526e87")
        for x in (4, 19, 33, 45):
            p.box(x, 16 + x % 10, 13, 16, "608199")
        p.line(5, 35, w - 5, 32, 2, "e3e0c2")
        glints(p, 0.43)
        rim(p, 1, 1, w - 2, h - 2, "1b2d45", "a3b7bf", 4)
    elif name == "VanEnd":
        p.box(0, 6, w, 5, WHITE)
        p.line(0, 15, w, 15, 1.4, "af5734")
        p.box(w * 0.296, 26, w * 0.407, 36, NAVY, 8)
        for j in range(4):
            p.box(w * 0.325, 29 + 7 * j, w * 0.352, 3, "7c8491", 1)
        p.oval(w * 0.5, 28, 14, 9, "16364b")
        p.oval(w * 0.5, 27, 12, 7, WHITE)
        p.path([(w * 0.5 - 7, 28), (w * 0.5, 24), (w * 0.5 + 7, 28)], 2.6, "107780")
        for x in (w * 0.079, w * 0.92):
            p.dot(x, 74, 8, NAVY)
            p.dot(x, 74, 6, "e7e8db")
            p.dot(x - 1, 72, 3, GOLD)
    elif name == "Plate":
        p.fill("f3edcd")
        rim(p, 1, 1, w - 2, h - 2, "244951", "eeebd2", 2.3)
        p.text("SQ 24", w * 0.5, 8, 12, "254157", 0.19, 0.93)
        for x in (7, w - 7):
            p.screw(x, 6, 1.2)
    elif name in ("Tail", "Beam", "TailRight", "BeamRight"):
        p.wash(
            *(
                ["ffb680", "f44845", "b1393d"]
                if name.startswith("Tail")
                else ["e9fffa", "ffecb1", "c7b7ae"]
            )
        )
        for x in range(6, w, 4):
            p.box(x, 3, 2, h - 6, WHITE, a=0.36)
        p.box(6, 6, 10, h - 12, "f98c39", 2)
        p.box(8, 8, 6, 4, GOLD, 1)
        rim(p, 1, 1, w - 2, h - 2, size=3)
        if name.endswith("Right"):
            p.data[:] = p.data[:, ::-1].copy()
    elif name == "Roof":
        for y in (18, 37, 56, 75, 94):
            p.box(9, y, w - 18, 6, "b47244", 3, 0.74)
            p.box(11, y, w - 22, 4, "ffcd6d", 2)
            p.box(12, y, w - 24, 1.4, "fff4d6", 1)
    elif name == "Hub":
        x, y = w * 0.5, h * 0.5
        p.wash("f3f1e0", "b6bcc4", "e7ece6", along=np.hypot(p.u - 0.5, p.v - 0.5) * 2)
        for i in range(8):
            a = i * math.pi / 4
            p.dot(x + 31 * math.cos(a), y + 31 * math.sin(a), 6, "81909c")
            p.dot(x + 31 * math.cos(a), y + 31 * math.sin(a) - 0.7, 5, "384157")
            p.screw(x + 22 * math.cos(a + 0.19), y + 22 * math.sin(a + 0.19), 2)
        p.arc(x, y, 40, 40, 0, 360, 2.5, "5e788b")
        p.arc(x, y, 43, 43, 0, 360, 3, "e0e6e4")
    elif name == "Tire":
        p.wash("1d2534", "37374a", "232636", "424154", "1d243b")
        for x in range(0, w + 1, 16):
            p.path([(x - 6, 0), (x, 14), (x + 5, 16), (x, 21), (x - 6, 28)], 2, "111b30")
        p.dust(0.92)


def board(p, market):
    w, h = p.w, p.h
    p.wash("1a3843", "275254", "193747")
    p.dust(1.14)
    p.box(3, 2, w - 6, h - 5, "c78553", 4)
    p.box(5, 5, w - 10, h - 10, "edb167", 2)
    p.box(10, 10, w - 20, h - 20, "613b33", 2)
    p.box(12, 13, w - 24, h - 25, "215157", 2)
    p.data += (p.grain(3, 19, 4) + p.grain(2))[..., None]
    for x in (7, w - 8):
        for y in (8, h - 8):
            p.screw(x, y, 2)
    p.text("FRESH" if market else "MENU", 80, 25, 17, WHITE, 0.18, 1.12, 0.12)
    for x in (26, 134):
        p.star(x, 31, 7, GOLD)
    p.path([(31, 49), (52, 51), (125, 47)], 2, "f7b565")
    if market:
        basket(p, 56, 99, 1)
        basket(p, 106, 99, 0)
    else:
        pastry(p, 53, 100, 19, 0)
        pastry(p, 104, 100, 21, 2)
    for i, (item, price) in enumerate(
        [("APPLES", "2.50"), ("GRAPES", "4.00"), ("JUICE", "2.25")]
        if market
        else [("CAKE", "2.50"), ("BUN", "3.00"), ("COFFEE", "2.00")]
    ):
        y = 113 + 22 * i
        p.dot(26, y + 5, 2.6, "ffbe6e")
        p.text(item, 59, y, 9, WHITE, 0.148, 0.95, 0.09)
        p.text(price, 116, y, 9, "ffdb8a", 0.16, 0.99, 0.14)
        p.line(27, y + 15, 132, y + 15, 0.86, "95c2b2", 0.76)
    p.text("TODAY ONLY", 80, 185, 8, "94e4bf", 0.15, 0.99, 0.11)
    p.path([(45, 200), (86, 198), (114, 199), (104, 203)], 1.35, GOLD)
    scuff(p, 32, 218, 18)


def transit(p, route):
    w, h = p.w, p.h
    enamel(p, "f9f5e7", 2)
    if route:
        p.box(6, 6, w - 12, 75, "125ba2", 3)
        p.box(13, 15, 57, 56, WHITE, 8)
        p.box(19, 21, 45, 31, "215785", 6)
        p.box(24, 26, 35, 4, GOLD)
        p.box(39, 26, 3, 26, WHITE)
        for x in (25, 56):
            p.box(x - 4, 63, 9, 10, "224368", 3)
            p.dot(x, 57, 3.4, "236ea4")
        p.text("02", 114, 22, 40, WHITE, 0.18, 0.97)
        p.text("PORT", w / 2, 92, 24, "125085", 0.2, 1.19)
        p.text("SUNNY QUAY", w / 2, 126, 8, "367481", 0.18, 1, 0, 3.1)
        p.box(17, 156, w - 34, 4, "126b8d", 2)
        for i in range(5):
            x = 20 + 32 * i
            p.dot(x, 158, 7, "246090")
            p.dot(x, 158, 4, WHITE)
        p.dot(52, 158, 10, "e95443")
        p.dot(52, 158, 5, WHITE)
        p.poly([(45, 140), (59, 140), (52, 148)], "cc4932")
        p.text("MARKET TO PIER", w / 2, 177, 7.5, "325578", 0.18, 1)
    else:
        p.box(4, 4, w - 8, 27, "1e4f8b", 1)
        p.text("DEPARTURES", w / 2, 13, 9, WHITE, 0.17, 1)
        for j in range(9):
            y = 38 + j * 14
            c = "df5a49" if j < 3 else "1b7484"
            p.box(9, y, 24, 13, c)
            p.text(str(8 + j).zfill(2), 21, y + 3, 6, WHITE, 0.16, 0.97)
            for i in range(3):
                p.text(str(i * 20 + 5).zfill(2), 48 + i * 25, y + 3, 6, NAVY, 0.16, 0.98)
            p.box(34, y + 12, w - 42, 1, "a7b9ba")
        p.text("WEEKDAYS", w / 2, 170, 6.5, "1a6c88")
    rim(p, 1, 1, w - 2, h - 2, size=3)
    for x in (7, w - 7):
        for y in (7, h - 7):
            p.screw(x, y, 1.8)
    chips(p, w - 2, 0, h, 2, 1, 2)


def beacon_door(p):
    w, h = p.w, p.h
    enamel(p, "236181", 3, True)
    rim(p, 2, 2, w - 4, h - 4, size=6)
    for x in range(13, w - 8, 12):
        p.box(x, 9, 2, h - 18, NAVY)
        p.box(x + 1, 9, 1, h - 18, "72acbe")
    for y in (16, h - 23):
        p.box(9, y, w - 18, 9, "192c44")
        for x in (13, w - 13):
            p.screw(x, y + 4)
    p.dot(w * 0.5, 49, 20, NAVY)
    p.dot(w * 0.5, 49, 18, GOLD)
    p.dot(w * 0.5, 49, 15, "223d5a")
    p.arc(w * 0.5, 49, 12, 12, 193, 263, 4, "7ccce5")
    p.box(w - 24, 75, 10, 26, NAVY, 2)
    p.line(w - 19, 82, w - 33, 82, 4, GOLD)
    p.text("07", w * 0.5, 103, 11, WHITE, 0.19)
