"""Machine-readable arguments for the local tools. Uses the Python standard library."""
import json
import math
import re
from pathlib import Path


def obj(fields, optional=()):
    return {
        "type": "object",
        "properties": fields,
        "required": [key for key in fields if key not in optional],
        "additionalProperties": False,
    }


def array(items, low=1, high=None):
    s = {"type": "array", "items": items, "minItems": low}
    if high is not None:
        s["maxItems"] = high
    return s


def enum(*values):
    return {"type": "string", "enum": list(values)}


TEXT = {"type": "string", "pattern": r"\S"}
ID = {"type": "string", "pattern": r"^(?:[0-9]+_)?[A-Za-z][A-Za-z0-9_]*(?![\s\S])", "maxLength": 63}
NUMBER = {"type": "number"}
POSITIVE = {"type": "number", "exclusiveMinimum": 0}
PAIR = array(NUMBER, 2, 2)
RANGE = array(POSITIVE, 2, 2)
XYZ = array(NUMBER, 3, 3)
FLAG = {"type": "boolean"}
WIDTH = {"type": "integer", "minimum": 320, "maximum": 4096}
OUT = {**TEXT, "description": "A new local directory. Existing paths are refused."}
BLEND = {**TEXT, "description": "A trusted, saved .blend file. Read only."}
DOOR = obj(
    {
        "id": ID,
        "datum": enum("flush", "sill", "stairs"),
        "basis": TEXT,
        "left": XYZ,
        "right": XYZ,
        "head_z": NUMBER,
    }
)
# An optional planned transform ties a local prototype to the site in meters.
# Local +X and +Y follow the lot yaw. Only upright positive scales are supported.
FRAME = obj({"origin_m": XYZ, "scale_m_per_unit": array(POSITIVE, 3, 3)})
LOT = obj(
    {
        "object": ID,
        "mesh": ID,
        "use": TEXT,
        "center_m": PAIR,
        "size_m": RANGE,
        "yaw_deg": NUMBER,
        "height_m": RANGE,
        "entries": array(DOOR, 0),
        "frame": FRAME,
    },
    ("frame",),
)
BRIEF = obj(
    {
        "project": ID,
        "revision": ID,
        "scope": TEXT,
        "references": obj({k: TEXT for k in ("plan", "skyline", "construction", "scale")}),
        "cameras": obj({k: ID for k in ("plan", "overview", "street", "low")}),
        "limits": obj(
            {
                "body_height_m": POSITIVE,
                "door_width_h": RANGE,
                "door_height_h": RANGE,
                "clear_depth_m": POSITIVE,
                "clear_height_h": POSITIVE,
                "trim_allowance_m": {"type": "number", "minimum": 0},
                "anchor_tolerance_m": POSITIVE,
                "frontage_m": POSITIVE,
                "min_entries_per_10m": POSITIVE,
                "min_groups_per_10m": POSITIVE,
            }
        ),
        "boundary_m": array(PAIR, 3),
        "lots": array(LOT),
        "obstacle_collections": array(ID),
        "activity_groups": array(obj({"id": ID, "purpose": TEXT, "objects": array(ID, 2)})),
    }
)
ENVELOPE = {
    key: LOT["properties"][key] for key in ("object", "use", "center_m", "size_m", "yaw_deg")
}
RESERVES = array(obj(ENVELOPE), 0)
BRIEF["properties"]["reserves"] = RESERVES
STUDY = obj(
    {
        "stage": enum("massing"),
        "project": ID,
        "revision": ID,
        "scope": TEXT,
        "boundary_m": BRIEF["properties"]["boundary_m"],
        "lots": array(obj({**ENVELOPE, "height_m": RANGE})),
        "reserves": RESERVES,
    },
    ("reserves",),
)
PLAN = {"oneOf": [STUDY, BRIEF]}

