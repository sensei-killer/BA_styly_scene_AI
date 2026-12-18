"""Paint for the contacts people touch, the service alley and the pavement."""
import math
import numpy as np
from finishes import alloy, chips, enamel, scuff
from graphics import WHITE, NAVY, badge, emblem, louvers, rim


def kick_plate(p):
    """Edge roll, press line, countersunk fasteners and a few isolated shoe scrapes."""
    w, h = p.w, p.h
    alloy(p, "9eaebb")
    p.mix("4d4a55", 0.21 * p.v**5)
    p.mix("615345", 0.12 * np.exp(-(((p.x - w * 0.73) / (w * 0.18)) ** 2)) * p.v)
    for x in (11, w - 11):
        for y in (10, h - 11):
            p.screw(x, y, 3.2)
            p.arc(x, y, 5, 5, 105, 245, 0.85, "424862", 0.7)
    for x in (w * 0.18, w * 0.53, w * 0.76):
        a = x + p.rng.uniform(-22, 19)
        scuff(p, a, p.rng.uniform(0.37, 0.81) * h, p.rng.uniform(12, 30), int(p.rng.integers(0, 2)))
        for k in range(8):
            p.dot(
                p.rng.normal(a, 9),
                p.rng.uniform(0.29, 0.87) * h,
                p.rng.uniform(0.42, 1.07),
                "4d3b4f",
                0.55,
            )
    chips(p, w, h - 5, w, 2.8, 2, 3, "d5dbd4", "5b5a65")


def meter(p):
    w, h = p.w, p.h
    enamel(p, "b2c1c6", 3, True)
    rim(p, 4, 4, w - 8, h - 8, "485263", "c8cfc8", 4)
    p.box(14, 18, w - 28, 57, "59667a", 8)
    p.box(17, 20, w - 34, 51, "263547", 6)
    p.dot(w * 0.5, 47, 22, "657784")
    p.dot(w * 0.5, 46, 19, "e6e6d7")
    for i in range(11):
        a = math.pi * (0.96 + i * 0.106)
        p.line(
            w * 0.5 + 14 * math.cos(a),
            46 + 14 * math.sin(a),
            w * 0.5 + 17 * math.cos(a),
            46 + 17 * math.sin(a),
            1.3,
            NAVY,
        )
    p.line(w * 0.5, 48, w * 0.5 + 8, 36, 1.8, "c23b33")
    p.dot(w * 0.5, 48, 2, "495260")
    p.box(w * 0.5 - 14, 52, 28, 7, NAVY)
    p.text("03214", w * 0.5, 53, 4, WHITE, 0.19, 0.9)
    p.box(16, 84, w - 32, 5, "51667d", 2)
    p.box(16, 90, w - 32, 1.4, "fff8d9")
    badge(p, 17, 102, w - 34, 29)
    louvers(p, 17, h - 38, w - 34, 21, 4)
    for x in (10, w - 10):
        for y in (11, h - 10):
            p.screw(x, y, 2.3)
    chips(p, w - 9, 68, h * 0.56, 2, 1, 3)


def drain(p):
    w, h = p.w, p.h
    enamel(p, "72717c", 3, True)
    p.box(6, 6, w - 12, h - 12, "393b4c", 3)
    p.box(8, 8, w - 16, h - 16, "888490", 3)
    for y in (12, h * 0.5 + 3):
        for x in range(14, w - 14, 13):
            p.box(x, y, 8, h * 0.5 - 14, "b3aeb0", 3)
            p.box(x, y - 1, 8, h * 0.5 - 14, "363747", 3)
            p.box(x + 1, y, 5, h * 0.5 - 18, "21283a", 2)
    for x in (11, w - 12):
        for y in (12, h - 12):
            p.screw(x, y, 2.3)
    p.mix("714938", np.maximum(p.grain(0.24, 8) + 0.06, 0) * 0.76)
    for i in range(17):
        p.oval(p.rng.uniform(7, w - 8), p.rng.uniform(5, h - 7), 1.7, 1.1, "c2a871", 0.58)


