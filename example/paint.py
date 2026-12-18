"""Paint the little trim sheet and periodic road in sRGB bytes. No input assets."""
from pathlib import Path
import struct
import zlib
import numpy as np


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


# 5 x 7 shop lettering. Each number encodes one row, starting at the top.
FONT = {
    "A": [14, 17, 17, 31, 17, 17, 17],
    "B": [30, 17, 17, 30, 17, 17, 30],
    "C": [15, 16, 16, 16, 16, 16, 15],
    "D": [30, 17, 17, 17, 17, 17, 30],
    "E": [31, 16, 16, 30, 16, 16, 31],
    "F": [31, 16, 16, 30, 16, 16, 16],
    "G": [15, 16, 16, 23, 17, 17, 15],
    "H": [17, 17, 17, 31, 17, 17, 17],
    "I": [31, 4, 4, 4, 4, 4, 31],
    "K": [17, 18, 20, 24, 20, 18, 17],
    "L": [16, 16, 16, 16, 16, 16, 31],
    "M": [17, 27, 21, 17, 17, 17, 17],
    "N": [17, 25, 25, 21, 19, 19, 17],
    "O": [14, 17, 17, 17, 17, 17, 14],
    "P": [30, 17, 17, 30, 16, 16, 16],
    "R": [30, 17, 17, 30, 20, 18, 17],
    "S": [15, 16, 16, 14, 1, 1, 30],
    "T": [31, 4, 4, 4, 4, 4, 4],
    "U": [17, 17, 17, 17, 17, 17, 14],
    "V": [17, 17, 17, 17, 17, 10, 4],
    "Y": [17, 17, 10, 4, 4, 4, 4],
    "0": [14, 17, 19, 21, 25, 17, 14],
    "2": [30, 1, 1, 14, 16, 16, 31],
    " ": [0] * 7,
}
TILES = [
    "Glass",
    "Retail",
    "Door",
    "Blinds",
    "Mint",
    "Cafe",
    "Post",
    "Soda",
    "Machine",
    "Menu",
    "Windshield",
    "BusStop",
    "Hotel",
    "Water",
    "Bakery",
]
COLORS = """fffdf5 e0e9f6 c0cfe0 94a7bf 596d90 33496a 243349 19253b
f9e7c9 f5b55c f18a48 e45e50 b83f45 733e4b cd8b65 82565b
40c8b6 209a9a 137880 15548a 398bd6 60c4ef 9aebfc f9ec83
a8d85d 73c65a 4aa663 408459 247061 22505a b4e294 e3f0c6
fde3dc f0b4ba eb7a91 c880a9 697ea7 5977c4 476389 345174
95baba ebf6fd fbce92 d6b8ac b9a9aa ac8f79 967764 d39c71
d5dfe8 c6d3e1 b7c4d4 8595b5 647791 334571 924852 fff9e0
afcadd 95bbd6 86b5ce 719dc1 6484a9 a1c9df 80bddf bcdff2""".split()


