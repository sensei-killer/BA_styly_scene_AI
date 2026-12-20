"""World-space evidence for linear ambient visibility on level receivers."""

import numpy as np


def hemisphere(count):
    j = np.arange(count, dtype=float) + 0.5
    z = np.sqrt(j / count)
    r = np.sqrt(1 - z * z)
    return np.column_stack((r * np.cos(j * 2.39996323), r * np.sin(j * 2.39996323), z))


def bilinear(page, uv):
    """UVs and page rows both start at the bottom left."""
    size = np.array(page.shape[::-1])
    x, y = np.clip(uv * size - 0.5, 0, size - 1.00001).T
    i, j = x.astype(int), y.astype(int)
    k, l = x - i, y - j
    return ((1 - k) * page[j, i] + k * page[j, i + 1]) * (1 - l) + (
        (1 - k) * page[j + 1, i] + k * page[j + 1, i + 1]
    ) * l


def probes(xyz, uv):
    # Stay inside each triangle. Centroids alone miss dark fans close to a radial seam.
    bary = np.array(
        [
            [1 / 3] * 3,
            [0.7, 0.15, 0.15],
            [0.15, 0.7, 0.15],
            [0.15, 0.15, 0.7],
            [0.44, 0.44, 0.12],
            [0.12, 0.44, 0.44],
            [0.44, 0.12, 0.44],
        ]
    )
    a, b, c = xyz.transpose(1, 0, 2)
    area = np.cross(b - a, c - a)[:, 2] / 2
    if (area <= 0).any():
        raise ValueError("A contact probe requires an upward triangle")
    return (
        (bary @ xyz).reshape(-1, 3),
        (bary @ uv).reshape(-1, 2),
        np.repeat(area / len(bary), len(bary)),
    )


def residual(expected, measured, positions, area, tolerance):
    delta = expected - measured
    order = np.argsort(-delta)
    dark = delta > tolerance
    bright = delta < -tolerance
    worst = [
        dict(
            at_m=positions[i].round(5).tolist(),
            expected=round(float(expected[i]), 4),
            measured=round(float(measured[i]), 4),
        )
        for i in order[dark[order]][:5]
    ]
    return dict(
        probes=len(delta),
        surface_m2=round(float(area.sum()), 6),
        mean_abs=round(float(np.average(abs(delta), weights=area)), 6),
        dark_m2=round(float(area[dark].sum()), 6),
        light_m2=round(float(area[bright].sum()), 6),
        dark_fraction=float(area[dark].sum() / area.sum()),
        light_fraction=float(area[bright].sum() / area.sum()),
        dark_probes=int(dark.sum()),
        light_probes=int(bright.sum()),
        worst=worst,
        brightest=[
            dict(
                at_m=positions[i].round(5).tolist(),
                expected=round(float(expected[i]), 4),
                measured=round(float(measured[i]), 4),
            )
            for i in order[bright[order]][::-1][:5]
        ],
    )


class Strip:
    """Reserve whole rectangles above every previous UV, including all filter margins."""

    def __init__(self, width, height, top, padding):
        self.width, self.height = width, height
        self.padding = padding
        self.x = 0
        self.y = self.next_y = int(np.ceil(top * height)) + padding
        self.first = self.y

    def allocate(self, points, density, max_pixels=1000000):
        lo = points.min(axis=0)
        span = np.ceil((points.max(axis=0) - lo) * density).astype(int)
        pad = self.padding
        w, h = span + 1 + 2 * pad
        if min(span) < 1:
            raise ValueError("Empty contact region")
        if int(w) * int(h) > max_pixels:
            raise ValueError("Split this projection or reduce the sample budget")
        x, y, w, h, rotate = self.place(int(w), int(h))
        uv = (points - lo) * density
        if rotate:
            uv = np.column_stack((uv[:, 1], span[0] - uv[:, 0]))
        uv = (uv + np.array([x, y]) + pad + 0.5) / [self.width, self.height]
        u, v = np.meshgrid(np.arange(w) - pad, np.arange(h) - pad)
        samples = np.stack((span[0] - v, u) if rotate else (u, v), axis=-1)
        return uv, (lo + samples.reshape(-1, 2) / density), [x, y, w, h]

    def place(self, w, h):
        options = []
        for rotate, xw, yh in [(False, w, h), (True, h, w)]:
            if xw > self.width:
                continue
            x = self.x if self.x + xw <= self.width else 0
            y = self.y if x else self.next_y
            if y + yh <= self.height:
                options.append((max(self.next_y, y + yh), y, rotate, x, int(xw), int(yh)))
        if not options:
            raise ValueError("No free upper strip. Split the request or reduce the density.")
        end, y, rotate, x, w, h = min(options)
        self.x = x + w
        self.y = y
        self.next_y = int(end)
        return x, y, w, h, rotate


class FreeSpace(Strip):
    """Protect all existing triangles and their bleed on a conservative four-pixel grid."""

    def __init__(self, width, height, triangles, padding):
        super().__init__(width, height, 0, padding)
        rows, cols = height // 4, width // 4
        diff = np.zeros((rows + 1, cols + 1), np.int32)
        for uv in triangles:
            lo = np.floor((uv.min(axis=1) * [width, height] - padding) / 4)
            hi = np.ceil((uv.max(axis=1) * [width, height] + padding) / 4)
            x, y = lo.clip(0, [cols, rows]).astype(int).T
            x1, y1 = hi.clip(0, [cols, rows]).astype(int).T
            for row, col, sign in [(y, x, 1), (y1, x1, 1), (y, x1, -1), (y1, x, -1)]:
                np.add.at(diff, (row, col), sign)
        self.taken = diff.cumsum(0, dtype=np.int32).cumsum(1, dtype=np.int32)[:-1, :-1] > 0

    def place(self, w, h):
        v = np.pad(self.taken, ((1, 0), (1, 0))).cumsum(0, dtype=np.int32).cumsum(1, dtype=np.int32)
        rows, cols = self.taken.shape
        choices = []
        for dx, dy, rotate in ((w, h, False), (h, w, True)):
            a, b = (dx + 3) // 4, (dy + 3) // 4
            if b > rows or a > cols:
                continue
            sums = v[b:, a:] + v[:-b, :-a] - v[b:, :-a] - v[:-b, a:]
            j = int(np.argmin(sums))
            if sums.flat[j]:
                continue
            y, x = divmod(j, cols - a + 1)
            choices.append((y + b, x, y, b, a, dx, dy, rotate))
        if not choices:
            raise ValueError("No proven empty AO rectangle large enough")
        _, x, y, b, a, dx, dy, rotate = min(choices)
        self.taken[y : y + b, x : x + a] = True
        return x * 4, y * 4, dx, dy, rotate
