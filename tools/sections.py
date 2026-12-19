"""Triangle sections in world meters. The optional C++ backend uses the same rules."""
from math import sqrt


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(a):
    d = dot(a, a)
    if d < 1e-23:
        raise ValueError("Degenerate triangle or direction")
    return mul(a, 1 / sqrt(d))


def normal(t):
    return unit(cross(sub(t[1], t[0]), sub(t[2], t[0])))


def clip(points, n, base):
    """Retain the closed half-space dot(p - base, n) >= 0."""
    if not points:
        return []
    result = []
    a = points[-1]
    u = dot(sub(a, base), n)
    for b in points:
        v = dot(sub(b, base), n)
        if (u >= 0) != (v >= 0):
            result.append(add(a, mul(sub(b, a), u / (u - v))))
        if v >= 0:
            result.append(b)
        a, u = b, v
    return result


def interval(face, base, n, axis, tol):
    ds = [dot(sub(p, base), n) for p in face]
    if min(ds) >= -tol or max(ds) <= tol:
        return None
    values = []
    for i, j in ((0, 1), (1, 2), (2, 0)):
        if (ds[i] < 0) != (ds[j] < 0):
            point = add(face[i], mul(sub(face[j], face[i]), ds[i] / (ds[i] - ds[j])))
            values.append((dot(point, axis), point))
    return min(values), max(values)


def classify(a, b, u, v, tolerance, min_area):
    axis = cross(u, v)
    if dot(axis, axis) < 1e-8:
        if any(abs(dot(sub(p, a[0]), u)) > tolerance for p in b):
            return None
        polygon = b
        for i, j in ((0, 1), (1, 2), (2, 0)):
            polygon = clip(polygon, cross(u, sub(a[j], a[i])), a[i])
            if len(polygon) < 3:
                return None
        offsets = [sub(p, polygon[0]) for p in polygon[1:]]
        area = abs(sum(dot(cross(p, q), u) for p, q in zip(offsets, offsets[1:]))) * 0.5
        if area < min_area:
            return None
        point = tuple(sum(row) / len(polygon) for row in zip(*polygon))
        return (2 if dot(u, v) > 0 else 3, area, point)
    axis = unit(axis)
    left = interval(a, b[0], v, axis, tolerance)
    if not left:
        return None
    right = interval(b, a[0], u, axis, tolerance)
    if not right:
        return None
    lo = max(left[0][0], right[0][0])
    hi = min(left[1][0], right[1][0])
    if hi - lo <= tolerance:
        return None
    p = add(left[0][1], mul(axis, (lo + hi) * 0.5 - left[0][0]))
    return 1, hi - lo, p


def bounds(triangle):
    columns = tuple(zip(*triangle))
    return tuple(map(min, columns)), tuple(map(max, columns))


def candidates(faces, labels, mode, tol):
    limits = list(map(bounds, faces))
    widths = [max(b[1][i] for b in limits) - min(b[0][i] for b in limits) for i in range(3)]
    axis = widths.index(max(widths))
    others = ((axis + 1) % 3, (axis + 2) % 3)
    active = []
    for i in sorted(range(len(limits)), key=lambda k: limits[k][0][axis]):
        low, high = limits[i]
        active = [j for j in active if limits[j][1][axis] + tol >= low[axis]]
        for j in active:
            same = labels[i] == labels[j]
            if (mode == "between" and same) or (mode == "within" and not same):
                continue
            start, stop = limits[j]
            if all(start[d] <= high[d] + tol and stop[d] + tol >= low[d] for d in others):
                yield min(i, j), max(i, j)
        active.append(i)


def scan(faces, labels, mode="between", tolerance=0.000064, min_area=0.000003, native=None):
    if not faces or len(faces) != len(labels) or mode not in ("all", "between", "within"):
        raise ValueError("Use a labeled, nonempty triangle batch")
    normals = [normal(t) for t in faces]
    if native:
        return compiled(faces, labels, mode, tolerance, min_area, native)
    rows = []
    for i, j in candidates(faces, labels, mode, tolerance):
        item = classify(faces[i], faces[j], normals[i], normals[j], tolerance, min_area)
        if item:
            rows.append((i, j, *item))
            if len(rows) > 500000:
                raise ValueError("Split an excessively dense intersection batch")
    return sorted(rows)


def compiled(faces, labels, mode, tol, area, native):
    # The path comes from a fresh local compilation, never from a scene or JSON.
    import ctypes as c
    import numpy as np

    xyz = np.ascontiguousarray(faces, dtype=np.float64)
    ids = np.ascontiguousarray(labels, dtype=np.int32)
    if (
        xyz.shape != (len(faces), 3, 3)
        or ids.shape != (len(faces),)
        or len(faces) > 2000000
        or not np.isfinite(xyz).all()
    ):
        raise ValueError("Invalid or oversized intersection batch")
    scan_fn = c.CDLL(native).section_scan
    scan_fn.restype = c.c_longlong
    scan_fn.argtypes = [
        c.c_int,
        c.c_void_p,
        c.c_int,
        c.c_void_p,
        c.c_int,
        c.c_double,
        c.c_double,
        c.c_int,
        c.c_void_p,
    ]
    cap = 1024
    while True:
        output = np.empty((cap, 7), np.float64)
        count = scan_fn(
            len(faces),
            xyz.ctypes.data,
            len(ids),
            ids.ctypes.data,
            {"all": 4, "between": 5, "within": 6}[mode],
            tol,
            area,
            cap,
            output.ctypes.data,
        )
        if count < 0 or count > 500000:
            raise ValueError("Invalid or excessively dense native intersection batch")
        if count <= cap:
            return sorted(
                (int(i), int(j), int(k), float(size), (float(x), float(y), float(z)))
                for i, j, k, size, x, y, z in output[:count]
            )
        cap = count
