"""Physical surface scale, chart retention, user-defined limits and private reference pins."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from contract import TOOLS, validate
from texture_schema import check_measure, check_fit, targets
from studio_launch import prepare, Changed

try:
    import numpy as np
except ImportError:
    np = None
if np is not None:
    from texture_layout import Layout, source_grid, spans
    from texture_metrics import assess, footprint, coverage, colors, paint_samples, bilinear
    from texture_paint import pack, filter_chart, reduce_page, pigment, surface_paint


def read(name):
    return json.loads((ROOT / "example" / (name + ".json")).read_text("utf8"))


class Contracts(unittest.TestCase):
    def test_public_requests(self):
        for variant in ("fit", "measure"):
            data = read("texture-" + variant)
            validate(data, TOOLS["textures"][1])
            if variant == "measure":
                check_measure(data)
                p = ROOT / data["reference"]
                self.assertEqual(
                    data["reference_sha256"], hashlib.sha256(p.read_bytes()).hexdigest()
                )
                data.update(
                    source=str(ROOT / data["source"]), reference=str(p), reference_sha256="0" * 64
                )
                data["out"] = str(ROOT / "build/this-test-only-validates")
                with self.assertRaises(Changed):
                    prepare("textures", data, {})
            else:
                check_fit(data)
                self.assertEqual(
                    hashlib.sha256((ROOT / data["scene"]).read_bytes()).hexdigest(),
                    data["base_sha256"],
                )

    def test_invalid_roles(self):
        role = {"role": "Dorm"}
        for rules in [
            [dict(role, tiles=[1])],
            [dict(role, grid=[2, 1], tiles=[2])],
            [dict(role, grid=[2, 1], tiles=[0, 0])],
            [dict(role, range_px_m=[150, 110])],
            [dict(role, range_detail=[3, 8]), dict(role, range_detail=[3, 7])],
            [dict(role, range_density_ratio=[0.7, 1.3])],
            [dict(role, like="Wall")],
        ]:
            with self.subTest(rules=rules), self.assertRaises(ValueError):
                check_measure({"roles": rules})
        with self.assertRaises(ValueError):
            validate(
                dict(read("texture-measure"), roles=[dict(role, range_detail=[-1, 3])]),
                TOOLS["textures"][1],
            )
        for ref in (
            {},
            {"roles": {}},
            {"roles": {"Wall": {"px_m": [0, 0, 0]}}},
            read("street-density"),
        ):
            with self.assertRaises(ValueError):
                targets(
                    dict(
                        roles=[dict(role, like="Wall")],
                        instances="all" if "instances" in ref else "unique",
                    ),
                    ref,
                )

    def test_repack_preflight(self):
        for patch in (
            dict(divide=3),
            dict(divide=2, size=[16, 16]),
            dict(repack=dict(grid=[2, 2], inner_pad=5, zones=[dict(trim=True)])),
            dict(repack=dict(grid=[2, 2], inner_pad=5, zones=[dict(tiles=[4])])),
            dict(repack=dict(grid=[2, 2], inner_pad=5, floor_px_m=130)),
            dict(repack=dict(grid=[2, 2], inner_pad=5, zones=[dict(versions=3)])),
            dict(paint="Absent"),
            {},
        ):
            job = read("texture-fit")
            page = job["pages"][0]
            page.pop("size")
            page.pop("paint")
            page.update(patch)
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                check_fit(job)
        bad = read("texture-fit")
        bad["paints"][0]["ramp"].reverse()
        with self.assertRaises(ValueError):
            check_fit(bad)
        bad["paints"][0]["ramp"].reverse()
        bad["paints"][0]["finish"] = "glass"
        with self.assertRaises(ValueError):
            check_fit(bad)


@unittest.skipIf(np is None, "Requires NumPy")
class Paint(unittest.TestCase):
    def test_physical_footprint(self):
        pt = np.array([[[0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [0.0, 0.0, 0.5]]])
        uv = np.array([[[0.0, 0.0], [100.0, 0.0], [0.0, 100.0]]])
        metric = footprint(pt, uv)
        np.testing.assert_allclose(metric, [[0.5, 100, 50, 200, 0]])
        np.testing.assert_allclose(footprint(pt, uv[:, [0, 2, 1]]), metric)
        np.testing.assert_allclose(spans(pt, uv / 100), [[2, 0.5, 0.5]])
        # Check a shear against an independent SVD.
        uv[0, 2, 0] = 30.0
        a, b = np.linalg.svd([[50, 60], [0, 200]], compute_uv=False)
        np.testing.assert_allclose(footprint(pt, uv), [[0.5, 100, b, a, 0]])
        with self.assertRaises(ValueError):
            footprint(pt, uv * np.nan)

    def test_coverage_and_collapsed(self):
        # Many small faces must not outweigh the primary painting.
        rows = np.array(
            [[90.0, 120.0, 110.0, 130.0]]
            + [[0.01, 950.0, 10.0, 950.0]] * 100
            + [[9.0, 0.0, 0.0, 0.0]]
        )
        data = coverage(rows)
        self.assertEqual(data["px_m"], [120.0] * 3)
        self.assertEqual(data["collapsed_fraction"], 0.09)
        self.assertAlmostEqual(data["stretched_fraction"], 1 / 91, places=4)
        self.assertNotIn("px_m", coverage(rows[-1:]))
        zero = footprint(np.zeros((1, 3, 3)), np.zeros((1, 3, 2)))
        self.assertTrue(np.isfinite(zero).all())

    def test_detail_over_real_distance(self):
        xyz = np.array([[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]])
        uv = np.array([[[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]]])
        raw = np.full((128, 128, 4), 255, np.uint8)
        raw[:, :, :3] = [20, 45, 90]

        def stats(t, threshold=0):
            return colors(paint_samples(t, uv, np.array([0.5]), raw, False, threshold))

        flat = stats(xyz)
        self.assertEqual(flat["detail_mean"], 0)
        self.assertEqual(flat["blue_minus_red"], [70.0] * 3)
        self.assertEqual(flat["bands_srgb"], ["142D5A"] * 5)
        raw[:, :, 0] = np.arange(128)[None, :] % 7 * 40
        self.assertGreater(stats(xyz)["detail_mean"], 15)
        self.assertNotIn("detail_mean", stats(xyz * 0.01))
        raw[:, :, 3] = 0
        self.assertEqual(stats(xyz, 128)["samples"], 0)
        self.assertGreater(stats(xyz)["samples"], 0)

    def test_area_filter_and_wrap(self):
        rgb = np.zeros((6, 10, 3), np.uint8)
        rgb[:, 1::2] = 255
        self.assertTrue((reduce_page(rgb, 2) == 188).all())
        np.testing.assert_array_equal(filter_chart(rgb, 5, 3), reduce_page(rgb, 2))
        np.testing.assert_array_equal(filter_chart(rgb, 10, 6), rgb)
        self.assertEqual(filter_chart(rgb, 7, 4).shape, (4, 7, 3))
        with self.assertRaises(ValueError):
            filter_chart(rgb, 11, 2)
        with self.assertRaises(ValueError):
            reduce_page(rgb, 4)
        p = np.array([[0.0, 0.5], [1.0, 0.5]])
        np.testing.assert_allclose(bilinear(rgb, p, True)[:, 0], [127.5, 127.5])
        np.testing.assert_allclose(bilinear(rgb, p, False)[:, 0], [0.0, 255.0])

    def test_surface_paint(self):
        rgb = np.full((81, 110, 3), 118, np.uint8)
        r = dict(ramp=["151A22", "353B4A", "627481", "AFA599", "EEE2CE"], mask="cool")
        np.testing.assert_array_equal(pigment(rgb, r), rgb)
        for kind in ["stone", "glass", "panel"]:
            style = dict(r, finish=kind)
            if kind == "glass":
                style.update(surround="DDCCBB", sill=0.22)
            a = surface_paint(rgb, style, 11)
            self.assertEqual(a.dtype, np.uint8)
            self.assertGreater(np.ptp(a), 5)
            np.testing.assert_array_equal(a, surface_paint(rgb, style, 11))
            self.assertFalse(np.array_equal(a, surface_paint(rgb, style, 12)))

    def test_area_and_color_limits(self):
        profile = read("street-density")
        data = copy.deepcopy(profile["roles"]["StreetFacade"])
        data.update(samples=60)
        request = dict(
            roles=[
                dict(
                    role="Test",
                    like="StreetFacade",
                    range_density_ratio=[0.7, 1.3],
                    range_detail_ratio=[0.5, 1.5],
                    max_luma_delta=15,
                    max_bias_delta=25,
                    max_p90_px_m=190,
                )
            ]
        )
        request["targets"] = targets(request, profile)
        files = [dict(pages=dict(p=dict(width=1024, height=512)), skipped={})]

        def run():
            return assess({"Test": data}, files, request)

        self.assertEqual(run()[0], "ok")
        self.assertEqual(run()[2]["texels"], 524288)
        data["blue_minus_red"][1] += 26
        data["px_m"][1] *= 2
        data["luma"][1] += 35
        data["detail_mean"] *= 0.15
        request["max_page_side"] = 512
        self.assertEqual(len(run()[2]["failed"]), 5)
        self.assertEqual(run()[1], "TEXTURE_LIMIT")
        request.update(max_page_side=1024, require_complete=True)
        data.update(profile["roles"]["StreetFacade"])
        files[0]["skipped"] = {"Missing active UV0": 1}
        self.assertEqual(run()[0], "needs_review")
        files[0]["skipped"].clear()
        data.pop("detail_mean")
        self.assertEqual(run()[2]["unmeasured"], [["Test", "range_detail_ratio"]])
        self.assertEqual(assess({}, files, request)[2]["missing"], ["Test"])


@unittest.skipIf(np is None, "Requires NumPy")
class Packing(unittest.TestCase):
    def setUp(self):
        self.xyz = np.array(
            [
                [[0.0, 0.0, 0.0], [0.25, 0.0, 0.0], [0.25, 0.0, 0.125]],
                [[0.0, 0.0, 0.0], [0.25, 0.0, 0.125], [0.0, 0.0, 0.125]],
            ]
        )
        self.ids = np.array([[0, 1, 2], [0, 2, 3]])
        self.uv = np.array(
            [[[4.5, 4.5], [59.5, 4.5], [59.5, 59.5]], [[4.5, 4.5], [59.5, 59.5], [4.5, 59.5]]]
        ) / [128, 64]
        self.rule = dict(grid=[2, 1], inner_pad=4, padding=3, px_m=100, max_side=128)

    def put(self, layout, name, uv):
        data = uv.copy()
        data[:, :, 1] = 1 - data[:, :, 1]
        layout.insert(name, self.xyz, data, self.ids, np.array([0, 0]))

    def test_grid_ownership(self):
        with self.assertRaises(ValueError):
            source_grid(self.uv * [128, 64], [3, 1], np.array([128, 64]), 4)
        for i in (0, 0.5, 1):
            bad = self.uv.copy()
            bad[0, 0, 0] += i if i else -0.03
            with self.assertRaises(ValueError):
                self.put(Layout(self.rule, (128, 64)), "Bad", bad)

    def test_gutter_and_coordinates(self):
        atlas = Layout(self.rule, (128, 64))
        self.put(atlas, "Left", self.uv)
        self.put(atlas, "Right", self.uv + [0.5, 0])
        charts = atlas.plan()
        colors = np.zeros((64, 128, 3), np.uint8)
        colors[:, :64] = [255, 0, 0]
        colors[:, 64:] = [0, 0, 255]
        painted = atlas.render(colors, {}, None)
        self.assertEqual(len(charts), 2)
        for k, note in enumerate(charts):
            x, y, w, h = note["rect"]
            np.testing.assert_array_equal(
                painted[y - 3 : y + h + 3, x - 3 : x + w + 3],
                np.full((h + 6, w + 6, 3), colors[0, k * 64]),
            )
            ids, values, drift = atlas.uv_changes(("Left", "Right")[k])
            self.assertEqual(len(ids), 4)
            self.assertLess(drift, 1e-4)
            test = values * [atlas.width, atlas.height]
            np.testing.assert_allclose(test[0], [x + 0.5, atlas.height - y - 0.5])

    def test_floors_cropping_and_packing_limit(self):
        r = dict(
            self.rule,
            px_m=440,
            floor_px_m=80,
            max_side=64,
            zones=[dict(tiles=[0], min_size=[40, 14], trim=True)],
        )
        atlas = Layout(r, (128, 64))
        self.put(atlas, "Left", self.uv)
        self.put(atlas, "Right", self.uv + [0.5, 0])
        charts = atlas.plan()
        self.assertLess(atlas.ratio, 1)
        self.assertGreaterEqual(charts[0]["rect"][2], 40)
        self.assertEqual(charts[0]["minimum"][0], 40)
        for bad in (dict(r, max_texels=1024), dict(r, zones=[dict(min_size=[53, 53])])):
            atlas = Layout(bad, (128, 64))
            self.put(atlas, "Left", self.uv)
            self.put(atlas, "Right", self.uv + [0.5, 0])
            with self.assertRaises(ValueError):
                atlas.plan()
        with self.assertRaises(ValueError):
            pack({"A": (68, 23)}, 64, 2)
        a = Layout(
            dict(self.rule, zones=[dict(tiles=[0], trim=True, min_size=[48, 48])]), (128, 64)
        )
        self.put(a, "Small", self.uv)
        ch = a.plan()
        _, uv, _ = a.uv_changes("Small")
        self.assertEqual(ch[0]["trimmed_loops"], 4)
        self.assertLess(np.ptp(uv[:, 0]) * a.width, 28)


if __name__ == "__main__":
    unittest.main()
