"""Request contracts for measuring and fitting painted base maps."""


def schema(sha):
    from contract import BLEND, ID, TEXT, FLAG, OUT, POSITIVE, array, enum, obj

    def count(a, b):
        return {"type": "integer", "minimum": a, "maximum": b}

    unit = {"type": "number", "minimum": 0, "maximum": 1}
    grid = array(count(1, 256), 2, 2)
    tiles = array(count(0, 65535), 1, 1024)
    limits = {
        "range_px_m": array(POSITIVE, 2, 2),
        "range_density_ratio": array(POSITIVE, 2, 2),
        "range_detail_ratio": array({"type": "number", "minimum": 0}, 2, 2),
        "max_luma_delta": {"type": "number", "minimum": 0, "maximum": 255},
        "max_bias_delta": {"type": "number", "minimum": 0, "maximum": 510},
        "range_blue_minus_red": array({"type": "number", "minimum": -255, "maximum": 255}, 2, 2),
        "range_luma": array({"type": "number", "minimum": 0, "maximum": 255}, 2, 2),
        "range_detail": array({"type": "number", "minimum": 0, "maximum": 255}, 2, 2),
        "max_p90_px_m": POSITIVE,
        "min_thin_px_m": POSITIVE,
        "max_stretched": unit,
        "max_collapsed": unit,
    }
    role = obj(
        {
            "role": ID,
            "like": ID,
            "object": TEXT,
            "mesh": TEXT,
            "image": TEXT,
            "material": TEXT,
            "group": TEXT,
            "surface": enum("wall", "top", "bottom", "slope", "any"),
            "grid": grid,
            "tiles": tiles,
            **limits,
        },
        (
            "like",
            "object",
            "mesh",
            "image",
            "material",
            "group",
            "surface",
            "grid",
            "tiles",
            *limits,
        ),
    )
    measure = obj(
        {
            "kind": enum("measure"),
            "source": TEXT,
            "source_sha256": sha,
            "out": OUT,
            "filter": TEXT,
            "reference": TEXT,
            "reference_sha256": sha,
            "node_prefix": TEXT,
            "alpha": enum("opaque", "packed", "cutout"),
            "cutoff": count(1, 255),
            "roles": array(role, 1, 256),
            "instances": enum("unique", "all"),
            "subjects": FLAG,
            "max_texels": count(1, 10**13),
            "max_page_side": count(1, 33554432),
            "require_complete": FLAG,
        },
        (
            "filter",
            "source_sha256",
            "reference",
            "reference_sha256",
            "node_prefix",
            "cutoff",
            "instances",
            "subjects",
            "max_texels",
            "max_page_side",
            "require_complete",
        ),
    )
    hex_code = {"type": "string", "pattern": r"^[0-9a-fA-F]{6}$", "maxLength": 6}
    paint = obj(
        {
            "id": ID,
            "ramp": array(hex_code, 5, 5),
            "mix": unit,
            "retain_chroma": unit,
            "mask": enum("all", "cool", "neutral"),
            "finish": enum("tint", "glass", "stone", "panel", "skyglass", "clean", "ribbon"),
            "contrast": count(1, 255),
            "depth": count(1, 32),
            "panes": count(1, 8),
            "variation": unit,
            "surround": hex_code,
            "sill": {"type": "number", "minimum": 0.05, "maximum": 0.45},
        },
        (
            "mix",
            "retain_chroma",
            "mask",
            "finish",
            "panes",
            "variation",
            "surround",
            "sill",
            "contrast",
            "depth",
        ),
    )
    zone = obj(
        {
            "tiles": tiles,
            "mesh": TEXT,
            "paint": ID,
            "versions": count(1, 6),
            "shape": enum("portrait", "landscape"),
            "trim": FLAG,
            "min_size": array(count(2, 2048), 2, 2),
            "px_m": count(8, 1024),
        },
        ("tiles", "mesh", "paint", "versions", "min_size", "px_m", "shape", "trim"),
    )
    repack = obj(
        {
            "grid": grid,
            "inner_pad": count(0, 128),
            "padding": count(2, 32),
            "max_side": count(64, 4096),
            "max_texels": count(1024, 4096 * 4096),
            "px_m": count(8, 1024),
            "floor_px_m": count(8, 1024),
            "zones": array(zone, 1, 256),
        },
        ("padding", "max_side", "px_m", "zones", "floor_px_m", "max_texels"),
    )
    retouch = obj(
        {
            "tiles": tiles,
            "charts": array(array(count(0, 32768), 4, 4), 1, 4096),
            "paint": ID,
            "padding": count(0, 128),
            "seed": count(0, 2**31 - 1),
        },
        ("padding", "tiles", "charts", "seed"),
    )
    page = obj(
        {
            "image": TEXT,
            "sha256": sha,
            "divide": count(1, 16),
            "size": array(count(1, 8192), 2, 2),
            "paint": ID,
            "repack": repack,
            "retouch": array(retouch, 1, 512),
            "replacement": TEXT,
            "replacement_sha256": sha,
        },
        ("divide", "size", "paint", "repack", "retouch", "replacement", "replacement_sha256"),
    )
    fit = obj(
        {
            "kind": enum("fit"),
            "scene": BLEND,
            "base_sha256": sha,
            "out": OUT,
            "apply": FLAG,
            "node_prefix": TEXT,
            "paints": array(paint, 1, 128),
            "pages": array(page, 1, 256),
            "preview_sha256": sha,
        },
        ("apply", "node_prefix", "paints", "preview_sha256"),
    )
    receiver = obj({"object": TEXT, "z_m": {"type": "number"}})
    contacts = obj(
        {
            "kind": enum("contacts"),
            "scene": BLEND,
            "base_sha256": sha,
            "out": OUT,
            "image": TEXT,
            "uv": TEXT,
            "receivers": array(receiver, 1, 64),
            "mobile": array(TEXT, 1, 1024),
            "samples": count(16, 256),
            "px_m": count(4, 128),
            "radius_m": {"type": "number", "minimum": 0.05, "maximum": 5},
            "bias_m": {"type": "number", "minimum": 0.0001, "maximum": 0.04},
            "power": {"type": "number", "minimum": 0.5, "maximum": 4},
            "tolerance": {"type": "number", "minimum": 0.01, "maximum": 0.5},
            "max_dark_fraction": unit,
            "max_light_fraction": unit,
            "shared_self_only": FLAG,
            "free_space": FLAG,
            "padding": count(4, 48),
            "repair": FLAG,
            "apply": FLAG,
            "preview_sha256": sha,
        },
        (
            "base_sha256",
            "uv",
            "mobile",
            "samples",
            "px_m",
            "radius_m",
            "bias_m",
            "power",
            "tolerance",
            "max_dark_fraction",
            "max_light_fraction",
            "shared_self_only",
            "free_space",
            "padding",
            "repair",
            "apply",
            "preview_sha256",
        ),
    )
    selector = {
        "image": TEXT,
        "mesh": TEXT,
        "material": TEXT,
        "tiles": tiles,
        "grid": grid,
        "charts": array(array(count(0, 32768), 4, 4), 1, 4096),
        "require_all_charts": FLAG,
    }
    opt = ("mesh", "material", "tiles", "grid", "charts", "require_all_charts")
    glass = obj(
        {
            "kind": enum("glass"),
            **selector,
            "family": ID,
            "test_uv": FLAG,
            "min_chroma": count(1, 190),
        },
        (*opt, "family", "test_uv", "min_chroma"),
    )
    trim = obj(
        {
            "kind": enum("trim"),
            **selector,
            "depth": count(1, 32),
            "polished": FLAG,
            "min_uses": count(1, 8192),
            "contrast": count(1, 255),
            "min_pixels": count(1, 512),
        },
        (*opt, "depth", "min_uses", "contrast", "min_pixels", "polished"),
    )
    group = obj({"id": ID, "meshes": array(TEXT, 2, 128)})
    inspect = obj(
        {
            "kind": enum("inspect"),
            "buildings": array(group, 1, 64),
            "scene": BLEND,
            "base_sha256": sha,
            "out": OUT,
            "surfaces": array({"oneOf": [glass, trim]}, 1, 256),
            "node_prefix": TEXT,
            "max_hue": count(1, 180),
            "max_chroma": count(1, 255),
            "max_luma": count(1, 255),
            "max_warp": unit,
            "min_area_m2": POSITIVE,
            "straighten": FLAG,
            "apply": FLAG,
            "preview_sha256": sha,
        },
        (
            "buildings",
            "base_sha256",
            "node_prefix",
            "max_hue",
            "max_chroma",
            "max_luma",
            "max_warp",
            "min_area_m2",
            "straighten",
            "apply",
            "preview_sha256",
        ),
    )
    point = obj(
        {
            "id": ID,
            "camera": TEXT,
            "xy": array(unit, 2, 2),
            "expect": TEXT,
            "range_visibility": array(unit, 2, 2),
        },
        ("expect", "range_visibility"),
    )
    trace = obj(
        {
            "kind": enum("trace"),
            "scene": BLEND,
            "out": OUT,
            "points": array(point, 1, 512),
            "base_sha256": sha,
            "node_prefix": TEXT,
            "uv": TEXT,
            "require_ao": FLAG,
        },
        ("base_sha256", "node_prefix", "uv", "require_ao"),
    )
    return {"oneOf": [measure, fit, contacts, inspect, trace]}


