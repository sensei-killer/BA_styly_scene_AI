"""Probe separate ambient visibility masks at authored mesh positions."""

import math


def weights(point, normal, triangle):
    """Return barycentric weights for a coplanar hit on the requested side."""

    def dot(a, b):
        return sum(x * y for x, y in zip(a, b))

    def sub(a, b):
        return tuple(x - y for x, y in zip(a, b))

    a, b, c = triangle
    v, w, r = sub(b, a), sub(c, a), sub(point, a)
    axis = (v[1] * w[2] - v[2] * w[1], v[2] * w[0] - v[0] * w[2], v[0] * w[1] - v[1] * w[0])
    area2 = dot(axis, axis)
    if area2 < 1e-24 or dot(normal, axis) < 0.9999 * math.sqrt(area2):
        return None
    if abs(dot(axis, r)) > 1e-5 * math.sqrt(area2):
        return None
    s = (dot(w, w) * dot(v, r) - dot(v, w) * dot(w, r)) / area2
    t = (dot(v, v) * dot(w, r) - dot(v, w) * dot(v, r)) / area2
    result = (1 - s - t, s, t)
    return result if min(result) >= -1e-6 else None


def locate(mesh, point, normal):
    """Triangles sharing an edge must agree on the chart, UV and material."""
    if len(mesh.uv_layers) < 2 or mesh.uv_layers[1].name != "AO":
        raise ValueError("Use AO as UV1 on " + mesh.name)
    layer = mesh.uv_layers[1].uv
    hits = []
    for tri in mesh.loop_triangles:
        xyz = [mesh.vertices[i].co for i in tri.vertices]
        if any(
            p < min(q[j] for q in xyz) - 1e-5 or p > max(q[j] for q in xyz) + 1e-5
            for j, p in enumerate(point)
        ):
            continue
        bary = weights(point, normal, xyz)
        if bary:
            uv = [sum(w * layer[i].vector[j] for w, i in zip(bary, tri.loops)) for j in range(2)]
            if not all(0 <= u <= 1 for u in uv):
                raise ValueError("AO probe lies outside the image")
            hits.append((tri.material_index, uv, tri.polygon_index))
    if not hits:
        raise ValueError("Check the local point and flat outward normal on " + mesh.name)
    slot, uv, index = hits[0]
    if any(i != slot or math.dist(uv, p) > 1e-6 or index != f for i, p, f in hits):
        raise ValueError("Probe is on a seam or multiple faces. Move it inside one face.")
    return slot, uv, index


def mask(material, name):
    graph = material.node_tree if material else None
    matches = (
        [n for n in graph.nodes if n.type == "TEX_IMAGE" and n.image and n.image.name == name]
        if graph
        else []
    )
    if len(matches) != 1:
        raise ValueError("Expected one direct texture node for " + name)
    tex = matches[0]
    sources = tex.inputs["Vector"].links
    if tex.mute or not tex.outputs["Color"].is_linked or len(sources) != 1:
        raise ValueError("Use an active AO image with connected UV and color sockets")
    source = sources[0].from_node
    if source.type != "UVMAP" or source.mute or source.uv_map != "AO" or source.from_instancer:
        raise ValueError("Connect the image directly to the mesh AO UV map")
    if tex.image.colorspace_settings.name != "Non-Color" or tex.projection != "FLAT":
        raise ValueError("Use Non-Color data and flat projection")
    return tex.image


def bilinear(uv, width, height, fetch):
    """Sample untransformed linear data at level zero. Clamp the image border."""
    x, y = uv[0] * width - 0.5, uv[1] * height - 0.5
    i, j = math.floor(x), math.floor(y)
    value = 0.0
    for p in (i, i + 1):
        for q in (j, j + 1):
            rgb = fetch(min(max(0, p), width - 1), min(max(0, q), height - 1))
            if (
                len(rgb) != 3
                or not all(math.isfinite(v) and 0 <= v <= 1 for v in rgb)
                or max(rgb) - min(rgb) > 1e-5
            ):
                raise ValueError("Expected a scalar AO mask in [0,1] with equal RGB channels")
            value += rgb[0] * (1 - abs(x - p)) * (1 - abs(y - q))
    return value


def sample(obj, rule):
    if obj is None:
        raise ValueError("Object outside audit scope")
    slot, uv, index = locate(obj.data, rule["point"], rule["normal"])
    if slot >= len(obj.material_slots):
        raise ValueError("Missing material on probe face")
    image = mask(obj.material_slots[slot].material, rule["image"])
    width, height = image.size
    if not width or not height or len(image.pixels) != width * height * 4:
        raise ValueError("Expected a readable image with RGBA samples")

    def fetch(x, y):
        offset = 4 * (x + width * y)
        return image.pixels[offset : offset + 3]

    value = bilinear(uv, width, height, fetch)
    return dict(face=index, uv=uv, visibility=value)


def measure(rules, objects, fail):
    rows = []
    for rule in rules:
        row = dict(rule)
        rows.append(row)
        try:
            row.update(sample(objects.get(rule["object"]), rule))
        except ValueError as ex:
            row["pass"] = False
            fail("AO_SOURCE", rule["id"], str(ex))
            continue
        low, high = rule["range"]
        value = row["visibility"]
        row["pass"] = low - 1e-6 <= value <= high + 1e-6
        if not row["pass"]:
            fail("AO_VISIBILITY", rule["id"], f"Visibility {value:.4f} outside [{low}, {high}]")
    return rows
