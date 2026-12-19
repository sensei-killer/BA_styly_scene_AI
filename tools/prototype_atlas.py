"""Map painted prototype charts by physical span, including shared trim strips."""

import math
import numpy as np

from texture_paint import pack, filter_chart


def chart_sizes(skin, specs, density):
    recipes = {v["id"]: v for v in specs}
    spans = {key: np.zeros(2) for key in recipes}
    pieces = []
    for ids, (key, coords) in zip(skin.faces, skin.charts):
        xyz = np.array([skin.vertices[i] for i in ids])
        uv = np.array(coords, dtype=np.float64)
        # Normalize to a full painted chart, not the area of one clipped wall quad.
        matrix, _, rank, _ = np.linalg.lstsq(uv[1:] - uv[0], xyz[1:] - xyz[0], rcond=None)
        if rank < 2:
            raise ValueError("A painted face needs two UV directions")
        size = np.linalg.norm(matrix, axis=1)
        # On small unlabelled returns preserve scale by rotating or cropping the same art.
        reuse = recipes[key]["style"] in ("plain", "enamel", "stone", "timber") and np.array_equal(
            uv, [[0, 0], [1, 0], [1, 1], [0, 1]]
        )
        if reuse and size[1] > size[0]:
            uv = np.column_stack((uv[:, 1], 1 - uv[:, 0]))
            size = size[::-1]
        spans[key] = np.maximum(spans[key], size)
        pieces.append((key, uv, size, reuse))
    dims = {}
    for key, extent in spans.items():
        item = recipes[key]
        label = item.get("label", "")
        min_w, min_h = {
            "sign": (max(48, len(label) * 11), 32),
            "access": (max(96, len(label) * 9), 132),
            "vent": (52, 80),
            "glass": (48, 48),
        }.get(item["style"], (6, 6))
        w, h = (min(496, int(math.ceil(x * density)) + 1) for x in extent)
        dims[key] = (min(496, max(w, min_w)), min(496, max(h, min_h)))
    adjusted = []
    for key, uv, size, reuse in pieces:
        if reuse:
            ratio = np.minimum(1, np.maximum(size / spans[key], 1 / (np.asarray(dims[key]) - 1)))
            uv = (uv - 0.5) * ratio + 0.5
        adjusted.append((key, uv.tolist()))
    skin.charts = adjusted
    return dims


def allocate(skin, specs, colors, seed, paint, budget):
    density = budget.get("px_m", 120)
    pad = budget.get("padding", 4)
    dims = chart_sizes(skin, specs, density)
    w, h, origins = pack(dims, budget.get("max_side", 2048), pad)
    data = np.zeros((h, w, 3), np.uint8)
    charts = {}
    for i, spec in enumerate(specs):
        key = spec["id"]
        x, y = origins[key]
        dx, dy = dims[key]
        source = paint(spec, colors, np.random.default_rng(seed + i))
        cell = filter_chart(source, dx, dy)
        data[y - pad : y + dy + pad, x - pad : x + dx + pad] = np.pad(
            cell, ((pad, pad), (pad, pad), (0, 0)), mode="edge"
        )
        charts[key] = dict(
            x=x,
            y=y,
            width=dx,
            height=dy,
            pad=pad,
            role=spec["role"],
            style=spec["style"],
            base_hex=colors[spec["role"]],
        )
    return data, charts
