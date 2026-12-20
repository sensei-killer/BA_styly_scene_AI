"""Color, projection and contact regressions on small independent fixtures."""

import copy
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from contract import read, validate, TOOLS
from evidence import digest
import palette
from studio_launch import prepare
from texture_schema import check_fit

try:
    from PIL import Image
except ModuleNotFoundError:
    Image = None

try:
    import numpy as np
except ModuleNotFoundError:
    np = None
else:
    from contact_metrics import bilinear, hemisphere, probes, residual, Strip, FreeSpace
    from daylight_paint import skyglass, continuous_trim, retouch, fitted_regions
    from facade_metrics import (
        compare,
        compare_buildings,
        panel_changes,
        pane_stats,
        edge_damage,
        tame_edges,
    )


@unittest.skipUnless(Image, "Install Pillow to exercise PNG studies")
class Appearance(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "image.png"
        self.regions = [dict(role="Wall", rect=[i, 0, i + 4, 4]) for i in (0, 4, 8)]
        self.image = Image.new("RGB", (12, 4), (20, 40, 60))
        self.image.save(self.source)
        self.frame = dict(image=str(self.source), sha256=digest(self.source), regions=self.regions)
        self.job = dict(kind="study", out=str(self.root / "report"), frames=[self.frame])

    def test_frame_weight_and_deduplication(self):
        # File bytes differ. Re-encoding must not add a vote.
        copy_path = self.root / "again.png"
        self.image.convert("RGBA").save(copy_path)
        other = self.root / "second.png"
        Image.new("RGB", (4, 4), (220, 200, 180)).save(other)
        self.job["frames"].extend(
            [
                dict(image=str(copy_path), regions=self.regions),
                dict(image=str(other), regions=self.regions[:1]),
            ]
        )
        response = palette.run(self.job)
        self.assertEqual(response["code"], "PALETTE_STUDIED")
        data = response["data"]
        self.assertEqual((data["frames"], data["duplicates"]), (2, 1))
        self.assertEqual(data["roles"]["Wall"]["srgb"], ["787878"] * 3)
        rec = read(Path(data["study"]))
        self.assertEqual(rec["duplicates"][0]["same_as"], 1)
        self.assertEqual(rec["frames"][0]["samples"][0]["retained"], 16)
        self.assertEqual(data["study_sha256"], digest(data["study"]))
        profile = palette.load_profile(Path(data["profile_path"]))
        self.assertEqual(profile["evidence_sha256"], data["study_sha256"])
        self.assertEqual(profile["provenance"], "measured")
        self.assertEqual(palette.run(self.job)["status"], "invalid")

    def test_region_voting(self):
        self.image.paste((120, 120, 120), (4, 0, 8, 4))
        self.image.paste((203, 188, 168), (8, 0, 12, 4))
        self.image.save(self.source)
        self.frame.update(sha256=digest(self.source))
        self.assertEqual(palette.run(self.job)["data"]["roles"]["Wall"]["srgb"][1], "787878")

    def test_limits_and_conflicting_labels(self):
        for patch in (
            dict(rect=[0, 0, 13, 4]),
            dict(rect=[0, 0, 1, 1]),
            dict(rect=[5, 2, 0, 3]),
            dict(min_chroma=75),
            dict(luma=[200, 215]),
            dict(luma=[20, 10]),
        ):
            frame = dict(self.frame, regions=[dict(self.regions[0], **patch)])
            self.assertEqual(palette.run(dict(self.job, frames=[frame]))["status"], "invalid")
        for frames in (
            [dict(self.frame, regions=[self.regions[1]] * 2)],
            [self.frame, dict(self.frame, regions=self.regions[:2])],
        ):
            self.assertEqual(palette.run(dict(self.job, frames=frames))["status"], "invalid")
        self.assertFalse(Path(self.job["out"]).exists())

    def test_lit_targets_and_channel_limits(self):
        ref = palette.run(self.job)["data"]
        target = ref["profile_path"]
        self.image.paste((19, 58, 51), (0, 0, 12, 4))
        self.image.save(self.source)
        self.frame["sha256"] = digest(self.source)
        job = dict(
            self.job,
            target_profile=target,
            target_sha256=digest(target),
            out=str(self.root / "comparison"),
        )
        self.assertEqual(palette.run(dict(job, target_sha256="0" * 64))["status"], "failed")
        self.assertEqual(
            palette.run(dict(job, limits=[dict(role="Unknown", max_channel_delta=25)]))["status"],
            "invalid",
        )
        reply = palette.run(dict(job, limits=[dict(role="Wall", max_channel_delta=15)]))
        self.assertEqual(reply["code"], "APPEARANCE_LIMIT")
        self.assertEqual(reply["data"]["deltas"]["Wall"]["rgb_delta"], [-1, 18, -9])
        self.assertEqual(reply["data"]["failed"], ["Wall"])
        self.assertEqual(read(Path(reply["data"]["study"]))["failed"], ["Wall"])
        self.assertEqual(palette.run(dict(job, out=str(self.root / "measure")))["status"], "ok")

    def test_fresh_relative_directory(self):
        import os

        original = Path.cwd()
        try:
            os.chdir(self.root)
            result = palette.run(dict(self.job, out="fresh/report"))
            self.assertTrue(Path(result["data"]["study"]).is_absolute())
            self.assertTrue(Path(result["data"]["profile_path"]).is_file())
        finally:
            os.chdir(original)

    def test_reject_unsupported_embedded_profile(self):
        self.image.save(self.source, icc_profile=b"Unverified sRGB")
        self.frame["sha256"] = digest(self.source)
        self.assertEqual(palette.run(self.job)["status"], "invalid")

    def test_pin_and_alpha(self):
        self.frame["sha256"] = "1" * 64
        self.assertEqual(palette.run(self.job)["status"], "failed")
        self.frame.pop("sha256")
        transparent = self.image.convert("RGBA")
        transparent.putpixel((11, 3), (12, 32, 21, 254))
        transparent.save(self.source)
        self.assertEqual(palette.run(self.job)["status"], "invalid")
        self.assertFalse(Path(self.job["out"]).exists())


class Requests(unittest.TestCase):
    def test_published_daylight_palette(self):
        from xml.etree import ElementTree

        doc = ElementTree.parse(ROOT / "docs/images/daylight.svg")
        profile = palette.load_profile(ROOT / "example/daylight-palette.json")
        self.assertEqual(profile["provenance"], "illustrative")
        for swatch in profile["swatches"]:
            node = doc.find(".//*[@id='" + swatch["role"] + "']")
            self.assertEqual(node.find("{*}rect").get("fill"), "#" + swatch["hex"])

    def test_discovery_examples(self):
        for name in ("inspect", "trace", "contacts"):
            validate(read(ROOT / "example" / ("texture-" + name + ".json")), TOOLS["textures"][1])
        validate(read(ROOT / "example/palette-study.json"), TOOLS["palette"][1])

    def test_strict_coverage_and_study_runtime(self):
        from discovery import describe_one, doctor

        rules = read(ROOT / "example/texture-inspect.json")
        for rule in rules["surfaces"]:
            rule.update(require_all_charts=True)
        validate(rules, TOOLS["textures"][1])
        self.assertIn("study", doctor(None)["optional"]["pillow_for"])
        self.assertIn("Pillow", describe_one("palette", "study")["runtime"])

    def test_fresh_copy_and_selector_rules(self):
        rules = read(ROOT / "example/texture-inspect.json")
        no_pin = dict(rules, straighten=True, apply=True)
        malformed = dict(rules, surfaces=[dict(rules["surfaces"][0], tiles=[3])])
        mix = dict(rules, surfaces=[dict(rules["surfaces"][0], charts=[[0, 0, 2, 4]])])
        duplicate = dict(rules, buildings=[dict(id="Office", meshes=["A", "A"])])
        stain = read(ROOT / "example/texture-contacts.json")
        trace = read(ROOT / "example/texture-trace.json")
        for request, pattern in (
            (no_pin, "Pin"),
            (malformed, "outside"),
            (mix, "rectangles"),
            (duplicate, "[Dd]uplicate"),
            (dict(stain, apply=True), "rebake"),
            (dict(stain, receivers=[stain["receivers"][0]] * 2), "[Dd]uplicate"),
            (dict(trace, points=[dict(trace["points"][0], range_visibility=[1, 0])]), "ascending"),
        ):
            with tempfile.TemporaryDirectory() as temp:
                request = dict(request, out=str(Path(temp) / "work"))
                with self.assertRaisesRegex(ValueError, pattern):
                    prepare("textures", copy.deepcopy(request), {})

    def test_replacement_and_retouch_are_exclusive(self):
        page = dict(
            image="Walls", sha256="1" * 64, replacement="photo.png", replacement_sha256="2" * 64
        )
        check_fit(dict(pages=[page]))
        for job in (
            dict(pages=[page], apply=True),
            dict(pages=[dict(page, retouch=[])]),
            dict(pages=[dict(page, divide=2)]),
            dict(pages=[dict(page, paint="Blue")]),
            dict(pages=[dict(image="Walls", sha256="1" * 64, replacement="photo.png")]),
        ):
            with self.assertRaises(ValueError):
                check_fit(job)
        with self.assertRaises(ValueError):
            validate(
                dict(
                    read(ROOT / "example/texture-trace.json"),
                    points=[dict(id="Bad", camera="Front", xy=[0.5, 1.01])],
                ),
                TOOLS["textures"][1],
            )


@unittest.skipUnless(np is not None, "NumPy required")
class Panels(unittest.TestCase):
    def setUp(self):
        corners = np.array([[0, 0, 0], [2, 0, 0], [1.65, 0.4, 2], [0.35, 0.4, 2]], float)
        self.ids = np.array([[0, 1, 2], [0, 2, 3]])
        self.pos = corners[self.ids]
        self.tex = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]])[self.ids]

    def changes(self, xyz, uv):
        return panel_changes(xyz, uv, self.ids, np.array([3, 3]))

    def test_angled_panel_idempotent(self):
        (item,) = self.changes(self.pos, self.tex)
        self.assertEqual(item["faces"], [3])
        self.assertAlmostEqual(item["error"], 0.35)
        fixed = np.array(item["uv"]).reshape(2, 3, 2)
        np.testing.assert_allclose(fixed[:, :, 0], self.pos[:, :, 0] / 2, atol=1e-6)
        np.testing.assert_array_equal(fixed[:, :, 1], self.tex[:, :, 1])
        self.assertFalse(self.changes(self.pos, fixed))
        self.assertEqual(item["loops"], self.ids.ravel().tolist())
        mirrored = self.tex.copy()
        mirrored[:, :, 0] = 1 - self.tex[:, :, 0]
        (alt,) = self.changes(self.pos, mirrored)
        np.testing.assert_allclose(
            np.array(alt["uv"])[:, 0], 1 - fixed[:, :, 0].ravel(), atol=1.0e-6
        )

    def test_skip_seams_caps_folds_and_shear(self):
        for k in range(5):
            pos = self.pos.copy()
            uv = self.tex.copy()
            if k == 0:
                uv[0, 0, 0] += 0.05
            if k == 1:
                pos[:, :, 2] = 0.0
            if k == 2:
                pos[1, 2, 1] += 0.45
            if k == 3:
                uv[:, :, 0] = 0.35
            if k == 4:
                uv[:, :, 0] = 0.1 + 0.25 * pos[:, :, 0] + 0.11 * pos[:, :, 2]
            self.assertFalse(self.changes(pos, uv), k)
        self.assertFalse(self.changes(self.pos[:1], self.tex[:1]))

    def test_weighted_glass_and_no_glass(self):
        image = np.full((16, 16, 3), [60, 115, 170], np.uint8)
        image[:, 8:] = [94, 142, 195]
        coords = self.tex * 0.4 + 0.012
        coords[1, :, 0] += 0.5
        stats = pane_stats(image, coords, np.array([0.4, 3.0]), np.array([7, 10]), 16)
        self.assertEqual(stats["srgb"], "5E8EC3")
        self.assertEqual(stats["m2"], 3.4)
        image[:] = [215, 200, 130]
        self.assertIsNone(pane_stats(image, coords, np.ones(2), np.arange(2), 16))

    def test_groups_and_low_chroma(self):
        a = dict(hue=359, luma=[40, 100, 160], chroma=80, family="Sky")
        b = dict(a, hue=1)
        self.assertFalse(compare([a, b], {}))
        self.assertFalse(compare([a, dict(b, hue=180, chroma=20)], {"max_chroma": 100}))
        c = dict(b, hue=45)
        self.assertEqual(compare([a, c], {})[0]["failed"], ["hue"])
        self.assertFalse(compare([a, dict(c, family="Shops")], {}))
        groups = dict(buildings=[dict(id="Office", meshes=["Corner", "East", "West"])])
        subjects = {"Corner": dict(panes=[a]), "East": dict(panes=[c])}
        report = compare_buildings(subjects, groups)["Office"]
        self.assertEqual(report["comparisons"], 1)
        self.assertEqual(report["unmeasured"], ["West"])
        self.assertEqual(report["mismatches"][0]["pair"], [0, 1])
        self.assertEqual(compare_buildings(subjects, {}), {})

    def test_trim_bolts_and_polished_interior(self):
        rgb = np.full((24, 121, 3), 213, np.uint8)
        rgb[:2] = 125
        rgb[-2:] = 244
        rgb[9:12, 7:11] = 28
        self.assertFalse(edge_damage(rgb))
        self.assertTrue(edge_damage(rgb, polished=True))
        marked = rgb.copy()
        marked[1:4, 31:36] = 15
        marked[9:15, 0:2] = 36
        self.assertGreater(len(edge_damage(marked)), 10)
        clean = tame_edges(marked)
        np.testing.assert_array_equal(clean, rgb)
        strip = continuous_trim(marked)
        self.assertFalse(edge_damage(strip, polished=True))
        self.assertGreater(int(strip[8, 91, 1]) - int(strip[0, 91, 1]), 65)
        np.testing.assert_array_equal(
            continuous_trim(marked.transpose(1, 0, 2)), strip.transpose(1, 0, 2)
        )
        with self.assertRaises(ValueError):
            continuous_trim(rgb[:, :22])

    def test_guard_band_of_an_unselected_neighbor(self):
        layout = dict(
            padding=3,
            grid=[2, 2],
            charts=[dict(tile=0, rect=[4, 4, 12, 15]), dict(tile=0, rect=[22, 4, 12, 15])],
        )
        self.assertEqual(len(fitted_regions((32, 40), layout)), 2)
        for tile, rect in (
            (0, [21, 4, 12, 15]),
            (0, [1, 4, 12, 15]),
            (4, [22, 4, 12, 15]),
            (1, [3, 4, 12]),
        ):
            bad = copy.deepcopy(layout)
            bad["charts"][1] = dict(tile=tile, rect=rect)
            with self.assertRaises(ValueError):
                fitted_regions((32, 40), bad)

    def test_paint_seed_and_guard_pixels(self):
        p = np.full((32, 68, 3), [70, 125, 168], np.uint8)
        p[8:12, 12:17] = [218, 206, 168]
        style = dict(finish="skyglass", ramp="132145 324968 669FCC 9ECCE6 F5F9FF".split())
        out = skyglass(p, style, 1)
        np.testing.assert_array_equal(out, skyglass(p, style, 1))
        self.assertFalse(np.array_equal(out, skyglass(p, style, 2)))
        np.testing.assert_array_equal(p[9, 13], out[9, 13])
        layout = dict(
            padding=3,
            charts=[dict(tile=4, rect=[4, 4, 23, 24]), dict(tile=1, rect=[37, 4, 22, 24])],
        )
        spec = dict(tiles=[4], paint="Sea")
        painted, ledger = retouch(p, [spec], {"Sea": style}, layout)
        self.assertEqual(ledger[0]["padding"], 3)
        np.testing.assert_array_equal(p[:, 30:], painted[:, 30:])
        np.testing.assert_array_equal(painted[1:4, 4:27], np.repeat(painted[4:5, 4:27], 3, axis=0))
        for bad in (
            [spec, spec],
            [dict(spec, tiles=[5])],
            [dict(spec, padding=4)],
            [dict(paint="Sea", charts=[[4, 4, 20, 20]])],
        ):
            with self.assertRaises(ValueError):
                retouch(p, bad, {"Sea": style}, layout)
        with self.assertRaises(ValueError):
            skyglass(np.full_like(p, 247), style, 0)


