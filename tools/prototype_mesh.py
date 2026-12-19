"""Welded SceneDesk profiles. Pure Python geometry also serves preflight tests."""
from collections import Counter
from itertools import product
import math

from sections import add, sub, mul, dot, cross, unit, normal, scan


class Skin:
    def __init__(self):
        self.vertices = []
        self.index = {}
        self.faces = []
        self.charts = []
        self.normals = []

    def node(self, v):
        key = tuple(round(x, 8) for x in v)
        if not all(math.isfinite(x) and abs(x) < 10000 for x in key):
            raise ValueError("Use finite local coordinates within 10 km of the pivot")
        if key not in self.index:
            self.index[key] = len(self.vertices)
            self.vertices.append(key)
        return self.index[key]

    def face(self, points, finish, uv=None, normals=None):
        indexes = tuple(self.node(p) for p in points)
        if len(indexes) != len(set(indexes)):
            raise ValueError("A profile collapses at the mesh precision")
        n = normal(points)
        if any(abs(dot(n, sub(v, points[0]))) > 1e-6 for v in points):
            raise ValueError("Use planar panels or split this profile")
        self.faces.append(indexes)
        self.charts.append((finish, uv or ((0, 0), (1, 0), (1, 1), (0, 1))))
        self.normals.extend(normals or [n] * len(points))

    def check(self, finishes):
        used = {key for key, _ in self.charts}
        if used != finishes:
            raise ValueError(
                "Resolve missing or unused finishes: " + ", ".join(sorted(used ^ finishes))
            )
        directed = Counter()
        volume = 0
        triangles = []
        groups = []
        for i, (face, (_, uv)) in enumerate(zip(self.faces, self.charts)):
            if len(face) != len(uv):
                raise ValueError("Face is missing UV corners")
            for j, v in enumerate(face):
                directed[face[j - 1], v] += 1
            for j in range(1, len(face) - 1):
                a, b, c = (self.vertices[v] for v in (face[0], face[j], face[j + 1]))
                volume += dot(a, cross(b, c)) / 6
                triangles.append((a, b, c))
                groups.append(i)
        if (
            any(directed[b, a] != 1 or count != 1 for (a, b), count in directed.items())
            or volume <= 1e-10
        ):
            raise ValueError("Expected a closed, outward shell with positive volume")
        if scan(triangles, groups, tolerance=1e-7, min_area=1e-10):
            raise ValueError("A profile folds through itself or duplicates a finish")
        self.volume = volume