def check_measure(r):
    from contract import unique

    limits = {}
    if ("reference" in r) != ("reference_sha256" in r):
        raise ValueError("Pin a texture reference with reference_sha256")
    names = {}
    for rule in r["roles"]:
        if "like" in rule and names.setdefault(rule["role"], rule["like"]) != rule["like"]:
            raise ValueError("Conflicting reference roles")
        if ("grid" in rule) != ("tiles" in rule):
            raise ValueError("Pair a texture grid with its tile IDs")
        if "tiles" in rule:
            unique(rule["tiles"], "tile")
            cols, rows = rule["grid"]
            if max(rule["tiles"]) >= cols * rows:
                raise ValueError("Tile outside the declared grid")
        for k, value in rule.items():
            if k.startswith(("range_", "max_", "min_")):
                if k.startswith("range_") and value[0] > value[1]:
                    raise ValueError("Use ascending limits for " + k)
                if limits.setdefault((rule["role"], k), value) != value:
                    raise ValueError("Inconsistent " + k + " for role " + rule["role"])

    if bool(names) != ("reference" in r):
        raise ValueError("Pair a reference with at least one like role")
    for role, key in limits:
        if key.endswith(("_ratio", "_delta")) and role not in names:
            raise ValueError("A relative limit needs a like role")


