"""Numerical checks independent of Blender. The footprint estimate is not an exact union."""
import math


def _check_point(p):
    if len(p) != 3 or not all(math.isfinite(x) for x in p):
        raise ValueError("Expected three finite coordinates")
    return tuple(p)


def anchors(rule):
    """Return (area/line samples, perimeter probes). Coordinates are subject-local."""
    count = rule["samples"]
    if type(count) is not int or not 2 <= count <= 256:
        raise ValueError("samples must be an integer from 2 to 256")
    if rule["kind"] == "sill":
        a, b = (_check_point(rule[key]) for key in ("left", "right"))
        if a == b:
            raise ValueError("Sill endpoints must differ")
        return [
            tuple(x + (y - x) * i / (count - 1) for x, y in zip(a, b)) for i in range(count)
        ], []
    if rule["kind"] != "disk":
        raise ValueError("kind must be sill or disk")
    x, y, z = _check_point(rule["center"])
    radius = rule["radius"]
    if not math.isfinite(radius) or radius <= 0:
        raise ValueError("radius must be positive")
    values = [2 * (i + 0.5) / count - 1 for i in range(count)]
    area = [
        (x + radius * u, y + radius * v, z) for u in values for v in values if u * u + v * v <= 1
    ]
    angles = [math.tau * i / (4 * count) for i in range(4 * count)]
    edge = [(x + radius * math.cos(t), y + radius * math.sin(t), z) for t in angles]
    return area, edge


def contact(rule, measure):
    """measure(local_point) returns signed gap in world meters, or None on a miss."""
    tol = rule["tolerance_m"]
    if not math.isfinite(tol) or tol < 0:
        raise ValueError("Invalid tolerance")
    points, edge = anchors(rule)
    hits = [measure(p) for p in points + edge]
    if not all(x is None or math.isfinite(x) for x in hits):
        raise ValueError("Non-finite ray result")
    failures = [n for n, x in enumerate(hits) if x is None or abs(x) > tol]
    uncovered = sum(n < len(points) for n in failures)
    values = [v for v in hits if v is not None]
    return {
        "pass": not failures,
        "samples": len(points),
        "perimeter_samples": len(edge),
        "support_fraction": round((len(points) - uncovered) / len(points), 6),
        "perimeter_failures": len(failures) - uncovered,
        "ray_misses": hits.count(None),
        "min_gap_m": round(min(values), 6) if values else None,
        "max_gap_m": round(max(values), 6) if values else None,
        "failed_samples": len(failures),
        "first_bad_local": (points + edge)[failures[0]] if failures else None,
    }


def seam_levels(rgb, levels=4, ratio_limit=1.75, min_excess=1.0):
    """Compare the wrapped neighbor step with all internal steps on each axis.
    Input is an H x W x 3 array of sRGB values in [0,255], top or bottom up.
    """
    import numpy as np

    img = np.asarray(rgb, dtype="f")
    if img.ndim != 3 or img.shape[-1] != 3 or min(img.shape[:2]) < 2:
        raise ValueError("Need an RGB tile at least 2 by 2")
    if not np.isfinite(img).all() or img.min() < 0 or img.max() > 255.001:
        raise ValueError("Invalid color values")
    if (
        type(levels) is not int
        or not 1 <= levels <= 16
        or not math.isfinite(ratio_limit)
        or ratio_limit <= 1
        or not math.isfinite(min_excess)
        or min_excess < 0
    ):
        raise ValueError("Invalid seam settings")
    result = []
    for level in range(levels):
        h, w, _ = img.shape
        for axis, arr in (("V", img), ("U", img.swapaxes(0, 1))):
            edge = float(abs(arr[0] - arr[-1]).mean())
            # Chunk rows so large source textures don't need another full-size array.
            sums = []
            for j in range(0, len(arr) - 1, 64):
                rows = arr[j : j + 65]
                sums.append(float(abs(rows[1:] - rows[:-1]).sum(dtype="d")))
            interior = sum(sums) / ((len(arr) - 1) * arr[0].size)
            ratio = edge / max(interior, 0.001)
            result.append(
                {
                    "axis": axis,
                    "level": level,
                    "size": [w, h],
                    "edge": round(edge, 4),
                    "inside": round(interior, 4),
                    "ratio": round(ratio, 4),
                    "pass": not (edge - interior > min_excess and ratio > ratio_limit),
                }
            )
        if min(h, w) < 4 or h % 2 or w % 2:
            break
        img = img.reshape(h // 2, 2, w // 2, 2, 3).mean(axis=(1, 3))
    return result
