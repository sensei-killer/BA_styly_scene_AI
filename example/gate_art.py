"""Original Coral Gate artwork. The same brush and mesh helpers serve Sunny Quay."""
from pathlib import Path

import numpy as np

from brush import Canvas
from kit import Mesh, image_material
from paint import png

INK, STEEL, IVORY = "243349", "596D90", "FFFDF5"
BLUE, CORAL, GOLD = "398BD6", "E45E50", "F5B55C"
RNG = np.random.default_rng(418)


def cabinet():
    c = Canvas(256, 512, RNG)
    c.wash("F3FBFD", "D2E4F5", "ACC2D6")
    c.box(0, 0, 256, 54, BLUE)
    c.box(0, 50, 256, 4, IVORY)
    c.text("TICKETS", 131, 13, 23, IVORY, 0.14, 0.89)
    c.box(16, 72, 224, 144, STEEL, 11)
    c.box(16, 69, 224, 144, INK, 11)
    c.box(25, 78, 206, 126, "82D9EF", 6)
    c.poly([(25, 78), (160, 78), (91, 204), (25, 204)], "BAF2FF", 0.51)
    c.text("CORAL LINE", 124, 91, 14, "15548A", 0.13, 0.84)
    for i, key in enumerate((BLUE, "209A9A", CORAL)):
        y = 121 + i * 29
        c.box(39, y, 112, 4, key, 2)
        for x in range(39, 151, 26):
            c.dot(x, y + 2, 5, key)
            c.dot(x, y + 2, 2, IVORY)
        c.box(171, y - 6, 45, 17, key, 4)
        c.text(["120", "230", "360"][i], 193, y - 2, 8, IVORY)
    c.box(17, 231, 222, 84, "8AA6BF", 8)
    c.box(18, 229, 220, 82, IVORY, 8)
    c.box(31, 242, 95, 10, INK, 3)
    c.box(31, 251, 95, 3, "94A7BF")
    c.text("INSERT", 79, 265, 11, STEEL, 0.15)
    c.dot(194, 269, 29, INK)
    c.dot(194, 269, 25, "57A4D5")
    for r in (5, 11, 17):
        c.arc(188, 269, r, r, -44, 44, 2.5, IVORY)
    c.box(36, 339, 184, 55, STEEL, 6)
    c.box(38, 341, 180, 46, INK, 5)
    c.box(51, 358, 154, 24, "94A7BF", 3)
    c.box(62, 362, 132, 21, IVORY, 2)
    c.box(72, 367, 65, 3, "7EA8CE")
    c.box(72, 373, 110, 3, "A1C9DF")
    c.box(0, 465, 256, 47, STEEL)
    c.box(0, 465, 256, 4, "94A7BF")
    c.box(0, 500, 256, 12, INK)
    for x in (11, 245):
        for y in (63, 448):
            c.screw(x, y, 2.5)
    for _ in range(29):
        x, y = RNG.uniform(2, 240), RNG.uniform(470, 498)
        c.line(x, y, x + RNG.uniform(2, 11), y - 2, 1.1, "F5F6E7", 0.32)
    c.dust(0.22)
    # A printed maintenance tab provides an exact, asymmetric color witness.
    c.box(35, 413, 74, 28, "F18A48", 3)
    c.text("SERVICE", 169, 421, 11, STEEL)
    return c.finish()


def side():
    c = Canvas(192, 512, RNG)
    c.wash("E0E9F6", "BCD1E1", "9DAEC8")
    c.box(0, 0, 192, 52, BLUE)
    c.box(0, 49, 192, 5, IVORY)
    c.box(17, 78, 158, 357, INK, 7)
    c.box(19, 80, 154, 354, "C5D7E3", 6)
    for y in range(100, 169, 10):
        c.box(37, y + 2, 116, 5, IVORY, 2)
        c.box(37, y, 116, 5, STEEL, 2)
    for y in (188, 391):
        for x in (34, 157):
            c.screw(x, y, 3.1)
    c.box(38, 272, 92, 42, IVORY, 3)
    c.text("G 07", 82, 280, 14, INK)
    for x in range(46, 119, 4):
        c.box(x, 300, RNG.uniform(1, 3), 9, INK)
    c.box(0, 465, 192, 47, STEEL)
    c.box(0, 500, 192, 12, INK)
    c.dust(0.26)
    return c.finish()


