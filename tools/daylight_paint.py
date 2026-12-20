"""Paint material-specific highlights and glazing at the existing chart resolution."""

import numpy as np
from facade_metrics import tame_edges
from texture_paint import pigment, surface_paint


def curve(values, colors):
    ramp = np.array([list(bytes.fromhex(c)) for c in colors], np.float32)
    v = np.clip(values, 0, 1) * (len(colors) - 1)
    i = np.minimum(v.astype(int), len(colors) - 2)
    return ramp[i] + (ramp[i + 1] - ramp[i]) * (v - i)[..., None]


def cloud_band(u, v, rng):
    # A narrow scalloped shape with a flat underside, a soft blue body and a lit rim.
    x = rng.uniform(0.10, 0.90)
    y = rng.uniform(0.34, 0.7)
    extent = rng.uniform(0.14, 0.35)
    dx = (u - x) / extent
    height = v - y + dx * 0.018
    ridge = np.full_like(u, 10.0)
    for a, b, c in [
        (-0.58, 0.064, 0.42),
        (-0.25, 0.115, 0.35),
        (-0.045, 0.15, 0.33),
        (0.26, 0.095, 0.32),
        (0.58, 0.048, 0.38),
    ]:
        delta = dx - a
        arc = b * rng.uniform(0.65, 1.2) * np.sqrt(np.maximum(0, 1 - (delta / c) ** 2))
        ridge = np.minimum(ridge, -arc)
    alpha = np.clip((height - ridge + 0.009) * 85, 0, 1) * np.clip(-height * 95, 0, 1)
    lip = np.clip(1 - abs(height - ridge - 0.009) * 60, 0, 1)
    wisp = np.clip(1 - abs(height + 0.01) * 85, 0, 1) * np.clip(1.35 - abs(dx), 0, 1)
    return alpha * (0.68 + 0.32 * lip) + wisp * 0.25


def skyglass(rgb, paint, seed):
    """Shift cool panes onto one ramp. Retain existing grille, blinds and printed edges."""
    h, w = rgb.shape[:2]
    y, x = np.indices((h, w), dtype=np.float32)
    u, v = (x + 0.5) / w, (y + 0.5) / h
    rng = np.random.default_rng(seed)
    src = rgb.astype(np.float32)
    r, g, b = src.transpose(2, 0, 1)
    cool = (
        np.clip((b - r - 4) / 13, 0, 1)
        * np.clip((g - r + 3) / 9, 0, 1)
        * np.clip((b - g + 13) / 14, 0, 1)
    )
    if paint.get("mask") == "all":
        cool = np.ones_like(r)
    luma = src @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    pick = (cool > 0.48) & (luma > 24) & (luma < 222)
    if pick.sum() < 12:
        raise ValueError("The selected chart has too few cool pane pixels")
    p10, mid, p90 = np.percentile(luma[pick], [10, 50, 90])
    # Bound local normalization to avoid amplifying pixel noise on a nearly flat pane.
    depth = np.maximum(np.where(luma < mid, mid - p10, p90 - mid), 18)
    d = (luma - mid) / depth
    amount = paint.get("variation", 0.55)
    band = 0.50 + 0.247 * d + 0.05 * (v - 0.5) + amount * rng.uniform(-0.042, 0.042)
    target = curve(band, paint["ramp"])
    target += (src - luma[..., None]) * paint.get("retain_chroma", 0.03)
    if amount:
        field = u + 0.36 * v
        pos = rng.uniform(0.02, 1.20)
        ray = np.clip(1 - abs(field - pos) * 7, 0, 1) ** 2
        line = np.clip(1 - abs(field - pos - 0.075) * 160, 0, 1)
        sheen = (0.15 * ray + 0.115 * line) * amount
        if rng.random() < 0.47:
            sheen += 0.50 * amount * cloud_band(u, v, rng)
        sheen *= np.clip((luma - 42) / 45, 0, 1)
        target += ([241, 249, 255] - target) * np.minimum(sheen, 0.75)[..., None]
    # Exclude extreme highlights and shadows from the repaint, keep the cool frame legible.
    mask = cool * np.clip((244 - luma) / 27, 0, 1) * np.clip((luma - 20) / 30, 0, 1)
    result = src + (target - src) * (paint.get("mix", 1) * mask)[..., None]
    return np.rint(result).clip(0, 255).astype(np.uint8)


