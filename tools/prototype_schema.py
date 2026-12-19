"""One independently reusable mesh per design request."""


def schema(sha):
    from contract import ID, TEXT, OUT, NUMBER, POSITIVE, XYZ, PAIR, array, enum, obj

    name = {**ID, "maxLength": 52}
    size = {**POSITIVE, "maximum": 1000}
    finish = obj(
        {
            "id": ID,
            "role": ID,
            "style": enum("plain", "enamel", "stone", "glass", "timber", "vent", "access", "sign"),
            "ink": ID,
            "edge": ID,
            "accent": ID,
            "label": {
                "type": "string",
                "pattern": r"^[A-Z0-9 .+:/'!-]{1,18}(?![\s\S])",
                "maxLength": 18,
            },
            "wear": {"type": "number", "minimum": 0, "maximum": 1},
        },
        ("ink", "edge", "accent", "label", "wear"),
    )
    shared = {
        "name": name,
        "out": OUT,
        "profile": TEXT,
        "profile_sha256": sha,
        "finishes": array(finish, 1, 16),
        "texture_budget": obj(
            {
                "px_m": {"type": "integer", "minimum": 16, "maximum": 1024},
                "max_side": {"type": "integer", "minimum": 64, "maximum": 2048},
                "padding": {"type": "integer", "minimum": 2, "maximum": 16},
            },
            ("px_m", "max_side", "padding"),
        ),
        "seed": {"type": "integer", "minimum": 0, "maximum": 4294967295},
    }
    optional = ("profile", "profile_sha256", "seed", "texture_budget")
    ring = obj(
        {"z_m": NUMBER, "width_m": size, "depth_m": size, "bevel_m": size, "center_m": PAIR},
        ("center_m",),
    )
    band = obj({"front": ID, "side": ID, "back": ID, "edge": ID}, ("back", "edge"))
    opening = obj(
        {
            "x_m": NUMBER,
            "bottom_m": {"type": "number", "minimum": 0},
            "width_m": size,
            "height_m": size,
            "recess_m": size,
            "infill": ID,
        },
        ("recess_m", "infill"),
    )
    return {
        "oneOf": [
            obj(
                {
                    "kind": enum("shell"),
                    **shared,
                    "rings": array(ring, 2, 24),
                    "bands": array(band, 1, 23),
                    "top": ID,
                    "bottom": ID,
                },
                optional,
            ),
            obj(
                {
                    "kind": enum("wall"),
                    **shared,
                    "width_m": size,
                    "depth_m": size,
                    "height_m": size,
                    "front": ID,
                    "return": ID,
                    "back": ID,
                    "openings": array(opening, 0, 12),
                },
                optional,
            ),
            obj(
                {
                    "kind": enum("sweep"),
                    **shared,
                    "path_m": array(XYZ, 2, 20),
                    "plane_normal": XYZ,
                    "radius_m": size,
                    "sides": {"type": "integer", "minimum": 4, "maximum": 16},
                    "finish": ID,
                    "end": ID,
                },
                optional,
            ),
        ]
    }
