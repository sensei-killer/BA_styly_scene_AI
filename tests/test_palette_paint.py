"""Protect authored tints and the connection between swatch names and actual UV0 art."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "example"))
sys.path.insert(0, str(ROOT / "tools"))
from contract import read
import palette

try:
    import numpy as np
    import paint
    import paint_checks
except ModuleNotFoundError as exc:
    if exc.name != "numpy":
        raise
    np = None


@unittest.skipIf(np is None, "NumPy is optional for checking the drawing recipes outside Blender")
class PaintedColors(unittest.TestCase):
    def setUp(self):
        # Use the real coordinates and seeds. Avoid painting unrelated furniture for this test.
        charts = {k: paint.CELLS[k] for k in ("Palette", *paint.WALLS.values())}
        selected = patch.dict(paint.CELLS, charts, clear=True)
        selected.start()
        self.addCleanup(selected.stop)
        self.settings = read(ROOT / "example/scene.json")

    def test_published_roles_land_on_exact_chart_colors(self):
        sheet = paint.sheet(self.settings["seed"])
        for row in palette.load_profile(palette.STARTER)["swatches"]:
            code = row["hex"].lower()
            u, v = paint.uv(code, 0.5, 0.5)
            px = sheet[int((1 - v) * paint.SIZE), int(u * paint.SIZE)]
            self.assertEqual(bytes(px).hex(), code, row["role"])

    def test_editing_the_default_file_changes_only_the_requested_wall_and_bleed(self):
        before = paint.sheet(self.settings["seed"])
        self.assertEqual({s[0]: s[2] for s in self.settings["shops"]}, paint.WALL_BASE)
        mint = next(s for s in self.settings["shops"] if s[0] == "Mint")
        mint[2] = "c7dfeb"
        with patch.object(Path, "read_text", return_value=json.dumps(self.settings)):
            after = paint.sheet(self.settings["seed"])
        explicit = paint.sheet(self.settings["seed"], self.settings["shops"])
        self.assertTrue(np.array_equal(after, explicit))
        x, y, w, h = paint.CELLS["MintTile"]
        changed = np.any(before != after, axis=2)
        self.assertGreater(changed[y : y + h, x : x + w].mean(), 0.99)
        p = paint.PAD
        changed[y - p : y + h + p, x - p : x + w + p] = False
        self.assertFalse(changed.any())

    def test_wrong_hue_can_have_identical_detail(self):
        x, y, w, h = paint.CELLS["MintTile"]
        wall = paint.sheet(self.settings["seed"])[y : y + h, x : x + w]
        swap = wall[:, :, ::-1]
        uv = [(0, 0), (1, 0), (1, 1), (0, 1)]
        self.assertAlmostEqual(paint_checks.detail(wall, uv), paint_checks.detail(swap, uv))
        self.assertFalse(np.array_equal(np.median(wall, axis=(0, 1)), np.median(swap, axis=(0, 1))))
        result = palette.run(
            {"kind": "starter", "roles": ["WindowFrame"], "colors": ["33496A", "6A4933"]}
        )
        self.assertEqual([r["exact"] for r in result["data"]["nearest"]], [True, False])


if __name__ == "__main__":
    unittest.main()
