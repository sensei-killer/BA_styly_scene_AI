"""Measured sections for solid entry stairs and narrow, raised deck borders."""

from collections import Counter
from math import ceil, dist

from sections import add, cross, dot, mul, sub, unit


UP = (0, 0, 1)
DOWN = (0, 0, -1)


def intersect(origin, direction, length, triangle):
    """Closed triangle in double precision for a sample on a shared edge."""
    a, b, c = triangle
    u, v = sub(b, a), sub(c, a)
    axis = cross(direction, v)
    determinant = dot(u, axis)
    if abs(determinant) < 1e-15:
        return None
    d = sub(origin, a)
    beta = dot(d, axis) / determinant
    side = cross(d, u)
    gamma = dot(direction, side) / determinant
    t = dot(v, side) / determinant
    if min(beta, gamma, 1 - beta - gamma) < -1e-9 or not 0 <= t <= length:
        return None
    return t, unit(cross(u, v))


def horizontal(a, b):
    return unit((b[0] - a[0], b[1] - a[1], 0))


def left(d):
    return (-d[1], d[0], 0)


def interpolate(a, b, u):
    return add(a, mul(sub(b, a), u))


def flight_spec(r):
    """Use independent site controls. The mesh itself cannot define the expected grade."""
    runs = r["runs_m"]
    a, b = r["toe_m"], r["sill_m"]
    height = b[2] - a[2]
    rises = r.get("rises_m", [height / len(runs)] * len(runs))
    tol = r.get("tolerance_m", 0.002)
    length = dist(a[:2], b[:2])
    if length <= 2 * tol or abs(length - sum(runs)) > min(0.0001, tol):
        raise ValueError("The runs must span the horizontal toe-to-sill distance")
    if len(rises) != len(runs) or abs(sum(rises) - height) > min(0.0001, tol):
        raise ValueError("Use one rise per run and reach the sill elevation")
    if min(rises) <= 4 * tol or min(runs) <= 6 * tol or r["width_m"] <= 4 * tol:
        raise ValueError("Check the positive rises, runs and width against the tolerance")
    if r["object"] in r["hosts"]:
        raise ValueError("Measure the pavement on a separate host")
    embed = r.get("embed_m", 0.01)
    if embed > 0.5:
        raise ValueError("This check covers shallow footings up to 0.5 m")
    count = max(4, ceil(r["width_m"] / r.get("spacing_m", 0.12)))
    host_count = len(r["hosts"])
    per_row = 1 + host_count + int("threshold" in r) + len(runs) * (9 + 3 * host_count)
    if (count + 1) * per_row > 500000:
        raise ValueError("Split the flight or reduce the sample count")
    return list(zip(runs, rises)), tol, embed, count


def edge_spec(r):
    points = r["boundary_m"]
    width, height, inset = r["width_m"], r["height_m"], r["inset_m"]
    tol = r.get("tolerance_m", 0.003)
    spacing = r.get("spacing_m", 0.04)
    if inset < width / 2 + tol or min(width, height) <= 6 * tol:
        raise ValueError("Keep the entire curb on the deck and resolve its cross section")
    sign = 1 if r["inside"] == "left" else -1
    normals, counts = [], []
    for a, b in zip(points, points[1:]):
        length = dist(a[:2], b[:2])
        if length <= 2 * tol or abs(b[2] - a[2]) > length * 0.25:
            raise ValueError("Use a continuous deck edge with at most 25 percent grade")
        normals.append(mul(left(horizontal(a, b)), sign))
        counts.append(max(2, ceil(length / spacing)))
    if sum(counts) * 6 > 500000:
        raise ValueError("Split long edges or use a larger spacing")
    offsets = [normals[0]]
    for u, v in zip(normals, normals[1:]):
        scale = 1 + dot(u, v)
        if scale < 0.25:
            raise ValueError("Return is too sharp. Specify the actual chamfer stations")
        offsets.append(mul(add(u, v), 1 / scale))
    offsets.append(normals[-1])
    for i in range(len(normals)):
        a = add(points[i], mul(offsets[i], inset + width / 2))
        b = add(points[i + 1], mul(offsets[i + 1], inset + width / 2))
        if dot(sub(b, a), horizontal(points[i], points[i + 1])) <= 0:
            raise ValueError("The inside of this mitre folds back. Trim or widen the turn")
    return tol, normals, offsets, counts


