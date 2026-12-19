"""Exercise the public command protocol, plan constraints and review records without Blender."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import agent
import architecture as art
import evidence
from contract import check_config, check_settings, parse, read, validate, TOOLS


def example(name):
    return read(ROOT / "example" / (name + ".json"))


class Requests(unittest.TestCase):
    def cli(self, args, data=b""):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tools/agent.py"), *args],
            cwd=ROOT,
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(proc.stderr, b"")
        self.assertEqual(len(proc.stdout.splitlines()), 1)
        row = json.loads(proc.stdout)
        self.assertEqual(set(row), {"version", "tool", "status", "code", "data", "next"})
        self.assertEqual(proc.returncode, agent.EXIT[row["status"]])
        self.assertEqual(row["version"], "1.0")
        return row

    def test_catalog_and_examples(self):
        row = self.cli(["describe"])
        self.assertEqual(row["code"], "TOOL_CATALOG")
        intro = self.cli(["start"])
        self.assertEqual(intro["code"], "START_HERE")
        self.assertLess(len(json.dumps(intro)), 3000)
        self.assertEqual(intro, self.cli(["--help"]))
        self.assertEqual(intro, self.cli([]))
        self.assertEqual({item["name"] for item in row["data"]["tools"]}, set(TOOLS))
        for op in ("entry", "plan", "blockout", "build", "audit", "verify"):
            r = example("brief" if op == "plan" else op)
            self.assertEqual(validate(r, TOOLS[op][1]), r)
        check_config(example("checks"))
        check_settings(example("scene"))

    def test_invalid_input_never_emits_a_traceback(self):
        cases = [
            (["unknown", "-"], b"{}"),
            (["entry"], b""),
            (["entry", "-"], b"\xff"),
            (["entry", "-"], b"[]"),
            (["entry", "-"], b'{"datum":"sill"}'),
            (["plan", "-"], b'{"key":4,"key":9}'),
            (["plan", "-"], b'{"x":NaN}'),
            (["describe", "--other"], b""),
            (["entry", "-"], b'{"datum":"stairs","fake":true}'),
        ]
        for args, data in cases:
            with self.subTest(args=args, data=data):
                self.assertEqual(self.cli(args, data)["status"], "invalid")
        for val in ["1e999", "-Infinity", "NaN", '{"a":1,"a":1}']:
            with self.assertRaises(ValueError):
                parse(val)

    def test_requests_from_stdin_and_files(self):
        self.assertEqual(self.cli(["entry", "example/entry.json"])["code"], "OFFSET_COMPUTED")
        self.assertEqual(
            self.cli(["entry", "-"], b'\xef\xbb\xbf{"datum":"unknown"}')["code"], "MEASURE_SECTION"
        )
        b = example("brief")
        b["lots"][0]["center_m"] = [100, 0]
        self.assertEqual(self.cli(["plan", "-"], json.dumps(b).encode())["code"], "PLAN_FAILED")
        with tempfile.TemporaryDirectory() as folder:
            req = {"out": folder}
            self.assertEqual(
                self.cli(["build", "-"], json.dumps(req).encode())["status"], "invalid"
            )
            self.assertFalse(list(Path(folder).iterdir()))

    def test_request_validation(self):
        for changes in (
            {"width": True},
            {"width": 319},
            {"out": "  "},
            {"script": "file.py"},
            {"capture": 1},
        ):
            with self.assertRaises(ValueError):
                validate({**example("audit"), **changes}, TOOLS["audit"][1])
        cfg = example("checks")
        for key, value in (
            ("kind", "invalid"),
            ("samples", 257),
            ("samples", True),
            ("samples", 2.0),
            ("tolerance_m", False),
            ("supports", []),
            ("radius", 1),
            ("supports", [cfg["contacts"][0]["object"]]),
            ("range_m", 0.001),
        ):
            row = example("checks")
            row["contacts"][0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                check_config(row)
        cfg["tiles"][0]["ratio_limit"] = 1
        with self.assertRaises(ValueError):
            check_config(cfg)

    def test_surface_contract(self):
        row = example("checks")["surfaces"][0]
        self.assertTrue(check_config({"surfaces": [row]}))
        for patch in (
            {"normal": [1, 1, 0]},
            {"center": [0, 0]},
            {"min_detail": 0},
            {"min_span_px": False},
            {"id": "no spaces"},
            {"wrong": 2},
        ):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                check_config({"surfaces": [dict(row, **patch)]})
        for cfg in ({"surfaces": [row, row]}, {"paint_camera": "Cam_Close"}):
            with self.assertRaises(ValueError):
                check_config(cfg)
        old = example("scene")
        del old["cameras"]["Paint"]
        check_settings(old)

    def test_ambient_controls(self):
        old = example("scene")
        old.pop("ao_strength")
        old["cameras"].pop("Bay")
        check_settings(old)
        for value in (0, 1, 0.78):
            check_settings(dict(old, ao_strength=value))
        for value in (-0.001, 1.01, False, "1", None):
            with self.assertRaises(ValueError):
                check_settings(dict(old, ao_strength=value))
        contract = example("checks")["ao_probes"]
        check_config(dict(ao_probes=contract))
        for patch in (
            dict(range=[0.7, 0.2]),
            dict(range=[0, 1.1]),
            dict(normal=[0, 0, 0.3]),
            dict(point=[0, 1]),
        ):
            with self.assertRaises(ValueError):
                check_config(dict(ao_probes=[dict(contract[0], **patch)]))
        with self.assertRaises(ValueError):
            check_config(dict(ao_probes=contract + contract[:1]))

    def test_custom_settings(self):
        for col, value in [(0, "Mint"), (1, "abc"), (2, "ffffff\n"), (3, 0), (3, 13), (3, True)]:
            r = example("scene")
            r["shops"][0][col] = value
            with self.assertRaises(ValueError):
                check_settings(r)
        r = example("scene")
        r["cameras"]["Plan"][0][1] = 0.42
        with self.assertRaises(ValueError):
            check_settings(r)

    def test_no_empty_or_unmarked_block_audit(self):
        with tempfile.TemporaryDirectory() as folder:
            f = Path(folder) / "checks.json"
            data = {"checks": str(f), "brief": str(ROOT / "example/brief.json")}
            rows = [{}, {"tiles": []}, {**example("checks"), "require_custom_normals": False}]
            for row in rows:
                f.write_text(json.dumps(row), encoding="utf-8")
                with self.assertRaises(ValueError):
                    agent.preflight(data)
            f.write_text(json.dumps(example("checks")), encoding="utf-8")
            self.assertIsNone(agent.preflight(data))
            settings = example("checks")
            del settings["require_english_ids"]
            f.write_text(json.dumps(settings), encoding="utf-8")
            self.assertIsNone(agent.preflight(data))
            for patch in ({"capture": True}, {"width": 640}):
                with self.assertRaises(ValueError):
                    agent.preflight({"checks": str(f), **patch})


class Layout(unittest.TestCase):
    def test_early_study_is_useful_before_doors_exist(self):
        study = example("study")
        answer = agent.call("plan", study)
        self.assertEqual(answer["code"], "MASSING_CHECKED")
        self.assertEqual(answer["data"]["reserves"], 4)
        self.assertEqual(answer["data"]["lots"], 10)
        self.assertIn("doors", answer["data"]["not_checked"])
        self.assertNotIn("entries", answer["data"])
        with self.assertRaisesRegex(ValueError, "massing plan"):
            agent.preflight(
                {
                    "brief": str(ROOT / "example/study.json"),
                    "checks": str(ROOT / "example/checks.json"),
                }
            )
        study["reserves"][0]["center_m"] = [-14, -13]
        violations = art.plan(study)["errors"]
        self.assertIn("RESERVED_AREA", {row["code"] for row in violations})
        self.assertTrue(any("Market_Street" in row["detail"] for row in violations))

    def test_displaced_frame_or_fake_activity_member(self):
        b = example("brief")
        b["lots"][0]["frame"]["origin_m"][0] += 3
        self.assertEqual([e["code"] for e in art.plan(b)["errors"]], ["DOOR_OUTSIDE"])
        b["activity_groups"][0]["objects"][0] = b["lots"][0]["object"]
        with self.assertRaisesRegex(ValueError, "street furniture"):
            art.plan(b)

    def test_plan_and_density(self):
        b = example("brief")
        original = art.plan(b)
        self.assertEqual(original["errors"], [])
        self.assertEqual(original["entries_per_10m"], 2.5)
        self.assertEqual(original["groups_per_10m"], 1.875)
        self.assertEqual(original["framed_entries"], 4)
        del b["lots"][2]["frame"]
        self.assertEqual(art.plan(b)["framed_entries"], 3)
        b["limits"]["frontage_m"] = 30
        self.assertEqual([e["code"] for e in art.plan(b)["errors"]], ["LOW_DENSITY"] * 2)

    def test_concave_shore_can_cut_through_an_edge(self):
        shore = [[0, 0], [10, 0], [10, 8], [6, 8], [6, 3], [4, 3], [4, 8], [0, 8]]
        rect = [(2, 2), (8, 2), (8, 6), (2, 6)]
        art.check_boundary(shore)
        self.assertTrue(all(art.inside(p, shore) for p in rect))
        self.assertFalse(art.contains(shore, rect))
        self.assertFalse(art.contains(shore[::-1], rect[::-1]))
        self.assertTrue(art.contains(shore, [(0, 0), (10, 0), (10, 3), (0, 3)]))

    def test_invalid_boundaries(self):
        for ring in (
            [[0, 0], [4, 3], [0, 4], [2, 0]],
            [[0, 0], [0, 1], [0, 0]],
            [[0, 0], [0, 4], [0, 1], [1, 0]],
            [[0, 0], [1, 0], [2, 0]],
        ):
            with self.assertRaises(ValueError):
                art.check_boundary(ring)

    def test_rotated_lots_and_shared_edge(self):
        def rect(x, y, angle):
            return art.rectangle(dict(center_m=[x, y], size_m=[4, 2], yaw_deg=angle))

        self.assertFalse(art.overlaps(rect(0, 0, 0), rect(4, 0, 0)))
        self.assertTrue(art.overlaps(rect(0, 0, 0), rect(3.999, 0, 0)))
        self.assertTrue(art.overlaps(rect(0, 0, 45), rect(0, 0, -45)))
        self.assertFalse(art.overlaps(rect(0, 0, 45), rect(2.9, 2.9, 45)))
        b = example("brief")
        b["lots"][0]["yaw_deg"] = 45
        self.assertEqual({e["code"] for e in art.plan(b)["errors"]}, {"LOT_OVERLAP", "LOT_OUTSIDE"})

    def test_planned_frame(self):
        b = example("brief")
        lot = b["lots"][0]
        lot.update(yaw_deg=90, frame={"origin_m": [1, 2, 3], "scale_m_per_unit": [2, 3, 4]})
        p = art.site_point(lot, [1, 2, 1])
        for expected, actual in zip([-5, 4, 7], p):
            self.assertAlmostEqual(expected, actual)
        a, _, _, d = art.approach(lot, lot["entries"][0], 1.2)
        self.assertAlmostEqual(d[0] - a[0], 1.2)
        self.assertAlmostEqual(d[1] - a[1], 0)
        self.assertIn("DOOR_SCALE", {r["code"] for r in art.plan(b)["errors"]})

    def test_unique_ids_and_ranges(self):
        for mutate in [
            lambda b: b["lots"][1].update(object=b["lots"][0]["object"]),
            lambda b: b["lots"][0].update(height_m=[7, 6]),
            lambda b: b["lots"][0].update(mesh="A\n"),
            lambda b: b["lots"][0]["entries"][0].update(head_z=0),
            lambda b: b["activity_groups"][0]["objects"].append(
                b["activity_groups"][1]["objects"][0]
            ),
            lambda b: b["activity_groups"][0].update(objects=["One"]),
            lambda b: b["cameras"].update(low=b["cameras"]["plan"]),
            lambda b: b["limits"].update(door_width_h=[1.49, 1.13]),
        ]:
            b = example("brief")
            mutate(b)
            with self.assertRaises(ValueError):
                art.plan(b)

    def test_two_doors_on_the_same_subject(self):
        b = example("brief")
        cfg = example("checks")
        b["lots"][0]["entries"].append({**b["lots"][0]["entries"][0], "id": "SideDoor"})
        with self.assertRaisesRegex(ValueError, "Missing matching"):
            art.bind_entries(b, cfg)
        extra = {**cfg["contacts"][0], "id": "SideDoor"}
        cfg["contacts"].append(extra)
        self.assertIn("SideDoor", art.bind_entries(b, cfg))
        extra["samples"] = 4
        with self.assertRaisesRegex(ValueError, "five"):
            art.bind_entries(b, cfg)


class Entrances(unittest.TestCase):
    def test_original_sections(self):
        for g, o, t, s, keep, flush in [
            (0.067, 0.082, 0.161, 0.86292, 9.27, 15.39),
            (0.067, 0.082, 0.105, 1.10168, 5.25, 13.07),
            (0.067, 0.067, 0.094, 0.934794, 2.15, 8.79),
            (0.081, 0.07, 0.109, 1.309, 3.87, 13.17),
        ]:
            for datum, cm in [("flush", flush), ("sill", keep)]:
                r = dict(
                    example("entry"), datum=datum, ground_m=g, origin_m=o, local_top_m=t, scale_z=s
                )
                out = art.entry(r)
                self.assertEqual(round(-100 * out["offset_m"], 2), cm)
                self.assertEqual(out["offset_m"], out["alternatives_m"][datum])

    def test_no_automatic_stair_or_slope_offset(self):
        for patch in [
            {"datum": "stairs"},
            {"datum": "unknown"},
            {"datum": "flush", "level_upright": False},
            {"datum": "sill", "original_section": False},
        ]:
            out = agent.call("entry", patch)
            self.assertEqual(out["status"], "needs_review")
            self.assertIsNone(out["data"]["offset_m"])
            self.assertNotIn("alternatives_m", out["data"])


class ReviewRecords(unittest.TestCase):
    """All reviewer decisions here are synthetic in-memory fixtures written to a temp folder."""

    def fixture(self, dir, captured=True, passed=True, paint=False):
        d = Path(dir)
        source = {}
        for name in ("scene", "brief", "checks", "external"):
            (d / name).write_bytes(b"fixture")
            source[name] = str(d / name)
        report = {
            "pass": passed,
            "errors": [],
            "external_files": [source["external"]],
            "block": {
                "buildings": [{"object": "A"}],
                "plan": {"project": "Test", "revision": "Test_1", "lots": 1},
                "cameras": {k: {"name": "Cam_" + k} for k in evidence.QUESTIONS},
            },
        }
        (d / "views").mkdir()
        if paint:
            report.update(paint_camera="Cam_Close", surfaces=[{"pass": True}])
        for name in evidence.files(captured, paint):
            if name != "report.json":
                (d / name).write_bytes(b"fixture")
        evidence.save(d / "report.json", report)
        return evidence.record(d, evidence.inputs(source), report, captured)

    def verify(self, d, review):
        (Path(d) / "review.json").write_text(json.dumps(review), encoding="utf-8")
        return agent.call("verify", {"run": str(d)})["code"]

    def test_review_lifecycle(self):
        with tempfile.TemporaryDirectory() as d:
            review = self.fixture(d)
            self.assertEqual(self.verify(d, review), "REVIEW_PENDING")
            for row in review["views"].values():
                row.update(status="PASS", observation="Synthetic test observation")
            self.assertEqual(self.verify(d, review), "REVIEW_PENDING")
            review["reviewer"] = "UnitTest"
            self.assertEqual(self.verify(d, review), "BLOCK_REVIEWED")
            row = review["views"]["plan"]
            row["observation"] = " "
            self.assertEqual(self.verify(d, review), "REVIEW_PENDING")
            row["status"] = "FAIL"
            self.assertEqual(self.verify(d, review), "REVIEW_REJECTED")
            row["status"] = "UNKNOWN"
            with self.assertRaises(ValueError):
                self.verify(d, review)
            row["status"] = "PENDING"
            row["camera"] = "Different"
            with self.assertRaises(ValueError):
                self.verify(d, review)
            del review["views"]["low"]
            with self.assertRaises(ValueError):
                self.verify(d, review)

    def test_paint_pair_requires_one_additional_decision(self):
        for proof in ("paint", "base_color"):
            with self.subTest(proof=proof), tempfile.TemporaryDirectory() as d:
                review = self.fixture(d, paint=True)
                review["reviewer"] = "UnitTest"
                for k in evidence.QUESTIONS:
                    review["views"][k].update(status="PASS", observation="Synthetic")
                self.assertEqual(self.verify(d, review), "REVIEW_PENDING")
                review["views"]["paint"].update(status="FAIL", observation="Synthetic")
                self.assertEqual(self.verify(d, review), "REVIEW_REJECTED")
                review["views"]["paint"].update(status="PASS", observation="Synthetic")
                self.assertEqual(self.verify(d, review), "BLOCK_REVIEWED")
                (Path(d) / "views" / (proof + ".png")).unlink()
                self.assertEqual(self.verify(d, review), "STALE_EVIDENCE")

    def test_stale_sources_and_files(self):
        for name in [
            "scene",
            "brief",
            "checks",
            "external",
            "manifest.json",
            *evidence.files(True),
        ]:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as d:
                review = self.fixture(d)
                file = Path(d) / name
                if name == "views/plan.png":
                    file.unlink()
                else:
                    file.write_bytes(file.read_bytes() + b" ")
                self.assertEqual(self.verify(d, review), "STALE_EVIDENCE")

    def test_no_views_or_failed_report(self):
        for captured, passed, response in [
            (False, True, "VIEWS_REQUIRED"),
            (True, False, "FAILED_AUDIT"),
        ]:
            with tempfile.TemporaryDirectory() as d:
                self.assertEqual(self.verify(d, self.fixture(d, captured, passed)), response)


if __name__ == "__main__":
    unittest.main()
