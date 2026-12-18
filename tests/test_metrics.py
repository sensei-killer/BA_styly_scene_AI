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
        self.assertEqual(a.shape, (1024, 1024, 3))
        self.assertTrue(np.array_equal(a, paint.sheet(1207)))
        self.assertEqual(len(set(paint.COLORS)), 64)


if __name__ == "__main__":
    unittest.main()
