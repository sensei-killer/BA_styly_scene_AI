"""Inspect a declared quad on the export path. This cannot assess art direction."""
import numpy as np


def footprint(uv, width, height):
    """Conservative altitude at the narrowest corner in image pixels, allowing rotation."""
    points = np.array(uv, dtype=float, copy=True)
    if points.shape != (4, 2) or not np.isfinite(points).all():
        raise ValueError("Expected four finite UV pairs")
    if np.any(points < 0) or np.any(points > 1):
        raise ValueError("Choose one nonrepeating chart inside [0,1]")
    points *= np.array((width, height))
    edge = np.roll(points, -1, axis=0) - points
    prev = np.roll(edge, 1, axis=0)
    cross = edge[:, 0] * prev[:, 1] - edge[:, 1] * prev[:, 0]
    if not ((cross > 0).all() or (cross < 0).all()):
        return 0.0
    longer = np.maximum(np.linalg.norm(edge, axis=1), np.linalg.norm(prev, axis=1))
    return float(np.min(np.abs(cross) / longer))


def detail(pixels, uv):
    """Measure structure in sRGB bytes after averaging and removing smooth color ramps.

    The buffer and UVs both start at the bottom left. Jitter within a fixed grid
    to keep a fine checker or noise from aliasing into a strong graphic.
    """
    h, w, channels = pixels.shape
    if channels != 3:
        raise ValueError("Use RGB channels")
    a, b, c, d = np.asarray(uv, float)
    cells, taps = 16, 12
    n = cells * taps
    grid = np.indices((n, n))
    v, u = (grid + np.random.default_rng(194).random(grid.shape)) / n
    u, v = u[..., None], v[..., None]
    pos = ((1 - u) * a + u * b) * (1 - v) + ((1 - u) * d + u * c) * v
    x, y = (pos * (w, h)).astype(int).transpose(2, 0, 1)
    samples = pixels[y.clip(0, h - 1), x.clip(0, w - 1)]
    means = samples.reshape(cells, taps, cells, taps, 3).mean(axis=(1, 3), dtype=float)
    # Discard the outer ring. An empty panel with a frame should still fail.
    rgb = means[1:-1, 1:-1].reshape(-1, 3)
    y, x = np.indices((cells - 2, cells - 2)).reshape(2, -1)
    fit = np.stack((np.ones_like(x), x, y, x * y), axis=1)
    residual = rgb - fit @ np.linalg.lstsq(fit, rgb, rcond=None)[0]
    return float(np.sqrt(np.mean(residual**2)))


def measure(pixels, uv, min_span_px, min_detail):
    h, w, _ = pixels.shape
    span = footprint(uv, w, h)
    value = detail(pixels, uv) if span >= min_span_px else None
    code = "PAINT_SPAN" if value is None else "PAINT_FLAT" if value < min_detail else None
    return {
        "span_px": round(span, 4),
        "detail": None if value is None else round(value, 4),
        "pass": code is None,
        "code": code,
    }


def source(material, uv_name):
    """Follow the active all-engines output used by the example FBX exporter."""
    if material is None or not material.node_tree:
        raise ValueError("Missing node material")
    output = material.node_tree.get_output_node("ALL")

    def upstream(socket, kind, port):
        if not socket.is_linked or len(socket.links) != 1:
            raise ValueError("Missing direct " + kind + " link")
        link = socket.links[0]
        node = link.from_node
        if (
            not link.is_valid
            or link.is_muted
            or node.mute
            or node.type != kind
            or link.from_socket.name != port
        ):
            raise ValueError("Expected direct " + kind + " " + port + " output")
        return node

    if not output:
        raise ValueError("Missing active export output")
    shader = upstream(output.inputs["Surface"], "BSDF_PRINCIPLED", "BSDF")
    tex = upstream(shader.inputs["Base Color"], "TEX_IMAGE", "Color")
    if (
        not tex.image
        or tex.image.source != "FILE"
        or tex.image.colorspace_settings.name != "sRGB"
        or tex.image.is_float
        or tex.projection != "FLAT"
        or tex.image.depth not in (24, 32)
    ):
        raise ValueError("Expected a flat 8-bit sRGB file image")
    if tex.inputs["Vector"].is_linked:
        node = upstream(tex.inputs["Vector"], "UVMAP", "UV")
        if (node.uv_map or uv_name) != uv_name or node.from_instancer:
            raise ValueError("Image does not use this object's UV0")
    return tex


def target(obj, rule):
    """Resolve a face by its local anchors rather than a fragile polygon index."""
    from mathutils import Vector

    if obj is None:
        raise ValueError("Object missing or excluded")
    center, normal = Vector(rule["center"]), Vector(rule["normal"])
    matches = [
        poly
        for poly in obj.data.polygons
        if poly.loop_total == 4
        and (poly.center - center).length <= 0.0001
        and poly.normal.dot(normal) > 0.9999
    ]
    if len(matches) != 1:
        raise ValueError(f"Expected one matching local quad, found {len(matches)}")
    return matches[0]


