"""Named, measured placement checks. All world positions and gaps are in meters."""
from collections import Counter
from itertools import product
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from sections import add, clip, dot, mul, normal, scan, sub, unit
from studio_color import check_color
from studio_scene import object_named, require_plain, rules


class World:
    def __init__(self):
        self.scale = bpy.context.scene.unit_settings.scale_length
        self.cache = {}
        self.images = {}
        self.bounds = {}
        self.sealed = {}

    def mesh(self, name):
        if name not in self.cache:
            obj = require_plain(object_named(name))
            matrix = obj.matrix_world
            # Keep the local precision when a small detail sits far from world zero.
            # A float32 world-space transform can turn a shared edge into a sliver.
            coords = np.empty(len(obj.data.vertices) * 3, np.float32)
            obj.data.vertices.foreach_get("co", coords)
            transform = np.asarray(matrix, dtype=np.float64)
            xyz = coords.reshape(-1, 3) @ transform[:3, :3].T + transform[:3, 3]
            points = list(map(tuple, (xyz * self.scale).tolist()))
            indices = [tuple(t.vertices) for t in obj.data.loop_triangles]
            if not indices or not all(math.isfinite(x) for point in points for x in point):
                raise ValueError("Missing or nonfinite triangle data on " + name)
            if matrix.to_3x3().determinant() < 0:
                indices = [(i, k, j) for i, j, k in indices]
            faces = [tuple(points[i] for i in tri) for tri in indices]
            tree = BVHTree.FromPolygons(points, indices, all_triangles=True)
            self.cache[name] = (obj, faces, tree)
        return self.cache[name]

    def candidates(self, name, lo, hi):
        if name not in self.bounds:
            faces = np.asarray(self.mesh(name)[1])
            self.bounds[name] = faces.min(axis=1), faces.max(axis=1)
        low, high = self.bounds[name]
        return np.flatnonzero(((low <= hi) & (high >= lo)).all(axis=1)).tolist()

    def is_closed(self, name):
        if name not in self.sealed:
            self.sealed[name] = closed(self.mesh(name)[1])
        return self.sealed[name]

    def ray(self, hosts, point, direction, reach):
        start = point - direction * reach
        hits = []
        for name in hosts:
            p, n, tri, distance = self.mesh(name)[2].ray_cast(start, direction, 2 * reach)
            if p is not None:
                hits.append((distance - reach, name, tri, p, n))
        if not hits:
            return None
        gap, host, tri, p, n = min(hits)
        return dict(
            gap_m=round(gap, 7),
            host=host,
            triangle=tri,
            hit_m=list(p),
            facing=round(-n.dot(direction), 6),
        )


def contacts(world, r, points, direction):
    reach = r.get("reach_m", 0.5)
    tol = r.get("tolerance_m", 0.005)
    embed = r.get("embed_m", 0.001)
    if embed >= reach:
        raise ValueError("Choose a search reach beyond the allowed embed")
    own = world.mesh(r["object"])[2]
    counts = Counter()
    failed = []
    gaps = []
    for point in points:
        sample = world.ray(r["hosts"], point, direction, reach)
        rival = world.ray(r.get("obstacles", []), point, direction, reach)
        issue = None
        if own.find_nearest(point, 0.0002)[0] is None:
            issue = "OFF_SUBJECT"
        elif rival and (not sample or rival["gap_m"] <= sample["gap_m"] + 1e-6):
            issue = "WRONG_HOST"
        elif not sample:
            issue = "NO_SUPPORT"
        elif sample["facing"] < 0.01:
            issue = "BACKFACE"
        elif sample["gap_m"] > tol + 1e-6:
            issue = "GAP"
        elif sample["gap_m"] < -embed - 1e-6:
            issue = "BURIED"
        if sample:
            gaps.append(sample["gap_m"])
        if issue:
            counts[issue] += 1
            if len(failed) < 8:
                failed.append(
                    {"reason": issue, "point_m": list(point), "support": sample, "competing": rival}
                )
    result = {
        "points": len(points),
        "hosts": r["hosts"],
        "direction_world": list(direction),
        "tolerance_m": tol,
        "embed_m": embed,
        "failures": dict(counts),
        "witnesses": failed,
        "gap_range_m": [min(gaps), max(gaps)] if gaps else None,
    }
    return ("CONTACT_FAILED" if counts else None), result


