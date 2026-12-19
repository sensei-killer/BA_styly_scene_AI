"""Paint the shop atlas and periodic road in sRGB bytes. No input assets."""
from pathlib import Path
import struct
import zlib
import numpy as np

from brush import Canvas, ink
import finishes
import details
import graphics as art


def png(path, pixels):
    height, width, channels = pixels.shape
    assert channels == 3 and pixels.dtype == np.uint8

    def chunk(kind, data):
        return (
            struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        )

    rows = b"".join(b"\0" + row.tobytes() for row in pixels)
    header = struct.pack(">2I5B", width, height, 8, 2, 0, 0, 0)
    Path(path).write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(rows, 6))
        + chunk(b"IEND", b"")
    )


def rgb(code):
    return np.array(list(bytes.fromhex(code)), dtype=np.uint8)


def road(seed, broken=False):
    """Evaluate each octave on a lattice with wrapped neighbors, even at corners."""
    size = 512
    rng = np.random.default_rng(seed)
    value = rng.normal(0, 3.5, (size, size))
    for cells, weight in ((5, 3), (14, 2.7), (54, 2.5), (126, 1.5)):
        p = (np.arange(size) + 0.5) * cells / size
        a = np.floor(p).astype(int)
        b = (a + 1) % cells
        t = p - a
        t = t * t * (3 - 2 * t)
        f = rng.normal(0, weight, (cells, cells))
        g = f[:, a] * (1 - t) + f[:, b] * t
        value += g[a] * (1 - t[:, None]) + g[b] * t[:, None]
    y, x = rng.integers(0, size, (2, 3800))
    tint = rng.normal(3, 9, len(x))
    for dx, dy in ((0, 0), (0, 1), (1, 0)):
        value[(y + dy) % size, (x + dx) % size] += tint
    if broken:
        value += np.linspace(-18, 18, size)
    return np.clip(rgb("858da6") + value[..., None], 0, 255).astype(np.uint8)


COLORS = """fffdf5 e0e9f6 c0cfe0 94a7bf 596d90 33496a 243349 19253b
f9e7c9 f5b55c f18a48 e45e50 b83f45 733e4b cd8b65 82565b
40c8b6 209a9a 137880 15548a 398bd6 60c4ef 9aebfc f9ec83
a8d85d 73c65a 4aa663 408459 247061 22505a b4e294 e3f0c6
fde3dc f0b4ba eb7a91 c880a9 697ea7 5977c4 476389 345174
95baba ebf6fd fbce92 d6b8ac b9a9aa ac8f79 967764 d39c71
d5dfe8 c6d3e1 b7c4d4 8595b5 647791 334571 924852 fff9e0
afcadd 95bbd6 86b5ce 719dc1 6484a9 a1c9df 80bddf bcdff2""".split()