def targets(r, doc):
    """Accept an existing measurement report or its compact numeric subset."""
    import math

    if not isinstance(doc, dict) or not isinstance(doc.get("roles"), dict):
        raise ValueError("Use a footprint report or a texture reference profile")
    if doc.get("instances", "unique") != r.get("instances", "unique"):
        raise ValueError("Match the reference instance policy")
    result = {}
    for rule in r["roles"]:
        if "like" not in rule:
            continue
        ref = rule["like"]
        raw = doc["roles"].get(ref)
        if not isinstance(raw, dict):
            raise ValueError("Missing texture reference role " + ref)
        values = {}
        for k, lo, hi in (
            ("px_m", 0, math.inf),
            ("detail_mean", 0, 255),
            ("blue_minus_red", -255, 255),
            ("luma", 0, 255),
        ):
            v = raw.get(k)
            vals = [v] if k == "detail_mean" else v
            if (
                not isinstance(vals, list)
                or len(vals) != (1 if k == "detail_mean" else 3)
                or any(
                    type(x) not in (int, float) or not math.isfinite(x) or not lo <= x <= hi
                    for x in vals
                )
                or vals != sorted(vals)
            ):
                raise ValueError("Invalid or missing reference " + k + " for " + ref)
            values[k] = vals[len(vals) // 2]
        if min(values["px_m"], values["detail_mean"]) <= 0:
            raise ValueError("Use a nonzero reference density and detail level")
        result[rule["role"]] = dict(like=ref, **values)
    return result


def check_fit(req):
    from contract import unique

    unique((p["id"] for p in req.get("paints", [])), "paint name")
    colors = {p["id"]: p for p in req.get("paints", [])}
    for style in colors.values():
        values = [
            sum(a * b for a, b in zip(bytes.fromhex(code), [0.2126, 0.7152, 0.0722]))
            for code in style["ramp"]
        ]
        if any(a > b for a, b in zip(values, values[1:])):
            raise ValueError("Use a dark-to-light paint ramp")
        if (
            any(k in style for k in ("panes", "surround", "sill"))
            and style.get("finish") != "glass"
        ):
            raise ValueError("Only glass paint uses window details")
        if style.get("finish") != "clean" and ("depth" in style or "contrast" in style):
            raise ValueError("Depth and contrast apply to edge cleaning only")
        if style.get("finish") == "skyglass" and style.get("mask") == "neutral":
            raise ValueError("Use a cool or full glass mask")
        if "sill" in style and "surround" not in style:
            raise ValueError("Provide the surround color for a sill")
    unique((p["image"] for p in req["pages"]), "source image")
    for p in req["pages"]:
        if ("replacement" in p) != ("replacement_sha256" in p):
            raise ValueError("Pin replacement paint with its SHA-256 digest")
        if "retouch" in p or "replacement" in p:
            if (
                sum(k in p for k in ("divide", "repack", "size", "paint", "retouch", "replacement"))
                != 1
            ):
                raise ValueError("Choose exactly one chart retouch or replacement page")
            if req.get("apply") and not req.get("preview_sha256"):
                raise ValueError("Review the artwork and pin a preview before applying")
            for job in p.get("retouch", []):
                if ("tiles" in job) == ("charts" in job) or job["paint"] not in colors:
                    raise ValueError("Name a paint and choose either tiles or rectangles")
                unique(job.get("tiles", []), "tile")
            continue
        if p.get("divide", 1) not in (1, 2, 4, 8, 16):
            raise ValueError("Use a power-of-two reduction")
        if sum(k in p for k in ("repack", "divide", "size")) > 1:
            raise ValueError("Choose divide, size or repack for each page")
        if "repack" not in p and "size" not in p and p.get("divide", 1) == 1 and "paint" not in p:
            raise ValueError("Specify a page change")
        layout = p.get("repack", {})
        if layout.get("floor_px_m", 0) > layout.get("px_m", 120):
            raise ValueError("The density floor exceeds the page target")
        for zone in [p] + layout.get("zones", []):
            if zone.get("px_m", 1024) < layout.get("floor_px_m", 0):
                raise ValueError("The density floor exceeds a zone target")
            if "paint" in zone and zone["paint"] not in colors:
                raise ValueError("Missing paint " + zone["paint"])
            if "tiles" in zone:
                unique(zone["tiles"], "tile")
                x, y = layout["grid"]
                if max(zone["tiles"]) >= x * y:
                    raise ValueError("Tile outside the declared grid")
            style = colors.get(zone.get("paint", p.get("paint")), {})
            if style.get("finish") in ("skyglass", "clean", "ribbon"):
                raise ValueError("Use retouch on existing charts for skyglass, ribbon or clean")
            if zone.get("trim") and (
                not zone.get("tiles")
                or style.get("finish") == "glass"
                or zone.get("versions", 1) > 1
            ):
                raise ValueError("Restrict trim cropping to explicit unprinted tiles")
            if zone.get("versions", 1) > 1 and style.get("finish", "tint") == "tint":
                raise ValueError("Use a painted finish for chart variations")
        if "repack" not in p and colors.get(p.get("paint"), {}).get("finish", "tint") != "tint":
            raise ValueError("Procedural finishes require isolated charts")
