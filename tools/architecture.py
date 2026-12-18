"""Block planning and entrance math. Coordinates for site tests are world XY in meters."""
from itertools import combinations
import math

from contract import PLAN, ENTRY, unique, validate

EPS = 1e-8


def entry(request):
    r = validate(request, ENTRY)
    if (
        r["datum"] in ("unknown", "stairs")
        or r.get("level_upright") is False
        or r.get("original_section") is False
    ):
        return {
            "decision": "MEASURE_SECTION",
            "offset_m": None,
            "next": "Recover the original section. Check both sides of the landing, the first riser and the top tread in world space.",
        }
    missing = set(ENTRY["properties"]) - r.keys()
    if missing:
        raise ValueError(f"Missing measurements for a level section: {sorted(missing)}")
    g = r["ground_m"]
    t = r["origin_m"] + r["local_top_m"] * r["scale_z"]
    b = t - r["local_thickness_m"] * r["scale_z"]
    if not all(math.isfinite(x) for x in (t, b, g - b, g - t)) or b >= t:
        raise ValueError("Check the slab dimensions and scale")
    offsets = {"sill": round(g - b, 9), "flush": round(g - t, 9)}
    return {
        "decision": r["datum"],
        "offset_m": offsets[r["datum"]],
        "alternatives_m": offsets,
        "elevations_m": {"ground": g, "bottom": round(b, 9), "top": round(t, 9)},
        "next": "Compare all entrances before moving a building. Recheck attached parts, pavement overlaps and AO.",
    }


def edges(points):
    return zip(points, points[1:] + points[:1])


def sub(a, b):
    return a[0] - b[0], a[1] - b[1]


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def cuts(a, b, c, d):
    """Parameters on edge AB where CD meets it. Include shared edge endpoints."""
    u, v, w = sub(b, a), sub(d, c), sub(c, a)
    det = cross(u, v)
    if abs(det) > EPS:
        t = cross(w, v) / det
        s = cross(w, u) / det
        if -EPS <= t <= 1 + EPS and -EPS <= s <= 1 + EPS:
            return [max(0.0, min(1.0, t))]
    elif abs(cross(w, u)) <= EPS:
        lo, hi = sorted(dot(sub(x, a), u) / dot(u, u) for x in (c, d))
        if hi >= 0 and lo <= 1:
            return [max(0.0, lo), min(1.0, hi)]
    return []


def check_boundary(ring):
    if any(math.dist(a, b) <= EPS for a, b in edges(ring)):
        raise ValueError(
            "Use distinct consecutive boundary points and omit the repeated closing point"
        )
    if abs(sum(cross(a, b) for a, b in edges(ring))) < EPS:
        raise ValueError("The site boundary has no area")
    for i, (a, b) in enumerate(edges(ring)):
        c = ring[(i + 2) % len(ring)]
        if abs(cross(sub(a, b), sub(c, b))) <= EPS and dot(sub(a, b), sub(c, b)) > 0:
            raise ValueError("The site boundary doubles back")
        for j, (c, d) in enumerate(edges(ring)):
            if j <= i + 1 or (i == 0 and j == len(ring) - 1):
                continue
            if cuts(a, b, c, d):
                raise ValueError("The site boundary crosses itself")


def inside(p, ring):
    """Even-odd point test with the boundary included."""
    x, y = p
    hit = False
    for a, b in edges(ring):
        if abs(cross(sub(b, a), sub(p, a))) <= EPS and dot(sub(p, a), sub(p, b)) <= EPS:
            return True
        if (a[1] > y) != (b[1] > y):
            if x < a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
                hit = not hit
    return hit


def contains(ring, rect):
    # A concave coastline can cut through a lot with all four corners on land.
    for a, b in edges(rect):
        if not inside(a, ring):
            return False
        marks = sorted({0.0, 1.0, *(t for c, d in edges(ring) for t in cuts(a, b, c, d))})
        for lo, hi in zip(marks, marks[1:]):
            t = (lo + hi) / 2
            mid = [x + t * (y - x) for x, y in zip(a, b)]
            if not inside(mid, ring):
                return False
    return True


def rectangle(lot):
    angle = math.radians(lot["yaw_deg"])
    c, s = math.cos(angle), math.sin(angle)
    x, y = lot["center_m"]
    w, d = (v / 2 for v in lot["size_m"])
    return [(x + u * c - v * s, y + u * s + v * c) for u, v in ((-w, -d), (w, -d), (w, d), (-w, d))]


def overlaps(p, q):
    """Separating axis test for oriented rectangles. A shared edge is allowed."""
    for rect in (p, q):
        for a, b in list(edges(rect))[:2]:
            axis = sub(b, a)
            u, v = ([dot(x, axis) for x in poly] for poly in (p, q))
            if min(max(u), max(v)) <= max(min(u), min(v)) + EPS:
                return False
    return True


def site_point(lot, local):
    """Place a local anchor in the approved upright frame, independent of the saved mesh."""
    frame = lot["frame"]
    u, v, w = [x * s for x, s in zip(local, frame["scale_m_per_unit"])]
    x, y, z = frame["origin_m"]
    angle = math.radians(lot["yaw_deg"])
    c, s = math.cos(angle), math.sin(angle)
    return (x + u * c - v * s, y + u * s + v * c, z + w)


