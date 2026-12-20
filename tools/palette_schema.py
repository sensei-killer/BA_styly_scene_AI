"""Palette requests and saved profiles. Discovery needs only the standard library."""

MAX_ROLES = 256
DIGEST = {"type": "string", "pattern": "^[0-9a-fA-F]{64}$", "maxLength": 64}
BYTE = {"type": "integer", "minimum": 0, "maximum": 255}
COORD = {"type": "integer", "minimum": 0}
CUTOFF = {"type": "integer", "minimum": 1, "maximum": 255}


def _alpha():
    from contract import enum

    return {
        **enum("opaque", "cutout", "packed"),
        "description": (
            "Require a fully opaque image, skip pixels below cutoff (default 128), "
            "or treat alpha as unrelated packed data and read every RGB triple."
        ),
    }


def profile_schema():
    from contract import COLOR, ID, TEXT, array, enum, obj

    swatch = obj(
        {
            "role": ID,
            "hex": COLOR,
            "group": TEXT,
            "use": TEXT,
            "x": COORD,
            "y": COORD,
            "alpha": BYTE,
        },
        ("group", "use", "x", "y", "alpha"),
    )
    source = obj(
        {
            "sha256": DIGEST,
            "width": {"type": "integer", "minimum": 1},
            "height": {"type": "integer", "minimum": 1},
            "origin": enum("top-left"),
            "mode": enum("RGB", "RGBA"),
            "alpha": _alpha(),
            "cutoff": CUTOFF,
        },
        ("cutoff",),
    )
    return obj(
        {
            "version": enum("1.0"),
            "space": enum("sRGB"),
            "provenance": enum("illustrative", "sampled", "measured"),
            "evidence_sha256": DIGEST,
            "source": source,
            "swatches": array(swatch, 1, MAX_ROLES),
        },
        ("source", "evidence_sha256"),
    )


def schema():
    from contract import COLOR, ID, OUT, TEXT, array, enum, obj

    reference = {
        "profile": {**TEXT, "description": "Local JSON profile. Defaults to example/palette.json."},
        "profile_sha256": DIGEST,
        "roles": array(ID, 1, MAX_ROLES),
    }
    image = {
        "image": {**TEXT, "description": "Authorized 8-bit sRGB RGB or RGBA base color PNG."},
        "sha256": DIGEST,
        "alpha": _alpha(),
        "cutoff": CUTOFF,
    }
    optional = ("sha256", "cutoff")
    region = obj(
        {"role": ID, "rect": array(COORD, 4, 4), "luma": array(BYTE, 2, 2), "min_chroma": BYTE},
        ("luma", "min_chroma"),
    )
    frame = obj({"image": TEXT, "sha256": DIGEST, "regions": array(region, 1, 128)}, ("sha256",))
    sample = obj({"role": ID, "x": COORD, "y": COORD, "group": TEXT, "use": TEXT}, ("group", "use"))
    return {
        "oneOf": [
            obj(
                {
                    "kind": enum("study"),
                    "frames": array(frame, 1, 128),
                    "out": OUT,
                    "target_profile": TEXT,
                    "target_sha256": DIGEST,
                    "limits": array(obj({"role": ID, "max_channel_delta": BYTE}), 1, MAX_ROLES),
                },
                ("target_profile", "target_sha256", "limits"),
            ),
            obj(
                {"kind": enum("starter"), **reference, "colors": array(COLOR, 1, MAX_ROLES)},
                (*reference, "colors"),
            ),
            obj(
                {
                    "kind": enum("extract"),
                    **image,
                    "samples": array(sample, 1, MAX_ROLES),
                    "out": OUT,
                },
                optional,
            ),
            obj({"kind": enum("check"), **image, **reference}, (*optional, *reference)),
            obj(
                {
                    "kind": enum("map"),
                    **image,
                    **reference,
                    "out": OUT,
                    "max_distance": {
                        "type": "number",
                        "minimum": 0,
                        "description": "Refuse a map if any selected RGB moves farther in sRGB bytes.",
                    },
                },
                (*optional, *reference, "max_distance"),
            ),
        ]
    }
