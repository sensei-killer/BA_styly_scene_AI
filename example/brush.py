"""Small sRGB brush library for the original, UV-aligned artwork.

A drawing lives in its own design coordinates. Clip every brush to its cell,
then filter the cell before extending its border into the atlas gutter.
"""
from functools import lru_cache
import math
import numpy as np


@lru_cache(None)
def ink(code):
    return np.array(list(bytes.fromhex(code)), dtype=np.float32)


def tone(c, offset):
    return np.clip((ink(c) if isinstance(c, str) else c) + offset, 0, 255)


# Strokes lie on a four by six grid. A space lifts the pen.
LETTERS = {
    "A": "062046 1434",
    "B": "06003041422303 2344453606",
    "C": "4130100105163645",
    "D": "06002041452606",
    "E": "40000646 0333",
    "F": "060040 0333",
    "G": "41301001051636454323",
    "H": "0006 4046 0343",
    "I": "0040 2026 0646",
    "J": "004045361605",
    "K": "0006 400346",
    "L": "000646",
    "M": "0600234046",
    "N": "06004640",
    "O": "103041453616050110",
    "P": "06003041423303",
    "Q": "103041453616050110 2446",
    "R": "06003041423303 2346",
    "S": "413010010213334445361605",
    "T": "0040 2026",
    "U": "000516364540",
    "V": "002640",
    "W": "0006234640",
    "X": "0046 4006",
    "Y": "002340 2326",
    "Z": "00400646",
    "0": "103041453616050110 0541",
    "1": "022026 0646",
    "2": "01103041420646",
    "3": "0010304142233344453606",
    "4": "3036 300444",
    "5": "4000033344453606",
    "6": "403010010516364544331303",
    "7": "004016",
    "8": "103041423313020110 1304051636454433",
    "9": "4303130201103041453606",
    "-": "0343",
    ".": "1516",
    "+": "0343 2125",
    "/": "0640",
    ":": "2122 2425",
    " ": "",
    "'": "2021",
    "!": "2023 2526",
}


