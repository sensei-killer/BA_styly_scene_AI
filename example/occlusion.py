"""Small CPU example for a quad-only prop. Not a general atlas packer."""
import math
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from paint import png


def bake(mesh, folder):
    # All instances use this prototype in isolation. No adjacent vehicle or sun.
    tree = BVHTree.FromPolygons(
        [p.co for p in mesh.vertices], [f.vertices[:] for f in mesh.polygons]
    )
    size = 512
    cols = math.ceil(math.sqrt(len(mesh.polygons)))
    side = size // cols
    pad = 5
    steps = side - pad * 2
    if steps < 6 or not all(len(f.vertices) == 4 for f in mesh.polygons):
        raise ValueError("This teaching baker expects a small quad-only mesh")
    data = np.ones((size, size), np.float32)
    ao = mesh.uv_layers.new(name="AO", do_init=False)
    coords = []
    samples = 32
    radius = 0.34
    for i, f in enumerate(mesh.polygons):
        x = (i % cols) * side + pad
        y = (i // cols) * side + pad
        coords.extend(
            [
                (x / size, y / size),
                ((x + steps) / size, y / size),
                ((x + steps) / size, (y + steps) / size),
                (x / size, (y + steps) / size),
            ]
        )
        a, b, c, d = [mesh.vertices[k].co for k in f.vertices]
        normal = f.normal.normalized()
        u = (b - a).normalized()
        v = normal.cross(u)
        rays = []
        for n in range(samples):
            r = math.sqrt((n + 0.5) / samples)
            phi = n * 2.39996323
            rays.append((u * math.cos(phi) + v * math.sin(phi)) * r + normal * math.sqrt(1 - r * r))
        # Use one 16 x 16 integration grid per chart. Extend the edge into padding.
        count = 16
        patch = np.empty((count, count))
        for j in range(count):
            t = (j + 0.5) / count
            for k in range(count):
                origin = a.lerp(d, t).lerp(b.lerp(c, t), (k + 0.5) / count) + normal * 0.0004
                value = 0.0
                for ray in rays:
                    dist = tree.ray_cast(origin, ray, radius)[3]
                    value += 1.0 if dist is None else min(1, dist / radius)
                patch[j, k] = value / samples
        q = np.clip(((np.arange(side) - pad + 0.5) * count / steps).astype(int), 0, count - 1)
        data[y - pad : y - pad + side, x - pad : x - pad + side] = patch[np.ix_(q, q)]
    ao.uv.foreach_set("vector", [num for pair in coords for num in pair])
    mesh.uv_layers.active_index = 0
    mesh.uv_layers[0].active_render = True
    target = folder / "AO_Soda.png"
    png(target, np.repeat(np.rint(data[::-1] * 255).astype("uint8")[..., None], 3, axis=2))
    material = mesh.materials[0].copy()
    mesh.materials[0] = material
    material.name = "M_Quay_SodaAO"
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    occ = nodes.new("ShaderNodeTexImage")
    occ.name = "AO linear"
    occ.image = bpy.data.images.load(str(target))
    occ.image.colorspace_settings.name = "Non-Color"
    occ.image.pack()
    occ.image.filepath_raw = "//Textures/" + target.name
    occ.location = (-350, -140)
    uv = nodes.new("ShaderNodeUVMap")
    uv.uv_map = "AO"
    uv.location = (-590, -140)
    links.new(uv.outputs["UV"], occ.inputs["Vector"])
    # Leave the default export graph clean. Only the EEVEE preview applies AO.
    preview = nodes.new("ShaderNodeOutputMaterial")
    preview.target = "EEVEE"
    preview.location = (646, -120)
    shader = nodes.new("ShaderNodeBsdfPrincipled")
    shader.location = (320, -155)
    mul = nodes.new("ShaderNodeMixRGB")
    mul.blend_type = "MULTIPLY"
    mul.inputs[0].default_value = 0.46
    mul.location = (31, -144)
    links.new(nodes["Base Color"].outputs["Color"], mul.inputs[1])
    links.new(occ.outputs["Color"], mul.inputs[2])
    links.new(mul.outputs[0], shader.inputs["Base Color"])
    links.new(shader.outputs[0], preview.inputs["Surface"])
    nodes.active = nodes["Base Color"]
