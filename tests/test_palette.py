"""Portable profile, PNG and CLI regressions using only original or synthetic swatches."""
import copy
import json
import math
from pathlib import Path
import random
import statistics
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from contract import read
from evidence import digest
import palette

try:
    from PIL import Image, PngImagePlugin
except ModuleNotFoundError as exc:
    if exc.name != "PIL":
        raise
    Image = None


def example(name):
    return read(ROOT / "example" / f"palette-{name}.json")


def cli(request, cwd, no_deps=False):
    args = [sys.executable, "-B"] + (["-S"] if no_deps else [])
    run = subprocess.run(
        [*args, str(ROOT / "tools/agent.py"), "palette", "-"],
        cwd=cwd,
        input=json.dumps(request).encode("utf-8"),
        capture_output=True,
        check=False,
    )
    if run.stderr or len(run.stdout.splitlines()) != 1:
        raise AssertionError((run.stdout, run.stderr))
    return run.returncode, json.loads(run.stdout)


class Profiles(unittest.TestCase):
    def test_starter_and_dependency_hint_without_site_packages(self):
        code, reply = cli(example("demo"), ROOT / "tests", True)
        self.assertEqual((code, reply["code"]), (0, "PALETTE_READY"))
        data = reply["data"]
        self.assertEqual(data["provenance"], "illustrative")
        self.assertEqual(data["distinct_swatches"], 5)
        self.assertTrue(data["nearest"][0]["exact"])
        self.assertEqual(data["nearest"][1]["role"], "WindowFrame")
        self.assertAlmostEqual(data["nearest"][1]["distance"], 17**0.5, places=4)
        code, reply = cli(example("check"), ROOT / "tests", True)
        self.assertEqual((code, reply["code"]), (4, "PILLOW_REQUIRED"))
        self.assertIn("python -m pip install Pillow", reply["next"])

    def test_published_swatches_are_the_ones_shown(self):
        doc = ElementTree.parse(ROOT / "docs/images/palette-roles.svg")
        entries = palette.load_profile(palette.STARTER)["swatches"]
        self.assertEqual(len(entries), 24)
        self.assertEqual(len({s["group"] for s in entries}), 6)
        for entry in entries:
            row = doc.find(".//*[@id='" + entry["role"] + "']")
            self.assertEqual(row.find("{*}rect").get("fill"), "#" + entry["hex"])
            self.assertEqual(
                [n.text for n in row.findall("{*}text")], [entry["role"], "#" + entry["hex"]]
            )

    def test_provenance_and_selection(self):
        profile = palette.load_profile(palette.STARTER)
        measured = dict(profile, provenance="measured", evidence_sha256="b" * 64)
        self.assertEqual(palette.validate_profile(measured), measured)
        for bad in (
            dict(profile, provenance="sampled"),
            dict(profile, evidence_sha256="b" * 64),
            dict(measured, evidence_sha256="bad"),
            dict(profile, swatches=[dict(role="Wall", hex="abcdef", x=0)]),
            dict(
                profile, swatches=[dict(role="Wall", hex="123456"), dict(role="wall", hex="111111")]
            ),
        ):
            with self.assertRaises(ValueError):
                palette.validate_profile(bad)
        for extra in (
            {"roles": ["Leaf", "Leaf"]},
            {"roles": ["Missing"]},
            {"roles": []},
            {"colors": ["#E0E9F6"]},
            {"out": "unused"},
        ):
            self.assertEqual(palette.run(dict(kind="starter", **extra))["status"], "invalid")
        stale = palette.run(dict(kind="starter", profile_sha256="a" * 64))
        self.assertEqual(stale["code"], "STALE_INPUT")