def approach(lot, door, depth):
    """World-space guide for a flat door approach. A raised entry needs a section."""
    p, q = (site_point(lot, door[key]) for key in ("left", "right"))
    dx, dy = sub(q, p)
    width = math.hypot(dx, dy)
    if width < EPS:
        raise ValueError("Degenerate entry frame: " + door["id"])

    def offset(v):
        return (v[0] + dy * depth / width, v[1] - dx * depth / width, v[2])

    return [p, q, offset(q), offset(p)]


def issue(code, item, detail):
    return {"code": code, "item": item, "detail": detail}


def plan(brief):
    """Check the declarations before Blender runs. This does not inspect any meshes."""
    b = validate(brief, PLAN, "brief")
    lots = b["lots"]
    ring = b["boundary_m"]
    reserves = b.get("reserves", [])
    check_boundary(ring)
    unique((row["object"] for row in lots + reserves), "lot or reserve ID")
    errors = []
    footprints = {}
    for lot in lots:
        obj = lot["object"]
        if lot["height_m"][0] > lot["height_m"][1]:
            raise ValueError("Reversed height range for " + obj)
        rect = rectangle(lot)
        footprints[obj] = rect
        if not contains(ring, rect):
            errors.append(issue("LOT_OUTSIDE", obj, "Move the whole lot inside the site boundary."))
    for (a, p), (c, q) in combinations(footprints.items(), 2):
        if overlaps(p, q):
            errors.append(issue("LOT_OVERLAP", a, "Shares plan area with " + c))
    for row in reserves:
        rect = rectangle(row)
        for target, lot in footprints.items():
            if overlaps(rect, lot):
                errors.append(issue("RESERVED_AREA", target, "Encroaches on " + row["object"]))
    result = {
        "project": b["project"],
        "revision": b["revision"],
        "scope": b["scope"],
        "stage": b.get("stage", "block"),
        "lots": len(lots),
        "reserves": len(reserves),
        "errors": errors,
    }
    if result["stage"] == "massing":
        result["not_checked"] = ["doors", "street_density", "scene_geometry", "cameras"]
        return result
    limits = b["limits"]
    groups = b["activity_groups"]
    unique((e["id"] for lot in lots for e in lot["entries"]), "entry ID")
    unique((g["id"] for g in groups), "activity group")
    unique((o for g in groups for o in g["objects"]), "activity object")
    if any(o in footprints for g in groups for o in g["objects"]):
        raise ValueError("Count street furniture separately from the scheduled buildings")
    unique(b["obstacle_collections"], "obstacle collection")
    unique(b["cameras"].values(), "camera role assignment")
    for key in ("door_width_h", "door_height_h"):
        if limits[key][0] > limits[key][1]:
            raise ValueError("Reversed range for " + key)
    for lot in lots:
        for e in lot["entries"]:
            if abs(e["left"][2] - e["right"][2]) > EPS or e["head_z"] <= e["left"][2]:
                raise ValueError("Use a level opening with a higher head for " + e["id"])
            if math.dist(e["left"], e["right"]) <= EPS:
                raise ValueError("Coincident jambs for " + e["id"])
            if "frame" in lot:
                p, q, *_ = approach(lot, e, limits["clear_depth_m"])
                envelope = rectangle(
                    {**lot, "size_m": [v + 2 * limits["trim_allowance_m"] for v in lot["size_m"]]}
                )
                if not all(inside(point[:2], envelope) for point in (p, q)):
                    errors.append(
                        issue(
                            "DOOR_OUTSIDE",
                            e["id"],
                            "Jambs fall outside the lot. Check the planned transform and anchors.",
                        )
                    )
                height = (e["head_z"] - e["left"][2]) * lot["frame"]["scale_m_per_unit"][2]
                for metric, size in (("door_width_h", math.dist(p, q)), ("door_height_h", height)):
                    lo, hi = limits[metric]
                    ratio = size / limits["body_height_m"]
                    if ratio < lo - 1e-6 or ratio > hi + 1e-6:
                        errors.append(
                            issue(
                                "DOOR_SCALE",
                                e["id"],
                                f"Planned {metric} is {ratio:.4f}, expected {lo} to {hi}.",
                            )
                        )
    frontage = limits["frontage_m"]
    doors = sum(len(lot["entries"]) for lot in lots)
    for name, n in (("entries", doors), ("groups", len(groups))):
        rate = 10 * n / frontage
        target = limits["min_" + name + "_per_10m"]
        if rate + EPS < target:
            errors.append(
                issue("LOW_DENSITY", name, f"{rate:.3f} per 10 m, expected at least {target}")
            )
    return {
        **result,
        "entries": doors,
        "activity_groups": len(groups),
        "framed_entries": sum(len(lot["entries"]) for lot in lots if "frame" in lot),
        "entries_per_10m": round(10 * doors / frontage, 4),
        "groups_per_10m": round(10 * len(groups) / frontage, 4),
    }


def bind_entries(brief, checks):
    """Every declared entrance needs a distinct named support rule on that object."""
    rules = {}
    for rule in checks.get("contacts", []):
        if rule["kind"] != "sill":
            continue
        key = rule.get("id", rule["object"])
        if key in rules:
            raise ValueError("Assign a unique id to each sill rule on " + rule["object"])
        rules[key] = rule
    for lot in brief["lots"]:
        for e in lot["entries"]:
            r = rules.get(e["id"])
            if r is None or r["object"] != lot["object"]:
                raise ValueError("Missing matching sill check for " + e["id"])
            if type(r["samples"]) is not int or r["samples"] < 5:
                raise ValueError("Use at least five sill probes for " + e["id"])
    return rules