ENTRY = obj(
    {
        "datum": enum("flush", "sill", "stairs", "unknown"),
        "ground_m": NUMBER,
        "origin_m": NUMBER,
        "local_top_m": NUMBER,
        "local_thickness_m": POSITIVE,
        "scale_z": POSITIVE,
        "original_section": FLAG,
        "level_upright": FLAG,
    },
    (
        "ground_m",
        "origin_m",
        "local_top_m",
        "local_thickness_m",
        "scale_z",
        "original_section",
        "level_upright",
    ),
)
ENTRY["description"] = (
    "Use unknown or stairs without measurements to ask for a section. "
    "For an offset, supply all fields and set both evidence flags to true."
)
AUDIT = obj(
    {
        "scene": BLEND,
        "checks": {**TEXT, "description": "Path to a review config with named checks."},
        "brief": {**TEXT, "description": "Path to a block brief. Omit for targeted checks only."},
        "out": OUT,
        "capture": FLAG,
        "width": WIDTH,
    },
    ("brief", "capture", "width"),
)
BLOCKOUT = obj(
    {
        "brief": {**TEXT, "description": "Path to a block brief."},
        "out": OUT,
        "capture": FLAG,
        "width": WIDTH,
    },
    ("capture", "width"),
)
BASE_CONTACT = {
    "id": TEXT,
    "object": TEXT,
    "supports": array(TEXT),
    "samples": {"type": "integer", "minimum": 2, "maximum": 256},
    "tolerance_m": {"type": "number", "minimum": 0},
    "range_m": POSITIVE,
}
CONTACT = {
    "oneOf": [
        obj({**BASE_CONTACT, "kind": enum("sill"), "left": XYZ, "right": XYZ}, ("id", "range_m")),
        obj(
            {**BASE_CONTACT, "kind": enum("disk"), "center": XYZ, "radius": POSITIVE},
            ("id", "range_m"),
        ),
    ]
}
TILE = obj(
    {
        "image": TEXT,
        "levels": {"type": "integer", "minimum": 1, "maximum": 16},
        "ratio_limit": {"type": "number", "exclusiveMinimum": 1},
        "min_excess": {"type": "number", "minimum": 0},
    },
    ("levels", "ratio_limit", "min_excess"),
)
SURFACE = obj(
    {
        "id": ID,
        "object": TEXT,
        "center": {
            **XYZ,
            "description": "Center of one authored quad in object-local coordinates.",
        },
        "normal": {**XYZ, "description": "Outward face normal in the same local frame."},
        "image": TEXT,
        "min_span_px": POSITIVE,
        "min_detail": POSITIVE,
    }
)
AO_PROBE = obj(
    {
        "id": ID,
        "object": TEXT,
        "point": {**XYZ, "description": "Interior point on a face in mesh-local coordinates."},
        "normal": {**XYZ, "description": "Unit geometric normal in the same space."},
        "image": TEXT,
        "range": array({"type": "number", "minimum": 0, "maximum": 1}, 2, 2),
    }
)
CONFIG_FIELDS = {
    "root": TEXT,
    "exclude_collections": array(TEXT, 0),
    "require_english_ids": FLAG,
    "require_custom_normals": FLAG,
    "require_uv0": FLAG,
    "required_cameras": array(TEXT, 0),
    "ao_meshes": array(TEXT, 0),
    "ao_probes": array(AO_PROBE, 0),
    "contacts": array(CONTACT, 0),
    "tiles": array(TILE, 0),
    "surfaces": array(SURFACE, 0),
    "paint_camera": TEXT,
}
CHECKS = obj(CONFIG_FIELDS, tuple(CONFIG_FIELDS))
COLOR = {"type": "string", "pattern": "^[0-9a-fA-F]{6}$", "maxLength": 6}


def tuple_schema(*items):
    return {
        "type": "array",
        "prefixItems": list(items),
        "minItems": len(items),
        "maxItems": len(items),
    }