@unittest.skipIf(Image is None, "Install Pillow to exercise local PNG operations")
class Images(unittest.TestCase):
    def setUp(self):
        session = tempfile.TemporaryDirectory(prefix="Paint trial ")
        self.addCleanup(session.cleanup)
        self.root = Path(session.name)
        self.demo = self.root / "build/palette-demo"
        self.demo.mkdir(parents=True)
        self.path = self.demo / "tiles.png"
        self.pixels = [
            (32, 154, 154, 255),
            (33, 154, 154, 255),
            (10, 17, 33, 0),
            (255, 253, 245, 255),
            (255, 252, 245, 128),
            (32, 154, 154, 255),
        ]
        with Image.new("RGBA", (3, 2)) as img:
            img.putdata(self.pixels)
            img.save(self.path)
        self.base = digest(self.path)
        self.extract = {
            **example("extract"),
            "image": str(self.path),
            "out": str(self.demo / "samples"),
            "sha256": self.base,
        }
        self.check = {"kind": "check", "image": str(self.path), "alpha": "cutout"}
        self.mapping = dict(self.check, kind="map", out=str(self.demo / "mapped"))

    def test_documented_trial_from_an_unrelated_working_directory(self):
        code, result = cli(example("extract"), self.root)
        self.assertEqual((code, result["code"]), (0, "PALETTE_EXTRACTED"))
        sample = result["data"]
        profile = palette.load_profile(sample["profile_path"], sample["profile_sha256"])
        self.assertEqual(profile["source"]["sha256"], self.base)
        self.assertEqual(profile["source"]["origin"], "top-left")
        self.assertEqual([s["hex"] for s in profile["swatches"]], ["209A9A", "FFFDF5"])
        self.assertNotIn(str(self.root), json.dumps(profile))
        files = list(self.demo.rglob("*"))
        code, result = cli(example("check"), self.root)
        self.assertEqual((code, result["code"]), (3, "PALETTE_MISMATCH"))
        data = result["data"]
        self.assertEqual((data["unmatched_rgb"], data["unmatched_pixels"]), (2, 2))
        self.assertEqual((data["checked_pixels"], data["skipped_pixels"]), (5, 1))
        self.assertEqual(data["examples"][0]["input_hex"], "219A9A")
        self.assertEqual(list(self.demo.rglob("*")), files)
        self.assertEqual(digest(self.path), self.base)
        code, result = cli(example("map"), self.root)
        self.assertEqual((code, result["code"]), (0, "PALETTE_MAPPED"))
        record = read(result["data"]["report"])
        self.assertEqual(record["before"]["unmatched_pixels"], 2)
        self.assertEqual(record["before"]["distance"]["max"], 1)
        self.assertEqual(record["before"]["distance"]["mean"], 0.4)
        self.assertEqual(record["after"]["unmatched_pixels"], 0)
        mapped = Path(result["data"]["mapped"])
        self.assertEqual(digest(mapped), record["mapped_sha256"])
        with Image.open(mapped) as img:
            self.assertEqual(img.getpixel((2, 0)), self.pixels[2])
            self.assertEqual(img.getpixel((1, 1)), (255, 253, 245, 128))
            self.assertEqual(img.getpixel((1, 0)), self.pixels[0])
        self.assertEqual(digest(self.path), self.base)
        code, result = cli(dict(example("check"), image=str(mapped)), self.root)
        self.assertEqual((code, result["code"]), (0, "PALETTE_CHECKED"))
        for kind in ("extract", "map"):
            self.assertEqual(cli(example(kind), self.root)[0], 2)
        self.assertEqual(digest(mapped), record["mapped_sha256"])

    def test_alpha_meaning_is_explicit_and_packed_data_survives(self):
        request = dict(self.extract, samples=[dict(role="Panel", x=2, y=0)])
        for mode in ("opaque", "cutout"):
            self.assertEqual(palette.run(dict(request, alpha=mode))["status"], "invalid")
        del request["cutoff"]
        result = palette.run(dict(request, alpha="packed"))
        profile = result["data"]["profile"]
        self.assertEqual(profile["swatches"][0]["hex"], "0A1121")
        self.assertEqual(profile["swatches"][0]["alpha"], 0)
        packed = palette.run(dict(self.mapping, alpha="packed"))["data"]
        self.assertEqual(packed["after"]["checked_pixels"], 6)
        with Image.open(packed["mapped"]) as image:
            self.assertEqual(image.getchannel("A").tobytes(), bytes(p[3] for p in self.pixels))
            self.assertNotEqual(image.getpixel((2, 0)), self.pixels[2])
        for key, value in (("x", 3), ("y", 2), ("alpha", 256)):
            bad = copy.deepcopy(profile)
            bad["swatches"][0][key] = value
            with self.assertRaises(ValueError):
                palette.validate_profile(bad)
        for extra in ({"alpha": "opaque"}, {"mode": "RGB"}, {"alpha": "cutout", "cutoff": 1}):
            with self.assertRaises(ValueError):
                palette.validate_profile(dict(profile, source=dict(profile["source"], **extra)))

    def test_guardrails_refuse_writes(self):
        for request, expected in (
            (dict(self.mapping, sha256="0" * 64), "STALE_INPUT"),
            (dict(self.mapping, profile_sha256="0" * 64), "STALE_INPUT"),
            (dict(self.mapping, max_distance=0.99), "PALETTE_DISTANCE"),
            (dict(self.mapping, alpha="packed", cutoff=2), "INVALID_REQUEST"),
            (dict(self.mapping, alpha="opaque"), "INVALID_REQUEST"),
            (dict(self.mapping, out=str(self.path)), "INVALID_REQUEST"),
            (dict(self.check, out=self.mapping["out"]), "INVALID_REQUEST"),
            (dict(self.extract, samples=self.extract["samples"] * 2), "INVALID_REQUEST"),
            (dict(self.extract, samples=[dict(role="Wall", x=3, y=0)]), "INVALID_REQUEST"),
            (dict(self.extract, samples=[dict(role="Wall", x=1.25, y=0)]), "INVALID_REQUEST"),
        ):
            self.assertEqual(palette.run(request)["code"], expected)
        with patch.object(palette, "MAX_NEW_COLORS", 1):
            self.assertEqual(palette.run(self.mapping)["status"], "invalid")
        self.assertEqual(list(self.demo.iterdir()), [self.path])
        self.assertEqual(digest(self.path), self.base)

    def test_an_intact_color_set_cannot_excuse_false_source_locations(self):
        job = palette.run(self.extract)["data"]
        path = Path(job["profile_path"])
        original = read(path)
        edited = copy.deepcopy(original)
        a, b = edited["swatches"]
        a["hex"], b["hex"] = b["hex"], a["hex"]
        path.write_text(json.dumps(edited), encoding="utf-8")
        for request in (self.check, self.mapping):
            result = palette.run(dict(request, profile=str(path)))
            self.assertEqual(result["code"], "STALE_INPUT")
            self.assertIn(a["role"], result["data"]["message"])
        self.assertFalse(Path(self.mapping["out"]).exists())
        edited["source"]["width"] += 1
        path.write_text(json.dumps(edited), encoding="utf-8")
        self.assertEqual(palette.run(dict(self.check, profile=str(path)))["code"], "STALE_INPUT")

    def test_largest_shift_is_reported_beyond_the_first_examples(self):
        with Image.new("RGB", (12, 1)) as image:
            image.putdata([(255, 253, b) for b in range(234, 245)] + [(0, 0, 0)])
            image.save(self.path)
        refused = palette.run(dict(self.mapping, roles=["SunWall"], max_distance=20))
        self.assertEqual(refused["code"], "PALETTE_DISTANCE")
        report = refused["data"]["before"]
        self.assertEqual(len(report["examples"]), 8)
        self.assertEqual(report["worst"]["x"], 11)
        self.assertEqual(report["worst"]["input_hex"], "000000")
        self.assertFalse(Path(self.mapping["out"]).exists())

    def test_independent_mapping_and_pixel_weighted_distance(self):
        rng = random.Random(971)
        for count in (1, 2, 12, 24):
            rows = palette.load_profile(palette.STARTER)["swatches"][:count]
            selection = [bytes.fromhex(row["hex"]) for row in rows]
            pixels = [bytes(rng.randrange(256) for _ in range(4)) for _ in range(17 * 47)]
            with Image.frombytes("RGBA", (17, 47), b"".join(pixels)) as image:
                image.save(self.path)
            request = dict(
                self.mapping,
                roles=[row["role"] for row in rows],
                cutoff=72,
                out=str(self.demo / f"trial-{count}"),
            )
            mapped = palette.run(request)["data"]
            expected, errors = [], []
            for pixel in pixels:
                if pixel[3] < 72:
                    expected.append(pixel)
                    continue
                nearest = min(selection, key=lambda color: math.dist(color, pixel[:3]))
                expected.append(nearest + pixel[3:])
                errors.append(math.dist(pixel[:3], nearest))
            with Image.open(mapped["mapped"]) as result:
                self.assertEqual(result.tobytes(), b"".join(expected))
            stats = mapped["before"]["distance"]
            self.assertEqual(stats["mean"], round(statistics.mean(errors), 4))
            self.assertEqual(stats["median_low"], round(statistics.median_low(errors), 4))
            self.assertTrue(math.isclose(stats["max"], max(errors), rel_tol=1e-15))

    def test_exact_set_counts_ties_and_rgb_mode(self):
        with Image.new("RGB", (4, 1)) as img:
            img.putdata([(1, 1, 1), (1, 1, 3), (1, 1, 2), (1, 1, 2)])
            img.save(self.path)
        samples = [dict(role=role, x=x, y=0) for x, role in [(0, "A"), (1, "B"), (1, "C")]]
        result = palette.run(dict(self.extract, samples=samples, sha256=digest(self.path)))
        job = dict(self.mapping, profile=result["data"]["profile_path"], roles=["B", "A", "C"])
        data = palette.run(job)["data"]
        self.assertEqual(data["distinct_swatches"], 2)
        self.assertEqual(data["before"]["unmatched_rgb"], 1)
        self.assertEqual(data["before"]["unmatched_pixels"], 2)
        self.assertEqual(data["before"]["examples"][0]["role"], "B")
        with Image.open(data["mapped"]) as image:
            self.assertEqual(image.mode, "RGB")
            self.assertEqual(image.getpixel((2, 0)), (1, 1, 3))

    def test_reject_unusable_pngs_and_empty_alpha_coverage(self):
        gamma = PngImagePlugin.PngInfo()
        gamma.add(b"gAMA", (100000).to_bytes(4, "big"))
        for mode, options in (
            ("RGBA", {}),
            ("L", {}),
            ("P", {}),
            ("I;16", {}),
            ("RGB", {"transparency": (1, 2, 3)}),
            ("RGB", {"pnginfo": gamma}),
            ("RGB", {"icc_profile": b"unverified"}),
        ):
            with Image.new(mode, (2, 2)) as img:
                img.save(self.path, **options)
            self.assertEqual(palette.run(self.check)["status"], "invalid", mode)
        self.path.write_bytes(b"invalid input")
        self.assertEqual(palette.run(self.check)["status"], "invalid")


if __name__ == "__main__":
    unittest.main()