def contact(world, r):
    obj = world.mesh(r["object"])[0]
    points = [(obj.matrix_world @ Vector(p)) * world.scale for p in r["points"]]
    direction = obj.matrix_world.to_3x3() @ Vector(r["direction"])
    if direction.length < 1e-8 or obj.name in r["hosts"] or obj.name in r.get("obstacles", []):
        raise ValueError("Declare a nonzero direction and separate supporting objects")
    return contacts(world, r, points, direction.normalized())


def footing(world, r):
    _, faces, _ = world.mesh(r["object"])
    floor = min(p[2] for t in faces for p in t)
    band = r.get("band_m", 0.0002)
    soles = [t for t in faces if max(p[2] for p in t) <= floor + band and normal(t)[2] < -0.999]
    if not soles:
        raise ValueError(
            "No horizontal downward sole in the bottom band. Mark explicit contact points"
        )
    points = {}
    for tri in soles:
        center = sum((Vector(v) for v in tri), Vector()) / 3
        for v in tri:
            p = Vector(v).lerp(center, 0.0001)
            points[tuple(round(v, 6) for v in p)] = p
        points[tuple(center)] = center
    if len(points) > 20000:
        raise ValueError("Mark the load-bearing faces for a dense mesh")
    code, row = contacts(world, r, list(points.values()), Vector((0, 0, -1)))
    row.update(sole_faces=len(soles), lowest_m=floor)
    return code, row


def front(world, r):
    o = world.mesh(r["object"])[0]
    heading = r.get("local", rules(o).get("front"))
    if not heading:
        raise ValueError("Set a local front vector or mark the asset")
    a = o.matrix_world.to_3x3() @ Vector(heading)
    b = Vector(r["toward_m"]) - o.matrix_world.translation * world.scale
    a.z = b.z = 0
    if min(a.length, b.length) < 1e-8:
        raise ValueError("Use an off-center street point and horizontal front")
    angle = math.degrees(a.angle(b))
    return ("FACING_AWAY" if angle > r["max_deg"] + 1e-5 else None), dict(
        angle_deg=angle,
        limit_deg=r["max_deg"],
        front_xy=list(a.normalized())[:2],
        toward_m=r["toward_m"],
    )


def portal_frame(world, o, center, front, r):
    """Witness the actual jambs and lintel on both sides of the requested section."""
    tangent = Vector((-front.y, front.x, 0))
    up = Vector((0, 0, 1))
    tree = world.mesh(o.name)[2]
    tolerance = r.get("frame_search_m", 0.25)
    rows = []
    for offset in (-0.001, 0.001):
        section = center + front * offset
        for key, ray, origin, expected in (
            ("left", -tangent, section + up * (r["height_m"] * 0.5), r["width_m"] / 2),
            ("right", tangent, section + up * (r["height_m"] * 0.5), r["width_m"] / 2),
            ("head", up, section + up * (r["height_m"] * 0.5), r["height_m"] / 2),
        ):
            p, n, tri, d = tree.ray_cast(origin, ray, expected + tolerance + 1e-5)
            ok = (
                p is not None
                and expected - 1e-5 <= d <= expected + tolerance + 1e-5
                and n.dot(ray) < -0.01
            )
            rows.append(
                dict(
                    side=key,
                    depth_m=offset,
                    triangle=tri,
                    distance_m=d,
                    point_m=list(p) if p is not None else None,
                    matched=ok,
                )
            )
    return dict(anchored=all(t["matched"] for t in rows), sections=rows)


def path(world, r):
    if r["kind"] == "portal":
        o = world.mesh(r["object"])[0]
        axes = o.matrix_world.to_3x3()
        if (axes @ Vector((0, 0, 1))).normalized().z < 0.99999:
            raise ValueError("Use a level upright frame for a portal")
        center = (o.matrix_world @ Vector(r["point"])) * world.scale
        direction = axes @ Vector(r["front"])
        direction.z = 0
        direction.normalize()
        half = direction * (r["depth_m"] * 0.5)
        frame = portal_frame(world, o, center, direction, r)
        if not frame["anchored"]:
            return "PORTAL_UNMATCHED", frame
        code, row = segment(
            world,
            dict(r, obstacles=r["obstacles"] + [o.name]),
            tuple(center - half),
            tuple(center + half),
        )
        return code, dict(row, frame=frame)
    if "segments" in r:
        rows = []
        for i, (a, b) in enumerate(r["segments"]):
            code, row = segment(world, r, tuple(a), tuple(b))
            rows.append(dict(segment=i, code=code, **row))
        bad = [t for t in rows if t["code"]]
        return ("ROUTE_FAILED" if bad else None), dict(
            segments=len(rows),
            failed_segments=len(bad),
            samples=sum(t["samples"] for t in rows),
            unsupported=sum(t["unsupported"] for t in rows),
            no_hit=sum(t["no_hit"] for t in rows),
            tolerance_m=r.get("tolerance_m", 0.005),
            max_abs_grade_error_m=max(t["max_abs_grade_error_m"] for t in rows),
            failures=bad,
        )
    return segment(world, r, tuple(r["start_m"]), tuple(r["end_m"]))


