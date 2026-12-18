"""Unit tests run outside Blender. Only the tile tests need numpy."""
import math
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "example"))
from scene_metrics import anchors, contact, seam_levels

try:
    import numpy as np
    import paint
    import paint_checks as detail
    from brush import LETTERS
except ModuleNotFoundError as ex:
    if ex.name != "numpy":
        raise
    np = None


class Geometry(unittest.TestCase):
    disk = dict(kind="disk", center=[0, 0, 0], radius=1, samples=40, tolerance_m=0.003)
    line = dict(kind="sill", left=[-1, 0, 0], right=[1, 0, 0], samples=5, tolerance_m=0.003)

    def test_perimeter_is_checked_separately(self):
        # A thin unsupported rim falls between the grid centers.
        result = contact(self.disk, lambda p: 0 if math.hypot(*p[:2]) < 0.999999 else None)
        self.assertFalse(result["pass"])
        self.assertEqual(result["support_fraction"], 1)
        self.assertEqual(result["perimeter_failures"], 160)

    def test_center_can_land_on_an_edge(self):
        result = contact(self.disk, lambda p: 0 if p[0] <= 0 else None)
        self.assertFalse(result["pass"])
        self.assertEqual(result["support_fraction"], 0.5)
        self.assertGreater(result["ray_misses"], 0)

    def test_ground_gap_and_burial(self):
        self.assertEqual(anchors(self.line)[0][2], (0, 0, 0))
        self.assertTrue(contact(self.line, lambda _: 0)["pass"])
        self.assertFalse(contact(self.line, lambda p: p[0] * 0.01)["pass"])
        self.assertEqual(contact(self.line, lambda p: -0.015)["min_gap_m"], -0.015)
        self.assertEqual(contact(self.line, lambda p: 0.11)["failed_samples"], 5)

    def test_invalid_rules(self):
        for patch in (
            {"samples": 1},
            {"samples": 3.5},
            {"radius": -1},
            {"kind": "disc"},
            {"center": [0, 0, float("nan")]},
            {"tolerance_m": -1},
        ):
            with self.assertRaises(ValueError):
                contact({**self.disk, **patch}, lambda p: 0)
        with self.assertRaises(ValueError):
            contact(self.line, lambda _: math.nan)


@unittest.skipIf(np is None, "numpy is only needed for pixel tests")
class Textures(unittest.TestCase):
    def test_tile_wrap_and_axis(self):
        clean = paint.road(1207)
        self.assertTrue(all(d["pass"] for d in seam_levels(clean, 5)))
        self.assertTrue(np.array_equal(clean, paint.road(1207)))
        bad = paint.road(1207, True)
        for tile, axis in ((bad, "U"), (bad.transpose(1, 0, 2), "V")):
            rows = seam_levels(tile, 5)
            self.assertEqual([d["axis"] for d in rows if not d["pass"]], [axis] * 5)
        self.assertAlmostEqual(seam_levels(bad)[1]["edge"], 35.9648, places=3)

    def test_odd_and_flat(self):
        self.assertEqual(len(seam_levels(np.ones((9, 10, 3)))), 2)
        self.assertTrue(all(v["pass"] for v in seam_levels(np.zeros((16, 32, 3)))))
        with self.assertRaises(ValueError):
            seam_levels(np.zeros((3, 4, 4)))

    def test_sheet_reproducible(self):
        a = paint.sheet(1207)
        self.assertEqual(a.shape, (2048, 2048, 3))
        self.assertTrue(np.array_equal(a, paint.sheet(1207)))
        self.assertEqual(len(set(paint.COLORS)), 64)
        occupied = np.zeros(a.shape[:2], np.uint8)
        pad = paint.PAD
        for key, (x, y, w, h) in paint.CELLS.items():
            with self.subTest(key=key):
                self.assertGreaterEqual(min(x, y), pad)
                self.assertLessEqual(max(x + w, y + h) + pad, paint.SIZE)
                occupied[y - pad : y + h + pad, x - pad : x + w + pad] += 1
                cell = a[y : y + h, x : x + w]
                self.assertTrue(
                    np.array_equal(
                        a[y - pad : y + h + pad, x - pad : x + w + pad],
                        np.pad(cell, ((pad, pad), (pad, pad), (0, 0)), mode="edge"),
                    )
                )
                self.assertGreater(float(np.std(cell.astype(float), axis=(0, 1)).max()), 1)
                self.assertTrue(
                    np.allclose(
                        np.array(paint.uv(key, 0, 1)) * paint.SIZE, [x + 0.5, paint.SIZE - y - 0.5]
                    )
                )
        self.assertEqual(occupied.max(), 1)
        for glyph in LETTERS.values():
            self.assertTrue(all(len(path) % 2 == 0 for path in glyph.split()))

    def test_texel_centers_keep_loop_order_and_image_origin(self):
        uv = [(0.0625, 0.125), (0.8125, 0.125), (0.8125, 0.625), (0.0625, 0.625)]
        want = [[0, 3], [6, 3], [6, 1], [0, 1]]
        self.assertEqual(detail.texel_corners(uv, (8, 4)), want)
        self.assertEqual(detail.texel_corners(uv[::-1], (8, 4)), want[::-1])

    def test_short_span_rotation_mirroring_and_fold(self):
        uv = np.array([[0.2, 0.1], [0.8, 0.1], [0.8, 0.8], [0.2, 0.8]])
        self.assertAlmostEqual(detail.footprint(uv, 200, 100), 70)
        self.assertAlmostEqual(detail.footprint(uv[::-1], 200, 100), 70)
        self.assertAlmostEqual(detail.footprint(uv[:, ::-1], 100, 200), 70)
        self.assertEqual(detail.footprint(uv[[0, 2, 1, 3]], 200, 100), 0)
        self.assertEqual(detail.footprint(uv * 0, 200, 100), 0)
        thin = [[0.01, 0.01], [0.5, 0.5], [0.99, 0.991], [0.5, 0.501]]
        self.assertLess(detail.footprint(thin, 256, 256), 1)
        for bad in (uv * 2, uv[:3], uv * np.nan):
            with self.assertRaises(ValueError):
                detail.footprint(bad, 100, 100)

    def test_empty_gradient_and_noise_do_not_replace_art(self):
        v, u = np.mgrid[:256, :256]
        uv = [[0, 0], [1, 0], [1, 1], [0, 1]]
        rng = np.random.default_rng(23)
        for val in (
            u * 0 + 45,
            u * 0.37 + v * 0.56,
            64 + u * v * 0.002,
            rng.normal(144, 13, u.shape),
            np.where((u > 8) & (v > 8) & (u < 248) & (v < 248), 200, 50),
        ):
            img = np.repeat(val[:, :, None], 3, axis=2)
            self.assertEqual(detail.measure(img, uv, 128, 3)["code"], "PAINT_FLAT")
        img = np.repeat(
            np.where((u - 128) ** 2 + (v - 128) ** 2 < 58**2, 180, 54)[:, :, None], 3, axis=2
        )
        self.assertTrue(detail.measure(img, uv, 128, 3)["pass"])
        self.assertEqual(detail.measure(img, np.array(uv) / 32, 128, 3)["code"], "PAINT_SPAN")


if __name__ == "__main__":
    unittest.main()
