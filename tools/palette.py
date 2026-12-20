"""Read named sRGB swatches, sample PNGs and check or map discrete color sets."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path

from contract import parse, unique, validate
from evidence import digest
from palette_schema import profile_schema, schema

STARTER = Path(__file__).resolve().parents[1] / "example/palette.json"
MAX_PIXELS = 4096 * 4096
MAX_NEW_COLORS = 262144
MAX_COMPARISONS = 16777216
METRIC = "Euclidean distance in sRGB bytes"


def _result(code, data, step, status="ok"):
    return {"status": status, "code": code, "data": data, "next": step}


class _Stale(ValueError):
    pass


def _pin(actual, expected, label):
    if expected is not None and actual != expected.lower():
        raise _Stale(f"{label} SHA-256 differs from the recorded input")


def _roles(names):
    unique((name.casefold() for name in names), "role")


def _cutoff(settings):
    if settings["alpha"] == "cutout":
        return settings.get("cutoff", 128)
    if "cutoff" in settings:
        raise ValueError("Only cutout accepts a cutoff")
    return 255 if settings["alpha"] == "opaque" else 0


def validate_profile(profile):
    """Validate both the JSON shape and the evidence attached to each role."""
    validate(profile, profile_schema(), "profile")
    _roles(s["role"] for s in profile["swatches"])
    sampled = profile["provenance"] == "sampled"
    if ("source" in profile) != sampled:
        raise ValueError("Exactly one source is required for sampled profiles only")
    if "evidence_sha256" in profile and profile["provenance"] != "measured":
        raise ValueError("Only a measured study can name an evidence_sha256")
    if sampled:
        src = profile["source"]
        cutoff = _cutoff(src)
        if src["alpha"] == "cutout" and "cutoff" not in src:
            raise ValueError("Record the sample cutoff in the profile")
    for row in profile["swatches"]:
        fields = {"x", "y", "alpha"}.intersection(row)
        if len(fields) != (3 if sampled else 0):
            raise ValueError("Only sampled roles require x, y and alpha together")
        if sampled:
            if row["x"] >= src["width"] or row["y"] >= src["height"]:
                raise ValueError(f"Sample outside the source for {row['role']}")
            if row["alpha"] < cutoff or (src["mode"] == "RGB" and row["alpha"] != 255):
                raise ValueError(f"Incompatible sampled alpha for {row['role']}")
    return profile


def _read_profile(path, sha256):
    raw = Path(path).read_bytes()
    key = hashlib.sha256(raw).hexdigest()
    _pin(key, sha256, "Profile")
    return validate_profile(parse(raw.decode("utf-8-sig"))), key


def load_profile(path, sha256=None):
    return _read_profile(path, sha256)[0]


def _verify_samples(profile, image, source):
    """When checking the original image, verify the claims made at its recorded pixels."""
    recorded = profile.get("source")
    if not recorded or recorded["sha256"].lower() != source["sha256"]:
        return
    if any(recorded[key] != source[key] for key in ("width", "height", "mode")):
        raise _Stale("Recorded image dimensions or channel layout differ")
    if recorded["alpha"] == "opaque" and image.mode == "RGBA" and image.getextrema()[3][0] != 255:
        raise _Stale("Recorded opaque source contains nonopaque pixels")
    for row in profile["swatches"]:
        pixel = image.getpixel((row["x"], row["y"]))
        alpha = pixel[3] if len(pixel) == 4 else 255
        if bytes(pixel[:3]) != bytes.fromhex(row["hex"]) or alpha != row["alpha"]:
            raise _Stale(f"Sampled value differs from the source at role {row['role']}")


def _selection(request):
    profile, key = _read_profile(request.get("profile", STARTER), request.get("profile_sha256"))
    swatches = {s["role"]: s for s in profile["swatches"]}
    names = request.get("roles", list(swatches))
    _roles(names)
    missing = set(names) - swatches.keys()
    if missing:
        raise ValueError(f"Unknown palette roles: {sorted(missing)}")
    # Multiple names may legitimately refer to the same color. The first wins ties.
    palette = {}
    for name in names:
        rgb = tuple(bytes.fromhex(swatches[name]["hex"]))
        palette.setdefault(rgb, name)
    data = {
        "profile_sha256": key,
        "provenance": profile["provenance"],
        "roles": names,
        "distinct_swatches": len(palette),
    }
    return profile, data, palette


def _nearest(rgb, palette):
    r, g, b = rgb
    best = 3 * 255 * 255 + 1
    for color in palette:
        x, y, z = color
        error = (r - x) ** 2 + (g - y) ** 2 + (b - z) ** 2
        if error < best:
            closest, best = color, error
    return closest, best


def _match(rgb, palette):
    closest, error = _nearest(rgb, palette)
    return {
        "input_hex": bytes(rgb).hex().upper(),
        "role": palette[closest],
        "hex": bytes(closest).hex().upper(),
        "distance": round(math.sqrt(error), 4),
        "exact": error == 0,
    }


def _starter(request):
    profile, data, palette = _selection(request)
    data["profile"] = profile
    data["metric"] = METRIC
    data["nearest"] = [
        _match(tuple(bytes.fromhex(color)), palette) for color in request.get("colors", [])
    ]
    return _result(
        "PALETTE_READY",
        data,
        "Choose roles by use. Compare the finished chart and base color on the intended face.",
    )


# Blender's compact RGB display profile. Its D50 matrix and parametric
# transfer curve agree with sRGB. Do not trust a profile description alone.
RENDER_SRGB = "c56e1685d888f5edb92fe07f2750f387f8fe8e91b32ff8fb0b56bfbbb9458353"


def _image(path, policy, Image, *, render=False):
    """Read an explicitly declared sRGB file without color transforms or alpha compositing."""
    path = Path(path)
    cutoff = _cutoff(policy)
    with path.open("rb") as stream:
        header = stream.read(26)
        # Pillow can quietly downsample 16-bit RGB. Check IHDR before asking it to decode.
        if (
            len(header) != 26
            or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
            or header[24] != 8
            or header[25] not in (2, 6)
        ):
            raise ValueError("Expected an 8-bit RGB or RGBA PNG")
        size = int.from_bytes(header[16:20], "big") * int.from_bytes(header[20:24], "big")
        if not 1 <= size <= MAX_PIXELS:
            raise ValueError(f"Choose a chart with at most {MAX_PIXELS} pixels")
    key = digest(path)
    _pin(key, policy.get("sha256"), "Image")
    with Image.open(path) as probe:
        probe.verify()
    image = Image.open(path)
    try:
        if image.mode not in ("RGB", "RGBA") or image.format != "PNG" or image.is_animated:
            raise ValueError("Use a static RGB or RGBA PNG")
        image.load()
        info = image.info
        if "transparency" in info:
            raise ValueError("Use explicit RGBA instead of a PNG transparency key")
        if (
            (
                "icc_profile" in info
                and (
                    not render
                    or not info["icc_profile"]
                    or hashlib.sha256(info["icc_profile"]).hexdigest() != RENDER_SRGB
                )
            )
            or abs(info.get("gamma", 0.45455) - 0.45455) > 0.0001
            or (
                "chromaticity" in info
                and (
                    "srgb" not in info
                    or not all(
                        abs(x - y) < 0.0001
                        for x, y in zip(
                            info["chromaticity"],
                            (0.3127, 0.329, 0.64, 0.33, 0.30, 0.60, 0.15, 0.06),
                        )
                    )
                )
            )
        ):
            raise ValueError("Convert the image to 8-bit sRGB without an embedded ICC profile")
        if policy["alpha"] == "opaque" and image.mode == "RGBA":
            if image.getextrema()[3][0] != 255:
                raise ValueError("Opaque requires alpha 255 everywhere. Inspect the alpha channel.")
        _pin(digest(path), key, "Image")
        source = {
            "sha256": key,
            "width": image.width,
            "height": image.height,
            "origin": "top-left",
            "mode": image.mode,
            "alpha": policy["alpha"],
        }
        if render and "icc_profile" in info:
            source["icc_sha256"] = RENDER_SRGB
        if policy["alpha"] == "cutout":
            source["cutoff"] = cutoff
        return image, source
    except Exception:
        image.close()
        raise


def _save(path, obj):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(obj, stream, indent=2, allow_nan=False)
        stream.write("\n")


def _extract(request, image, source, out):
    _roles(s["role"] for s in request["samples"])
    swatches = []
    for item in request["samples"]:
        if item["x"] >= image.width or item["y"] >= image.height:
            raise ValueError(f"Sample outside the image for {item['role']}")
        pixel = image.getpixel((item["x"], item["y"]))
        alpha = pixel[3] if len(pixel) == 4 else 255
        if alpha < _cutoff(source):
            raise ValueError(f"Cutout excludes sample for {item['role']}")
        swatches.append(dict(item, hex=bytes(pixel[:3]).hex().upper(), alpha=alpha))
    profile = validate_profile(
        {
            "version": "1.0",
            "space": "sRGB",
            "provenance": "sampled",
            "source": source,
            "swatches": swatches,
        }
    )
    _pin(digest(request["image"]), source["sha256"], "Image")
    out.mkdir(parents=True)
    path = out / "profile.json"
    _save(path, profile)
    saved = digest(path)
    if load_profile(path, saved) != profile:
        raise RuntimeError("Saved profile differs from the sampled colors")
    return _result(
        "PALETTE_EXTRACTED",
        {"profile": profile, "profile_path": str(path), "profile_sha256": saved},
        "Review the sampled roles and alpha. Pass profile_path as profile to check a separate PNG.",
    )


def _scan(image, palette, cutoff, mapping=False):
    """Check every included pixel. Mapping modifies a decoded buffer only on explicit request."""
    seen = bytearray(1 << 21)  # One bit per possible RGB, independent of image complexity.
    known = set()
    examples = []
    replacements = {}
    errors = Counter()
    worst = None
    max_error = 0
    limit = min(MAX_NEW_COLORS, MAX_COMPARISONS // len(palette))
    distinct = missing = checked = 0
    pixels = image.load()
    rgba = image.mode == "RGBA"
    for y in range(image.height):
        for x in range(image.width):
            pixel = pixels[x, y]
            if rgba and pixel[3] < cutoff:
                continue
            checked += 1
            rgb = pixel[:3]
            r, g, b = rgb
            index, bit = (r << 13) | (g << 5) | (b >> 3), 1 << (b & 7)
            first = (seen[index] & bit) == 0
            if first:
                seen[index] |= bit
                distinct += 1
            if rgb in palette:
                if first:
                    known.add(rgb)
                continue
            missing += 1
            if first and len(examples) < 8:
                examples.append(dict(x=x, y=y, **_match(rgb, palette)))
            if mapping:
                if first:
                    if len(replacements) >= limit:
                        raise ValueError(
                            f"Over {limit} new RGB values for this selection. "
                            "Map a smaller chart or reduce the role count."
                        )
                    replacements[rgb] = _nearest(rgb, palette)
                    if replacements[rgb][1] > max_error:
                        max_error = replacements[rgb][1]
                        worst = (x, y, rgb)
                new, error = replacements[rgb]
                pixels[x, y] = new + pixel[3:]
                errors[error] += 1
    if not checked:
        raise ValueError("No pixels meet the alpha cutoff")
    summary = {
        "checked_pixels": checked,
        "skipped_pixels": image.width * image.height - checked,
        "distinct_rgb": distinct,
        "unmatched_rgb": distinct - len(known),
        "unmatched_pixels": missing,
        "examples": examples,
    }
    if mapping:
        errors[0] = checked - missing
        accumulated = 0
        for error in sorted(errors):
            accumulated += errors[error]
            if accumulated * 2 >= checked:
                break
        summary["distance"] = {
            "metric": METRIC,
            "mean": round(math.fsum(math.sqrt(k) * n for k, n in errors.items()) / checked, 4),
            "median_low": round(math.sqrt(error), 4),
            "max": math.sqrt(max_error),
        }
        if worst:
            x, y, rgb = worst
            summary["worst"] = dict(x=x, y=y, **_match(rgb, palette))
    return summary


def _check_inputs(request, data):
    _pin(digest(request["image"]), data["source"]["sha256"], "Image")
    _pin(digest(request.get("profile", STARTER)), data["profile_sha256"], "Profile")


def _map(request, image, source, palette, data, out, Image):
    from PIL import ImageChops, PngImagePlugin

    cutoff = _cutoff(source)
    alpha = image.getchannel("A") if image.mode == "RGBA" else None
    before = _scan(image, palette, cutoff, mapping=True)
    data["before"] = before
    _check_inputs(request, data)
    if before["distance"]["max"] > request.get("max_distance", math.inf):
        return _result(
            "PALETTE_DISTANCE",
            data,
            "No output was written. Inspect the largest shifts and choose closer swatches.",
            "failed",
        )
    out.mkdir(parents=True)
    target = out / "mapped.png"
    image.info.clear()
    tags = PngImagePlugin.PngInfo()
    tags.add(b"sRGB", b"\0")
    with target.open("xb") as stream:
        image.save(stream, format="PNG", pnginfo=tags)
    # Compare decoded bytes in every channel, including RGB below a cutout and packed alpha.
    policy = {k: source[k] for k in ("alpha", "cutoff") if k in source}
    saved, meta = _image(target, policy, Image)
    with saved:
        if saved.size != image.size or saved.mode != image.mode:
            raise RuntimeError("Mapped PNG dimensions or channel layout changed")
        if any(hi for _, hi in ImageChops.difference(image, saved).getextrema()):
            raise RuntimeError("Mapped PNG differs from the intended pixel values")
        if alpha is not None and ImageChops.difference(alpha, saved.getchannel("A")).getbbox():
            raise RuntimeError("Mapped PNG changed the original alpha bytes")
        after = _scan(saved, palette, cutoff)
    if after["unmatched_pixels"] or after["checked_pixels"] != before["checked_pixels"]:
        raise RuntimeError("Mapped PNG failed the readback check")
    _check_inputs(request, data)
    data.update(after=after, mapped_sha256=meta["sha256"])
    report = out / "report.json"
    _save(report, data)
    data.update(mapped=str(target), report=str(report))
    return _result(
        "PALETTE_MAPPED",
        data,
        "Review the mapped PNG at the intended UV scale. Check lettering, gradients and small marks.",
    )


def _images(request):
    try:
        from PIL import Image
    except ImportError:
        return _result(
            "PILLOW_REQUIRED",
            {},
            "Run python -m pip install Pillow in the calling Python environment. "
            "The starter request needs only Python.",
            "error",
        )
    kind = request["kind"]
    out = None
    if "out" in request:
        out = Path(request["out"]).absolute()
        if out.exists() or out.is_symlink():
            raise ValueError("Choose a fresh output directory")
    if kind != "extract":
        profile, data, palette = _selection(request)
    image, source = _image(request["image"], request, Image)
    with image:
        if kind == "extract":
            return _extract(request, image, source, out)
        _verify_samples(profile, image, source)
        data["source"] = source
        if kind == "map":
            return _map(request, image, source, palette, data, out, Image)
        data.update(_scan(image, palette, _cutoff(source)))
    _check_inputs(request, data)
    if data["unmatched_pixels"]:
        return _result(
            "PALETTE_MISMATCH",
            data,
            "Inspect the unmatched pixel examples. Revise the artwork or request map in a new folder.",
            "failed",
        )
    return _result(
        "PALETTE_CHECKED",
        data,
        "Only selected RGB membership was checked. Verify roles, UVs and appearance separately.",
    )


def run(request):
    """Return the standard tool envelope. Starter, discovery and profile loading need no Pillow."""
    try:
        validate(request, schema())
        if request["kind"] == "study":
            from palette_study import study

            return study(request)
        return _starter(request) if request["kind"] == "starter" else _images(request)
    except _Stale as exc:
        return _result(
            "STALE_INPUT",
            {"message": str(exc)},
            "Inspect the changed inputs and choose a verified revision.",
            "failed",
        )
    except (ValueError, FileExistsError, FileNotFoundError, IsADirectoryError, SyntaxError) as exc:
        return _result(
            "INVALID_REQUEST",
            {"message": str(exc)},
            "Check the palette request, input files and role names against the palette guide.",
            "invalid",
        )