def segment(world, r, a, b):
    trim = r.get("inset_m", 0)
    if trim:
        step = mul(sub(b, a), trim / math.dist(a[:2], b[:2]))
        a, b = add(a, step), sub(b, step)
    delta = sub(b, a)
    length = math.hypot(*delta[:2])
    along = unit((delta[0], delta[1], 0))
    left = (-along[1], along[0], 0)
    slope = delta[2] / length
    half = r["width_m"] / 2
    foot = r.get("floor_margin_m", 0.02)
    height = r["height_m"]
    tolerance = r.get("tolerance_m", 0.005)
    spacing = r.get("spacing_m", 0.1)

    def project(p):
        v = sub(p, a)
        u = dot(v, along)
        return u, dot(v, left), v[2] - slope * u

    def position(u, v, z=0):
        return add(add(a, mul(along, u)), add(mul(left, v), (0, 0, z + u * slope)))

    # Shear the corridor to the floor line, then clip every candidate triangle
    # against all six planes. Floor probes alone can miss even a wide thin sign.
    limits = ((0, length), (-half, half), (foot, height))
    counts = Counter()
    hits = []
    checked = 0
    corners = np.asarray([position(*v) for v in product(*limits)])
    low, high = corners.min(0), corners.max(0)
    for name in sorted(set(r["obstacles"] + r["hosts"])):
        _, faces, tree = world.mesh(name)
        candidates = world.candidates(name, low, high)
        for i in candidates:
            tri = faces[i]
            checked += 1
            polygon = [project(p) for p in tri]
            for axis, (lo, hi) in enumerate(limits):
                if (
                    max(p[axis] for p in polygon) <= lo + 1e-6
                    or min(p[axis] for p in polygon) >= hi - 1e-6
                ):
                    polygon = []
                    break
                n = tuple(int(j == axis) for j in range(3))
                polygon = clip(polygon, n, mul(n, lo + 1e-6))
                polygon = clip(polygon, mul(n, -1), mul(n, hi - 1e-6))
                if not polygon:
                    break
            if polygon:
                counts[name] += 1
                if len(hits) < 10:
                    witness = tuple(sum(col) / len(polygon) for col in zip(*polygon))
                    hits.append(dict(object=name, triangle=i, point_m=position(*witness)))
        if not counts[name]:
            center = position(length / 2, 0, (height + foot) / 2)
            lower, upper = world.bounds[name]
            if (
                np.all(lower.min(0) <= center)
                and np.all(upper.max(0) >= center)
                and world.is_closed(name)
                and inside(faces, center)
            ):
                counts[name] += 1
                hits.append(dict(object=name, point_m=center, reason="ENCLOSED"))
    nx = max(2, math.ceil(length / spacing))
    ny = max(2, math.ceil(half * 2 / spacing))
    missing = []
    total_bad = no_hit = 0
    worst = 0.0
    direction = Vector((0, 0, -1))
    for i, j in product(range(nx + 1), range(ny + 1)):
        p = Vector(position(length * i / nx, half * (2 * j / ny - 1)))
        support = world.ray(r["hosts"], p, direction, max(0.1, 2 * tolerance))
        if not support:
            no_hit += 1
        else:
            worst = max(worst, abs(support["gap_m"]))
        if not support or support["facing"] < 0.01 or abs(support["gap_m"]) > tolerance + 1e-6:
            total_bad += 1
            if len(missing) < 6:
                missing.append(dict(point_m=list(p), support=support))
    code = "BLOCKED_PATH" if counts else "FLOOR_GAP" if total_bad else None
    return code, dict(
        triangles=checked,
        blockers=dict(counts),
        witnesses=hits,
        no_hit=no_hit,
        max_abs_grade_error_m=worst,
        tolerance_m=tolerance,
        samples=(nx + 1) * (ny + 1),
        unsupported=total_bad,
        floor_witnesses=missing,
    )


def closed(faces):
    edges = Counter(tuple(sorted((t[i], t[i - 1]))) for t in faces for i in range(3))
    return bool(edges) and all(n == 2 for n in edges.values())


