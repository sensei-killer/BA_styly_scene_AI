"""Small CLI requests, safe preflight and independent tone weights."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import agent
from contract import TOOLS, validate
from studio_launch import prepare


def cli(*args, input_data=None, cwd=None):
    run = subprocess.run(
        [sys.executable, "-B", "-S", str(ROOT / "tools/agent.py"), *args],
        cwd=cwd or ROOT,
        input=input_data,
        capture_output=True,
    )
    assert not run.stderr, run.stderr
    assert len(run.stdout.splitlines()) == 1
    row = json.loads(run.stdout)
    assert run.returncode == agent.EXIT[row["status"]]
    return row


class Startup(unittest.TestCase):
    def test_tool_manifest_without_site_packages(self):
        start = cli()
        self.assertEqual(start["code"], "START_HERE")
        self.assertLess(len(json.dumps(start)), 3000)
        result = cli("doctor", "--blender", "NotARealProgram12345")
        self.assertIsNone(result["data"]["blender"]["path"])
        self.assertTrue(all(result["data"]["sample_files"].values()))
        tools = {item["name"] for item in cli("describe")["data"]["tools"]}
        self.assertEqual(tools, set(TOOLS))
        for route in start["data"]["routes"].values():
            self.assertLessEqual(set(route), tools)
        for tool, (description, _) in TOOLS.items():
            item = agent.call("describe", {"name": tool})["data"]
            self.assertEqual(description, item["description"])
            for variant in item.get("variants", []):
                subset = agent.call("describe", {"name": tool, "variant": variant})["data"]
                self.assertEqual(subset["variant"], variant)
                if "request" in subset:
                    validate(subset["request"], subset["inputSchema"])
                    validate(subset["request"], TOOLS[tool][1])

    def test_view_settings(self):
        req = dict(scene="Demo.blend", out="preview")
        schema = TOOLS["view"][1]
        for engine in ("SCENE", "BLENDER_EEVEE", "CYCLES"):
            validate(dict(req, engine=engine, preview_max_edge=128, preview_max_bytes=8192), schema)
        for bad in (
            dict(engine="unknown"),
            dict(preview_max_edge=0),
            dict(preview_max_edge=1025),
            dict(preview_max_bytes=8191),
            dict(preview_max_bytes=262145),
            dict(preview=1),
        ):
            with self.assertRaises(ValueError):
                validate(dict(req, **bad), schema)
        with tempfile.TemporaryDirectory() as folder:
            for key in ("preview_max_edge", "preview_max_bytes"):
                with self.assertRaisesRegex(ValueError, "preview limits"):
                    prepare(
                        "view",
                        dict(req, out=str(Path(folder) / "test"), preview=False, **{key: 128}),
                        {},
                    )

    def test_scale_examples(self):
        from check_release import SD_GUIDE

        view = cli("describe", "view")["data"]
        self.assertEqual(view["reference"], SD_GUIDE)
        self.assertEqual(view["example"], cli()["data"]["scale"])
        self.assertNotIn("prepare", view)
        self.assertEqual(cli("describe", "edit", "append")["data"]["expected"], "EDIT_PREVIEW")
        request = json.loads((ROOT / "example/sd-append.json").read_text("utf8"))
        validate(request, TOOLS["edit"][1])
        for slug in ("arcade", "book-return"):
            req = json.loads((ROOT / f"example/{slug}-scale.json").read_text("utf8"))
            validate(req, TOOLS["view"][1])
            spec = req["scale_guides"][0]
            with tempfile.TemporaryDirectory() as folder:
                source = str(ROOT / req["scene"])
                job = dict(req, out=str(Path(folder) / "preview"), scene=source)
                pins = {}
                prepare("view", job, pins)
                self.assertIn((ROOT / SD_GUIDE).resolve(), pins)
                self.assertEqual(len(pins), 2)
                self.assertFalse(Path(job["out"]).exists())
                for guides in (
                    [spec, spec],
                    [dict(spec, hosts=[spec["id"]])],
                    [dict(spec, hosts=["Plaza"] * 2)],
                ):
                    with self.assertRaises(ValueError):
                        prepare("view", dict(job, scale_guides=guides), {})
                for guides in ([], [dict(spec, height_m=0)], [dict(spec, at_m=[0, 0])]):
                    with self.assertRaises(ValueError):
                        validate(dict(req, scale_guides=guides), TOOLS["view"][1])

    def test_included_scenes(self):
        commands = cli()["data"]["included_scenes"]
        self.assertEqual(len(commands), 2)
        self.assertIn(cli("describe", "check")["data"]["example"], commands)
        for variant, index in (("portal", 0), ("front", 1)):
            focused = cli("describe", "check", variant)["data"]
            self.assertNotIn("prepare", focused)
            self.assertEqual(focused["expected"], "CHECK_PASSED")
            original = json.loads((ROOT / commands[index].split()[-1]).read_text("utf8"))
            request = focused["request"]
            self.assertEqual(request["base_sha256"], original["base_sha256"])
            self.assertEqual(request["scene"], original["scene"])
            self.assertEqual(len(request["tests"]), 1)
            self.assertIn(request["tests"][0], original["tests"])
            self.assertEqual(request["tests"][0]["kind"], variant)
        exercise = cli("describe", "check", "path")["data"]
        self.assertIn("practice", exercise["prepare"])
        self.assertEqual(exercise["expected"], "CHECK_FAILED")

    def test_focused_help(self):
        for pair in (
            ("prototype", "wall"),
            ("edit", "instance"),
            ("check", "path"),
            ("palette", "extract"),
        ):
            row = cli("describe", *pair)
            self.assertEqual(row["code"], "TOOL_DESCRIPTION")
            self.assertLess(len(json.dumps(row)), 6000)
            self.assertEqual(row["data"]["variant"], pair[1])
        self.assertEqual(cli("describe", "check", "misspelled")["status"], "invalid")
        self.assertEqual(cli("describe", "nonexistent")["status"], "invalid")

    def test_json_and_cwd(self):
        with tempfile.TemporaryDirectory(prefix="Call from here ") as d:
            row = cli("plan", str(ROOT / "example/brief.json"), cwd=d)
            self.assertEqual(row["code"], "PLAN_CHECKED")
            self.assertEqual(
                cli("palette", "-", input_data=b'{"kind":"starter"}', cwd=d)["code"],
                "PALETTE_READY",
            )
            self.assertEqual(
                cli("edit", "-", input_data=b'{"scene":"a.blend","ops":[{"kind":"bogus"}]}', cwd=d)[
                    "status"
                ],
                "invalid",
            )
            self.assertFalse(list(Path(d).iterdir()))

    def test_stale_before_blender(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "sample.blend"
            p.write_bytes(b"stand-in for preflight only")
            out = p.parent / "new"
            result = agent.call(
                "edit",
                dict(
                    scene=str(p),
                    apply=True,
                    base_sha256="0" * 64,
                    out=str(out),
                    ops=[dict(kind="unique", object="A")],
                ),
                "no-blender",
            )
            self.assertEqual(result["code"], "STALE_INPUT")
            self.assertFalse(out.exists())
            self.assertEqual(p.read_bytes(), b"stand-in for preflight only")
            for patch in (
                {"apply": True},
                {"apply": True, "out": str(out)},
                {"apply": False, "out": str(out)},
            ):
                with self.assertRaises(ValueError):
                    agent.call(
                        "edit",
                        dict(scene=str(p), ops=[dict(kind="unique", object="A")], **patch),
                        "no-blender",
                    )

    def test_separate_ao_and_catalog_radius(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "sample.blend"
            p.touch()
            ao = dict(
                scene=str(p), object="Path", radius_m=0.7, casters=[], out=str(p.parent / "mask")
            )
            prepare("ao", ao, {})
            with self.assertRaises(ValueError):
                prepare("catalog", dict(scene=str(p), radius_m=0.7), {})
            prepare("catalog", dict(scene=str(p), radius_m=0.7, near_m=[0, 0, 0]), {})

    def test_semantic_checks_before_runtime(self):
        path = dict(
            id="A",
            kind="path",
            start_m=[0, 0, 0],
            end_m=[0, 1, 0],
            hosts=["Ground"],
            obstacles=["Sign"],
            width_m=1,
            height_m=1.2,
        )
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "sample.blend"
            p.touch()
            for test in (
                dict(path, inset_m=0.51),
                dict(path, spacing_m=1e-6),
                dict(path, end_m=[0, 0, 1]),
                dict(path, segments=[[[0, 0, 0], [0, 1, 0]]]),
                dict(path, hosts=["Ground", "Ground"]),
                dict(path, floor_margin_m=1.2),
                dict(path, kind="wrong"),
                dict(kind="joint", id="Seat", objects=["A", "A"], min_area_m2=0.01),
                dict(kind="assembly", id="Item", objects=["A", "B"], roots=["C"]),
                dict(
                    kind="contact",
                    object="A",
                    id="Test",
                    points=[[0, 0, 0]],
                    hosts=["B"],
                    direction=[0, 0, 0],
                ),
            ):
                with self.subTest(test=test), self.assertRaises(ValueError):
                    agent.call("check", dict(scene=str(p), tests=[test]), "no-blender")
            with self.assertRaises(ValueError):
                agent.call(
                    "edit", dict(scene=str(p), ops=[{"object": "A", "kind": "move"}]), "no-blender"
                )
            with self.assertRaises(ValueError):
                agent.call(
                    "audit",
                    dict(scene=str(p), out=str(p.parent / "bad"), checks="missing.json"),
                    "no-blender",
                )


try:
    from tones_metrics import ramp
except ModuleNotFoundError as exc:
    if exc.name != "numpy":
        raise
    ramp = None


@unittest.skipIf(ramp is None, "The study runs with Blender NumPy. Local NumPy is optional")
class Ramp(unittest.TestCase):
    def samples(self, values, scene):
        return {
            (str(scene), i, 0): ((v, v, v, 255), (scene, "Panel", i, "Finish"))
            for i, v in enumerate(values)
        }

    def test_scene_balance(self):
        row = ramp([self.samples([128], 1), self.samples([0] + [255] * 9, 2)])
        body = row["tones"]["Body"]
        self.assertEqual(body["hex"], "808080")
        self.assertEqual(body["mean_srgb"], [128] * 3)
        self.assertEqual(body["scene_index"], 1)
        self.assertEqual(row["samples"], 11)

    def test_solid(self):
        row = ramp([self.samples([2], 1)])
        self.assertEqual(row["distinct_rgb"], 1)
        self.assertTrue(row["collapsed"])
        self.assertEqual({s["hex"] for s in row["tones"].values()}, {"020202"})


if __name__ == "__main__":
    unittest.main()