def shell(s, r):
    """Bridge corresponding chamfered sections without internal caps."""
    if len(r["rings"]) != len(r["bands"]) + 1:
        raise ValueError("Use one finish band between consecutive rings")
    rings = []
    for layer in r["rings"]:
        x, y, z = layer["width_m"] / 2, layer["depth_m"] / 2, layer["z_m"]
        cx, cy = layer.get("center_m", [0, 0])
        b = layer["bevel_m"]
        if b >= min(x, y) or (rings and z <= rings[-1][0][2]):
            raise ValueError("Keep bevels below half size and ring heights increasing")
        corners = (
            (-x + b, -y),
            (x - b, -y),
            (x, -y + b),
            (x, y - b),
            (x - b, y),
            (-x + b, y),
            (-x, y - b),
            (-x, -y + b),
        )
        rings.append([(u + cx, v + cy, z) for u, v in corners])
    for bottom, top, band in zip(rings, rings[1:], r["bands"]):
        for i in range(8):
            j = (i + 1) % 8
            key = "edge" if i % 2 else ("front", "side", "back", "side")[i // 2]
            s.face([bottom[i], bottom[j], top[j], top[i]], band.get(key, band["side"]))
    for ring, cap in ((rings[0][::-1], "bottom"), (rings[-1], "top")):
        x, y, _ = zip(*ring)
        uv = [
            ((a - min(x)) / (max(x) - min(x)), (b - min(y)) / (max(y) - min(y))) for a, b, z in ring
        ]
        s.face(ring, r[cap], uv)


def wall(s, r):
    """Subdivide only at opening edges. Emit faces only at the solid-air boundary."""
    w, d, h = r["width_m"], r["depth_m"], r["height_m"]
    holes = []
    xs, ys, zs = {-w / 2, w / 2}, {0, d}, {0, h}
    for a in r["openings"]:
        left, right = a["x_m"] - a["width_m"] / 2, a["x_m"] + a["width_m"] / 2
        low, high = a["bottom_m"], a["bottom_m"] + a["height_m"]
        depth = a.get("recess_m", d)
        if min(a["width_m"], a["height_m"], depth) < 0.0001:
            raise ValueError("Opening dimensions must be at least 0.1 mm")
        if -w / 2 >= left or right >= w / 2 or high >= h or depth > d:
            raise ValueError("Keep jambs and a lintel inside the wall")
        if ("recess_m" in a) != ("infill" in a) or ("infill" in a and depth >= d):
            raise ValueError(
                "Through openings omit both infill and recess_m. Recesses require both"
            )
        if any(
            min(u, right) >= max(t, left) and min(top, high) >= max(base, low)
            for t, u, base, top, _, _ in holes
        ):
            raise ValueError("Leave material between openings")
        holes.append((left, right, low, high, depth, a.get("infill")))
        xs.update([left, right])
        ys.add(depth)
        zs.update([low, high])
    axes = [sorted({round(x, 8) for x in axis}) for axis in (xs, ys, zs)]
    if any(b - a < 0.0001 for axis in axes for a, b in zip(axis, axis[1:])):
        raise ValueError("Separate distinct opening edges by at least 0.1 mm")
    if math.prod(len(axis) - 1 for axis in axes) > 1200:
        raise ValueError("Split this facade into smaller wall modules")
    solid = {}
    for index in product(*(range(len(axis) - 1) for axis in axes)):
        x, y, z = ((axis[i] + axis[i + 1]) / 2 for axis, i in zip(axes, index))
        hole = next((v for v in holes if v[0] < x < v[1] and v[2] < z < v[3]), None)
        if not hole or y > hole[4]:
            solid[index] = hole
    # Each tuple is normal axis, sign, horizontal UV axis and direction, vertical UV axis.
    planes = (
        (0, -1, 1, -1, 2),
        (0, 1, 1, 1, 2),
        (1, -1, 0, 1, 2),
        (1, 1, 0, -1, 2),
        (2, -1, 0, -1, 1),
        (2, 1, 0, 1, 1),
    )
    for index, hole in solid.items():
        for axis, sign, u, us, v in planes:
            other = list(index)
            other[axis] += sign
            if tuple(other) in solid:
                continue
            pts = []
            for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)):
                corner = list(index)
                corner[axis] += int(sign > 0)
                corner[u] += a if us > 0 else 1 - a
                corner[v] += b
                pts.append(tuple(ax[i] for ax, i in zip(axes, corner)))
            key = r["return"]
            uv = None
            if axis == 1 and sign < 0:
                if hole:
                    l, rt, z0, z1, _, key = hole
                    uv = [((x - l) / (rt - l), (z - z0) / (z1 - z0)) for x, y, z in pts]
                else:
                    key = r["front"]
                    uv = [(x / w + 0.5, z / h) for x, y, z in pts]
            elif axis == 1 and sign > 0:
                key = r["back"]
                uv = [(0.5 - x / w, z / h) for x, y, z in pts]
            s.face(pts, key, uv)


def sweep(s, r):
    """Cut each profile at the elbow bisector so adjacent runs share one ring."""
    path = r["path_m"]
    up = unit(r["plane_normal"])
    directions = [unit(sub(b, a)) for a, b in zip(path, path[1:])]
    if any(abs(dot(t, up)) > 1e-6 for t in directions):
        raise ValueError("Path does not lie in the declared plane")
    sides = r["sides"]
    left = [cross(up, d) for d in directions]
    edges = []
    for j in range(len(path)):
        a, b = left[max(j - 1, 0)], left[min(j, len(left) - 1)]
        e = add(a, b)
        if dot(e, a) < 1e-6:
            raise ValueError("Folded elbow")
        edges.append(mul(e, 1 / dot(e, a)))
    circle = [
        (math.cos(i * math.tau / sides), math.sin(i * math.tau / sides)) for i in range(sides)
    ]
    rings = [
        [add(p, mul(add(mul(e, x), mul(up, y)), r["radius_m"])) for x, y in circle]
        for p, e in zip(path, edges)
    ]
    distance = [0]
    for p, q in zip(path, path[1:]):
        distance.append(distance[-1] + math.dist(p, q))
    for j, (p, q, t) in enumerate(zip(rings, rings[1:], directions)):
        if min(dot(sub(b, a), t) for a, b in zip(p, q)) < 1e-6:
            raise ValueError("Reduce the radius or increase elbow spacing")
        for i in range(sides):
            k = (i + 1) % sides
            uv = [
                (u / sides, distance[v] / distance[-1])
                for u, v in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
            ]
            directions_uv = [
                add(mul(left[j], circle[l][0]), mul(up, circle[l][1])) for l in (i, k, k, i)
            ]
            s.face([p[i], p[k], q[k], q[i]], r["finish"], uv, directions_uv)
    uv = [(0.5 + x * 0.5, 0.5 + y * 0.5) for x, y in circle]
    s.face(rings[0][::-1], r["end"], uv[::-1])
    s.face(rings[-1], r["end"], uv)


def design(r):
    mesh = Skin()
    {"wall": wall, "sweep": sweep, "shell": shell}[r["kind"]](mesh, r)
    mesh.check({f["id"] for f in r["finishes"]})
    return mesh
