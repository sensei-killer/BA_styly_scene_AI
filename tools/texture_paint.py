"""Deterministic filtering for opaque painted pages, without third-party image codecs."""
import numpy as np


def linear_table():
    c = np.arange(256, dtype=np.float32) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def srgb_bytes(values):
    c = np.clip(values, 0, 1)
    s = np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1.0 / 2.4) - 0.055)
    return np.rint(s * 255).astype(np.uint8)


def reduce_page(rgb, divisor):
    """Average integer footprints in linear light. Divisible chart boundaries stay independent."""
    h, w, c = rgb.shape
    if (
        divisor not in (1, 2, 4, 8, 16)
        or w % divisor
        or h % divisor
        or c != 3
        or rgb.dtype != np.uint8
    ):
        raise ValueError("Use an RGB8 page divisible by its reduction factor")
    if divisor == 1:
        return rgb.copy()
    table = linear_table()
    result = np.empty((h // divisor, w // divisor, 3), np.uint8)
    step = max(1, 64 // divisor)
    for y in range(0, h // divisor, step):
        part = table[rgb[y * divisor : (y + step) * divisor]]
        values = part.reshape(-1, divisor, w // divisor, divisor, 3).mean(axis=(1, 3))
        result[y : y + step] = srgb_bytes(values)
    return result


def filter_chart(rgb, w, h):
    """Area filter a single chart before the gutter is extruded."""
    sy, sx = rgb.shape[:2]
    if not (1 <= w <= sx and 1 <= h <= sy):
        raise ValueError("Chart size must fit its source painting")
    values = linear_table()[rgb]
    for axis, count in enumerate((h, w)):
        values = np.moveaxis(values, axis, 0)
        n = len(values)
        if n != count:
            t = np.linspace(0, n, count + 1)
            i = np.minimum(t.astype(int), n - 1)
            integral = np.empty((n + 1, *values.shape[1:]), np.float64)
            integral[0] = 0
            np.cumsum(values, axis=0, dtype=np.float64, out=integral[1:])
            sums = integral[i] + (t - i)[:, None, None] * values[i]
            values = np.diff(sums, axis=0) * (count / n)
        values = np.moveaxis(values, 0, axis)
    return srgb_bytes(values)


def pack(charts, cap, pad):
    """Place padded rectangles on a power-of-two page, with stable tie breaks."""

    def layout(w, h):
        skyline = np.zeros(w, np.int32)
        positions = {}
        for key, xlen, ylen in sorted(items, key=lambda r: (-r[2], -r[1], r[0])):
            if xlen > w or ylen > h:
                return None
            xs = np.r_[0, np.flatnonzero(np.diff(skyline)) + 1]
            xs = xs[xs + xlen <= w]
            y, x = min((int(skyline[x : x + xlen].max()), int(x)) for x in xs)
            if y + ylen > h:
                return None
            positions[key] = (x + pad, y + pad)
            skyline[x : x + xlen] = y + ylen
        return positions

    items = [(key, w + pad * 2, h + pad * 2) for key, (w, h) in charts.items()]
    sizes = [v for v in (32, 64, 128, 256, 512, 1024, 2048, 4096) if v <= cap]
    needed = sum(w * h for _, w, h in items)
    shapes = sorted((w * h, abs(w - h), w, h) for w in sizes for h in sizes if w * h >= needed)
    for _, _, w, h in shapes:
        placement = layout(w, h)
        if placement:
            return w, h, placement
    raise ValueError(
        "Cannot pack painted charts within the requested cap. Split the asset or lower px_m."
    )


def pigment(rgb, style):
    """Piecewise sRGB tone curve with a separate residual color control."""
    if not style:
        return rgb
    levels = np.array([list(bytes.fromhex(code)) for code in style["ramp"]], dtype=np.float32)
    result = np.empty_like(rgb)
    for row in range(0, len(rgb), 128):
        source = rgb[row : row + 128].astype(np.float32)
        r, g, b = source.transpose(2, 0, 1)
        intensity = 0.2126 * r + 0.7152 * g + 0.0722 * b
        index = np.minimum((intensity / 63.75).astype(np.int32), 3)
        t = (intensity / 63.75 - index)[..., None].astype(np.float32)
        color = levels[index] * (1 - t) + levels[index + 1] * t
        color += (source - intensity[..., None]) * style.get("retain_chroma", 0.4)
        mix = style.get("mix", 1.0)
        if style.get("mask") == "cool":
            mix = mix * np.clip((b - r - 5) / 26, 0, 1)[..., None]
        elif style.get("mask") == "neutral":
            mix = mix * np.clip((64 - np.ptp(source, axis=2)) / 40, 0, 1)[..., None]
        result[row : row + 128] = (
            np.rint(source + (color - source) * mix).clip(0, 255).astype(np.uint8)
        )
    return result


def surface_paint(rgb, style, seed):
    """Keep existing artwork under glazing, shallow grout and panel edge paint."""
    rgb = pigment(rgb, style)
    if not style or style.get("finish", "tint") == "tint":
        return rgb
    h, w = rgb.shape[:2]
    y, x = np.indices((h, w), dtype=np.float32)
    u, v = (x + 0.5) / w, (y + 0.5) / h
    a = style.get("variation", 0.65)
    rng = np.random.default_rng(seed)
    result = rgb.astype(np.float32)

    def glaze(mask, target, amount):
        result[:] += (np.asarray(target, np.float32) - result) * (mask * (amount * a))[..., None]

    def stripe(field, center, thickness):
        return np.maximum(0.0, 1.0 - np.abs(field - center) / thickness)

    if style["finish"] == "glass":
        # A few rooms have blinds or a warm interior, with clear space at each mullion.
        n = style.get("panes", 3)
        in_pane = (u * n) % 1
        room = (in_pane > 0.045) & (in_pane < 0.955) & (v > 0.045) & (v < 0.913)
        roofline = rng.uniform(0.57, 0.81, size=10)
        ridge = roofline[np.minimum((u * 10).astype(int), 9)]
        glaze(room & (v > ridge), [38, 46, 63], 0.14)
        for i in range(n):
            pane = room & (u * n >= i) & (u * n < i + 1)
            tint = rng.choice([[253, 228, 185], [42, 47, 75], [124, 161, 167], [203, 217, 226]])
            glaze(pane, tint, rng.uniform(0.04, 0.26))
            if rng.random() < 0.51:
                top = rng.uniform(0.17, 0.60)
                shade = pane & (v < top)
                glaze(shade, [176, 187, 194], 0.39)
                glaze(shade * stripe(v % 0.043, 0.018, 0.009), [235, 227, 209], 0.53)
                glaze(pane * stripe(v, top, 0.012), [33, 44, 61], 0.65)
            if rng.random() < 0.34:
                line = rng.uniform(0.12, 0.28)
                glaze(
                    pane & (v > line) & (v < line + 0.024) & (in_pane > 0.14) & (in_pane < 0.86),
                    [244, 237, 209],
                    0.65,
                )
            if rng.random() < 0.30:
                glaze(pane & (v > 0.68) & (in_pane < 0.32), [49, 58, 74], 0.28)
                glaze(pane & (v > 0.66) & (v < 0.7) & (in_pane < 0.35), [225, 207, 173], 0.34)
        # Preserve mullion paint. Let one broad reflection cross neighboring panes.
        spec = u + v * 0.42 - rng.uniform(0.06, 1.15)
        glaze(room & (spec > 0) & (spec < 0.104), [215, 232, 235], 0.19)
        glaze(room & (spec > 0.12) & (spec < 0.14), [236, 240, 238], 0.24)
        glaze(room * np.exp(-v * 12), [26, 39, 56], 0.39)
        glaze(stripe(v, 0.927, 0.009), [227, 220, 206], 0.58)
        if "surround" in style:
            window_frame(result, u, v, rng, style)
    else:
        edge = np.minimum.reduce((u, 1 - u, v, 1 - v))
        if style["finish"] == "stone":
            # Slight shifts across neighboring slabs, with a dark seam and a raised lip.
            iy = (v * 3).astype(int)
            px = u * 4 + (iy % 2) * 0.5
            tint = rng.normal(0, 5.5, (3, 5))[iy, px.astype(int)]
            result += tint[..., None] * a
            joint = np.minimum(np.abs(px - np.rint(px)) * 0.25, np.abs(v * 3 - np.rint(v * 3)) / 3)
            glaze(np.exp(-joint * 205), [74, 67, 68], 0.7)
            glaze(stripe(joint, 0.008, 0.005), [249, 241, 219], 0.47)
        else:
            glaze(np.exp(-edge * 110), [52, 52, 64], 0.64)
            glaze(stripe(edge, 0.015, 0.009), [245, 238, 213], 0.6)
            mark = rng.uniform(0.32, 0.72)
            glaze(stripe(u, mark, 0.005), [57, 60, 72], 0.27)
            glaze(stripe(u, mark + 0.009, 0.004), [245, 233, 218], 0.39)
        # Hairline paint loss remains confined to the margins.
        for _ in range(9):
            start = rng.uniform(0.05, 0.93)
            y0 = rng.choice([0.012, 0.985]) + rng.uniform(-0.006, 0.006)
            glaze(
                (u > start) & (u < start + rng.uniform(0.014, 0.072)) & (np.abs(v - y0) < 0.005),
                [239, 228, 206],
                0.63,
            )
    return result.round().clip(0, 255).astype(np.uint8)


def window_frame(result, u, v, rng, style):
    """Add a shallow reveal, transom and tile apron to a complete painted bay."""
    color = np.array(list(bytes.fromhex(style["surround"])), dtype=np.float32)
    sill = 1 - style.get("sill", 0.19)
    n = style.get("panes", 3)
    side = 0.044
    top = 0.064
    inside = (u >= side) & (u <= 1 - side) & (v >= top) & (v < sill)

    def over(mask, rgb, mix):
        result[:] += (np.asarray(rgb, np.float32) - result) * (mix * mask)[..., None]

    def band(x, t, r):
        return np.maximum(0.0, 1.0 - np.abs(x - t) / r)

    # Woven curtains behind the glazing. The outer jambs and transom sit in front.
    if rng.random() < 0.75:
        edge = rng.choice([u, 1 - u])
        phase = rng.uniform(0, 6.28)
        drape = (edge < rng.uniform(0.125, 0.29) + 0.04 * np.cos(v * 4.2)) & inside
        ripple = np.sin(edge * 145 + v * 2.3 + phase) + 0.45 * np.sin(edge * 257 - v * 3.1)
        tint = np.array([177, 183, 178]) + 18 * ripple[..., None]
        over(drape, tint, 0.38)
    over((v > top) & (v < sill) & inside, np.array([66, 86, 108]), 0.08)
    near = np.minimum(u, 1 - u)
    over(inside * np.exp(-np.maximum(v - top, 0) * 10), [31, 29, 45], 0.57)
    over(inside * band(v, top + (sill - top) * 0.245, 0.021), [33, 37, 48], 0.86)
    over(inside * band(v, top + (sill - top) * 0.245 + 0.015, 0.008), [191, 203, 202], 0.8)
    for i in range(1, n):
        over(inside * band(u, i / n, 0.009), [37, 39, 51], 0.93)
        over(inside * band(u, i / n + 0.006, 0.004), [204, 205, 195], 0.73)
    # Light stone return, warm thin cladding courses and metal drip edge.
    paint = color + ((u - 0.5) * 6 + (v - 0.5) * 8)[..., None]
    over(~inside, paint, 0.99)
    over((v > sill) * band(v, sill + 0.075, 0.01), color * 0.61, 0.48)
    for i in range(1, 5):
        over((v > sill + 0.055) * band(u, i / 5, 0.003), color * 0.58, 0.66)
        over((v > sill + 0.055) * band(u, i / 5 + 0.005, 0.0035), [249, 238, 220], 0.56)
    over(band(near, side, 0.012), [52, 46, 53], 0.95)
    over(band(near, side - 0.012, 0.006), [249, 234, 218], 0.92)
    over((near >= side) * band(v, top, 0.028), [53, 47, 54], 0.9)
    over((near >= side - 0.014) * band(v, sill, 0.026), [45, 42, 55], 0.92)
    over((near >= side - 0.014) * band(v, sill + 0.018, 0.014), [246, 232, 214], 0.98)
    over(np.clip((v - 0.958) * 22, 0, 1), color * 0.61, 0.9)
    over(band(near, 0.002, 0.008), color * 0.71, 0.81)