def continuous_trim(rgb):
    """Keep the cross-section of a long polished strip, never stamp its damage along a sweep."""
    h, w = rgb.shape[:2]
    if max(w, h) < min(w, h) * 3 or min(w, h) < 6:
        raise ValueError("Use continuous trim on an elongated strip at least 6 pixels wide")
    p = rgb if h > w else rgb.transpose(1, 0, 2)
    n = len(p)
    # Reject the end caps, then retain the median crest, gasket and ceramic edge.
    inside = p[n // 5 : n - n // 5].astype(np.float32)
    cross = np.median(inside, axis=0, keepdims=True)
    drift = np.clip(np.median(p - cross, axis=1, keepdims=True), -6, 6)
    out = (cross + 0.45 * drift).round().clip(0, 255).astype(np.uint8)
    return out if h > w else out.transpose(1, 0, 2)


def artwork(rgb, style, seed):
    if style.get("finish") == "ribbon":
        return continuous_trim(pigment(rgb, style))
    if style.get("finish") == "skyglass":
        return skyglass(rgb, style, seed)
    if style.get("finish") == "clean":
        return tame_edges(pigment(rgb, style), style.get("depth", 5), style.get("contrast", 44))
    return surface_paint(rgb, style, seed)


def fitted_regions(shape, layout):
    """Check every fitted gutter, including neighbors outside the requested edits."""
    h, w = shape
    if (
        not isinstance(layout, dict)
        or type(layout.get("padding")) is not int
        or not 0 <= layout["padding"] <= 128
    ):
        raise ValueError("Malformed fitted padding")
    if not isinstance(layout.get("charts"), list) or not layout["charts"]:
        raise ValueError("No fitted charts")
    grid = layout.get("grid")
    if grid is not None and (
        not isinstance(grid, list)
        or len(grid) != 2
        or any(type(k) is not int or k < 1 for k in grid)
    ):
        raise ValueError("Malformed source grid")
    pad = layout["padding"]
    occupied = np.zeros((h, w), bool)
    regions = {}
    for chart in layout["charts"]:
        if (
            not isinstance(chart, dict)
            or type(chart.get("tile")) is not int
            or chart["tile"] < 0
            or (grid and chart["tile"] >= grid[0] * grid[1])
        ):
            raise ValueError("Invalid fitted tile")
        rect = chart.get("rect")
        if not isinstance(rect, list) or len(rect) != 4 or any(type(k) is not int for k in rect):
            raise ValueError("Malformed fitted rectangle")
        x, y, dx, dy = rect
        if min(x, y) < pad or min(dx, dy) < 2 or x + dx + pad > w or y + dy + pad > h:
            raise ValueError("Clipped fitted rectangle or padding")
        part = occupied[y - pad : y + dy + pad, x - pad : x + dx + pad]
        if part.any():
            raise ValueError("Overlapping fitted guard bands")
        part[:] = True
        regions[tuple(rect)] = chart["tile"]
    return regions


def retouch(rgb, jobs, paints, layout=None):
    """Choose an existing chart, paint within its guard band, and rebuild the bleed."""
    h, w = rgb.shape[:2]
    used = np.zeros((h, w), bool)
    result = rgb.copy()
    regions = fitted_regions((h, w), layout) if layout is not None else {}
    ledger = []
    for job in jobs:
        if "tiles" in job:
            rows = [r for r, tile in regions.items() if tile in job["tiles"]]
            if set(job["tiles"]) != {regions[r] for r in rows}:
                raise ValueError("All requested tiles must be present in the fitted layout")
        else:
            rows = list(map(tuple, job["charts"]))
        for i, rect in enumerate(rows):
            x, y, dx, dy = rect
            if layout and rect not in regions:
                raise ValueError("Use complete fitted charts")
            pad = layout["padding"] if layout else job.get("padding", 0)
            if layout and "padding" in job and pad != job["padding"]:
                raise ValueError("Retain the fitted padding")
            if min(x, y) < pad or min(dx, dy) < 2 or x + dx + pad > w or y + dy + pad > h:
                raise ValueError("Out-of-bounds chart or padding")
            box = np.s_[y - pad : y + dy + pad, x - pad : x + dx + pad]
            if used[box].any():
                raise ValueError("Retouch charts or padding overlap")
            used[box] = True
            src = rgb[y : y + dy, x : x + dx]
            seed = job.get("seed", 0) + i
            painted = artwork(src, paints[job["paint"]], seed)
            result[box] = np.pad(painted, ((pad, pad), (pad, pad), (0, 0)), mode="edge")
            ledger.append(dict(rect=list(rect), paint=job["paint"], seed=seed, padding=pad))
    return result, ledger
