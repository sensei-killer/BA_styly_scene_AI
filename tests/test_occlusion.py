"""Geometry and scalar AO checks that do not require Blender."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "example"))
from ao_checks import weights, bilinear

try:
    from ao_layout import shelves
except ModuleNotFoundError as ex:
    if ex.name != "numpy":
        raise
    shelves = None


class Ambient(unittest.TestCase):
    def test_point_uses_face_orientation_and_plane(self):
        normal = (0, 0, 1)
        tri = [(-1, 1, 2), (1, 1, 2), (-1, 2, 2)]
        pt = (-0.5, 1.5, 2)
        self.assertEqual(weights(pt, normal, tri), (0.25, 0.25, 0.5))
        for p, face in ((pt, tri[::-1]), ((0, 2, 2), tri), ((0, 1, 2.01), tri), (pt, [pt] * 3)):
            self.assertIsNone(weights(p, normal, face))

    def test_linear_footprint(self):
        def fetch(x, y):
            return [(x + 2 * y) / 3] * 3

        for uv, expected in [((0, 0), 0), ((1, 1), 1), ((0.5, 0.5), 0.5), ((0.25, 0.75), 2 / 3)]:
            self.assertAlmostEqual(bilinear(uv, 2, 2, fetch), expected)
        for bad in [(1, 1, 0.9), (1.1,) * 3, (float("nan"),) * 3, (0.5,)]:
            with self.assertRaises(ValueError):
                bilinear((0.5, 0.5), 2, 2, lambda x, y: bad)

    @unittest.skipIf(shelves is None, "Layout needs numpy")
    def test_ao_padding(self):
        extents = [(2, 1), (1, 1), (3, 0.2), (1, 0.3), (0.06, 0.03)] * 7
        layout = shelves(extents, 8, 128, 2)
        self.assertEqual(layout, shelves(extents, 8, 128, 2))
        used = set()
        for x, y, w, h in layout:
            self.assertGreaterEqual(min(w, h), 4)
            for i in range(x - 2, x + w + 2):
                for j in range(y - 2, y + h + 2):
                    self.assertTrue(0 <= i < 128 and 0 <= j < 128)
                    self.assertNotIn((i, j), used)
                    used.add((i, j))
        self.assertIsNone(shelves(extents, 25, 64, 2))


if __name__ == "__main__":
    unittest.main()