SHOP = tuple_schema(
    enum("Soda", "Post", "Cafe", "Mint"),
    COLOR,
    COLOR,
    {"type": "integer", "minimum": 1, "maximum": 12},
)
SETTINGS = obj(
    {
        "seed": {"type": "integer", "minimum": 0, "maximum": 4294967295},
        "shops": array(SHOP, 4, 4),
        "ao_strength": {"type": "number", "minimum": 0, "maximum": 1},
        "cameras": obj(
            {
                k: tuple_schema(XYZ, XYZ, POSITIVE)
                for k in ("Street", "Shop", "Pier", "Sill", "Seam", "Plan", "Paint", "Bay")
            },
            ("Paint", "Bay"),
        ),
    },
    ("ao_strength",),
)

TOOLS = {
    "plan": (
        "Check a massing plan or full block brief. Only full briefs check entries and activity groups.",
        PLAN,
    ),
    "blockout": (
        "Turn an accepted plan into an editable massing study with lot and approach guides.",
        BLOCKOUT,
    ),
    "entry": (
        "Compare two vertical corrections from the original level section. Never edits a scene.",
        ENTRY,
    ),
    "build": (
        "Build the four-shop Sunny Quay example in a fresh folder and test it.",
        obj(
            {
                "out": OUT,
                "render": FLAG,
                "self_test": FLAG,
                "fbx": FLAG,
                "width": WIDTH,
                "settings": {
                    **TEXT,
                    "description": "Optional compatible Sunny Quay scene settings.",
                },
            },
            ("render", "self_test", "fbx", "width", "settings"),
        ),
    ),
    "survey": (
        "Count reference geometry and shading data without copying assets or names.",
        obj(
            {
                "source": {**TEXT, "description": "A trusted .blend file or reference directory."},
                "out": OUT,
            }
        ),
    ),
    "inventory": (
        "List mesh objects. Use face_objects for authored quad centers, normals, images and UV spans.",
        obj({"scene": BLEND, "out": OUT, "face_objects": array(TEXT, 1, 32)}, ("face_objects",)),
    ),
    "audit": (
        "Measure configured contacts, AO probes, tiles and painted quads. Add a brief to check a block and camera views.",
        AUDIT,
    ),
    "verify": (
        "Check whether an audited block and its visual review are still current.",
        obj({"run": {**TEXT, "description": "Directory created by audit with a brief."}}),
    ),
}


def validate(value, schema, path="$"):
    """Validate the subset of JSON Schema keywords emitted by this module."""
    if schema is PLAN:
        return validate(
            value, STUDY if isinstance(value, dict) and "stage" in value else BRIEF, path
        )
    if "oneOf" in schema:
        # Command variants have disjoint kind tags. A study uses stage instead.
        tag = value.get("kind") if isinstance(value, dict) else None
        for variant in schema["oneOf"]:
            if tag in variant["properties"]["kind"]["enum"]:
                return validate(value, variant, path)
        kinds = [v for s in schema["oneOf"] for v in s["properties"]["kind"]["enum"]]
        raise ValueError(f"{path}.kind must be one of {kinds}")
    kind = schema["type"]
    expected = {
        "object": (dict,),
        "array": (list,),
        "string": (str,),
        "number": (float, int),
        "integer": (int,),
        "boolean": (bool,),
    }
    if type(value) not in expected[kind]:
        raise ValueError(f"{path} must be a {kind}")
    if kind == "object":
        unknown = set(value) - schema["properties"].keys()
        missing = set(schema["required"]) - value.keys()
        if unknown:
            raise ValueError(f"{path} unknown fields: {sorted(unknown)}")
        if missing:
            raise ValueError(f"{path} missing fields: {sorted(missing)}")
        for key, item in value.items():
            validate(item, schema["properties"][key], f"{path}.{key}")
    elif kind == "array":
        if len(value) < schema["minItems"] or len(value) > schema.get("maxItems", math.inf):
            raise ValueError(f"{path} has an invalid item count")
        for i, item in enumerate(value):
            rule = schema["prefixItems"][i] if "prefixItems" in schema else schema["items"]
            validate(item, rule, f"{path}[{i}]")
    elif kind == "string":
        if "\0" in value or len(value) > schema.get("maxLength", math.inf):
            raise ValueError(f"{path} has an invalid length or null byte")
        if "enum" in schema and value not in schema["enum"]:
            raise ValueError(f"{path} must be one of {schema['enum']}")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            raise ValueError(f"{path} must match {schema['pattern']}")
    elif kind in ("integer", "number"):
        if (
            not math.isfinite(value)
            or value < schema.get("minimum", -math.inf)
            or value <= schema.get("exclusiveMinimum", -math.inf)
            or value > schema.get("maximum", math.inf)
        ):
            raise ValueError(f"{path} is outside its allowed range")
    return value


