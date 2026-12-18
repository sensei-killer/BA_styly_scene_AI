"""Low-poly modeling helpers. Geometry uses +Z up and -Y as the front."""
import math
import bpy
from mathutils import Vector
import paint

TAU = math.tau
IVORY, PALE, EDGE, INK = "fffdf5", "e0e9f6", "94a7bf", "33496a"
METAL, DARK, MINT, BLUE, RED = "596d90", "243349", "40c8b6", "398bd6", "e45e50"
GOLD, WOOD, SKY = "f5b55c", "cd8b65", "60c4ef"


def layer(name, parent=None):
    collection = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(collection)
    return collection


def instance(group, name, data, xyz, yaw=0, scale=1):
    obj = bpy.data.objects.new(name, data)
    if obj.name != name:
        raise ValueError("Duplicate or truncated ID: " + name)
    group.objects.link(obj)
    obj.location = xyz
    obj.rotation_euler.z = yaw
    obj.scale = (scale,) * 3
    return obj


def image_material(name, file):
    image = bpy.data.images.load(str(file))
    image.pack()
    image.filepath_raw = "//Textures/" + file.name
    mat = bpy.data.materials.new(name)
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    tex = nodes.new("ShaderNodeTexImage")
    tex.name = "Base Color"
    tex.image = image
    tex.location = (-350, 260)
    shader = nodes["Principled BSDF"]
    links.new(tex.outputs["Color"], shader.inputs["Base Color"])
    shader.inputs["Roughness"].default_value = 0.82
    shader.inputs["Specular IOR Level"].default_value = 0.12
    return mat


class Mesh:
    """A named prototype can have many object instances. Boxes start at z."""

    def __init__(self):
        self.points, self.faces, self.uvs, self.normals = [], [], [], []

    def face(self, coords, color, normals=None, uvs=None):
        pts = [Vector(p) for p in coords]
        n = len(pts)
        if normals is None:
            normal = (pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized()
            if normal.length < 0.99:
                raise ValueError(f"Collapsed face {coords}")
            normals = [normal] * n
        start = len(self.points)
        self.points.extend(pts)
        self.faces.append(tuple(range(start, start + n)))
        self.normals.extend(normals)
        if uvs is None:
            if n == 4:
                xy = [(0, 0), (1, 0), (1, 1), (0, 1)]
            else:
                xy = [
                    (0.5 + 0.49 * math.cos(TAU * j / n), 0.5 + 0.49 * math.sin(TAU * j / n))
                    for j in range(n)
                ]
            uvs = [paint.uv(color, u, v) for u, v in xy]
        self.uvs.extend(uvs)

    def panel(self, x, y, z, w, h, paint_key):
        self.face(
            [(x - w / 2, y, z), (x + w / 2, y, z), (x + w / 2, y, z + h), (x - w / 2, y, z + h)],
            paint_key,
        )

    def box(
        self,
        x,
        y,
        z,
        w,
        d,
        h,
        color,
        front=None,
        top=None,
        bottom=True,
        sides=None,
        repeat=(1, 1),
        side_repeat=None,
    ):
        """Use side indices 0, 1, 2, 3 for -Y, +X, +Y, -X. Keep writing upright on every side."""
        p = [
            (x - w / 2, y - d / 2, z),
            (x + w / 2, y - d / 2, z),
            (x + w / 2, y + d / 2, z),
            (x - w / 2, y + d / 2, z),
        ]
        q = [(a, b, z + h) for a, b, _ in p]
        for i in range(4):
            j = (i + 1) % 4
            key = (sides or {}).get(i, front if i == 0 and front else color)
            count = (side_repeat or {}).get(i, 1)
            for k in range(count):

                def along(a, b, step):
                    return tuple(u + (v - u) * step / count for u, v in zip(a, b))

                self.face(
                    [
                        along(p[i], p[j], k),
                        along(p[i], p[j], k + 1),
                        along(q[i], q[j], k + 1),
                        along(q[i], q[j], k),
                    ],
                    key,
                )
        cols, rows = repeat
        if repeat == (1, 1):
            self.face(q, top or color)
        else:
            for row in range(rows):
                for col in range(cols):
                    self.face(
                        [
                            (
                                x + w * ((col + u) / cols - 0.5),
                                y + d * ((row + v) / rows - 0.5),
                                z + h,
                            )
                            for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))
                        ],
                        top or color,
                    )
        if bottom:
            self.face(p[::-1], color)

    def rod(
        self, a, b, radius, color, sides=8, end_radius=None, caps=True, base=True, cap_color=None
    ):
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        u = axis.orthogonal().normalized()
        v = axis.cross(u)
        end_radius = radius if end_radius is None else end_radius
        circle = [
            u * math.cos(TAU * i / sides) + v * math.sin(TAU * i / sides) for i in range(sides)
        ]
        pn = [a + radius * d for d in circle]
        qn = [b + end_radius * d for d in circle]
        slope = (radius - end_radius) / (b - a).length
        ns = [(d + slope * axis).normalized() for d in circle]
        for i in range(sides):
            j = (i + 1) % sides
            uv = [paint.uv(color, (i + u) / sides, v) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))]
            self.face([pn[i], pn[j], qn[j], qn[i]], color, [ns[i], ns[j], ns[j], ns[i]], uv)
        if caps and base:
            self.face(pn[::-1], cap_color or color)
        if caps:
            self.face(qn, cap_color or color)

    def pole(self, x, y, z, r, h, color, n=8, end=None):
        self.rod((x, y, z), (x, y, z + h), r, color, n, end)

    def make(self, name, material="M_Quay"):
        me = bpy.data.meshes.new("SM_" + name)
        if me.name != "SM_" + name:
            raise ValueError("Duplicate prototype " + name)
        me.from_pydata([tuple(p) for p in self.points], [], self.faces, shade_flat=False)
        me.materials.append(bpy.data.materials[material])
        layer0 = me.uv_layers.new(name="UVMap")
        layer0.uv.foreach_set("vector", [x for uv in self.uvs for x in uv])
        me.update()
        me.normals_split_custom_set(self.normals)
        me.update()
        return me
