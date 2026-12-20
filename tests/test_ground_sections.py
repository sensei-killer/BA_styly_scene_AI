"""Known good sections and faults that a top-surface test cannot see."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "example"))
from ground_demo import request
from ground_sections import edge, edge_spec, flight, flight_spec, intersect
from contract import validate, TOOLS
from studio_launch import check_tests


def box(a, b):
    x, y, z = a
    u, v, w = b
    p = [(x, y, z), (u, y, z), (u, v, z), (x, v, z), (x, y, w), (u, y, w), (u, v, w), (x, v, w)]
    return [
        tuple(p[j] for j in tri)
        for i, j, k, l in (
            (0, 3, 2, 1),
            (4, 5, 6, 7),
            (0, 1, 5, 4),
            (1, 2, 6, 5),
            (2, 3, 7, 6),
            (3, 0, 4, 7),
        )
        for tri in ((i, j, k), (i, k, l))
    ]


def cast(objects):
    def hit(name, origin, direction, length):
        tests = (intersect(origin, direction, length, t) for t in objects[name])
        return min((h for h in tests if h), key=lambda v: v[0], default=None)

    return hit


class GroundTests(unittest.TestCase):
    def setUp(self):
        self.flight, self.edge = request()["tests"]
        self.geometry = {
            "Walk": box((-2, -0.5, -0.2), (2, 1, 0)),
            "Stairs": box((-0.75, 0, -0.003), (0.75, 0.2, 0.06))
            + box((-0.75, 0.2, -0.003), (0.75, 0.5, 0.12)),
            "StairsSill": box((-0.75, 0.50, 0.12), (0.75, 0.65, 0.15)),
            "Deck": box((-1, 2, -0.45), (2, 4, 0)),
            "Curb": box((-0.8, 2.04, 0), (1.96, 2.14, 0.08))
            + box((1.86, 2.14, 0), (1.96, 3.8, 0.08)),
        }

    def test_positive(self):
        validate(request(), TOOLS["check"][1])
        check_tests(request()["tests"], None)
        self.assertIsNone(flight(self.flight, cast(self.geometry))[0])
        self.assertIsNone(edge(self.edge, cast(self.geometry))[0])

    def test_thin_first_slab_retains_correct_top(self):
        self.geometry["Stairs"] = box((-0.75, 0, 0.0595), (0.75, 0.2, 0.06)) + box(
            (-0.75, 0.2, 0), (0.75, 0.5, 0.12)
        )
        code, data = flight(self.flight, cast(self.geometry))
        self.assertEqual(code, "FLIGHT_FAILED")
        self.assertEqual(set(data["failures"]), {"FOOT_LATE", "RISER_MISSING"})
        self.assertAlmostEqual(data["offset_ranges_m"]["FOOT"][1], 0.0595)

    def test_wrong_threshold_and_buried_sole(self):
        self.geometry["StairsSill"] = box((-0.75, 0.517, 0.12), (0.75, 0.61, 0.15))
        _, data = flight(dict(self.flight, embed_m=0.001), cast(self.geometry))
        self.assertEqual(set(data["failures"]), {"FOOT_EARLY", "SILL_LATE"})

    def test_local_paver(self):
        self.geometry["Walk"] += box((0.27, -0.18, 0), (0.40, 0.31, 0.008))
        _, data = flight(self.flight, cast(self.geometry))
        self.assertIn("GRADE_EARLY", data["failures"])
        self.assertIn("PAVEMENT_EARLY", data["failures"])

    def test_wrong_edge_section(self):
        self.geometry["Curb"] = box((-0.8, 2.04, 0), (1.78, 2.14, 0.08)) + box(
            (1.86, 2.21, 0), (1.96, 3.8, 0.08)
        )
        code, data = edge(self.edge, cast(self.geometry))
        self.assertEqual(code, "EDGE_FAILED")
        self.assertIn("CURB_MISSING", data["failures"])
        self.assertIn("CAP_MISSING", data["failures"])

    def test_raised_curb_base(self):
        self.geometry["Curb"] = box((-0.8, 2.04, 0.004), (1.96, 2.14, 0.08)) + box(
            (1.86, 2.14, 0.004), (1.96, 3.8, 0.08)
        )
        _, data = edge(self.edge, cast(self.geometry))
        self.assertIn("TOE_MISSING", data["failures"])

    def test_spacing_budget(self):
        with self.assertRaises(ValueError):
            flight_spec(dict(self.flight, width_m=200, spacing_m=0.002))
        with self.assertRaises(ValueError):
            edge_spec(dict(self.edge, boundary_m=[[0, 0, 0], [250, 0, 0]], spacing_m=0.002))

    def test_unsupported_lip(self):
        self.geometry["Deck"] = box((-1, 2.017, -0.45), (2, 4, 0))
        _, data = edge(self.edge, cast(self.geometry))
        self.assertIn("FASCIA_LATE", data["failures"])

    def test_reverse(self):
        r = dict(self.edge, inside="right", boundary_m=self.edge["boundary_m"][::-1])
        self.assertIsNone(edge(r, cast(self.geometry))[0])

    def test_geometry_preflight(self):
        for updates in (
            dict(rises_m=[0.05, 0.05]),
            dict(rises_m=[0.12]),
            dict(runs_m=[0.12, 0.15]),
            dict(hosts=["Stairs"]),
            dict(sill_m=[0, 0.5, -0.01]),
            dict(embed_m=0.8),
        ):
            with self.assertRaises(ValueError):
                flight_spec(dict(self.flight, **updates))
        for updates in (
            dict(inset_m=0.02),
            dict(height_m=0.003),
            dict(boundary_m=[[0, 0, 0], [0, 0, 1]]),
            dict(boundary_m=[[0, 0, 0], [1, 0, 0], [0, 0, 0]]),
            dict(boundary_m=[[0, 0, 0], [0.05, 0, 0], [0.05, 1, 0]]),
        ):
            with self.assertRaises(ValueError):
                edge_spec(dict(self.edge, **updates))

    def test_shared_diagonal(self):
        triangles = box((-1, -1, 0), (1, 1, 0.04))[2:4]
        for t in triangles:
            self.assertAlmostEqual(intersect((0, 0, 0.09), (0, 0, -1), 0.12, t)[0], 0.05)
        self.assertIsNone(intersect((0, 0, 0.09), (1, 0, 0), 0.12, triangles[0]))


if __name__ == "__main__":
    unittest.main()
