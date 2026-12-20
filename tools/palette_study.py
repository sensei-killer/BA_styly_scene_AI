"""Compare labeled regions of lit reference frames without weighting repeated uploads."""

from collections import defaultdict
import hashlib
from pathlib import Path
from statistics import median

from evidence import digest, save


def luma(rgb):
    return (2126 * rgb[0] + 7152 * rgb[1] + 722 * rgb[2]) / 10000


def medians(values):
    return tuple(round(median(channel)) for channel in zip(*values))


def bands(pixels):
    # A central luminance rank interval retains color correlation in a blue highlight.
    ordered = sorted(pixels, key=luma)
    count = len(ordered)
    return [
        medians(ordered[int(lo * count) : max(int(lo * count) + 1, round(hi * count))])
        for lo, hi in [(0.06, 0.16), (0.42, 0.58), (0.84, 0.94)]
    ]


def hx(rgb):
    return bytes(rgb).hex().upper()


def take(image, spec):
    x, y, end_x, end_y = spec["rect"]
    if not (0 <= x < end_x <= image.width and 0 <= y < end_y <= image.height):
        raise ValueError("Choose an interior top-left rectangle for " + spec["role"])
    weights = (end_x - x) * (end_y - y)
    step = max(1, int((weights / 16000) ** 0.5 + 0.9999))
    pts = []
    a, b = spec.get("luma", [1, 254])
    if a > b:
        raise ValueError("Use ascending luma limits")
    sample = image.load()
    for j in range(y + min(end_y - y - 1, step // 2), end_y, step):
        for i in range(x + min(end_x - x - 1, step // 2), end_x, step):
            rgb = sample[i, j]
            if a <= luma(rgb) <= b and max(rgb) - min(rgb) >= spec.get("min_chroma", 0):
                pts.append(rgb)
    if len(pts) < 12:
        raise ValueError("Fewer than twelve retained samples for " + spec["role"])
    ramp = bands(pts)
    return ramp, dict(**spec, stride=step, retained=len(pts), srgb=[hx(p) for p in ramp])


def compare_roles(r, result):
    from palette import _read_profile, _roles

    if "target_profile" not in r:
        if "limits" in r or "target_sha256" in r:
            raise ValueError("Declare target_profile and target_sha256 together")
        return {}
    if "target_sha256" not in r:
        raise ValueError("Pin the target profile")
    profile, sha = _read_profile(r["target_profile"], r["target_sha256"])
    target = {swatch["role"]: swatch["hex"] for swatch in profile["swatches"]}
    limits = r.get("limits", [])
    _roles(item["role"] for item in limits)
    if set(result) - target.keys() or any(item["role"] not in result for item in limits):
        raise ValueError(
            "Every measured role must exist in the target. Every limit needs a measurement."
        )
    checks = {}
    for name, values in result.items():
        source = bytes.fromhex(values["srgb"][1])
        ref = bytes.fromhex(target[name])
        delta = [a - b for a, b in zip(source, ref)]
        checks[name] = dict(
            target=target[name],
            rgb_delta=delta,
            max_channel_delta=max(map(abs, delta)),
            luma_delta=round(luma(source) - luma(ref), 2),
        )
    failed = [
        item["role"]
        for item in limits
        if checks[item["role"]]["max_channel_delta"] > item["max_channel_delta"]
    ]
    return dict(target_sha256=sha, deltas=checks, limits=limits, failed=failed)


def study(r):
    from palette import _image, _result, _roles, validate_profile, _pin

    try:
        from PIL import Image
    except ImportError:
        return _result(
            "PILLOW_REQUIRED", {}, "Run python -m pip install Pillow for PNG sampling.", "error"
        )
    dest = Path(r["out"]).absolute().resolve()
    if dest.exists() or Path(r["out"]).is_symlink():
        raise ValueError("Choose a fresh output directory")
    frames = {}
    pins = {}
    skipped = []
    for i, f in enumerate(r["frames"], 1):
        path = Path(f["image"]).resolve()
        image, source = _image(path, dict(f, alpha="opaque"), Image, render=True)
        with image:
            rgb = image.convert("RGB")
            key = hashlib.sha256(bytes(str(rgb.size), "ascii") + rgb.tobytes()).hexdigest()
        if path in pins:
            _pin(source["sha256"], pins[path], "Image")
        pins[path] = source["sha256"]
        if key in frames:
            prior = frames[key]
            if f["regions"] != prior["regions"]:
                raise ValueError("Combine different regions from the same frame into one entry")
            skipped.append(dict(index=i, same_as=prior["index"], sha256=source["sha256"]))
            rgb.close()
            continue
        used = set()
        votes = defaultdict(list)
        examples = []
        for spec in f["regions"]:
            mark = spec["role"], tuple(spec["rect"])
            if mark in used:
                raise ValueError("Repeated rectangle for " + spec["role"])
            used.add(mark)
            value, witness = take(rgb, spec)
            examples.append(witness)
            votes[spec["role"]].append(value)
        rgb.close()
        frames[key] = dict(
            index=i,
            regions=f["regions"],
            source=source,
            samples=examples,
            colors={name: [medians(g) for g in zip(*v)] for name, v in votes.items()},
        )
    roles = defaultdict(list)
    for item in frames.values():
        for role, value in item.pop("colors").items():
            roles[role].append(value)
    _roles(roles)
    if len(roles) > 256:
        raise ValueError("Split studies above 256 roles")
    result = {}
    for name, values in sorted(roles.items()):
        ramp = [medians(g) for g in zip(*values)]
        result[name] = dict(
            frames=len(values),
            srgb=[hx(c) for c in ramp],
            luma=[round(luma(p), 2) for p in ramp],
            blue_minus_red=[p[2] - p[0] for p in ramp],
        )
    for p, h in pins.items():
        _pin(digest(p), h, "Image")
    comparisons = compare_roles(r, result)
    dest.mkdir(parents=True)
    record = dest / "study.json"
    save(
        record,
        dict(
            scope="Lit reference appearance. Review exposure, sky, cast shadows and viewing distance before choosing base paint.",
            method="Per-channel medians in low, central and high luma bands. One vote per region within a frame and one vote per distinct frame for each role.",
            frames=list(frames.values()),
            duplicates=skipped,
            roles=result,
            **comparisons,
        ),
    )
    profile = validate_profile(
        dict(
            version="1.0",
            space="sRGB",
            provenance="measured",
            evidence_sha256=digest(record),
            swatches=[
                dict(
                    role=key,
                    hex=v["srgb"][1],
                    group="Appearance",
                    use="Lit reference midpoint. Adjust for illumination before painting.",
                )
                for key, v in result.items()
            ],
        )
    )
    out = dest / "profile.json"
    save(out, profile)
    failed = bool(comparisons.get("failed"))
    return _result(
        "APPEARANCE_LIMIT" if failed else "PALETTE_STUDIED",
        dict(
            study=str(record),
            study_sha256=digest(record),
            profile_path=str(out),
            profile_sha256=digest(out),
            frames=len(frames),
            duplicates=len(skipped),
            roles=result,
            **comparisons,
        ),
        "Review the failed roles with matching illumination and framing."
        if failed
        else "Keep ambient, glass, sunlit and shadow references distinct. Compare a lit view to this study and inspect UV0 separately.",
        "failed" if failed else "ok",
    )