@unittest.skipUnless(np is not None, "NumPy required")
class Contacts(unittest.TestCase):
    def test_area_coverage_and_signed_outliers(self):
        xyz = np.array([[[0.0, 0.0, 0.0], [4, 0, 0], [0, 2, 0]]])
        points, uv, mass = probes(xyz, xyz[:, :, :2])
        self.assertEqual(len(points), 7)
        self.assertAlmostEqual(mass.sum(), 4)
        self.assertTrue((uv > 0).all())
        with self.assertRaises(ValueError):
            probes(xyz[:, ::-1], xyz[:, :, :2])
        observed = np.array([0, 1, 0.5, 0.5, 0.5, 0.5, 0.5])
        stats = residual(np.full(7, 0.5), observed, points, mass, 0.17)
        self.assertAlmostEqual(stats["dark_fraction"], 1 / 7)
        self.assertAlmostEqual(stats["light_fraction"], 1 / 7)
        self.assertEqual(len(stats["worst"]), 1)
        rays = hemisphere(48)
        np.testing.assert_allclose(np.linalg.norm(rays, axis=1), 1)
        self.assertTrue((rays[:, 2] > 0).all())

    def test_strip_rotation_filter_and_allocation_limit(self):
        coords = np.array([[1.0, 4.0], [5.0, 4.0], [5.0, 5.0]])
        strip = Strip(32, 96, 0.125, 4)
        uv, loc, box = strip.allocate(coords, 12)
        x, y, w, h = box
        self.assertGreater(h, w)
        self.assertGreaterEqual(y, 16)
        image = np.zeros((96, 32))
        for dim in [0, 1]:
            image[y : y + h, x : x + w] = loc[:, dim].reshape(h, w)
            np.testing.assert_allclose(bilinear(image, uv), coords[:, dim])
        with self.assertRaises(ValueError):
            strip.allocate(coords, 12)
        with self.assertRaises(ValueError):
            Strip(128, 128, 0, 4).allocate(coords, 12, 100)
        with self.assertRaises(ValueError):
            Strip(64, 64, 0, 4).allocate(coords[:2], 8)

    def test_free_space_protects_old_uv_and_new_bleed(self):
        occupied = np.array([[[0.0, 0.0], [0.35, 0], [0.35, 1]]])
        band = FreeSpace(80, 64, [occupied], 4)
        coords = np.array([[0.0, 0.0], [1.5, 1.5]])
        seen = np.zeros((64, 80), bool)
        for _ in range(3):
            _, _, (x, y, w, h) = band.allocate(coords, 8)
            self.assertGreaterEqual(x, 32)
            self.assertFalse(seen[y : y + h, x : x + w].any())
            seen[y : y + h, x : x + w] = True
        with self.assertRaises(ValueError):
            band.allocate(coords, 48)


if __name__ == "__main__":
    unittest.main()