def board():
    c = Canvas(944, 128, RNG)
    c.wash("3164A4", "1E467A", "233554")
    c.box(0, 0, 944, 4, "8DC8DD")
    c.box(0, 116, 944, 8, CORAL)
    c.box(26, 15, 89, 87, IVORY, 13)
    c.text("04", 71, 40, 36, "15548A", 0.14, 0.82)
    c.text("CORAL QUAY", 416, 24, 48, IVORY, 0.14, 0.88)
    c.text("LOCAL  /  EAST PIER", 411, 86, 13, "9AEBFC", 0.13, 0.86, spacing=4.5)
    c.dot(834, 56, 40, BLUE)
    c.path([(814, 56), (834, 36), (854, 56)], 8, IVORY)
    c.line(834, 40, 834, 77, 8, IVORY)
    for x in (10, 934):
        for y in (10, 100):
            c.screw(x, y, 3)
    c.dust(0.22)
    return c.finish()


def paving():
    c = Canvas(496, 496, RNG)
    c.fill("8796B2")
    for x in range(0, 496, 62):
        for y in range(0, 496, 62):
            c.box(x + 1, y + 1, 60, 60, IVORY, 2)
            c.box(x + 1, y + 2, 60, 59, RNG.choice(["C6D3E1", "D5DFE8", "D1DEEA"]), 2)
    for x in (139, 351):
        c.box(x, 12, 6, 472, "F6F5DE")
    for x in range(170, 331, 27):
        c.box(x, 334, 25, 30, GOLD, 1)
        for offset in (5, 12, 19):
            c.line(x + offset, 340, x + offset, 357, 3.4, "FFE9A1")
    for y in (134, 298):
        c.path([(229, y), (248, y - 17), (267, y)], 6, IVORY)
    c.dust(0.42)
    return c.finish()


def atlas(folder):
    from texture_paint import filter_chart

    art = np.zeros((512, 512, 3), np.uint8)
    charts = {}

    def place(key, x, y, rgba):
        h, w = rgba.shape[:2]
        art[y - 4 : y + h + 4, x - 4 : x + w + 4] = np.pad(
            rgba, ((4, 4), (4, 4), (0, 0)), mode="edge"
        )
        charts[key] = (x, y, w, h)

    place("ticket", 8, 8, filter_chart(cabinet(), 84, 176))
    place("side", 8, 200, filter_chart(side(), 64, 176))
    place("paving", 104, 8, filter_chart(paving(), 400, 400))
    place("board", 8, 420, filter_chart(board(), 352, 48))
    for i, key in enumerate((INK, STEEL, IVORY, "94A7BF", "E0E9F6", BLUE)):
        place(key, 8 + 24 * i, 484, np.full((8, 8, 3), list(bytes.fromhex(key)), np.uint8))
    folder.mkdir()
    path = Path(folder) / "CoralGate.png"
    png(path, art)
    image_material("M_Coral", path)
    return charts


def case(charts, name, w, d, h, b, front, side, top, edge):
    """One closed chamfered shell. The flat panels have their own painted regions."""
    mesh = Mesh()
    x, y = w / 2, d / 2
    ring = [
        (-x + b, -y),
        (x - b, -y),
        (x, -y + b),
        (x, y - b),
        (x - b, y),
        (-x + b, y),
        (-x, y - b),
        (-x, -y + b),
    ]

    def emit(coords, key, uv):
        a, bp, dx, dy = charts[key]
        mesh.face(
            coords,
            key,
            uvs=[
                ((a + 0.5 + u * (dx - 1)) / 512, 1 - (bp + 0.5 + (1 - v) * (dy - 1)) / 512)
                for u, v in uv
            ],
        )

    for i in range(8):
        p, q = ring[i], ring[(i + 1) % 8]
        key = front if i == 0 else side if i % 2 == 0 else edge
        if i == 4 and front == "board":
            key = front
        emit([(*p, 0), (*q, 0), (*q, h), (*p, h)], key, [(0, 0), (1, 0), (1, 1), (0, 1)])
    for z, cap, color in ((h, ring, top), (0, list(reversed(ring)), INK)):
        emit([(u, v, z) for u, v in cap], color, [(0.5 + u / w, 0.5 + v / d) for u, v in cap])
    return mesh.make(name, "M_Coral")