def uv(key, u, v):
    """UV0 in bottom-left origin. Only the road repeats outside the atlas."""
    if key in ("Blinds", "Schedule"):
        key, v = "Blinds", 0.54 * v + 0.46 if key == "Blinds" else 0.4 * v
    if key in TILES:
        i = TILES.index(key)
        return ((i % 4 + (6 + 244 * u) / 256) / 4, 1 - (i // 4 + (250 - 244 * v) / 256) / 4)
    i = COLORS.index(key)
    return ((768 + (i % 8) * 32 + 14 + 4 * u) / 1024, 1 - (768 + (i // 8) * 32 + 18 - 4 * v) / 1024)


def sheet(seed):
    rng = np.random.default_rng(seed)
    atlas = np.zeros((1024, 1024, 3), dtype=np.uint8)
    yy, xx = np.indices((256, 256))
    white = "fffdf5"

    def rect(x, y, w, h, ink):
        cell[y : y + h, x : x + w] = rgb(ink)

    def label(text, cx, y, sx, sy, ink):
        left = cx - (len(text) * 6 - 1) * sx // 2
        for i, char in enumerate(text):
            for j, bits in enumerate(FONT[char]):
                for k in range(5):
                    if bits & (16 >> k):
                        rect(left + (6 * i + k) * sx, y + j * sy, sx, sy, ink)

    def circle(x, y, r, ink):
        cell[(yy - y) ** 2 + (xx - x) ** 2 < r * r] = rgb(ink)

    def wash(a, b):
        t = (yy / 255)[..., None]
        cell[:] = rgb(a) * (1 - t) + rgb(b) * t

    drinks = ["ff9b61", "f4cb5a", "68d9d3", "7fa7ff", "ec8688", "eee6d8"]
    signs = {
        "Mint": ("138e8d", "MINT", "MARKET"),
        "Cafe": ("ed7951", "SALT", "CAFE"),
        "Post": ("3069af", "PORT", "POST"),
        "Soda": ("df4657", "SODA", "ICE"),
    }
    for i, tile in enumerate(TILES + ["Palette"]):
        y, x = i // 4 * 256, i % 4 * 256
        cell = atlas[y : y + 256, x : x + 256]
        if tile == "Palette":
            for n, code in enumerate(COLORS):
                rect(n % 8 * 32, n // 8 * 32, 32, 32, code)
        elif tile in signs:
            col, name, sub = signs[tile]
            cell[:] = rgb(col)
            rect(13, 16, 230, 5, white)
            rect(13, 235, 230, 5, white)
            label(name, 128, 52, 8, 14, white)
            label(sub, 128, 178, 4, 5, "ffeda6")
        elif tile == "Retail" or tile == "Machine":
            wash("224066", "678ba5")
            cols = 7 if tile == "Machine" else 10
            for j, base in enumerate([75, 148, 221]):
                for k in range(cols):
                    w = 222 // cols - 5
                    a = 17 + k * (w + 5)
                    h = int(rng.integers(26, 48))
                    rect(a, base - h, w, h, rng.choice(drinks))
                    rect(a + 1, base - h + 6, w - 2, 8, white)
                    rect(a + 2, base - h - 4, w - 4, 5, "c8eeff")
                    rect(a + 2, base - 10, 4, 5, "ffecc3")
                rect(9, base, 238, 9, "e7f5ff")
                rect(9, base + 9, 238, 6, "395789")
            glass = (xx + yy * 0.55) % 161 < 28
            cell[glass] = cell[glass] * 0.8 + rgb("b0ecff") * 0.2
        elif tile in ("Door", "Glass", "Windshield", "Hotel"):
            wash("365078" if tile != "Hotel" else "5d7198", "8fd0e4")
            if tile in ("Glass", "Hotel"):
                for a in range(0, 256, 64):
                    rect(a, 155 - int(a % 47), 46, 65, "759cc1")
                for k in [22, 113, 206]:
                    rect(k, 30, 26, 3, "cbe6fa")
                rect(0, 184, 256, 72, "5481ad")
                rect(0, 192, 256, 61, "799dc0")
            if tile == "Windshield":
                for k in (32, 160):
                    rect(k, 105, 65, 76, "364969")
                    rect(k + 11, 79, 43, 32, "4a5e7d")
                rect(0, 178, 256, 78, "233654")
                rect(0, 185, 256, 12, "405578")
            if tile == "Door":
                rect(0, 199, 256, 57, "3f5370")
                rect(122, 0, 12, 256, white)
                rect(15, 67, 87, 35, "fdf8e1")
                label("OPEN", 59, 76, 3, 2, "354c6c")
                for k in [97, 151]:
                    rect(k, 119, 9, 55, white)
            cell[xx + yy * 0.52 < 193] = cell[xx + yy * 0.52 < 193] * 0.78 + rgb("7bcdff") * 0.22
            mark = (xx + yy * 0.52) % 181 < 18
            cell[mark] = cell[mark] * 0.87 + rgb("d1faff") * 0.13
            for k in [0, 1, 2, 3]:
                cell[:10] = rgb("283e64")
                cell[10:14] = rgb("d4ecff")
                cell = np.rot90(cell)
            if tile == "Hotel":
                for k in (83, 168):
                    rect(k, 0, 7, 256, "d3e3ee")
                rect(0, 81, 256, 5, "e0e9f6")
        elif tile == "Blinds":
            wash("a3b7d4", "d3dae1")
            for a in range(6, 250, 11):
                rect(0, a, 256, 2, "7c92ae")
                rect(0, a + 2, 256, 1, white)
            rect(0, 143, 256, 113, white)
            rect(18, 149, 220, 16, "316dba")
            for j in range(6):
                rect(18, 170 + j * 13, 30, 7, "ca6943")
                for g in range(6):
                    rect(59 + g * 30, 170 + j * 13, 20 if (j + g) % 3 else 9, 5, "6289a9")
        elif tile == "Menu":
            cell[:] = rgb("295765")
            label("MENU", 128, 25, 7, 6, white)
            for j, col in enumerate(drinks[:4]):
                y1 = 93 + 38 * j
                circle(42, y1, 13, col)
                rect(70, y1 - 6, 96 - j % 2 * 30, 6, white)
                rect(70, y1 + 6, 69, 3, "afe5d2")
                rect(191, y1 - 5, 29, 8, "ffe39b")
        elif tile == "BusStop":
            cell[:] = rgb(white)
            rect(0, 0, 256, 94, "2064b3")
            label("02", 128, 13, 12, 10, white)
            label("PORT", 128, 112, 7, 6, "14538b")
            rect(28, 199, 200, 7, "15999b")
            for a in range(28, 229, 50):
                circle(a, 202, 11, "e96456" if a == 78 else "277cb7")
        elif tile == "Bakery":
            wash("37486a", "8f7166")
            for x1 in (41, 126, 211):
                rect(x1, 0, 3, 32, "dec5ae")
                circle(x1 + 1, 34, 9, "f7a769")
                circle(x1 + 1, 37, 6, "fff9b4")
            for y1 in (113, 170, 227):
                for x1 in (36, 82, 128, 174, 220):
                    rect(x1 - 19, y1 - 7, 39, 5, "fff6d5")
                    if y1 == 113:
                        rect(x1 - 14, y1 - 30, 28, 23, "eaa876")
                        rect(x1 - 14, y1 - 21, 28, 5, "fff9e0")
                        rect(x1 - 14, y1 - 31, 28, 7, white)
                        circle(x1, y1 - 34, 6, "df5257")
                        circle(x1 - 2, y1 - 36, 2, "ffb09b")
                    else:
                        circle(x1, y1 - 18, 15, "eda25f")
                        circle(x1 - 3, y1 - 22, 11, "ffcf7a")
                        for dx in (-6, 0, 6):
                            rect(x1 + dx, y1 - 32, 3, 10, "fff1b2")
                rect(6, y1, 244, 7, "e7f5ff")
                rect(6, y1 + 7, 244, 5, "784f53")
            glint = (xx + yy * 0.65) % 126 < 13
            cell[glint] = cell[glint] * 0.88 + rgb("b3edf5") * 0.12
        elif tile == "Water":
            wash("4ed9de", "2079ce")
            for _ in range(240):
                a, b = rng.integers(0, 256, 2)
                rect(a, b, int(rng.integers(2, 18)), 1, rng.choice(["70e7fc", "e1ffff", "238eda"]))
        if tile != "Palette":
            cell[:6] = cell[6]
            cell[250:] = cell[249]
            cell[:, :6] = cell[:, 6:7]
            cell[:, 250:] = cell[:, 249:250]
    return atlas