def inside(faces, p, tolerance=0.000002):
    """Use double-precision solid angles for a point away from a closed boundary."""
    vertices = np.asarray(faces, dtype=np.float64) - p
    # A float ray in a distant scene can put a seated cap just inside its host.
    # Recenter first, then exclude actual contacts before summing solid angles.
    near = ((vertices.min(axis=1) <= tolerance) & (vertices.max(axis=1) >= -tolerance)).all(axis=1)
    if near.any():
        from mathutils.geometry import closest_point_on_tri

        for face in vertices[near]:
            if closest_point_on_tri(Vector(), *map(Vector, face)).length <= tolerance:
                return False
    lengths = np.linalg.norm(vertices, axis=2, keepdims=True)
    if np.any(lengths < 1e-12):
        return False
    a, b, c = (vertices / lengths).transpose(1, 0, 2)
    angle = np.arctan2((np.cross(a, b) * c).sum(axis=1), 1 + (a * b + b * c + c * a).sum(axis=1))
    winding = float(angle.sum()) / (2 * math.pi)
    if abs(winding - round(winding)) > 1e-4:
        raise ValueError("Ambiguous shell orientation for containment")
    return abs(winding) > 0.5


def flatten(world, names):
    faces, labels, local = [], [], []
    for j, name in enumerate(names):
        tris = world.mesh(name)[1]
        faces.extend(tris)
        labels.extend([j] * len(tris))
        local.extend(range(len(tris)))
    return faces, labels, local


def overlap(world, r, native):
    names = r["objects"]
    faces, labels, local = flatten(world, names)
    mode = r.get("mode", "between")
    tol = r.get("tolerance_m", 0.000064)
    joint = r["kind"] == "joint"
    hits = scan(
        faces,
        labels,
        "all" if joint else mode,
        tol,
        1e-10 if joint else r.get("min_area_m2", 0.000003),
        native,
    )
    if joint:
        # A duplicated receiver can inflate the apparent bearing area. Reject
        # self-intersections and count opposing surfaces across members only.
        hits = [t for t in hits if t[2] != 3 or labels[t[0]] != labels[t[1]]]
    counts = Counter()
    witnesses = []
    seats = []
    for i, j, kind, measure, point in hits:
        label = {1: "crossing", 2: "coincident", 3: "opposed"}[kind]
        counts[label] += 1
        bucket = seats if kind == 3 else witnesses
        if len(bucket) < 12:
            bucket.append(
                {
                    "kind": label,
                    "pair": [names[labels[k]] for k in (i, j)],
                    "triangles": [local[i], local[j]],
                    "point_m": point,
                    "length_m" if kind == 1 else "area_m2": measure,
                }
            )
    unsealed = []
    if mode != "within":
        for name in names:
            _, shell, tree = world.mesh(name)
            if not closed(shell):
                unsealed.append(name)
                continue
            low = [min(p[i] for t in shell for p in t) for i in range(3)]
            high = [max(p[i] for t in shell for p in t) for i in range(3)]
            for other in names:
                if name == other:
                    continue
                member = world.mesh(other)[1]
                # This extra pass only claims whole-object containment. Surface
                # sections above still apply to every named open or closed mesh.
                if not all(
                    low[i] - tol <= p[i] <= high[i] + tol
                    for t in member
                    for p in t
                    for i in range(3)
                ):
                    continue
                point = tuple(sum(d) / 3 for d in zip(*member[0]))
                if inside(shell, point, tol):
                    counts["enclosed"] += 1
                    if len(witnesses) < 12:
                        witnesses.append(
                            {"kind": "inside_witness", "pair": [name, other], "point_m": point}
                        )
    area = math.fsum(t[3] for t in hits if t[2] == 3)
    code = "INTERSECTION" if witnesses else None
    if not code and joint and area < r["min_area_m2"]:
        code = "JOINT_GAP"
    return code, dict(
        mode=mode,
        backend="cpp" if native else "python",
        triangles=len(faces),
        opposed_area_m2=area,
        counts=dict(counts),
        witnesses=witnesses,
        opposed_contacts=seats,
        unsealed=unsealed,
    )


def distance2(a, b):
    """Closest vertex, edge and transverse witnesses between two triangles."""
    from mathutils.geometry import closest_point_on_tri, intersect_line_line, intersect_ray_tri

    result = float("inf")
    for p, q in ((a, b), (b, a)):
        for i, start in enumerate(p):
            result = min(result, (closest_point_on_tri(start, *q) - start).length_squared)
            d = p[i - 1] - start
            hit = intersect_ray_tri(*q, d, start, True)
            if hit is not None and (hit - start).length_squared <= d.length_squared:
                return 0.0
            if p is b:
                continue
            for j, base in enumerate(q):
                e = q[j - 1] - base
                pair = intersect_line_line(start, p[i - 1], base, q[j - 1])
                if not pair:
                    continue
                u, v = pair
                if (
                    0 <= (u - start).dot(d) <= d.length_squared
                    and 0 <= (v - base).dot(e) <= e.length_squared
                ):
                    result = min(result, (u - v).length_squared)
    return result


