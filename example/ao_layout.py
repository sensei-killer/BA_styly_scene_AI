"""Pixel-aligned UV1 charts for the flat, hard-edged faces in Sunny Quay."""
import numpy as np


def priority(name, face):
    """Reserve the most linear density for faces a visitor can reach."""
    _, y, z = face.center
    _, ny, nz = face.normal
    if name == "Curb":
        # The curb mesh includes distant slabs, the retaining wall and the opposite bank.
        if face.area > 650 or z < -0.35 or y > 16:
            return 0.025
        if y > 0 or y < -7.5:
            return 0.36
        return 0.3 if z < 0.105 else 0.96
    if name.startswith("Shop_"):
        if ny < -0.8 and y < 0.2:
            return 1.4 if z < 2.5 else 1.02
        return 0.67 if y > 2.5 or nz > 0.75 else 0.9
    if name == "Sidewalk":
        return 1.55 if z > 0.1 else 0.44
    if name == "Pier" and z < -0.03:
        return 0.5
    return {"Road": 0.76, "Sailboat": 0.54, "SodaMachine": 1.5}.get(name, 1.0)


def project(mesh, face):
    """Project along the longest edge, rotating the long dimension onto U."""
    pts = [mesh.vertices[i].co for i in face.vertices]
    edge = max((b - a for a, b in zip(pts, pts[1:] + pts[:1])), key=lambda v: v.length_squared)
    n = face.normal.normalized()
    v = n.cross(edge).normalized()
    u = v.cross(n)
    xy = np.array([((p - pts[0]).dot(u), (p - pts[0]).dot(v)) for p in pts])
    if np.ptp(xy[:, 0]) < np.ptp(xy[:, 1]):
        xy = np.column_stack((xy[:, 1], -xy[:, 0]))
    span = np.ptp(xy, axis=0)
    if min(span) < 1e-7:
        raise ValueError(f"Flat UV1 projection on {mesh.name} face {face.index}")
    return (xy - xy.min(axis=0)) / span, span


def shelves(extents, scale, size, pad):
    """Best fit on shelves of decreasing height. Never scale below the minimum footprint."""
    rows = []
    boxes = []
    top = 0
    for i, (w, h) in enumerate(extents):
        width, height = (max(4, round(n * scale) + 1) for n in (w, h))
        boxes.append((height + 2 * pad, width + 2 * pad, i))
    layout = [None] * len(boxes)
    for h, w, i in sorted(boxes, reverse=True):
        if w > size:
            return None
        row = min((r for r in rows if r[0] >= w), default=None)
        if row is None:
            if top + h > size:
                return None
            row = [size, top]
            rows.append(row)
            top += h
        x, y = size - row[0], row[1]
        layout[i] = (x + pad, y + pad, w - 2 * pad, h - 2 * pad)
        row[0] -= w
    return layout


def unwrap(meshes, size):
    """Set UV1 only. Padded rectangles are disjoint, including across different meshes."""
    pad = size // 256
    shapes, extents = [], []
    for name, mesh in meshes.items():
        if len(mesh.uv_layers) != 1 or mesh.uv_layers[0].name != "UVMap":
            raise ValueError("Expected original UV0 before bake on " + mesh.name)
        for face in mesh.polygons:
            xy, span = project(mesh, face)
            shapes.append(xy)
            extents.append(tuple(float(x) * priority(name, face) for x in span))
    low, high = 1, size
    while low < high:
        mid = (low + high + 1) // 2
        if shelves(extents, mid, size, pad) is None:
            high = mid - 1
        else:
            low = mid
    blocks = shelves(extents, low, size, pad)
    if not blocks:
        raise ValueError("AO chart count exceeds the padded page budget")
    cursor = 0
    reserved = 0
    area = 0
    for mesh in meshes.values():
        uv = np.empty((len(mesh.loops), 2), dtype="f")
        for face in mesh.polygons:
            x, y, w, h = blocks[cursor]
            # Keep the geometric edge just outside the first and last texel centers.
            points = shapes[cursor] * (w - 0.5, h - 0.5) + (x + 0.25, y + 0.25)
            uv[face.loop_start : face.loop_start + face.loop_total] = points / size
            nxt = np.roll(points, -1, axis=0)
            signed = 0.5 * (points[:, 0] @ nxt[:, 1] - points[:, 1] @ nxt[:, 0])
            if signed <= 0:
                raise ValueError(f"Reversed UV1 on {mesh.name} face {face.index}")
            area += float(signed)
            reserved += (w + 2 * pad) * (h + 2 * pad)
            cursor += 1
        layer = mesh.uv_layers.new(name="AO", do_init=False)
        layer.uv.foreach_set("vector", uv.ravel())
        mesh.uv_layers.active_index = 0
        mesh.uv_layers[0].active_render = True
        mesh.update()
    return dict(
        size_px=size,
        padding_px=pad,
        faces=len(blocks),
        pixels_per_meter=low,
        occupied_fraction=round(area / size**2, 4),
        padded_fraction=round(reserved / size**2, 4),
    )


def check_charts(meshes, size, pad):
    """Reconstruct padded bounds from the stored UVs. Each flat face has one chart here."""
    claimed = np.zeros((size, size), dtype=bool)
    count = 0
    for mesh in meshes:
        layers = mesh.uv_layers
        if [u.name for u in layers] != ["UVMap", "AO"] or not layers[0].active_render:
            raise ValueError("Expected active UV0 and AO on UV1 on " + mesh.name)
        uv = np.empty(len(mesh.loops) * 2, "f")
        layers[1].uv.foreach_get("vector", uv)
        coords = uv.reshape(-1, 2) * size
        if not np.isfinite(coords).all():
            raise ValueError("Invalid UV1 on " + mesh.name)
        for face in mesh.polygons:
            pts = coords[face.loop_start : face.loop_start + face.loop_total].astype("d")
            x, y = np.floor(pts.min(axis=0)).astype(int) - pad
            right, top = np.ceil(pts.max(axis=0)).astype(int) + pad
            region = claimed[y:top, x:right]
            nxt = np.roll(pts, -1, axis=0)
            area = 0.5 * (pts[:, 0] @ nxt[:, 1] - pts[:, 1] @ nxt[:, 0])
            if area <= 0 or x < 0 or y < 0 or right > size or top > size or region.any():
                raise ValueError(
                    f"Check AO chart, winding and padding on {mesh.name} face {face.index}"
                )
            region[:] = True
            count += 1
    return count