def cover(p):
    """Cast iron with a port crest, bolt recesses and peened ribs."""
    w = p.w
    r = x = y = w * 0.5
    p.wash("817574", "564957", "7e7074", along=np.hypot(p.x - x, p.y - y) / r)
    for rad, width, c in (
        (0.963, 5, "2d3546"),
        (0.922, 3, "b4a1a0"),
        (0.88, 5, "473f50"),
        (0.8, 1.5, "b7a5a2"),
        (0.52, 3, "b4a299"),
        (0.49, 4, "353344"),
        (0.42, 2, "af9992"),
    ):
        p.arc(x, y, r * rad, r * rad, 0, 360, width, c)
    for i in range(32):
        a = i * math.tau / 32

        def pt(t, q):
            return x + r * q * math.cos(a + t), y + r * q * math.sin(a + t)

        p.path([pt(0.03, 0.6), pt(-0.055, 0.68), pt(0.03, 0.75)], 5, "383648")
        p.path([pt(0.036, 0.58), pt(-0.036, 0.66), pt(0.036, 0.746)], 3, "b19e92")
        if i % 8 == 0:
            p.dot(*pt(0.0, 0.847), 4.9, "2f3044")
            p.screw(*pt(0.0, 0.847), 3.5)
    p.text("QUAY", x, y - 21, 11, "eed6ab", 0.18, 1.03)
    for j in range(2):
        p.path(
            [(x + t, y + j * 9 + 4.2 * math.sin(t * 0.17)) for t in range(-29, 31, 3)],
            3.4,
            "bdab9f",
        )
    p.dust(2.9)
    scuff(p, x + 20, y + 22, 16)


def soil(p):
    p.fill("674237")
    p.dust(2.5)
    for i in range(110):
        x, y = p.rng.uniform(0, p.w), p.rng.uniform(0, p.h)
        p.oval(
            x,
            y,
            p.rng.uniform(1, 4),
            p.rng.uniform(0.5, 2.5),
            p.rng.choice(["4c3141", "b88054", "845741", "886247"]),
            0.76,
        )
    p.mix("462936", np.clip(np.hypot(p.u - 0.5, p.v - 0.5) - 0.33, 0, 0.2) * 4.3)


def lamp_tag(p):
    enamel(p, "294960", 3, True)
    w, h = p.w, p.h
    rim(p, 3, 3, w - 6, h - 6, "364757", "b6c4c5", 4)
    p.box(7, 7, w - 14, 22, "d4dace", 1)
    p.text("B04", w / 2, 13, 10, NAVY, 0.22, 0.91)
    p.box(14, 36, 20, 3, "3b2639", 1)
    badge(p, 11, 45, w - 22, 22)
    p.screw(24, 77, 2.3)


def parcel_box(p):
    w, h = p.w, p.h
    p.wash("d7a864", "dea862", "b5794c")
    p.dust(1.3)
    p.box(w * 0.39, 0, w * 0.22, h, "e5b768", a=0.85)
    p.box(1, h * 0.14, w - 2, 2, "714738")
    p.box(1, h * 0.155, w - 2, 1.4, "ffdf99")
    p.box(10, 25, w * 0.48, h * 0.52, "e8dfbd", 2)
    emblem(p, "Cafe", w * 0.27, h * 0.47, h * 0.223)
    badge(p, w * 0.63, h * 0.21, w * 0.31, h * 0.4)
    p.text("B04", w * 0.795, h * 0.69, 10, "533344", 0.21, 0.95)
    for x in (0, w - 2):
        p.box(x, 0, 2, h, "744a38", a=0.6)
    p.line(0, h - 3, w, h - 3, 3, "865540")
    chips(p, w, h - 2, w, 2, 2, 4, "c39264", "5b392f")


def rollup(p):
    w, h = p.w, p.h
    p.wash("2d485a", "657c8b", "556877")
    for y in range(6, h - 7, 9):
        p.box(4, y, w - 8, 1.9, "2d3b51")
        p.box(4, y + 2, w - 8, 1, "b7c4c8")
    p.box(1, h - 15, w - 2, 13, "303d52")
    for x in (w * 0.29, w * 0.71):
        p.box(x - 14, h - 23, 28, 9, "999ea6", 2)
        p.box(x - 12, h - 21, 24, 5, "263548", 2)
    p.box(w * 0.5 - 37, 32, 74, 30, NAVY, 3)
    p.box(w * 0.5 - 35, 34, 70, 26, "e9e6d8", 2)
    p.text("LOADING", w * 0.5, 38, 7.9, NAVY, 0.18, 1)
    p.text("ONLY", w * 0.5, 49, 7.3, "b55240", 0.2, 1.07)
    p.mix("27293d", 0.61 * np.exp(-np.minimum(p.x, w - p.x) / 12))
    p.dust(0.85)
    scuff(p, w * 0.36, h * 0.85, 32)
    chips(p, w - 0.5, 0, h, 2, 1, 4)


def paint(p, name):
    if name.startswith("Kick"):
        kick_plate(p)
    else:
        {
            "Meter": meter,
            "Drain": drain,
            "Hatch": cover,
            "Soil": soil,
            "LampTag": lamp_tag,
            "Parcel": parcel_box,
            "Rollup": rollup,
        }[name](p)
