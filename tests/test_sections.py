"""Portable geometry controls including native parity when the optional tools exist."""
from pathlib import Path
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from contract import TOOLS, read, validate
from prototype_mesh import design
from sections import scan


def sample(tag):
    return read(ROOT / "example" / ("shop-" + tag + ".json"))


class Authoring(unittest.TestCase):
    def test_prototypes(self):
        for tag in ("wall", "case", "rail"):
            req = sample(tag)
            validate(req, TOOLS["prototype"][1])
            geo = design(req)
            self.assertEqual(len(geo.vertices), len(set(geo.vertices)))
            self.assertEqual(len(geo.normals), sum(map(len, geo.faces)))
            self.assertTrue(all(abs(math.hypot(*n) - 1) < 1e-6 for n in geo.normals))
            self.assertGreater(geo.volume, 0)
        r = sample("wall")
        v = r["depth_m"] * r["width_m"] * r["height_m"]
        for opening in r["openings"]:
            v -= opening["width_m"] * opening["height_m"] * opening.get("recess_m", r["depth_m"])
        self.assertAlmostEqual(design(r).volume, v)

    def test_book_return(self):
        request = read(ROOT / "example/book-return.json")
        validate(request, TOOLS["prototype"][1])
        geo = design(request)
        self.assertEqual(len(geo.vertices), 80)
        self.assertEqual(len(geo.faces), 74)
        self.assertEqual(sum(len(face) - 2 for face in geo.faces), 156)
        self.assertEqual(len(geo.vertices), len(set(geo.vertices)))
        self.assertEqual(len(request["finishes"]), 8)

    def test_float_header_and_bad_openings(self):
        w = sample("wall")
        w["openings"][0].update(height_m=1.2)
        w["openings"][1].update(bottom_m=0.1, height_m=1.1)
        design(w)
        for change in (
            {"bottom_m": 2},
            {"x_m": 0.14},
            {"width_m": 1e-8},
            {"recess_m": 0.25},
            {"recess_m": 0.24},
        ):
            w = sample("wall")
            w["openings"][1].update(change)
            with self.assertRaises(ValueError):
                design(w)
        w = sample("wall")
        w["openings"][0]["infill"] = "Window"
        with self.assertRaises(ValueError):
            design(w)

    def test_tight_bends_and_shells(self):
        for change in (
            {"radius_m": 0.2},
            {"plane_normal": [0, 1, 0]},
            {"path_m": [[0, 0, 0], [0, 0, 1], [0, 0, 0]]},
        ):
            with self.assertRaises(ValueError):
                design(dict(sample("rail"), **change))
        case = sample("case")
        case["bands"].pop()
        with self.assertRaises(ValueError):
            design(case)
        for change in ({"bevel_m": 1}, {"z_m": 0}):
            case = sample("case")
            case["rings"][2].update(change)
            with self.assertRaises(ValueError):
                design(case)

    def test_finish_roles(self):
        from studio_launch import prepare

        for tag in ("wall", "case", "rail"):
            r = dict(sample(tag), out=str(ROOT / "build/nonexistent-unit-test-out"))
            prepare("prototype", r, {})
            r["finishes"][0]["role"] = "NotInProfile"
            with self.assertRaises(ValueError):
                prepare("prototype", r, {})


class Sections(unittest.TestCase):
    def test_cross_overlay_and_support(self):
        a = ((0.0, 0.0, 0.0), (2.0, 0.0, 0.0), (0.0, 2.0, 0.0))
        b = ((0.5, -0.5, -1.0), (0.5, 1.5, 1.0), (0.5, 1.5, -1.0))
        result = scan([a, b], [0, 1])
        self.assertEqual(len(result), 1)
        i, j, k, size, p = result[0]
        self.assertEqual(k, 1)
        self.assertAlmostEqual(size, 1.0)
        self.assertAlmostEqual(p[0], 0.5)
        self.assertEqual(scan([a, a], [0, 1])[0][2:4], (2, 2.0))
        self.assertEqual(scan([a, a[::-1]], [0, 1])[0][2:4], (3, 2.0))
        shifted = tuple((x, y, z + 0.001) for x, y, z in a)
        self.assertFalse(scan([a, shifted], [0, 1]))
        self.assertFalse(scan([a, a], [0, 0]))
        self.assertTrue(scan([a, a], [0, 0], mode="within"))
        neighbor = ((2.0, 0.0, 0.0), (2.0, 2.0, 0.0), (0.0, 2.0, 0.0))
        self.assertEqual(scan([a, neighbor], [0, 1]), [])
        with self.assertRaises(ValueError):
            scan([a, ((0, 0, 0),) * 3], [0, 1])

    @unittest.skipUnless(
        os.environ.get("TEST_NATIVE") == "1",
        "Set TEST_NATIVE=1 to compare optional C++ and Python sections",
    )
    def test_cpp(self):
        from studio_launch import build_native

        self.assertTrue(shutil.which("g++") or shutil.which("clang++"))
        with tempfile.TemporaryDirectory(prefix="Scan in ") as d:
            native = build_native(Path(d))
            # A separate interpreter releases the Windows library before cleanup.
            subprocess.run(
                [sys.executable, "-B", str(Path(__file__).resolve()), "parity", native], check=True
            )


def parity(library):
    from random import Random

    rng = Random(51)
    t = [tuple(tuple(rng.random() for j in range(3)) for k in range(3)) for i in range(90)]
    t.extend((t[0], t[0][::-1]))
    labels = [i % 3 for i in range(len(t))]
    for mode in ("all", "between", "within"):
        left = scan(t, labels, mode)
        right = scan(t, labels, mode, native=library)
        if not left or len(left) != len(right):
            raise AssertionError((mode, len(left), len(right)))
        for a, b in zip(left, right):
            if a[:3] != b[:3] or abs(a[3] - b[3]) > 1e-8 or math.dist(a[4], b[4]) > 1e-8:
                raise AssertionError((a, b))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "parity":
        parity(sys.argv[2])
    else:
        unittest.main()