class Survey:
    def __init__(self, cast):
        self.cast = cast
        self.failures = Counter()
        self.samples = Counter()
        self.witnesses = []
        self.range = {}

    def test(self, key, names, at, direction, before, after, lo, hi, facing=0.2):
        self.samples[key] += 1
        start = sub(at, mul(direction, before))
        hits = []
        for name in names:
            hit = self.cast(name, start, direction, before + after)
            if hit:
                distance, normal = hit
                hits.append((distance - before, name, -dot(normal, direction)))
        issue = None
        if not hits:
            error, name, alignment = None, None, None
            issue = "MISSING"
        else:
            error, name, alignment = min(hits)
            a, b = self.range.get(key, (error, error))
            self.range[key] = [min(a, error), max(b, error)]
            if alignment < facing:
                issue = "BACKFACE"
            elif error < lo - 1e-6:
                issue = "EARLY"
            elif error > hi + 1e-6:
                issue = "LATE"
        if issue:
            code = key + "_" + issue
            if len(self.witnesses) < 12 and self.failures[code] < 3:
                self.witnesses.append(dict(reason=code, point_m=at, hit=name, offset_m=error))
            self.failures[code] += 1

    def result(self, code, **extra):
        return (code if self.failures else None), dict(
            samples=dict(self.samples),
            failures=dict(self.failures),
            offset_ranges_m=self.range,
            witnesses=self.witnesses,
            **extra,
        )


def flight(r, cast):
    steps, tol, embed, count = flight_spec(r)
    toe, sill = r["toe_m"], r["sill_m"]
    run = horizontal(toe, sill)
    test = Survey(cast)
    step = [r["object"]]
    pave = r["hosts"]
    width = r["width_m"]
    for j in range(count + 1):
        p = add(toe, mul(left(run), width * (j / count - 0.5)))
        test.test("GRADE", pave, sub(p, mul(run, 0.025)), DOWN, 0.18, 0.24, -tol, tol)
        for depth, rise in steps:
            # Shoot into three heights on the vertical return. A door panel at the
            # back of a thin slab cannot substitute for a missing front riser.
            reach = min(0.06, depth * 0.42)
            for u in (0.17, 0.49, 0.74):
                test.test("RISER", step, add(p, mul(UP, u * rise)), run, reach, reach, -tol, tol)
            for u in (0.12, 0.5, 0.91):
                point = add(p, mul(run, u * depth))
                bed = (point[0], point[1], toe[2])
                test.test("PAVEMENT", pave, bed, DOWN, 0.18, 0.24, -tol, tol)
                test.test(
                    "FOOT", step, bed, UP, embed + 0.025, sill[2] - toe[2] + 0.01, -embed, tol
                )
                test.test(
                    "TREAD", step, add(point, mul(UP, rise)), DOWN, 0.035, rise + 0.01, -tol, tol
                )
            p = add(add(p, mul(run, depth)), mul(UP, rise))
        test.test("LANDING", step, sub(p, mul(run, tol)), DOWN, 0.035, 0.04, -tol, tol)
        if "threshold" in r:
            # Use the usable span of the landing when the stone extends past the jamb.
            test.test(
                "SILL", [r["threshold"]], add(p, mul(UP, 2 * tol)), run, 0.035, 0.035, -tol, tol
            )
    return test.result(
        "FLIGHT_FAILED",
        rows=count + 1,
        steps=len(steps),
        embed_m=embed,
        tolerance_m=tol,
        hosts=pave,
        toe_m=toe,
        sill_m=sill,
    )


def edge(r, cast):
    tol, normals, offsets, counts = edge_spec(r)
    points = r["boundary_m"]
    trim, deck = [r["object"]], [r["deck"]]
    width, height, offset = r["width_m"], r["height_m"], r["inset_m"]
    test = Survey(cast)
    for i, (n, count) in enumerate(zip(normals, counts)):
        a, b = points[i : i + 2]
        for j in range(count):
            # Half intervals include short chamfers and avoid ambiguous shared vertices.
            u = (j + 0.5) / count
            line = interpolate(a, b, u)
            side = interpolate(offsets[i], offsets[i + 1], u)
            seat = add(line, mul(side, offset))
            strip = sub(seat, mul(side, width / 2))
            for sign in (-1, 1):
                face = add(seat, mul(side, sign * width / 2))
                test.test(
                    "CURB",
                    trim,
                    add(face, mul(UP, height * 0.51)),
                    mul(n, -sign),
                    width * 0.34,
                    width * 0.44,
                    -tol,
                    tol,
                )
            test.test(
                "TOE",
                trim,
                add(strip, mul(UP, tol + 1e-5)),
                n,
                width * 0.22,
                width * 0.42,
                -tol,
                max(tol, 0.09 * width),
            )
            # Check the exposed deck just inside the border and the fascia below
            # the outer line. These also flag notches on non-overlapping solid parts.
            inside = add(seat, mul(side, width * 0.72))
            test.test("DECK", deck, inside, DOWN, min(0.035, height * 0.7), 0.09, -tol, tol)
            test.test("FASCIA", deck, sub(line, mul(UP, 0.025)), n, 0.065, 0.065, -tol, tol)
            top = add(add(seat, mul(side, 0.407 * width)), mul(UP, height))
            test.test("CAP", trim, top, DOWN, min(0.024, height * 0.44), height * 0.52, -tol, tol)
    return test.result(
        "EDGE_FAILED", spans=len(counts), sections=sum(counts), deck=r["deck"], tolerance_m=tol
    )