SIZE = 2048
PAD = 8
# Width and height of each drawing in texels, exclusive of its eight-pixel bleed.
# Group names are semantic. Geometry and texture generation use the same layout.
REGIONS = {
    "Machine": (336, 256),
    "CaseFront": (280, 448),
    "CaseSide": (180, 428),
    "Pickup": (220, 62),
    "Coin": (64, 120),
    "Advert": (216, 82),
    "Menu": (160, 218),
    "Produce": (160, 218),
    "BusStop": (168, 210),
    "Schedule": (120, 184),
    "Bakery": (360, 226),
    "Retail": (360, 226),
    "PostWindow": (360, 226),
    "DrinkWindow": (360, 226),
    "Windshield": (220, 130),
    "Cab": (152, 109),
    "Glass": (144, 102),
    "RearGlass": (180, 108),
    "RailGlass": (246, 54),
    "Transom": (330, 28),
    "Skyline": (288, 64),
    "Cabin": (180, 72),
    "Hotel0": (220, 140),
    "Hotel1": (220, 140),
    "Hotel2": (220, 140),
    "Hotel3": (220, 140),
    "Hotel4": (220, 140),
    "VanSide": (530, 100),
    "VanEnd": (240, 96),
    "VanRear": (240, 96),
    "VanFar": (530, 100),
    "Mirror": (60, 48),
    "MirrorCase": (62, 53),
    "TailRight": (60, 36),
    "BeamRight": (60, 36),
    "Plate": (80, 28),
    "Beam": (60, 36),
    "Tail": (60, 36),
    "Roof": (202, 112),
    "Hub": (96, 96),
    "Tire": (256, 28),
    "TowerDoor": (96, 148),
    "TowerRed": (384, 76),
    "TowerWhite": (384, 88),
    "Masonry": (294, 84),
    "Planks": (336, 136),
    "Sea": (224, 212),
    "Stucco": (256, 368),
    "Porcelain": (256, 368),
    "BayTile": (256, 368),
    "MintTile": (256, 368),
    "Charcoal": (256, 62),
    "Brick": (256, 122),
    "Paving": (320, 288),
    "WallSeal": (192, 144),
    **{name: (340, 38) for name in finishes.CROSSWALK},
    "EdgeLine": (208, 12),
    "CenterLine": (264, 12),
    "CenterLineB": (264, 12),
    "CenterLineC": (264, 12),
    "StopLine": (14, 170),
    "CurbB": (144, 34),
    "GuideNew": (108, 48),
    "Curb": (144, 34),
    "CurbSide": (112, 192),
    "Guide": (108, 48),
    "Fan": (192, 128),
    "Vent": (192, 62),
    "BenchOak": (270, 24),
    "BenchAsh": (270, 24),
    "BenchElm": (270, 24),
    "Branch": (68, 188),
    "Leaf": (42, 96),
    "Planter": (196, 50),
    "CanopyA": (120, 120),
    "CanopyB": (120, 120),
    "CanopyC": (120, 120),
    "CanopyD": (120, 120),
    "CanopyE": (120, 120),
    "Steel": (40, 264),
    "WhitePost": (36, 266),
    "BluePost": (40, 254),
    "InkPost": (40, 240),
    "Sill": (256, 28),
    "Frame": (172, 28),
    "Trim": (236, 26),
    "Foot": (140, 30),
    "TileLip": (222, 38),
    "Copper": (176, 30),
    "RedPanel": (82, 110),
    "KickA": (224, 66),
    "KickB": (224, 66),
    "KickC": (224, 66),
    "KickD": (224, 66),
    "Meter": (106, 184),
    "Drain": (184, 112),
    "Hatch": (210, 210),
    "LampTag": (48, 86),
    "Soil": (96, 96),
    "Parcel": (138, 94),
    "Rollup": (216, 240),
    "VanTrim": (294, 98),
    "CanvasWhite": (54, 174),
    "HemWhite": (54, 26),
    "Palette": (192, 192),
}
for brand in art.BRANDS:
    for prefix, dims in (
        ("Sign", (640, 78)),
        ("Blade", (100, 166)),
        ("Door", (200, 228)),
        ("Canvas", (54, 174)),
        ("Hem", (54, 26)),
    ):
        REGIONS[prefix + brand] = dims


def layout():
    """Pack upright charts. Keep every empty strip after a split, except contained strips."""
    free = [(0, 0, SIZE, SIZE)]
    rects = {}
    for key, (w, h) in sorted(REGIONS.items(), key=lambda item: -max(item[1])):
        rw, rh = w + 2 * PAD, h + 2 * PAD
        fits = [
            (min(c - a - rw, d - b - rh), max(c - a - rw, d - b - rh), b, a)
            for a, b, c, d in free
            if c - a >= rw and d - b >= rh
        ]
        if not fits:
            raise ValueError(f"Atlas overflow at {key}")
        _, _, y, x = min(fits)
        rects[key] = (x + PAD, y + PAD, w, h)
        right, bottom = x + rw, y + rh
        spaces = []
        for a, b, c, d in free:
            if a >= right or b >= bottom or c <= x or d <= y:
                spaces.append((a, b, c, d))
                continue
            if a < x:
                spaces.append((a, b, x, d))
            if b < y:
                spaces.append((a, b, c, y))
            if c > right:
                spaces.append((right, b, c, d))
            if d > bottom:
                spaces.append((a, bottom, c, d))
        free = [
            (a, b, c, d)
            for a, b, c, d in set(spaces)
            if not any(
                (a, b, c, d) != (left, top, r, base)
                and left <= a
                and top <= b
                and c <= r
                and d <= base
                for left, top, r, base in spaces
            )
        ]
    return rects


CELLS = layout()


