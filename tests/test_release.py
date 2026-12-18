"""Check the publication rules with small in-memory fixtures."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from check_release import validate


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

    def test_public_text_and_names(self):
        marker = chr(0x4E00)
        for filename, data in [
            ("docs/" + marker + ".md", b"Draft"),
            ("templates/brief.md", marker.encode()),
            ("example/scene.json", json.dumps({"title": marker}).encode()),
            ("tools/entry.html", ("<p>&#%d;</p>" % ord(marker)).encode()),
        ]:
            with self.subTest(filename=filename), self.assertRaisesRegex(ValueError, "English"):
                self.check({filename: data})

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
