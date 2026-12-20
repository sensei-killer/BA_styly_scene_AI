"""Inspect only the staged Git tree, never local untracked references or build logs."""
import csv
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import posixpath
import re
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
TEXT = {".md", ".html", ".py", ".cjs", ".csv", ".json", ".svg"}
TOP_LEVEL = {"README.md", "AGENTS.md", ".gitignore", ".gitattributes"}
PRIVATE_PATH = re.compile(
    rb"(?i)(?:[a-z]:[\\/](?:users|projects?|temp|documents)[\\/]|/(?:users|home)/[^/\s]+/)"
)
# Only these reviewed snapshots can ship as binary Blender files.
SD_GUIDE = "scenes/SD_A.blend"
SCENES = {
    SD_GUIDE: "54f57947826296212f1541cf166b912bebf124225fe58f18127b609eedfd91dc",
    "scenes/CoralQuay_Arcade.blend": "c207d70a3d2f11096be7a973173c327a6d6947128bb1ea4b2b6f0ccc25bdeb2a",
    "scenes/CoralQuay_BookReturn.blend": "7c87e7e955e50e10e99b09f85bd6b9880fc1a3c997f4379ce2286d064b3f8d06",
}


def without_comments(data):
    """Drop render-time COM records from a newly produced JPEG. Keep the compressed scan intact."""
    if data[:2] != b"\xff\xd8":
        raise ValueError("Expected a JPEG")
    i = 2
    header = bytearray(data[:i])
    while i + 4 < len(data) and data[i] == 255:
        marker = data[i + 1]
        if marker == 218:
            output = bytes(header) + data[i:]
            jpeg_check(output)
            return output
        n = int.from_bytes(data[i + 2 : i + 4], "big")
        if n < 2 or i + 2 + n > len(data):
            break
        if marker != 254:
            header.extend(data[i : i + 2 + n])
        i += 2 + n
    raise ValueError("Incomplete render header")


def jpeg_check(data):
    """Reject EXIF, XMP and JPEG comments, including Blender stamp metadata."""
    if data[:2] != b"\xff\xd8" or data[-2:] != b"\xff\xd9":
        raise ValueError("Not a complete JPEG")
    i = 2
    while i + 4 < len(data):
        if data[i] != 255:
            raise ValueError("Unexpected JPEG header")
        marker = data[i + 1]
        if marker == 218:
            return
        length = int.from_bytes(data[i + 2 : i + 4], "big")
        if length < 2 or i + 2 + length > len(data):
            raise ValueError("Truncated JPEG segment")
        app1 = marker == 225 and not data[i + 4 : i + 2 + length].startswith(b"NeoGeo\0")
        if marker == 254 or app1 or marker == 237:
            raise ValueError("Remove JPEG comments, EXIF, XMP and IPTC before publishing")
        i += length + 2
    raise ValueError("No JPEG image data")


def read_index():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT)

    files = {}
    for item in git("ls-files", "-s", "-z").split(b"\0"):
        if not item:
            continue
        header, name = item.split(b"\t", 1)
        mode, key, stage = header.split()
        if mode not in (b"100644", b"100755") or stage != b"0":
            raise ValueError("Check symlink or unmerged file")
        files[name.decode("utf-8")] = git("cat-file", "blob", key.decode("ascii"))
    return files


def validate(files):
    if not TOP_LEVEL.issubset(files):
        raise ValueError("Run from a staged or cloned repository")
    links = 0
    for name, data in files.items():
        path = PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts or any(ord(c) < 32 for c in name):
            raise ValueError("Invalid repository path: " + name)
        if name in SCENES:
            if not data.startswith(b"BLENDER") or hashlib.sha256(data).hexdigest() != SCENES[name]:
                raise ValueError("Unexpected Blender snapshot: " + name)
            continue
        if len(data) > 1024 * 1024 or PRIVATE_PATH.search(data) or b"Blender:" + b"File:" in data:
            raise ValueError("Check size or local path metadata in " + name)
        if path.suffix == ".jpg" and path.parent.as_posix() == "docs/images":
            try:
                jpeg_check(data)
            except ValueError as exc:
                raise ValueError(name + ": " + str(exc)) from exc
            continue
        if (
            name not in TOP_LEVEL
            and name != "tools/native/sections.cpp"
            and (
                path.suffix not in TEXT
                or path.parts[0] not in {"example", "docs", "tests", "tools"}
            )
        ):
            raise ValueError("Review file outside publication scope: " + name)
        content = data.decode("utf-8")
        if "\0" in content:
            raise ValueError("Binary in text file: " + name)
        if path.suffix == ".json":
            json.loads(content)
        if path.suffix == ".svg":
            ET.fromstring(data)
        elif path.suffix == ".py":
            compile(content, name, "exec")
        elif path.suffix == ".csv":
            rows = list(csv.reader(io.StringIO(content)))
            if not rows or any(len(row) != len(rows[0]) for row in rows):
                raise ValueError("CSV row width mismatch: " + name)
        if path.suffix in (".md", ".html"):
            for url in re.findall(r'(?:\]\(|href=")([^)"]+)(?:\)|")', content):
                if url.startswith(("https://", "#")):
                    continue
                target = posixpath.normpath(posixpath.join(str(path.parent), url.split("#", 1)[0]))
                if target not in files:
                    raise ValueError("Missing link in " + name + ": " + url)
                links += 1
    print("STAGED CHECK OK", len(files), "files,", links, "local links")


if __name__ == "__main__":
    validate(read_index())