def uv(key, u, v):
    """Use the first and last pixel centers, with bottom-left UV coordinates."""
    if key in CELLS:
        x, y, w, h = CELLS[key]
    else:
        # Tiny end caps, hidden backs and distant silhouettes may share solid swatches.
        i = COLORS.index(key)
        x, y, _, _ = CELLS["Palette"]
        x, y, w, h = x + 24 * (i % 8) + 10, y + 24 * (i // 8) + 10, 4, 4
    return ((x + 0.5 + (w - 1) * u) / SIZE, 1 - (y + 0.5 + (h - 1) * (1 - v)) / SIZE)


def draw(p, key, brands, walls):
    if key in walls:
        finishes.finish(p, key)
        # Shift the finish relative to its original recipe. Keep the painted variations.
        color, default = walls[key]
        p.data += (ink(color) - ink(default)) * 0.82
    elif finishes.finish(p, key):
        return
    elif key == "Palette":
        for n, code in enumerate(COLORS):
            p.box(n % 8 * 24, n // 8 * 24, 24, 24, code)
    elif key.startswith("Kick") or key in (
        "Meter",
        "Drain",
        "Hatch",
        "Soil",
        "LampTag",
        "Parcel",
        "Rollup",
    ):
        details.paint(p, key)
    elif key == "VanTrim":
        finishes.enamel(p, "f5f0df", 1)
        for x in (12, 107, 193, 282):
            p.box(x, 2, 1.45, p.h - 4, "626d7f")
            p.box(x + 2, 2, 1.2, p.h - 4, "fffef7")
    elif key in ("BenchAsh", "BenchElm"):
        finishes.timber(p, "d39d6e" if key == "BenchAsh" else "c79160")
    elif key == "RedPanel":
        finishes.enamel(p, "ed513c", 2)
    elif key in ("Steel", "WhitePost", "BluePost", "InkPost"):
        finishes.alloy(
            p,
            {"Steel": "65768b", "WhitePost": "eceadb", "BluePost": "3079b4", "InkPost": "344a65"}[
                key
            ],
            False,
        )
    elif key in ("Sill", "Frame", "Trim", "Foot", "Copper"):
        finishes.alloy(
            p,
            {
                "Sill": "dedfe0",
                "Frame": "535e74",
                "Trim": "eeeada",
                "Foot": "36465b",
                "Copper": "e39845",
            }[key],
        )
    elif key == "Vent":
        finishes.enamel(p, "c8c9c6", 1)
        art.louvers(p, 7, 6, p.w - 14, p.h - 12, 7)
    elif key.startswith(("Sign", "Blade")):
        brand = key[5:] if key.startswith("Blade") else key[4:]
        art.sign(p, brand, brands[brand], key.startswith("Blade"))
    elif key.startswith(("Hem", "Canvas")):
        hem = key.startswith("Hem")
        finishes.stripe(p, brands[key[3:] if hem else key[6:]], hem)
    elif key.startswith("Door"):
        art.door(p, key[4:])
    elif key in ("Bakery", "Retail", "PostWindow", "DrinkWindow"):
        art.display(
            p,
            {"Bakery": "Cafe", "Retail": "Mint", "PostWindow": "Post", "DrinkWindow": "Soda"}[key],
        )
    elif key in ("Machine", "Advert", "Pickup", "Coin", "TowerDoor"):
        {
            "Machine": art.machine,
            "Advert": art.advert,
            "Pickup": art.hatch,
            "Coin": art.reader,
            "TowerDoor": art.beacon_door,
        }[key](p)
    elif key in ("CaseFront", "CaseSide"):
        art.casing(p, key == "CaseSide")
    elif key in ("Menu", "Produce"):
        art.board(p, key == "Produce")
    elif key in ("BusStop", "Schedule"):
        art.transit(p, key == "BusStop")
    elif key in (
        "Windshield",
        "Cab",
        "Glass",
        "RearGlass",
        "RailGlass",
        "Transom",
        "Skyline",
        "Cabin",
        "Hotel0",
        "Hotel1",
        "Hotel2",
        "Hotel3",
        "Hotel4",
    ):
        art.glass(p, key)
    elif key in (
        "VanSide",
        "VanFar",
        "VanEnd",
        "VanRear",
        "Mirror",
        "MirrorCase",
        "Plate",
        "Beam",
        "Tail",
        "TailRight",
        "BeamRight",
        "Roof",
        "Hub",
        "Tire",
    ):
        art.van(p, key)
    else:
        raise KeyError(key)


WALLS = {"Cafe": "Porcelain", "Post": "BayTile", "Soda": "Stucco", "Mint": "MintTile"}
# These are the authored neutral settings for the four finish recipes. Reading them
# from an editable scene.json would cancel any wall tint changed in that file.
WALL_BASE = {"Cafe": "fde3dc", "Post": "e0e9f6", "Soda": "f9e7c9", "Mint": "ebf6fd"}
DISPLAYS = {"Cafe": "Bakery", "Post": "PostWindow", "Soda": "DrinkWindow", "Mint": "Retail"}


def sheet(seed, shops=None):
    import json

    if shops is None:
        path = Path(__file__).with_name("scene.json")
        shops = json.loads(path.read_text(encoding="utf-8"))["shops"]
    brands = {"White": "fef7e8"}
    walls = {}
    for name, color, wall, _ in shops:
        brands[name] = color
        walls[WALLS[name]] = (wall, WALL_BASE[name])
    atlas = np.full((SIZE, SIZE, 3), 41, dtype=np.uint8)
    for key, (x, y, w, h) in CELLS.items():
        # A new cell or different ordering must not move wear on unrelated props.
        rng = np.random.default_rng([seed, zlib.crc32(key.encode("ascii"))])
        drawing = Canvas(w, h, rng)
        draw(drawing, key, brands, walls)
        atlas[y - PAD : y + h + PAD, x - PAD : x + w + PAD] = np.pad(
            drawing.finish(), ((PAD, PAD), (PAD, PAD), (0, 0)), mode="edge"
        )
    return atlas
