"""Bake ambient visibility into a separate UV set in a disposable Cycles scene."""
from contextlib import contextmanager
import json
import bpy
import numpy as np
from mathutils import Matrix
from ao_layout import unwrap
from paint import png

# The road and its applied paint are on different pages. Paint receives occlusion,
# but a stripe a few millimeters above the pavement must never block the road.
PAGES = {
    "Fronts": (2048, ("Shop_Soda", "Shop_Post", "Shop_Cafe", "Shop_Mint", "Road")),
    "Street": (2048, ("Sidewalk", "Curb", "Crossing", "Pier", "Beacon")),
    "Fixtures": (
        1024,
        ("SodaMachine", "BusStop", "Streetlight", "Bench", "MenuBoard", "Planter", "Sailboat"),
    ),
    "Van": (1024, ("DeliveryVan",)),
}
SITE = ("Fronts", "Street")
SAMPLES = 64
PASSES = 2
FLOOR = 0.10
POWER = 1.62
FAR_WEIGHT = 0.42
FIXED = {"Bench", "BusStop", "Streetlight", "SodaMachine", "Planter"}
STATIC = ({name for page in SITE for name in PAGES[page][1]} - {"Crossing"}) | FIXED
REACH = {
    "Fronts": (0.36, 1.45),
    "Street": (0.32, 1.35),
    "Fixtures": (0.095, 0.46),
    "Van": (0.14, 0.62),
}


def gather(group):
    """Group instances by exact prototype ID. A missing declaration never becomes a caster."""
    by_name = {}
    for obj in group.all_objects:
        if obj.type == "MESH":
            by_name.setdefault(obj.data.name.removeprefix("SM_"), []).append(obj)
    for name, objects in by_name.items():
        objects.sort(key=lambda o: o.name)
        if any(o.data is not objects[0].data for o in objects):
            raise ValueError("Duplicate prototype IDs at " + name)
    for page, (_, names) in PAGES.items():
        for name in names:
            if name not in by_name or (page in SITE and len(by_name[name]) != 1):
                raise ValueError("Check instance count for " + name)
    return by_name


def geometry(scene, label, parts, uv=False):
    """One temporary mesh per role keeps original collections and material slots intact."""
    verts, faces, coords = [], [], []
    for source, transform in parts:
        mesh = source.data
        offset = len(verts)
        verts.extend(transform @ v.co for v in mesh.vertices)
        faces.extend(tuple(offset + k for k in f.vertices) for f in mesh.polygons)
        if uv:
            arr = np.empty(len(mesh.loops) * 2, "f")
            mesh.uv_layers["AO"].uv.foreach_get("vector", arr)
            coords.append(arr)
    obj = proxy_mesh(scene, label, verts, faces)
    mesh = obj.data
    if uv:
        layer = mesh.uv_layers.new(name="AO", do_init=False)
        layer.uv.foreach_set("vector", np.concatenate(coords))
    mesh.update()
    return obj


