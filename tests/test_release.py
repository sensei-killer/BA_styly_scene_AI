"""Check the publication rules with small in-memory fixtures."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from check_release import SCENES, SD_GUIDE, validate, without_comments


class Publication(unittest.TestCase):
    def check(self, files):
        tree = {
            ".gitignore": b"",
            ".gitattributes": b"",
            "README.md": b"# Sunny Quay\n",
            "AGENTS.md": b"# Instructions\n",
        }
        with contextlib.redirect_stdout(io.StringIO()):
            validate({**tree, **files})

    def test_linked_guide(self):
        self.check(
            {
                "README.md": b"[Guide](docs/art.md#setup)\n",
                "docs/art.md": b"# Setup\n[A sample](../example/scene.json)\n",
                "example/scene.json": b'{"seed": 1207}\n',
            }
        )
        with self.assertRaisesRegex(ValueError, "Missing link"):
            self.check({"README.md": b"[Missing](docs/draft.md)"})

    def test_localized_project_notes(self):
        label = chr(0x4E00)
        self.check({"docs/" + label + ".md": label.encode("utf8")})
        self.check({"example/scene.json": json.dumps({"title": label}).encode()})
        for name in ("docs/../local/source.md", "docs/bad\nname.md"):
            with self.assertRaises(ValueError):
                self.check({name: b"Draft"})

    def test_published_blends_and_requests(self):
        root = Path(__file__).resolve().parents[1]
        requests = {"arcade": 21, "book-return": 19}
        checked = set()
        for slug, count in requests.items():
            path = root / "example" / (slug + "-check.json")
            request = json.loads(path.read_text("utf-8"))
            name = request["scene"]
            data = (root / name).read_bytes()
            self.assertEqual(SCENES[name], hashlib.sha256(data).hexdigest())
            self.assertEqual(request["base_sha256"], SCENES[name])
            self.assertEqual(len(request["tests"]), count)
            self.check({name: data})
            checked.add(name)
            with self.assertRaisesRegex(ValueError, "Unexpected Blender snapshot"):
                self.check({name: data + b"changed"})
        guide = (root / SD_GUIDE).read_bytes()
        plan = json.loads((root / "example/sd-append.json").read_text("utf8"))
        op = next(op for op in plan["ops"] if op["kind"] == "append")
        self.assertEqual(op["library"], SD_GUIDE)
        self.assertEqual(op["sha256"], hashlib.sha256(guide).hexdigest())
        self.assertEqual(op["sha256"], SCENES[SD_GUIDE])
        self.check({SD_GUIDE: guide})
        with self.assertRaisesRegex(ValueError, "Unexpected Blender snapshot"):
            self.check({SD_GUIDE: guide + b"changed"})
        self.assertEqual(checked | {SD_GUIDE}, set(SCENES))
        with self.assertRaises(ValueError):
            self.check({"scenes/unverified.blend": b"BLENDER"})

    def test_only_the_reviewed_native_source(self):
        self.check({"tools/native/sections.cpp": b"// test"})
        for name in ("tools/native/another.cpp", "tools/native/sections.dll", "tests/foreign.cpp"):
            with self.assertRaises(ValueError):
                self.check({name: b"test"})

    def test_render_comments(self):
        image = b"\xff\xd8\xff\xe0\x00\x04ok\xff\xda\x00\x08test\xff\xd9"
        marked = image[:2] + b"\xff\xfe\x00\x06path" + image[2:]
        self.assertEqual(without_comments(marked), image)
        with self.assertRaises(ValueError):
            without_comments(b"\xff\xd8\xff\xfe\xff\xffshort")
        self.check({"docs/images/render.jpg": without_comments(marked)})

    def test_local_files_and_metadata(self):
        for filename, data in [
            ("local/reference.blend", b""),
            ("docs/notes.md", b"/" + b"home/" + b"artist/private"),
            ("docs/images/preview.jpg", b"\xff\xd8\xff\xfe\x00\x05abc\xff\xd9"),
        ]:
            with self.subTest(filename=filename), self.assertRaises(ValueError):
                self.check({filename: data})


if __name__ == "__main__":
    unittest.main()