class Canvas:
    """Use top-left pixel coordinates. Polygon edges and line caps are antialiased."""

    def __init__(self, width, height, rng):
        self.w, self.h = width, height
        self.rng = rng
        self.data = np.zeros((height, width, 3), np.float32)
        self.y, self.x = np.mgrid[:height, :width].astype(np.float32) + 0.5
        self.u, self.v = self.x / width, self.y / height

    def fill(self, c):
        self.data[:] = ink(c) if isinstance(c, str) else c

    def mix(self, c, factor):
        color = ink(c) if isinstance(c, str) else c
        self.data += (color - self.data) * np.clip(factor, 0.0, 1.0)[..., None]

    def wash(self, *colors, along=None):
        t = np.clip(self.v if along is None else along, 0, 1) * (len(colors) - 1)
        i = np.minimum(t.astype(int), len(colors) - 2)
        palette = np.array([ink(c) if isinstance(c, str) else c for c in colors])
        self.data[:] = palette[i] + (palette[i + 1] - palette[i]) * (t - i)[..., None]

    def grain(self, strength=1.0, size=1, ysize=None):
        """Broken color on a chosen scale. Elongate the brush for brushed metal or grain."""
        if size == 1 and ysize is None:
            return self.rng.standard_normal((self.h, self.w), dtype=np.float32) * strength
        ysize = ysize or size
        a = np.arange(self.w) / size
        b = np.arange(self.h) / ysize
        i, j = a.astype(int), b.astype(int)
        m = self.rng.standard_normal((j[-1] + 2, i[-1] + 2), dtype=np.float32)
        s, t = a - i, b - j
        u = m[:, i] * (1 - s) + m[:, i + 1] * s
        return (u[j] + (u[j + 1] - u[j]) * t[:, None]) * strength

    def dust(self, strength=1):
        self.data += ((self.grain(1.25) + self.grain(2.1, 6) + self.grain(3.7, 32)) * strength)[
            ..., None
        ]

    def patch(self, x1, y1, x2, y2):
        i, j = max(0, math.floor(x1 - 1)), max(0, math.floor(y1 - 1))
        k, l = min(self.w, math.ceil(x2 + 1)), min(self.h, math.ceil(y2 + 1))
        if k <= i or l <= j:
            return None
        return self.x[j:l, i:k], self.y[j:l, i:k], self.data[j:l, i:k]

    @staticmethod
    def dab(buf, c, a):
        val = ink(c) if isinstance(c, str) else c
        buf += (val - buf) * np.clip(a, 0, 1)[..., None]

    def box(self, x, y, w, h, c, r=0, a=1):
        region = self.patch(x, y, x + w, y + h)
        if region is None or min(w, h) <= 0:
            return
        u, v, buf = region
        r = min(r, w / 2, h / 2)
        p = np.abs(u - (x + w * 0.5)) - w * 0.5 + r
        q = np.abs(v - (y + h * 0.5)) - h * 0.5 + r
        d = np.maximum(p, q)
        if r:
            d = np.minimum(d, 0) + np.hypot(np.maximum(p, 0), np.maximum(q, 0)) - r
        self.dab(buf, c, np.clip(0.5 - d, 0, 1) * a)

    def oval(self, x, y, rx, ry, c, a=1):
        region = self.patch(x - rx, y - ry, x + rx, y + ry)
        if region is None or min(rx, ry) <= 0:
            return
        u, v, buf = region
        d = np.hypot((u - x) / rx, (v - y) / ry)
        self.dab(buf, c, np.clip((1.0 - d) * min(rx, ry) + 0.5, 0, 1) * a)

    def dot(self, x, y, r, c, a=1):
        self.oval(x, y, r, r, c, a)

    def line(self, x1, y1, x2, y2, w, c, a=1):
        r = w / 2
        region = self.patch(min(x1, x2) - r, min(y1, y2) - r, max(x1, x2) + r, max(y1, y2) + r)
        if region is None:
            return
        x, y, buf = region
        dx, dy = x2 - x1, y2 - y1
        u, v = x - x1, y - y1
        t = np.clip((u * dx + v * dy) / max(dx * dx + dy * dy, 0.00001), 0, 1)
        d = np.hypot(u - t * dx, v - t * dy)
        self.dab(buf, c, np.clip(r + 0.5 - d, 0, 1) * a)

    def path(self, points, w, c, a=1):
        for p, q in zip(points, points[1:]):
            self.line(*p, *q, w, c, a)

    def poly(self, points, c, a=1):
        px, py = zip(*points)
        region = self.patch(min(px), min(py), max(px), max(py))
        if region is None:
            return
        x, y, buf = region
        hit = np.zeros(x.shape, bool)
        for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
            if y1 != y2:
                hit ^= ((y > y1) != (y > y2)) & (x < x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        val = ink(c) if isinstance(c, str) else c
        buf[hit] = buf[hit] * (1 - a) + val * a

    def arc(self, x, y, rx, ry, start, end, w, c, a=1):
        angles = np.linspace(
            math.radians(start), math.radians(end), max(5, int(abs(end - start) / 13))
        )
        self.path([(x + rx * math.cos(t), y + ry * math.sin(t)) for t in angles], w, c, a)

    def star(self, x, y, r, c):
        self.poly(
            [
                (x, y - r),
                (x + r * 0.20, y - r * 0.22),
                (x + 0.86 * r, y),
                (x + r * 0.20, y + 0.22 * r),
                (x, y + r),
                (x - 0.20 * r, y + 0.22 * r),
                (x - 0.86 * r, y),
                (x - 0.2 * r, y - 0.22 * r),
            ],
            c,
        )

    def text(self, s, x, y, height, c, weight=0.16, stretch=1, slant=0, spacing=2.2):
        # Center the lettering on x. Use a glyph-specific advance for punctuation.
        widths = [3.8 if ch in ".:!" else 4.5 if ch == " " else 4 + spacing for ch in s]
        sx, sy = height / 6 * stretch, height / 6
        p = x - sx * (sum(widths) - spacing) / 2
        for ch, advance in zip(s, widths):
            for stroke in LETTERS[ch].split():
                path = [
                    (
                        p + sx * (int(stroke[k]) + slant * (3 - int(stroke[k + 1]))),
                        y + sy * int(stroke[k + 1]),
                    )
                    for k in range(0, len(stroke), 2)
                ]
                self.path(path, height * weight, c)
            p += sx * advance

    def screw(self, x, y, r=2.4):
        self.dot(x, y + 0.45, r + 0.75, "263549", 0.82)
        self.dot(x, y, r, "a8b7c0")
        self.arc(x, y - 0.15, r * 0.8, r * 0.73, 178, 286, 0.9, "f3f2df")
        self.line(x - r * 0.52, y + r * 0.31, x + r * 0.52, y - r * 0.31, r * 0.5, "526074")

    def finish(self):
        return np.clip(self.data + 0.5, 0, 255).astype(np.uint8)