def proxy_mesh(scene, name, points, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    return obj


def support_planes(scene, targets):
    """Fixed feet rest on a generic plane, without borrowing an adjacent prop's shadow."""
    points, faces, ids = [], [], []
    for o, matrix in targets:
        if o.data.name.removeprefix("SM_") not in FIXED:
            continue
        ids.append(o.data.name)
        x, y, z = matrix.translation
        j = len(points)
        points.extend((x + u, y + v, z - 0.002) for u, v in ((-2, -2), (2, -2), (2, 2), (-2, 2)))
        faces.append(tuple(range(j, j + 4)))
    if ids:
        proxy_mesh(scene, "FootSupport", points, faces)
    return ids


def trunks(scene, instances):
    """Use the actual trunk sides at grade. Leave branches and leaves out of the ground bake."""
    points, faces, ids = [], [], []
    for k in ("StreetTree_00", "StreetTree_01"):
        for obj in instances[k]:
            ids.append(obj.name)
            me = obj.data
            sides = [
                f
                for f in me.polygons
                if f.loop_total == 4 and min(me.vertices[i].co.z for i in f.vertices) < 0.001
            ]
            if len(sides) != 7:
                raise ValueError("Check the tree trunk on " + obj.name)
            for f in sides:
                j = len(points)
                points.extend(obj.matrix_world @ me.vertices[i].co for i in f.vertices)
                faces.append(tuple(range(j, j + 4)))
    proxy_mesh(scene, "Trunks", points, faces)
    return sorted(ids)


@contextmanager
def isolated(size):
    """Only the explicitly linked geometry exists for the ray trace. Never toggle user objects."""
    window = bpy.context.window
    original = window.scene
    scene = bpy.data.scenes.new("BakeOnly")
    material = bpy.data.materials.new("Visibility")
    image = bpy.data.images.new(
        "BakeTarget", width=size, height=size, alpha=True, float_buffer=True
    )
    try:
        window.scene = scene
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = PASSES
        scene.cycles.use_adaptive_sampling = False
        scene.cycles.use_denoising = False
        image.colorspace_settings.name = "Non-Color"
        yield scene, material, image
    finally:
        window.scene = original
        for obj in list(scene.objects):
            mesh = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.meshes.remove(mesh)
        bpy.data.scenes.remove(scene)
        bpy.data.materials.remove(material)
        bpy.data.images.remove(image)


def visibility(material, image, radii):
    """Two finite cosine hemispheres. Emission transports only their scalar result."""
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    emit = nodes.new("ShaderNodeEmission")
    output = nodes.new("ShaderNodeOutputMaterial")
    links.new(emit.outputs[0], output.inputs["Surface"])
    mix = nodes.new("ShaderNodeMixRGB")
    mix.inputs[0].default_value = FAR_WEIGHT
    for i, radius in enumerate(radii):
        node = nodes.new("ShaderNodeAmbientOcclusion")
        node.samples = SAMPLES
        node.inputs["Distance"].default_value = radius
        links.new(node.outputs["AO"], mix.inputs[i + 1])
    links.new(mix.outputs[0], emit.inputs["Color"])
    target = nodes.new("ShaderNodeTexImage")
    target.image = image
    target.select = True
    nodes.active = target


def filter_mask(rgba):
    """Smooth sampling noise within the bleed and retain white in unused space."""
    weight = rgba[:, :, 3].copy()
    values = rgba[:, :, 0] * weight
    if not np.isfinite(rgba).all() or not weight.any():
        raise RuntimeError("Missing AO pixels")
    for axis in (0, 1):
        for field in (values, weight):
            line = np.swapaxes(field, 0, axis)
            line[1:-1] = (line[:-2] + 2 * line[1:-1] + line[2:]) * 0.25
    mask = rgba[:, :, 3] > 0
    values[mask] /= weight[mask]
    values[~mask] = 1
    values = np.clip(values, 0, 1)
    # Deepen sheltered joints. Preserve white on open planes and a readable floor in pockets.
    return FLOOR + (1 - FLOOR) * values**POWER


def trace(page, instances, report):
    size, names = PAGES[page]
    world = page in SITE
    if world:
        targets = [(instances[k][0], instances[k][0].matrix_world.copy()) for k in names]
        extra = [
            (o, o.matrix_world.copy()) for k in sorted(STATIC - set(names)) for o in instances[k]
        ]
    else:
        # Shared prototypes use their own coordinates. Separation exceeds both ray lengths.
        targets = [
            (instances[k][0], Matrix.Translation((12 * i, 0, 0))) for i, k in enumerate(names)
        ]
        extra = []
    report.update(
        mode="site" if world else "self",
        receivers=[o.data.name for o, _ in targets],
        contributors=sorted(o.name for o, _ in targets + extra),
        radii_m=list(REACH[page]),
        samples_per_radius=SAMPLES * PASSES,
    )
    with isolated(size) as (scene, mat, image):
        target = geometry(scene, "Receivers", targets, True)
        if extra:
            geometry(scene, "Blockers", extra)
        if world:
            report["trunks_only"] = trunks(scene, instances)
        elif page == "Fixtures":
            report["support_planes"] = support_planes(scene, targets)
        visibility(mat, image, REACH[page])
        target.data.materials.append(mat)
        bpy.context.view_layer.update()
        bpy.context.view_layer.objects.active = target
        target.select_set(True)
        if not bpy.ops.object.bake.poll():
            raise RuntimeError("The AO receiver is not active")
        result = bpy.ops.object.bake(
            type="EMIT",
            margin=report["padding_px"],
            margin_type="EXTEND",
            use_clear=True,
            use_selected_to_active=False,
            target="IMAGE_TEXTURES",
        )
        if result != {"FINISHED"}:
            raise RuntimeError("Failed to bake " + page)
        data = np.empty(size * size * 4, dtype="f")
        image.pixels.foreach_get(data)
        return filter_mask(data.reshape(size, size, 4))


def attach(material, mask, strength):
    """Keep the original all-engines export output and a distinct EEVEE preview."""
    graph = material.node_tree
    nodes, links = graph.nodes, graph.links
    tex = nodes.new("ShaderNodeTexImage")
    tex.name = "AO linear"
    tex.image = mask
    tex.location = (-350, -130)
    uv = nodes.new("ShaderNodeUVMap")
    uv.uv_map = "AO"
    uv.location = (-590, -130)
    links.new(uv.outputs["UV"], tex.inputs["Vector"])
    mul = nodes.new("ShaderNodeMixRGB")
    mul.blend_type = "MULTIPLY"
    mul.name = "AO Strength"
    mul.label = "AO Strength"
    mul.inputs[0].default_value = strength
    mul.location = (0, -120)
    links.new(nodes["Base Color"].outputs["Color"], mul.inputs[1])
    links.new(tex.outputs["Color"], mul.inputs[2])
    shader = nodes.new("ShaderNodeBsdfPrincipled")
    shader.location = (272, -120)
    shader.inputs["Roughness"].default_value = 0.82
    shader.inputs["Specular IOR Level"].default_value = 0.12
    links.new(mul.outputs[0], shader.inputs["Base Color"])
    output = nodes.new("ShaderNodeOutputMaterial")
    output.target = "EEVEE"
    output.location = (600, -100)
    links.new(shader.outputs[0], output.inputs["Surface"])
    nodes.active = nodes["Base Color"]


def input_source(node, slot):
    incoming = node.inputs[slot].links
    if len(incoming) != 1 or incoming[0].is_muted:
        raise ValueError(f"Missing connection to {node.name} / {slot}")
    return incoming[0].from_node


def check_pages(group, manifest):
    """Check sampled data, material routing and the stored padded charts on the sample."""
    from ao_layout import check_charts

    instances = gather(group)
    mapping = {}
    expected = {"AO_" + p + ".png" for p in PAGES}
    if set(manifest["pages"]) != expected:
        raise ValueError("AO manifest does not match this build")
    for page, (size, names) in PAGES.items():
        file = "AO_" + page + ".png"
        report = manifest["pages"][file]
        image = bpy.data.images[file]
        if (
            not image.packed_file
            or list(image.size) != [size, size]
            or image.colorspace_settings.name != "Non-Color"
        ):
            raise ValueError("Check image size, packing and color space on " + file)
        values = np.empty(size * size * 4, "f")
        image.pixels.foreach_get(values)
        values = values.reshape(-1, 4)
        if (
            not np.isfinite(values).all()
            or np.ptp(values[:, 0]) < 0.1
            or not np.array_equal(values[:, 0], values[:, 1])
            or not np.array_equal(values[:, 0], values[:, 2])
        ):
            raise ValueError("Expected a nonconstant grayscale mask on " + file)
        del values
        meshes = [instances[k][0].data for k in names]
        if (
            report["receivers"] != [m.name for m in meshes]
            or report["size_px"] != size
            or report["padding_px"] != size // 256
            or check_charts(meshes, size, report["padding_px"]) != report["faces"]
        ):
            raise ValueError("Receiver or chart list changed on " + file)
        if page in SITE and any(o.name in report["contributors"] for o in instances["DeliveryVan"]):
            raise ValueError("Van participated in a site bake")
        if page == "Van" and (
            report["contributors"] != [instances["DeliveryVan"][0].name]
            or report.get("support_planes")
        ):
            raise ValueError("Keep the van on an isolated page")
        mats = {m.materials[0] for m in meshes}
        if sorted(m.name for m in mats) != report["materials"]:
            raise ValueError("Material list changed on " + file)
        for mat in mats:
            nodes = mat.node_tree.nodes
            outputs = {target: mat.node_tree.get_output_node(target) for target in ("ALL", "EEVEE")}
            if any(not node or node.target != target for target, node in outputs.items()):
                raise ValueError("Missing separate preview or export output on " + mat.name)
            base = input_source(input_source(outputs["ALL"], "Surface"), "Base Color")
            preview = input_source(input_source(outputs["EEVEE"], "Surface"), "Base Color")
            tex = nodes["AO linear"]
            uv = input_source(tex, "Vector")
            if (
                base != nodes["Base Color"]
                or base.image.colorspace_settings.name != "sRGB"
                or preview != nodes["AO Strength"]
                or preview.blend_type != "MULTIPLY"
                or preview.inputs[0].is_linked
                or abs(preview.inputs[0].default_value - manifest["preview_strength"]) > 1e-6
                or input_source(preview, 1) != base
                or input_source(preview, 2) != tex
                or tex.image != image
                or uv.type != "UVMAP"
                or uv.uv_map != "AO"
                or any(n.mute for n in (base, tex, uv, preview))
            ):
                raise ValueError("Check preview and export paths on " + mat.name)
            mapping[mat.name] = file
    return mapping


def bake(group, folder, strength=0.94):
    bpy.context.view_layer.update()
    instances = gather(group)
    if not 0 <= strength <= 1:
        raise ValueError("Preview strength must be in [0,1]")
    manifest = {
        "preview_strength": strength,
        "floor": FLOOR,
        "exponent": POWER,
        "far_weight": FAR_WEIGHT,
        "pages": {},
    }
    for page, (size, names) in PAGES.items():
        meshes = {k: instances[k][0].data for k in names}
        report = unwrap(meshes, size)
        print("Baking", page, report, flush=True)
        ao = trace(page, instances, report)
        dest = folder / ("AO_" + page + ".png")
        png(dest, np.repeat(np.rint(ao[::-1] * 255).astype("uint8")[..., None], 3, axis=2))
        mask = bpy.data.images.load(str(dest))
        mask.colorspace_settings.name = "Non-Color"
        mask.pack()
        mask.filepath_raw = "//Textures/" + dest.name
        mats = {}
        for mesh in meshes.values():
            base = mesh.materials[0]
            if base not in mats:
                mat = base if base.name == "M_Asphalt" else base.copy()
                if mat is not base:
                    mat.name = base.name + "_" + page
                attach(mat, mask, strength)
                mats[base] = mat
            mesh.materials[0] = mats[base]
        report["materials"] = sorted(m.name for m in mats.values())
        manifest["pages"][dest.name] = report
        print(
            "Baked",
            dest.name,
            "min/mean/max",
            *[round(float(v), 3) for v in (ao.min(), ao.mean(), ao.max())],
            flush=True,
        )
    check_pages(group, manifest)
    (folder.parent / "ao.json").write_text(json.dumps(manifest, indent=2) + "\n", "utf-8")
    return manifest