def unique(items, label):
    items = list(items)
    if len(set(items)) != len(items):
        raise ValueError("Duplicate " + label)


def check_config(config):
    validate(config, CHECKS, "checks")
    for key in ("exclude_collections", "required_cameras", "ao_meshes"):
        unique(config.get(key, []), key)
    unique((t["image"] for t in config.get("tiles", [])), "tile image")
    probes = config.get("ao_probes", [])
    unique((r["id"] for r in probes), "AO probe ID")
    for rule in probes:
        if abs(math.hypot(*rule["normal"]) - 1) > 1e-4:
            raise ValueError("Expected a unit normal for " + rule["id"])
        if rule["range"][0] > rule["range"][1]:
            raise ValueError("Reversed AO visibility range for " + rule["id"])
    surfaces = config.get("surfaces", [])
    unique((r["id"] for r in surfaces), "surface ID")
    for rule in surfaces:
        if abs(math.hypot(*rule["normal"]) - 1) > 1e-4:
            raise ValueError("Expected a unit normal for " + rule["id"])
    if config.get("paint_camera") and not surfaces:
        raise ValueError("Name the surfaces for the paint camera")
    rows = config.get("contacts", [])
    unique((r.get("id", r["object"]) for r in rows), "contact ID")
    for r in rows:
        unique(r["supports"], "support name")
        if r["object"] in r["supports"]:
            raise ValueError("Use separate objects for the subject and its support")
        if r.get("range_m", 0.5) <= r["tolerance_m"]:
            raise ValueError("range_m must exceed tolerance_m")
        if r["kind"] == "sill" and r["left"] == r["right"]:
            raise ValueError("Sill endpoints must differ")
    return config


def check_settings(settings):
    validate(settings, SETTINGS, "settings")
    unique((row[0] for row in settings["shops"]), "shop sign")
    for key, (pos, aim, lens) in settings["cameras"].items():
        if pos == aim:
            raise ValueError("Camera and target coincide for " + key)
        if key in ("Plan", "Seam"):
            if pos[:2] != aim[:2] or pos[2] <= aim[2]:
                raise ValueError(key + " must look straight down")
        elif not 1 <= lens <= 5000:
            raise ValueError("Check the focal length of " + key)
    return settings


def parse(text):
    def pairs(values):
        unique((k for k, _ in values), "JSON key")
        return dict(values)

    def invalid(token):
        raise ValueError("Invalid JSON number " + token)

    def number(token):
        result = float(token)
        return result if math.isfinite(result) else invalid(token)

    return json.loads(text, object_pairs_hook=pairs, parse_constant=invalid, parse_float=number)


def read(path):
    return parse(Path(path).read_text("utf-8-sig"))


# Only standard library modules are needed to enumerate or validate commands.
from palette_schema import schema as palette_schema
from studio_schema import schemas as studio_schemas

STUDIO = studio_schemas()
TOOLS.update(STUDIO)
TOOLS.update(
    {
        "start": ("Choose a task and a first command. No files are modified.", obj({})),
        "doctor": ("Report installed runtimes and usable routes without opening a scene.", obj({})),
        "palette": (
            "Study labeled artwork, read swatches, sample albedo, check or remap a PNG.",
            palette_schema(),
        ),
    }
)
