"""UV0 footprint and paint measurements in scene meters. Requires NumPy, no Blender."""

import numpy as np


def footprint(xyz, uv_px):
    """Return surface areas, geometric-mean density, min/max axis densities and facing."""
    xyz = np.asarray(xyz, dtype=np.float64)
    uv_px = np.asarray(uv_px, dtype=np.float64)
    if not np.isfinite(xyz).all() or not np.isfinite(uv_px).all():
        raise ValueError("Nonfinite vertex or UV")
    a, b = xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0]
    n = np.cross(a, b)
    double_area = np.linalg.norm(n, axis=1)
    ok = double_area > 1e-12
    safe = np.where(ok, double_area, 1.0)
    u, v = uv_px[:, 1] - uv_px[:, 0], uv_px[:, 2] - uv_px[:, 0]
    det = np.abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]) / safe
    # Jacobian in the triangle's own orthonormal frame, without a batched SVD.
    length = np.where(ok, np.linalg.norm(a, axis=1), 1.0)
    x = u / length[:, None]
    y = (v * length[:, None] - x * np.sum(a * b, axis=1)[:, None]) / safe[:, None]
    half_trace = np.sum(x * x + y * y, axis=1) / 2
    high = np.sqrt(half_trace + np.sqrt(np.maximum(half_trace**2 - det**2, 0)))
    low = det / np.where(high > 0, high, 1.0)
    return np.column_stack((double_area * 0.5, np.sqrt(det), low, high, n[:, 2] / safe))


def quantiles(x, w, fractions=(0.1, 0.5, 0.9)):
    x, w = np.asarray(x), np.asarray(w)
    order = np.argsort(x)
    cdf = np.cumsum(w[order], dtype=np.float64)
    if not len(cdf) or cdf[-1] <= 0:
        raise ValueError("Quantiles need positive surface area")
    index = np.searchsorted(cdf, np.asarray(fractions) * cdf[-1])
    return x[order[index]].astype(np.float64).round(3).tolist()


def coverage(stats):
    a, d, low, high = stats[:, :4].T
    total = float(a.sum())
    valid = d > 1e-6
    area = float(a[valid].sum())
    result = {
        "area_m2": round(total, 6),
        "triangles": len(d),
        "collapsed_m2": round(total - area, 6),
        "collapsed_fraction": round((total - area) / total, 7) if total else None,
        "collapsed_triangles": int((~valid).sum()),
    }
    if area:
        result.update(
            px_m=quantiles(d[valid], a[valid]),
            thin_px_m=quantiles(low[valid], a[valid]),
            wide_px_m=quantiles(high[valid], a[valid]),
            stretched_fraction=round(float(a[valid & (high > 4 * low)].sum()) / area, 5),
        )
    return result


def surface_points(xyz, uv, areas, n):
    """Deterministic area-stratified samples and a second point 25 mm away on the same face."""
    k = np.arange(n, dtype=np.float64) + 0.5
    cdf = np.cumsum(areas, dtype=np.float64)
    index = np.searchsorted(cdf, k / n * cdf[-1])
    a = np.sqrt((k * 0.7548776662466927) % 1)
    b = (k * 0.5698402909980532) % 1
    weights = np.column_stack((1 - a, a * (1 - b), a * b))
    tri = xyz[index]
    maps = uv[index]
    point = np.einsum("ij,ijk->ik", weights, tri)
    coord = np.einsum("ij,ijk->ik", weights, maps)
    # Each segment stays inside its triangle. Omit tiny faces with no such segment.
    lengths = np.linalg.norm(tri - point[:, None], axis=2)
    rows = np.arange(n)
    pick = np.argmax(lengths, axis=1)
    dist = lengths[rows, pick]
    t = np.minimum(1.0, 0.025 / np.maximum(1e-12, dist))
    other = coord + t[:, None] * (maps[rows, pick] - coord)
    return coord, other, dist >= 0.025


def bilinear(raw, p, repeat):
    """Read bottom-up sRGB bytes at continuous UV coordinates."""
    h, w = raw.shape[:2]
    uv = (p % 1 if repeat else p.clip(0, 1)) * [w, h] - 0.5
    ij = np.floor(uv).astype(np.int64)
    x, y = (uv - ij).T[:, :, None]
    i, j = ij.T
    if repeat:
        l, r = i % w, (i + 1) % w
        b, t = j % h, (j + 1) % h
    else:
        l, r = i.clip(0, w - 1), (i + 1).clip(0, w - 1)
        b, t = j.clip(0, h - 1), (j + 1).clip(0, h - 1)
    return (raw[b, l] * (1 - x) + raw[b, r] * x) * (1 - y) + (
        raw[t, l] * (1 - x) + raw[t, r] * x
    ) * y


def paint_samples(xyz, uv, areas, raw, repeat, cutoff):
    n = int(np.clip(np.sqrt(areas.sum()) * 256, 96, 6144))
    p, q, valid = surface_points(xyz, uv, areas, n)
    left, right = bilinear(raw, p, repeat), bilinear(raw, q, repeat)
    weight = np.full(n, areas.sum() / n)
    keep = left[:, 3] >= cutoff
    valid &= right[:, 3] >= cutoff
    delta = np.max(np.abs(left[:, :3] - right[:, :3]), axis=1)
    return np.column_stack((weight, left[:, :3], np.where(valid, delta, -1)))[keep]