def assembly(world, r):
    from sections import candidates

    names, roots = r["objects"], set(r["roots"])
    tolerance = r.get("tolerance_m", 0.001)
    faces, labels, local = flatten(world, names)
    parent = list(range(len(faces)))

    def find(i):
        while i != parent[i]:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def join(i, j):
        a, b = find(i), find(j)
        parent[max(a, b)] = min(a, b)

    # Count connected parts even when many disconnected solids share an object.
    seen = {}
    for i, face in enumerate(faces):
        normal(face)
        for v in face:
            join(i, seen.setdefault((labels[i], v), i))
    components = [find(i) for i in range(len(parent))]
    connections = []
    for i, j in candidates(faces, components, "between", tolerance):
        if find(i) == find(j):
            continue
        gap = math.sqrt(distance2(tuple(map(Vector, faces[i])), tuple(map(Vector, faces[j]))))
        if gap <= tolerance + 1e-7:
            join(i, j)
            connections.append(
                dict(
                    pair=[names[labels[i]], names[labels[j]]],
                    triangles=[local[i], local[j]],
                    gap_m=gap,
                )
            )
    attached = {find(i) for i, j in enumerate(labels) if names[j] in roots}
    unconnected = {}
    for i, j in enumerate(labels):
        if find(i) not in attached:
            unconnected.setdefault(
                find(i), dict(object=names[j], triangle=local[i], point_m=faces[i][0])
            )
    return ("LOOSE_PART" if unconnected else None), dict(
        roots=sorted(roots),
        parts=len(set(components)),
        links=len(connections),
        contacts=connections[:12],
        loose=len(unconnected),
        witnesses=list(unconnected.values())[:12],
        tolerance_m=tolerance,
    )


def run_test(world, r, native):
    kind = r["kind"]
    if kind in ("flight", "edge"):
        from ground_sections import flight, edge, intersect

        def cast(name, origin, direction, length):
            _, faces, tree = world.mesh(name)
            hit, n, _, distance = tree.ray_cast(Vector(origin), Vector(direction), length)
            if hit is not None:
                return distance, n
            # A float BVH can miss a shot exactly along the seam between two
            # triangles. Re-test the same line against nearby world vertices.
            mid = add(origin, mul(direction, 0.5 * length))
            radius = length * 0.5 + max(1e-5, 2e-7 * max(map(abs, mid)))
            candidates = tree.find_nearest_range(Vector(mid), radius)
            hits = (intersect(origin, direction, length, faces[j]) for _, _, j, _ in candidates)
            return min((v for v in hits if v is not None), key=lambda v: v[0], default=None)

        return (flight if kind == "flight" else edge)(r, cast)
    if kind == "marked":
        o = world.mesh(r["object"])[0]
        anchors = rules(o).get("anchors", [])
        if not anchors:
            raise ValueError("No stored ground, mount or door anchors on this mesh")
        rows = []
        for anchor in anchors:
            code, info = contact(world, dict(anchor, object=o.name))
            rows.append({"id": anchor["id"], "kind": anchor["kind"], "code": code, **info})
        return ("CONTACT_FAILED" if any(row["code"] for row in rows) else None), {"anchors": rows}
    if kind == "color":
        return check_color(world.mesh(r["object"])[0], r, world.images)
    if kind in ("overlap", "joint"):
        return overlap(world, r, native)
    return {
        "footing": footing,
        "front": front,
        "contact": contact,
        "path": path,
        "portal": path,
        "assembly": assembly,
    }[kind](world, r)


def verify(tests, native):
    world = World()
    rows = []
    for r in tests:
        try:
            code, info = run_test(world, r, native)
        except ValueError as exc:
            code, info = "UNMEASURED", {"message": str(exc)}
        rows.append(
            {
                "id": r["id"],
                "kind": r["kind"],
                "subjects": r.get(
                    "objects", [r["object"]] if "object" in r else r.get("obstacles")
                ),
                "code": code,
                "pass": code is None,
                **info,
            }
        )
    return dict(
        count=len(rows),
        failed=sum(not t["pass"] for t in rows),
        rows=rows,
        scope="Named static geometry only. Contact points and floor grids are samples. Visual review and other objects remain open.",
    )
