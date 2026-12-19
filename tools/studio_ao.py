"""Isolated UV1 AO previews using the original example's Cycles visibility shader."""
import math
from pathlib import Path
import re
import sys

import bpy
from mathutils import Matrix
import numpy as np

from evidence import digest
from sections import candidates, classify, normal
from studio_scene import object_named, require_plain, rules

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "example"))
from occlusion import isolated, visibility, FAR_WEIGHT, FLOOR, POWER
from paint import png

TRAFFIC = re.compile(
    r"(?:^|[_ .-])(?:car|van|bus|cab|taxi|truck|vehicle|scooter|bicycle|motorcycle)(?:$|[_ .-])",
    re.I,
)


def mobile(o, named):
    if o.name in named:
        return True
    return rules(o).get("mobile", bool(TRAFFIC.search(o.name) or TRAFFIC.search(o.data.name)))


def validate_uv(me, name):
    if len(me.uv_layers) < 2 or not me.uv_layers[0].active_render or me.uv_layers[1].name != name:
        raise ValueError("An active base UV0 and a separate named UV1 are required")
    uv = me.uv_layers[1].uv
    faces = [tuple((*uv[i].vector, 0.0) for i in tri.loops) for tri in me.loop_triangles]
    if not faces or any(not (0 <= v <= 1) for t in faces for p in t for v in p):
        raise ValueError("Expected UV1 triangles inside the page")
    normals = [normal(t) for t in faces]
    for i, j in candidates(faces, [0] * len(faces), "all", 0):
        if classify(faces[i], faces[j], normals[i], normals[j], 1e-9, 1e-11):
            raise ValueError("UV1 triangles overlap: " + str((i, j)))


def proxy(scene, o, scale, mat=None):
    if not o.data.polygons:
        raise ValueError("No occlusion geometry on " + o.name)
    # Duplicate mesh data to preserve corner normals and avoid modifying linked users.
    me = o.data.copy()
    p = bpy.data.objects.new("Bake_" + o.name, me)
    scene.collection.objects.link(p)
    p.matrix_world = Matrix.Scale(scale, 4) @ o.matrix_world
    me.materials.clear()
    if mat:
        me.materials.append(mat)
        for f in me.polygons:
            f.material_index = 0
        me.uv_layers.active_index = 1
        me.uv_layers[1].active_render = True
    return p


def bake(r):
    target = require_plain(object_named(r["object"]))
    scale = bpy.context.scene.unit_settings.scale_length
    name = r.get("uv", "AO")
    validate_uv(target.data, name)
    size = r.get("size", 512)
    radius = r.get("radius_m", 1.2)
    samples = r.get("samples", 32)
    power = r.get("power", POWER)
    margin = r.get("margin", 2)
    if margin * 2 >= size:
        raise ValueError("Use a smaller bleed for this page")
    solo = r.get("self_only", False) or mobile(target, r.get("mobile", []))
    static, excluded = [], []
    for key in r["casters"]:
        o = object_named(key)
        if mobile(o, r.get("mobile", [])) or solo:
            excluded.append(key)
        else:
            static.append(require_plain(o))
    radii = [radius * 0.25, radius]
    passes = math.ceil(samples / 128)
    with isolated(size) as (scene, mat, img):
        scene.cycles.samples = passes
        obj = proxy(scene, target, scale, mat)
        for o in static:
            proxy(scene, o, scale)
        visibility(mat, img, radii)
        for n in mat.node_tree.nodes:
            if n.type == "AMBIENT_OCCLUSION":
                n.samples = math.ceil(samples / passes)
        bpy.context.view_layer.update()
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        result = bpy.ops.object.bake(
            type="EMIT",
            margin=margin,
            margin_type="EXTEND",
            use_clear=True,
            use_selected_to_active=False,
            uv_layer=name,
            target="IMAGE_TEXTURES",
        )
        if result != {"FINISHED"}:
            raise RuntimeError("Cycles failed to bake ambient visibility")
        raw = np.empty(size * size * 4, np.float32)
        img.pixels.foreach_get(raw)
        view = raw.reshape(size, size, 4)
        valid = view[:, :, 3] > 0
        if not valid.any() or not np.isfinite(view).all():
            raise ValueError("AO page contains no valid texels")
        mask = np.ones((size, size), np.float32)
        mask[valid] = FLOOR + (1 - FLOOR) * view[:, :, 0][valid].clip(0, 1) ** power
    dest = Path(r["out"]) / "Visibility.png"
    expected = np.rint(mask * 255).astype(np.uint8)
    png(dest, np.repeat(expected[::-1, :, None], 3, axis=2))
    image = bpy.data.images.load(str(dest), check_existing=False)
    image.colorspace_settings.name = "Non-Color"
    readback = np.empty(size * size * 4, np.float32)
    image.pixels.foreach_get(readback)
    actual = np.rint(readback.reshape(size, size, 4)[:, :, :3] * 255).astype(np.uint8)
    if not np.all(actual == expected[:, :, None]):
        raise RuntimeError("Linear AO values changed on PNG readback")
    data = dict(
        image=str(dest),
        sha256=digest(dest),
        uv=name,
        size=size,
        receiver=target.name,
        self_only=solo,
        casters=[o.name for o in static],
        excluded=excluded,
        coverage_with_bleed=int(valid.sum()),
        margin=margin,
        linear=True,
        min=float(mask[valid].min()),
        mean=float(mask[valid].mean()),
        max=float(mask[valid].max()),
        radii_m=radii,
        power=power,
        far_weight=FAR_WEIGHT,
        floor=FLOOR,
        samples_per_radius=math.ceil(samples / passes) * passes,
        readback=True,
    )
    return dict(
        status="ok",
        code="AO_BAKED",
        data=data,
        next="Inspect the mask as Non-Color. This is one receiver. Do not replace a shared atlas with a partial page.",
    )
