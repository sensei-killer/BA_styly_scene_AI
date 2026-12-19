"""Role-driven, padded UV0 panels using the shared brush library."""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "example"))
from brush import Canvas, ink
from paint import png


def face_paint(spec, swatches, rng):
    """Keep silhouette edges, localized wear and operating marks legible without light."""
    c = Canvas(496, 496, rng)
    style = spec["style"]
    body = ink(swatches[spec["role"]])
    wear = spec.get("wear", 0.45)
    dark = ink(swatches[spec["ink"]]) if "ink" in spec else body * 0.46 + np.array([2, 9, 20])
    light = (
        ink(swatches[spec["edge"]]) if "edge" in spec else body * 0.52 + np.array([122, 122, 122])
    )
    accent = ink(swatches[spec["accent"]]) if "accent" in spec else dark
    c.fill(body)
    if style == "plain":
        return c.finish()
    u, v = c.x, c.y
    if style == "glass":
        c.mix(dark, 0.62 * c.v)
        c.mix(light, 0.27 * np.exp(-(((c.v - 0.26) / 0.24) ** 2)))
        for x, y, w, h, amount in (
            (-70, 0, 180, 268, 0.17),
            (116, 0, 78, 248, 0.1),
            (252, 0, 124, 212, 0.12),
            (402, 0, 105, 284, 0.1),
        ):
            c.box(x, 496 - h, w, h, dark, 1, amount)
        for i in range(8):
            c.line(8, 36 + 14 * i, 488, 36 + 14 * i, 3, light, 0.34)
        for x, w in ((215, 76), (306, 16), (440, 23)):
            c.poly([(x, 0), (x + w, 0), (x + w - 250, 496), (x - 250, 496)], light, 0.24)
        for x in (12, 484):
            c.line(x, 0, x, 496, 16, dark)
            c.line(x - 3, 0, x - 3, 496, 2, light, 0.75)
        c.box(0, 472, 496, 24, dark)
        c.box(0, 470, 496, 4, light)
    elif style == "timber":
        c.data += (c.grain(9, 38, 4) + c.grain(7, 86, 1))[..., None]
        for y in range(0, 496, 124):
            c.box(0, y, 496, 5, dark)
            c.box(0, y + 6, 496, 3, light, 0, 0.7)
            for x in (19, 477):
                c.screw(x, y + 63, 4)
    elif style == "stone":
        c.data += (c.grain(2.1, 12) + c.grain(3.5, 96))[..., None]
        for y in (35, 393, 457):
            c.line(0, y, 496, y, 1.5, dark, 0.42)
            c.line(0, y + 3, 496, y + 3, 1.8, light, 0.92)
        c.box(0, 458, 496, 38, dark, 0, 0.25)
        for x in (35, 185, 371):
            c.line(x, 392, x, 459, 1.5, dark, 0.34)
    elif style == "sign":
        c.box(0, 0, 496, 63, accent)
        c.box(0, 71, 496, 10, light)
        c.box(0, 435, 496, 61, accent)
        label = spec["label"]
        # Work in the sign's long aspect ratio so horizontal and vertical
        # strokes are the same width after projection onto a banner.
        block = Canvas(1984, 260, rng)
        block.fill(body)
        height = min(238, 1650 / (1.04 * len(label)))
        block.text(label, 992, (260 - height) / 2, height, dark, 0.14)
        c.data[118:378] = block.data.reshape(260, 496, 4, 3).mean(axis=2)
        for x in (13, 483):
            c.oval(x, 244, 4.4, 18, light, 0.76)
    else:
        c.data += ((8 - 16 * c.v) + 6 * np.sin(2.6 * c.u + 2.2 * c.v) + c.grain(0.85, 19, 2))[
            ..., None
        ]
        if style == "vent":
            c.box(33, 93, 430, 275, dark, 16, 0.45)
            c.box(35, 94, 426, 272, body, 15)
            for y in range(120, 345, 21):
                c.box(64, y, 368, 12, dark, 5)
                c.box(64, y - 2, 368, 6, light, 3, 0.79)
            for x in (48, 448):
                for y in (105, 355):
                    c.screw(x, y, 4)
        elif style == "access":
            c.box(19, 13, 458, 466, dark, 12)
            c.box(22, 15, 452, 461, light, 11)
            c.box(26, 19, 444, 455, body, 10)
            for y in (68, 395):
                c.box(13, y, 31, 38, dark, 2)
                c.box(17, y + 1, 21, 35, light, 2)
                c.box(17, y + 11, 21, 2, dark)
            c.box(55, 48, 383, 68, accent, 6)
            if spec.get("label"):
                text = spec["label"]
                c.text(text, 246, 66, 31, light, 0.14, min(1.38, 334 / (len(text) * 34)))
            c.box(74, 164, 316, 45, dark, 6)
            c.box(86, 172, 292, 8, light, 2, 0.62)
            c.box(364, 242, 76, 82, dark, 5)
            c.box(372, 249, 60, 68, accent, 2)
            for x in range(383, 422, 18):
                for y in range(260, 307, 14):
                    c.dot(x, y, 4, light)
            c.box(70, 264, 118, 48, light, 2)
            for x in range(78, 180, 6):
                c.box(x, 275, rng.uniform(1, 5), 22, dark)
            c.box(69, 361, 350, 58, dark, 5, 0.78)
            c.box(71, 363, 346, 53, light, 5)
            c.box(74, 368, 340, 46, body, 4)
            for x in (96, 112, 128, 144, 160, 176):
                c.box(x, 376, 7, 28, dark, 3)
            c.box(302, 381, 78, 15, accent, 2)
            c.line(83, 215, 412, 215, 3, light, 0.9)
            for x in (56, 437):
                for y in (31, 455):
                    c.screw(x, y, 4)
            for i in range(24):
                x, y = rng.uniform(350, 415), rng.uniform(244, 324)
                c.line(x, y, x + rng.uniform(3, 23), y + 1, 2, light, wear * 0.52)
    e = np.minimum.reduce((u, v, 496 - u, 496 - v))
    c.mix(dark, 0.32 * np.exp(-e / 5))
    c.mix(light, 0.68 * np.exp(-(((e - 5) / 2.3) ** 2)))
    if style not in ("glass", "sign"):
        for j in range(round(58 * wear)):
            x, w = rng.uniform(6, 465), rng.uniform(3, 22)
            points = [(x, 0), (x + w, 0), (x + 0.61 * w, rng.uniform(2, 7)), (x, 3)]
            for _ in range(j % 4):
                points = [(496 - y, x) for x, y in points]
            c.poly(points, light, rng.uniform(0.28, 0.82))
    c.dust(0.38 if style != "glass" else 0.09)
    return c.finish()


def atlas(folder, specs, colors, seed, name):
    width = 1024 if len(specs) <= 4 else 2048
    side = width // 512
    data = np.zeros((width, width, 3), np.uint8)
    charts = {}
    for i, style in enumerate(specs):
        rng = np.random.default_rng(seed + i)
        cell = face_paint(style, colors, rng)
        x, y = (i % side) * 512, (i // side) * 512
        data[y : y + 512, x : x + 512] = np.pad(cell, ((8, 8), (8, 8), (0, 0)), mode="edge")
        charts[style["id"]] = {
            "x": x + 8,
            "y": y + 8,
            "role": style["role"],
            "style": style["style"],
            "base_hex": colors[style["role"]],
            "size": 496,
            "pad": 8,
        }
    target = folder / ("BC_" + name + ".png")
    png(target, data)
    return data, charts, target


def project(chart, u, v, width):
    return ((chart["x"] + 0.5 + 495 * u) / width, 1 - (chart["y"] + 0.5 + 495 * (1 - v)) / width)
