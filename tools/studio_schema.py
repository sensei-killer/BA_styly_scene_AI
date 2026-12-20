"""Public request definitions for the portable SceneDesk operations."""


def schemas():
    from prototype_schema import schema as prototype_schema
    from texture_schema import schema as texture_schema
    from contract import ID, XYZ, POSITIVE, TEXT, BLEND, FLAG, OUT, NUMBER, array, obj, enum

    sha = {"type": "string", "pattern": "^[0-9a-f]{64}$", "maxLength": 64}
    length = {"type": "number", "minimum": 0}
    positive = {**POSITIVE, "maximum": 10000}
    normal = {**XYZ, "description": "Nonzero direction in object-local coordinates."}
    name = {**TEXT, "maxLength": 63, "pattern": r"^[A-Za-z0-9_][A-Za-z0-9_ .-]*(?![\s\S])"}
    names = array(TEXT, 1, 2048)
    point = {**XYZ, "description": "Mesh-local point in Blender units."}
    ray = {
        "points": array(point, 1, 256),
        "direction": normal,
        "hosts": names,
        "tolerance_m": length,
        "embed_m": length,
        "reach_m": positive,
        "obstacles": array(TEXT, 0, 2048),
    }
    optional_ray = ("tolerance_m", "embed_m", "reach_m", "obstacles")
    anchor = obj(
        {"id": ID, "kind": enum("ground", "door", "mount"), **ray},
        optional_ray,
    )
    transform = {
        "at_m": XYZ,
        "delta_m": XYZ,
        "yaw_deg": {**NUMBER, "description": "Relative rotation about world +Z."},
    }

    def variant(tag, fields, optional=()):
        return obj({"kind": enum(tag), **fields}, optional)

    def op(tag, fields, optional=()):
        return variant(tag, {"object": TEXT, **fields}, optional)

    operations = {
        "oneOf": [
            op("move", transform, tuple(transform)),
            op(
                "instance",
                {"name": name, "collection": TEXT, **transform},
                ("collection", *transform),
            ),
            op("unique", {}),
            op("rename", {"name": name}),
            op("remove", {}),
            variant("collection", {"name": name, "parent": TEXT}, ("parent",)),
            op("relink", {"collection": TEXT}),
            op(
                "append",
                {
                    "library": BLEND,
                    "sha256": sha,
                    "name": name,
                    "at_m": XYZ,
                    "collection": TEXT,
                    "yaw_deg": NUMBER,
                    "source_meters_per_unit": positive,
                },
                ("collection", "yaw_deg", "source_meters_per_unit"),
            ),
            op(
                "texture",
                {
                    "slot": {"type": "integer", "minimum": 0},
                    "node": TEXT,
                    "image": TEXT,
                    "sha256": sha,
                },
            ),
            op(
                "mark",
                {"anchors": array(anchor, 0, 128), "front": normal, "mobile": FLAG, "shared": FLAG},
                ("front", "mobile", "shared"),
            ),
        ]
    }

    def test(tag, fields, optional=()):
        return variant(tag, {"id": ID, **fields}, optional)

    subject = {"object": TEXT}
    tests = {
        "oneOf": [
            test("contact", {**subject, **ray}, optional_ray),
            test("marked", subject),
            test(
                "flight",
                {
                    **subject,
                    "hosts": names,
                    "toe_m": {
                        **XYZ,
                        "description": "World center of the first riser at the finished pavement.",
                    },
                    "sill_m": {
                        **XYZ,
                        "description": "World center of the rear landing edge at sill height.",
                    },
                    "width_m": positive,
                    "runs_m": array(positive, 1, 128),
                    "rises_m": array(positive, 1, 128),
                    "threshold": TEXT,
                    "spacing_m": {**positive, "minimum": 0.002},
                    "tolerance_m": {**positive, "minimum": 0.00001, "maximum": 0.01},
                    "embed_m": {**length, "maximum": 0.5},
                },
                ("rises_m", "threshold", "spacing_m", "tolerance_m", "embed_m"),
            ),
            test(
                "edge",
                {
                    **subject,
                    "deck": TEXT,
                    "boundary_m": {
                        **array(XYZ, 2, 512),
                        "description": "Ordered outer deck corners at the walking surface, in world meters.",
                    },
                    "inside": enum("left", "right"),
                    "inset_m": {
                        **positive,
                        "description": "Perpendicular distance from the outer wall to the raised curb centerline.",
                    },
                    "width_m": positive,
                    "height_m": positive,
                    "spacing_m": {**positive, "minimum": 0.002},
                    "tolerance_m": {**positive, "minimum": 0.00001, "maximum": 0.01},
                },
                ("spacing_m", "tolerance_m"),
            ),
            test(
                "footing",
                {
                    **subject,
                    **{k: v for k, v in ray.items() if k not in ("points", "direction")},
                    "band_m": length,
                },
                (*optional_ray, "band_m"),
            ),
            test(
                "front",
                {
                    **subject,
                    "local": normal,
                    "toward_m": XYZ,
                    "max_deg": {"type": "number", "minimum": 0, "maximum": 180},
                },
                ("local",),
            ),
            test(
                "path",
                {
                    "start_m": XYZ,
                    "end_m": XYZ,
                    "segments": array(array(XYZ, 2, 2), 1, 512),
                    "width_m": positive,
                    "height_m": positive,
                    "inset_m": length,
                    "floor_margin_m": length,
                    "spacing_m": positive,
                    "tolerance_m": length,
                    "hosts": names,
                    "obstacles": names,
                },
                (
                    "start_m",
                    "end_m",
                    "segments",
                    "inset_m",
                    "floor_margin_m",
                    "spacing_m",
                    "tolerance_m",
                ),
            ),
            test(
                "portal",
                {
                    **subject,
                    "point": point,
                    "front": normal,
                    "width_m": positive,
                    "height_m": positive,
                    "depth_m": positive,
                    "frame_search_m": positive,
                    "floor_margin_m": length,
                    "spacing_m": positive,
                    "tolerance_m": length,
                    "hosts": names,
                    "obstacles": array(TEXT, 0, 2048),
                },
                ("floor_margin_m", "spacing_m", "tolerance_m", "frame_search_m"),
            ),
            test(
                "joint",
                {
                    "objects": array(TEXT, 2, 2),
                    "min_area_m2": positive,
                    "tolerance_m": {"type": "number", "minimum": 0, "maximum": 0.01},
                },
                ("tolerance_m",),
            ),
            test(
                "overlap",
                {
                    "objects": names,
                    "mode": enum("between", "within", "all"),
                    "tolerance_m": {"type": "number", "minimum": 0, "maximum": 0.01},
                    "min_area_m2": positive,
                },
                ("mode", "tolerance_m", "min_area_m2"),
            ),
            test(
                "assembly",
                {
                    "objects": names,
                    "roots": names,
                    "tolerance_m": {"type": "number", "minimum": 0, "maximum": 0.05},
                },
                ("tolerance_m",),
            ),
            test(
                "color",
                {
                    **subject,
                    "point": point,
                    "normal": normal,
                    "image": TEXT,
                    "hex": {"type": "string", "pattern": "^[A-Fa-f0-9]{6}$", "maxLength": 6},
                    "profile": TEXT,
                    "profile_sha256": sha,
                    "role": ID,
                    "max_delta": {"type": "integer", "minimum": 0, "maximum": 255},
                    "alpha": enum("opaque", "packed", "cutout"),
                    "cutoff": {"type": "integer", "minimum": 1, "maximum": 255},
                },
                ("hex", "profile", "profile_sha256", "role", "max_delta", "cutoff"),
            ),
        ]
    }
    shared = {"scene": BLEND, "base_sha256": sha}
    batch = array(tests, 1, 512)
    guide = obj(
        {
            "id": name,
            "at_m": {
                **XYZ,
                "description": "Foot origin in world meters. Local -Y faces forward at zero yaw.",
            },
            "yaw_deg": {**NUMBER, "description": "Counterclockwise from -Y about world +Z."},
            "height_m": {
                **POSITIVE,
                "description": "Optional uniform height override in meters. Omit for the original standing pose.",
            },
            "hosts": {
                **names,
                "description": "Optional static support meshes. Check both soles before rendering.",
            },
        },
        ("yaw_deg", "height_m", "hosts"),
    )
    return {
        "textures": (
            "Trace a camera sample, measure density, inspect glazing, straighten panels, test AO or fit UV0 paint on a copy.",
            texture_schema(sha),
        ),
        "prototype": (
            "Build one welded shell, architectural wall or swept rail with painted UV0 and separate UV1.",
            prototype_schema(sha),
        ),
        "practice": (
            "Create a small broken scene, a repair and runnable requests for local practice.",
            obj({"out": OUT}),
        ),
        "view": (
            "Render with the saved engine, local thumbnails and optional SD guides or unlit UV0.",
            obj(
                {
                    **shared,
                    "out": OUT,
                    "camera": TEXT,
                    "engine": {
                        **enum("SCENE", "BLENDER_EEVEE", "CYCLES"),
                        "description": "Use the saved scene engine by default. Overrides affect this preview only.",
                    },
                    "width": {"type": "integer", "minimum": 320, "maximum": 4096},
                    "samples": {"type": "integer", "minimum": 1, "maximum": 128},
                    "preview": {
                        **FLAG,
                        "description": "Write small local JPEGs by default. Originals stay in data.images.",
                    },
                    "preview_max_edge": {
                        "type": "integer",
                        "minimum": 128,
                        "maximum": 1024,
                        "description": "Longest edge of a thumbnail in pixels. Default 640.",
                    },
                    "preview_max_bytes": {
                        "type": "integer",
                        "minimum": 8192,
                        "maximum": 262144,
                        "description": "Combined thumbnail budget in bytes. Default 98304.",
                    },
                    "base_color": FLAG,
                    "frame_objects": names,
                    "scale_guides": array(guide, 1, 32),
                    "format": enum("PNG", "JPEG"),
                },
                (
                    "base_sha256",
                    "camera",
                    "engine",
                    "width",
                    "samples",
                    "preview",
                    "preview_max_edge",
                    "preview_max_bytes",
                    "base_color",
                    "frame_objects",
                    "scale_guides",
                    "format",
                ),
            ),
        ),
        "catalog": (
            "Read a saved scene digest, linked meshes, rules, materials and UVs.",
            obj(
                {
                    **shared,
                    "objects": names,
                    "find": TEXT,
                    "near_m": XYZ,
                    "radius_m": positive,
                    "limit": {"type": "integer", "minimum": 1, "maximum": 2048},
                    "out": OUT,
                },
                ("base_sha256", "objects", "find", "near_m", "radius_m", "limit", "out"),
            ),
        ),
        "check": (
            "Test contacts, stair flights, deck edges, facing, routes, layers, assembly and UV0 colors. Does not edit scenes.",
            obj({**shared, "tests": batch, "out": OUT}, ("base_sha256", "out")),
        ),
        "edit": (
            "Preview ordered scene operations. To save a verified copy set apply, base_sha256 and out.",
            obj(
                {
                    **shared,
                    "ops": array(operations, 1, 512),
                    "apply": FLAG,
                    "out": OUT,
                    "tests": batch,
                },
                ("apply", "out", "base_sha256", "tests"),
            ),
        ),
        "ao": (
            "Bake an isolated linear AO preview on UV1 with explicit static contributors.",
            obj(
                {
                    **shared,
                    **subject,
                    "out": OUT,
                    "casters": array(TEXT, 0, 2048),
                    "mobile": array(TEXT, 0, 2048),
                    "self_only": FLAG,
                    "uv": TEXT,
                    "radius_m": positive,
                    "size": {"type": "integer", "minimum": 32, "maximum": 4096},
                    "samples": {"type": "integer", "minimum": 1, "maximum": 512},
                    "margin": {"type": "integer", "minimum": 0, "maximum": 64},
                    "power": {"type": "number", "exclusiveMinimum": 0, "maximum": 4},
                },
                (
                    "base_sha256",
                    "mobile",
                    "self_only",
                    "uv",
                    "radius_m",
                    "size",
                    "samples",
                    "margin",
                    "power",
                ),
            ),
        ),
        "tones": (
            "Measure role-based sRGB tone ramps at UV0 triangle centroids across trusted Blender scenes.",
            obj(
                {
                    "source": TEXT,
                    "out": OUT,
                    "filter": TEXT,
                    "node_prefix": TEXT,
                    "alpha": enum("opaque", "packed", "cutout"),
                    "cutoff": {"type": "integer", "minimum": 1, "maximum": 255},
                    "roles": array(
                        obj(
                            {
                                "role": ID,
                                "object": TEXT,
                                "material": TEXT,
                                "group": TEXT,
                                "surface": enum("wall", "top", "bottom", "slope", "any"),
                            },
                            ("object", "material", "group", "surface"),
                        ),
                        1,
                        64,
                    ),
                },
                ("filter", "node_prefix", "cutoff"),
            ),
        ),
    }