def texel_corners(uv, size):
    """UV0 in loop order. The top-left texel center is (0, 0)."""
    w, h = size
    return [[round(u * w - 0.5, 4), round((1 - v) * h - 0.5, 4)] for u, v in uv]


def inventory(obj):
    """Return measurements that an agent can use to author its own surface rules."""
    me = obj.data
    uv0 = me.uv_layers[0] if me.uv_layers else None
    total = len(me.polygons)
    rows = []
    for f in me.polygons:
        if f.loop_total != 4:
            continue
        row = {
            "polygon": f.index,
            "center": [round(x, 7) for x in f.center],
            "normal": [round(x, 7) for x in f.normal],
            "local_area": round(f.area, 7),
        }
        rows.append(row)
        try:
            if uv0 is None or not uv0.active_render or f.material_index >= len(obj.material_slots):
                raise ValueError("Missing active UV0 or face slot")
            mat = obj.material_slots[f.material_index].material
            image = source(mat, uv0.name).image
            uv = [tuple(uv0.uv[i].vector) for i in f.loop_indices]
            row.update(material=mat.name, image=image.name)
            row["span_px"] = round(footprint(uv, *image.size), 4)
            row["corners_px"] = texel_corners(uv, image.size)
        except ValueError as exc:
            row["unsupported"] = str(exc)
    return {
        "mesh": me.name,
        "non_quads": total - len(rows),
        "quads": sorted(rows, key=lambda row: -row["local_area"]),
    }


def inspect(rules, objects, read_rgb, fail):
    """Read each chart from the actual object material slot, including object overrides."""
    results = []
    cache = {}
    for rule in rules:
        obj = objects.get(rule["object"])
        row = dict(rule)
        results.append(row)
        code = "PAINT_TARGET"
        try:
            face = target(obj, rule)
            row.update(mesh=obj.data.name, polygon=face.index)
            code = "PAINT_SOURCE"
            layers = obj.data.uv_layers
            if (
                not layers
                or not layers[0].active_render
                or face.material_index >= len(obj.material_slots)
            ):
                raise ValueError("Check the face's material slot and active UV0")
            mat = obj.material_slots[face.material_index].material
            tex = source(mat, layers[0].name)
            row.update(material=mat.name, actual_image=tex.image.name)
            if tex.image.name != rule["image"]:
                raise ValueError("Unexpected base color image " + tex.image.name)
            if tex.image not in cache:
                cache[tex.image] = read_rgb(tex.image)
            pixels = cache[tex.image]
            uv = [tuple(layers[0].uv[n].vector) for n in face.loop_indices]
            code = "PAINT_SPAN"
            row["corners_px"] = texel_corners(uv, tex.image.size)
            row.update(measure(pixels, uv, rule["min_span_px"], rule["min_detail"]))
            if not row["pass"]:
                msg = (
                    f"Short span {row['span_px']} px, expected at least {rule['min_span_px']}"
                    if row["code"] == "PAINT_SPAN"
                    else f"Filtered detail {row['detail']}, expected at least {rule['min_detail']}"
                )
                fail(row["code"], rule["id"], msg)
        except ValueError as exc:
            row.update({"pass": False, "code": code})
            fail(code, rule["id"], str(exc))
    return results


def unlit(scene):
    """Last render in a disposable Blender process. Never save the modified nodes."""
    import bpy

    # Only support direct UV0 image materials. A missing source cannot silently
    # turn into a shaded object in the proof.
    bindings = {}
    for ob in scene.objects:
        if ob.type != "MESH" or ob.hide_render:
            continue
        layers = ob.data.uv_layers
        if not layers or not layers[0].active_render or not ob.material_slots:
            raise ValueError("Base color proof needs an active UV0 and material on " + ob.name)
        for slot in ob.material_slots:
            bindings[slot.material] = source(slot.material, layers[0].name)
    for material, tex in bindings.items():
        nodes = material.node_tree.nodes
        links = material.node_tree.links
        emit = nodes.new("ShaderNodeEmission")
        links.new(tex.outputs["Color"], emit.inputs["Color"])
        for output in nodes:
            if output.type == "OUTPUT_MATERIAL":
                links.new(emit.outputs[0], output.inputs["Surface"])
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0
    scene.view_settings.gamma = 1
    scene.view_settings.use_curve_mapping = False
    scene.render.use_compositing = False
    scene.render.use_sequencer = False
    # A neutral world keeps sky graphics and atmospheric color off the proof.
    world = bpy.data.worlds.new("BaseColorBackdrop")
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.32, 0.37, 0.42, 1)
    scene.world = world