def colors(samples):
    if not len(samples):
        return {"samples": 0}
    w = samples[:, 0]
    rgb = samples[:, 1:4]
    lum = rgb @ [0.2126, 0.7152, 0.0722]
    gain = rgb[:, 2] - rgb[:, 0]
    delta = samples[:, 4]
    valid = delta >= 0
    summary = dict(
        samples=len(rgb),
        sampled_m2=round(float(w.sum()), 6),
        srgb=np.average(rgb, weights=w, axis=0).round(2).tolist(),
        luma=quantiles(lum, w),
        blue_minus_red=quantiles(gain, w),
        chroma=quantiles(np.ptp(rgb, axis=1), w),
        detail_samples=int(valid.sum()),
        detail_m2=round(float(w[valid].sum()), 6),
    )
    if np.any(valid):
        summary["detail_25mm"] = quantiles(delta[valid], w[valid], [0.5, 0.9, 0.99])
        summary["detail_mean"] = round(float(np.average(delta[valid], weights=w[valid])), 3)
    # Five equal-area lightness bands. Split the weights at exact boundaries.
    ids = lum.argsort(kind="stable")
    high = np.cumsum(w[ids])
    low = high - w[ids]
    tones = []
    for start, end in zip(np.arange(5), np.arange(1, 6)):
        weights = (
            np.minimum(high, end * high[-1] / 5) - np.maximum(low, start * high[-1] / 5)
        ).clip(0)
        tone = np.average(rgb[ids], weights=weights, axis=0)
        tones.append(bytes(tone.round().astype(np.uint8)).hex().upper())
    summary["bands_srgb"] = tones
    return summary


def assess(report, files, request):
    """Compare measurements with explicit per-role targets and a total matched-page budget."""
    roles = {}
    matches = {}
    for name, ref in request.get("targets", {}).items():
        row = report.get(name, {})
        diff = {}
        for key, field, ratio in (
            ("density_ratio", "px_m", True),
            ("detail_ratio", "detail_mean", True),
            ("luma_delta", "luma", False),
            ("bias_delta", "blue_minus_red", False),
        ):
            value = row.get(field)
            if isinstance(value, list):
                value = value[1]
            if value is not None:
                diff[key] = round(value / ref[field] if ratio else abs(value - ref[field]), 6)
        matches[name] = dict(reference=ref, **diff)
    failed = []
    unknown = []
    missing = sorted(
        {r["role"] for r in request["roles"] if not report.get(r["role"], {}).get("samples")}
    )
    for rule in request["roles"]:
        name = rule["role"]
        row = {**report.get(name, {}), **matches.get(name, {})}
        for key, field, q in (
            ("range_px_m", "px_m", 1),
            ("range_density_ratio", "density_ratio", None),
            ("range_detail_ratio", "detail_ratio", None),
            ("max_luma_delta", "luma_delta", None),
            ("max_bias_delta", "bias_delta", None),
            ("range_blue_minus_red", "blue_minus_red", 1),
            ("range_luma", "luma", 1),
            ("range_detail", "detail_mean", None),
            ("max_p90_px_m", "px_m", 2),
            ("min_thin_px_m", "thin_px_m", 0),
            ("max_stretched", "stretched_fraction", None),
            ("max_collapsed", "collapsed_fraction", None),
        ):
            if key not in rule or key in roles.get(name, {}):
                continue
            value = row.get(field)
            if value is not None and q is not None:
                value = value[q]
            goal = rule[key]
            if value is None:
                ok = None
                unknown.append([name, key])
            elif key.startswith("range"):
                ok = goal[0] <= value <= goal[1]
            else:
                ok = value <= goal if key.startswith("max") else value >= goal
            if ok is False:
                failed.append([name, key])
            roles.setdefault(name, {})[key] = {"value": value, "goal": goal, "pass": ok}
    pages = [p for f in files for p in f["pages"].values()]
    texels = sum(p["width"] * p["height"] for p in pages)
    side = max((max(p["width"], p["height"]) for p in pages), default=0)
    budget = {}
    for key, observed in (("max_texels", texels), ("max_page_side", side)):
        if key in request:
            ok = observed <= request[key]
            budget[key] = {"value": observed, "goal": request[key], "pass": ok}
            if not ok:
                failed.append(["pages", key])
    if request.get("require_complete"):
        ignored = {
            "Outside roles",
            "Outside object roles",
            "Linked at same scale",
            "Unused slot",
            "Unclassified triangles",
        }
        for i, f in enumerate(files, 1):
            if not f["pages"]:
                unknown.append([i, "No matching pages"])
            unknown.extend([i, k] for k, n in f["skipped"].items() if n and k not in ignored)
    if failed:
        status, code = "failed", "TEXTURE_LIMIT"
    elif missing or unknown:
        status, code = "needs_review", "TEXTURES_INCOMPLETE"
    else:
        status, code = "ok", "TEXTURES_MEASURED"
    return (
        status,
        code,
        dict(
            matches=matches,
            reference_sha256=request.get("reference_sha256"),
            limits=roles,
            budget=budget,
            missing=missing,
            unmeasured=unknown,
            failed=failed,
            texels=texels,
            largest_side=side,
        ),
    )
