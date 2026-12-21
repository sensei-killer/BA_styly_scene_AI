"""Build a solar halo from native Blender World nodes. No image files required."""
import bpy
import math


def local(u, v):
    v = -v
    return (
        round(0.669130606 * u - 0.743144825 * v, 6),
        round(0.743144825 * u + 0.669130606 * v, 6),
    )


FAMILIES = [
    ("Sanctum", (0.0, 0.0), 1.0, 1.0, "Full"),
    ("Eastern Companion", local(1.10, -0.335), 0.493, 0.72, "Full"),
    ("West Arc", local(-1.235, 0.035), 0.522, 0.62, "Double"),
    ("North Satellite", local(-0.98, 0.986), 0.457, 0.58, "Full"),
    ("High Meridian", local(0.773, 1.466), 0.361, 0.41, "Double"),
    ("Glancing Arc", local(-1.106, -0.94), 0.394, 0.46, "Single"),
    ("Outer Drift", local(1.924, 0.589), 0.47, 0.36, "Double"),
    ("Little Moon", local(0.853, 0.095), 0.098, 0.48, "Single"),
    ("Polar Echo", local(0.2, -1.065), 0.197, 0.39, "Single"),
    ("Western Echo", local(-0.983, 0.454), 0.13, 0.36, "Single"),
    ("Crown Echo", local(-0.912, 1.347), 0.219, 0.36, "Double"),
]
# Each belt is drawn in the nearest sector about its own slowly turning eccentric pivot.
# The largest arc fits inside its sector. Neighboring rings never pop at the wrap.
PERIOD = 1440
BELTS = [
    ("Inner sky", 5, 2.47, 1.085, 0.69, 17.0, (-0.201, 0.124), 0.145, "Nested"),
    ("Island sky", 7, 3.71, 1.24, 0.63, 38.0, (0.36, -0.215), 0.128, "Double"),
    ("Sea sky", 6, 6.06, 2.29, 0.71, 4.0, (0.57, 0.55), 0.146, "Nested"),
    ("Horizon sky", 8, 9.73, 2.88, 0.71, 13.0, (-0.75, -0.48), 0.095, "Double"),
]
PATHS = [
    ("Aureole", 2.198, 1.16, 0.60, (0.09, 0.225)),
    ("Equatorial", 4.568, 1.29, 0.66, (-0.517, 0.237)),
    ("Meridian", 7.936, 1.17, 0.62, (0.804, -0.33)),
]
# Width is a multiplier for a constant angular nib. Position depends only on world space.
PROFILES = {
    "Full": [
        (0.265, 0.64),
        (0.293, 0.74),
        (0.3025, 0.82),
        (0.446, 0.85),
        (0.485, 0.96),
        (1.0, 1.21),
    ],
    "Double": [(0.926, 0.79), (1.0, 0.98)],
    "Nested": [(0.291, 0.72), (0.452, 0.79), (0.481, 0.94), (1.0, 1.04)],
    "Single": [(1.0, 0.73)],
}


def polar(r, a):
    a = math.radians(a)
    return local(r * math.cos(a), r * math.sin(a))


# Marker type, track, bearing in the plane, radius, line weight.
MARKERS = [
    ("Ring", 0.485, 112.5, 0.0178, 0.96),
    ("Dot", 0.485, 107.3, 0.0064, 1.0),
    ("Dot", 0.293, 160.0, 0.00675, 1.0),
    ("Dot", 0.293, 340.0, 0.0079, 1.0),
    ("Ring", 1.0, 247.5, 0.033, 1.12),
    ("Dot", 1.0, 251.6, 0.0061, 1.0),
    ("Ring", 1.0, 43.0, 0.0194, 0.87),
    ("Dot", 1.0, 46.0, 0.0048, 1.0),
    ("Ring", 1.0, 166.0, 0.0095, 0.91),
]
VALUES = {
    "Altitude": 154.0,
    "Radius": 148.0,
    "Orientation": 0.0,
    "Line Weight": 0.76,
    "Main Rings": 0.76,
    "Satellite Rings": 0.75,
    "Sky Orbits": 0.955,
    "Long Arcs": 0.88,
    "Marker Gain": 1.16,
    "Turns": 1.0,
    "Phase Offset": 0.0,
    "Pillar": 0.40,
    "Starlight": 0.096,
    "Crown Glint": 0.56,
    "Cloud Cover": 0.9,
    "Daylight": (0.32, 1.25, 1.22, 1.0),
    "Flare Tint": (1.85, 1.05, 1.5, 1.0),
}


def socket(t, name, kind, io, value=None, bounds=None, desc=""):
    q = t.interface.new_socket(name=name, in_out=io, socket_type="NodeSocket" + kind)
    if value is not None:
        q.default_value = value
    if bounds and hasattr(q, "min_value"):
        q.min_value, q.max_value = bounds
    if desc:
        q.description = desc
    return q


def wire(t, v, port):
    if isinstance(v, bpy.types.NodeSocket):
        t.links.new(v, port)
    else:
        port.default_value = v


def node(t, typ, name):
    n = t.nodes.new("ShaderNode" + typ if not typ.startswith("Node") else typ)
    n.label = n.name = name
    return n


def arrange(t, last, span=214, gap=190):
    # Topological layers. Keep exclusive inputs adjacent to their consumers.
    seen = {}
    order = []

    def visit(n, depth):
        if n not in seen:
            order.append(n)
        if seen.get(n, -1) >= depth:
            return
        seen[n] = depth
        for i in n.inputs:
            for l in i.links:
                visit(l.from_node, depth + 1)

    visit(last, 0)
    ys = {}
    for n in order:
        col = seen[n]
        yy = ys.get(col, 0.0)
        n.location = (-span * col, yy)
        n.width = span - 32
        if n.type in {"MATH", "VECT_MATH"}:
            n.hide = True
        ys[col] = yy - (
            78
            if n.hide
            else max(
                gap,
                110
                + sum(
                    26
                    + (
                        57
                        if i.type == "VECTOR" and not i.is_linked and not i.hide_value
                        else 0
                    )
                    for i in n.inputs
                    if i.enabled
                ),
            )
        )
    for n in order:
        n.location.y -= ys[seen[n]] * 0.5


def val(x):
    return isinstance(x, bpy.types.NodeSocket)


class Graph:
    def __init__(self, name, ins, outs):
        self.t = t = bpy.data.node_groups.new("SKY | " + name, "ShaderNodeTree")
        self.t.color_tag = "CONVERTER"
        for n in outs:
            socket(t, n, outs[n], "OUTPUT")
        for n, kind in ins.items():
            if type(kind) == str:
                socket(t, n, kind, "INPUT")
            else:
                socket(t, n, kind[0], "INPUT", *kind[1:])
        self.begin = node(t, "NodeGroupInput", "Parameters")
        self.end = node(t, "NodeGroupOutput", "Result")
        self.inp = self.begin.outputs

    def done(self, *outputs, span=214):
        for i, v in enumerate(outputs):
            wire(self.t, v, self.end.inputs[i])
        arrange(self.t, self.end, span)
        return self.t

    def sub(self, t, name, *args):
        n = node(self.t, "Group", name)
        n.node_tree = t
        for i, v in enumerate(args):
            wire(self.t, v, n.inputs[i])
        return n.outputs

    def math(self, op, *args, label=None, clamp=False):
        n = node(self.t, "Math", label or op.title().replace("_", " "))
        n.operation = op
        n.use_clamp = clamp
        for i, a in enumerate(args):
            wire(self.t, a, n.inputs[i])
        return n.outputs[0]

    def vec(self, op, *args, label=None):
        n = node(self.t, "VectorMath", label or op.title().replace("_", " "))
        n.operation = op
        for i, a in enumerate(args):
            wire(
                self.t,
                a,
                n.inputs["Scale"] if op == "SCALE" and i == 1 else n.inputs[i],
            )
        return n.outputs[
            "Value" if op in ["LENGTH", "DOT_PRODUCT", "DISTANCE"] else "Vector"
        ]

    def join(self, x=0.0, y=0.0, z=0.0, label="Combine"):
        n = node(self.t, "CombineXYZ", label)
        for i, v in enumerate([x, y, z]):
            wire(self.t, v, n.inputs[i])
        return n.outputs[0]

    def split(self, a, name):
        n = node(self.t, "SeparateXYZ", name)
        wire(self.t, a, n.inputs[0])
        return n.outputs[:]

    def add(self, a, b, name="Sum"):
        return self.math("ADD", a, b, label=name)

    def subtr(self, a, b, name="Difference"):
        return self.math("SUBTRACT", a, b, label=name)

    def mult(self, a, b, name="Gain"):
        return self.math("MULTIPLY", a, b, label=name)

    def mad(self, a, b, c, name="Scale and offset"):
        return self.math("MULTIPLY_ADD", a, b, c, label=name)

    def div(self, a, b, name="Ratio"):
        return self.math("DIVIDE", a, b, label=name)

    def floor(self, a, b, name="Minimum value"):
        return self.math("MAXIMUM", a, b, label=name)

    def min(self, a, b, name="Smaller"):
        return self.math("MINIMUM", a, b, label=name)

    def sat(self, a, name="Saturate"):
        return self.math("MULTIPLY", a, 1.0, label=name, clamp=True)

    def sq(self, a):
        return self.mult(a, a, "Square")

    def abs(self, a):
        return self.math("ABSOLUTE", a)

    def smooth(self, a, lo, hi, name="Soft transition"):
        q = node(self.t, "MapRange", name)
        q.interpolation_type = "SMOOTHSTEP"
        q.clamp = True
        for k, b in enumerate([a, lo, hi, 0.0, 1.0]):
            wire(self.t, b, q.inputs[k])
        return q.outputs[0]

    def peak(self, x, width=1.0, name="Glow"):
        arg = (
            self.div(x, width, "Distance in widths")
            if val(width) or width != 1.0
            else x
        )
        return self.math("EXPONENT", self.mult(self.sq(arg), -1.0), label=name)

    def maximum(self, *args):
        if len(args) == 1:
            return args[0]
        n = len(args) // 2
        return self.floor(self.maximum(*args[:n]), self.maximum(*args[n:]), "Brighter")

    def sum(self, *args):
        if len(args) == 1:
            return args[0]
        n = len(args) // 2
        return self.add(self.sum(*args[:n]), self.sum(*args[n:]))

    def rotate(self, pos, angle):
        r = node(self.t, "VectorRotate", "Bearing about the spire")
        r.rotation_type = "Z_AXIS"
        r.invert = True
        wire(self.t, pos, r.inputs["Vector"])
        wire(self.t, angle, r.inputs["Angle"])
        return r.outputs["Vector"]


def orbit():
    g = Graph(
        "Projected distance",
        {"Point": "Vector", "Ray": "Vector", "Footprint": "Float", "Center": "Vector"},
        {"Distance": "Float", "Width": "Float"},
    )
    p, d, foot, c = g.inp[:4]
    v = g.vec("SUBTRACT", p, c, label="From local center")
    r = g.vec("LENGTH", v)
    slope = g.vec(
        "DOT_PRODUCT", g.vec("NORMALIZE", v), d, label="Angle to radial normal"
    )
    adjust = g.math("SQRT", g.add(1.0, g.sq(slope)), label="Perspective correction")
    return g.done(r, g.mult(foot, adjust, "Projected pen width"))


def ink():
    g = Graph(
        "Filament",
        {"Distance": "Float", "Width": "Float", "Radius": "Float", "Weight": "Float"},
        {"Coverage": "Float"},
    )
    d, w, r, k = g.inp[:4]
    x = g.div(g.subtr(d, r, "Signed radial distance"), g.mult(w, k), "Line coordinate")
    return g.done(
        g.add(
            g.mult(g.peak(x, 1.0, "Narrow core"), 0.912),
            g.mult(g.peak(x, 3.1, "Soft fringe"), 0.088),
            "Pen profile",
        )
    )


def family(name, rad, pen):
    g = Graph(
        name + " orbit",
        {
            "Point": "Vector",
            "Ray": "Vector",
            "Footprint": "Float",
            "Center": "Vector",
            "Scale": "Float",
        },
        {"Coverage": "Float"},
    )
    p, d, foot, c, s = g.inp[:5]
    r, w = g.sub(rad, "Local perspective", p, d, foot, c)[:2]
    vals = []
    for index, (ring, k) in enumerate(PROFILES[name]):
        vals.append(g.sub(pen, "Track %02d" % (index + 1), r, w, g.mult(s, ring), k)[0])
    return g.done(g.maximum(*vals))


def markerfield(rad, pen):
    g = Graph(
        "Orbital markers",
        {"Point": "Vector", "Ray": "Vector", "Footprint": "Float"},
        {"Coverage": "Float"},
    )
    p, d, foot = g.inp[:3]
    out = []
    # The caller transforms both the sample and its radial footprint.
    for band in (1.0, 0.485, 0.293):
        pos = p
        ray = d
        for i, (kind, r, a, size, weight) in enumerate(MARKERS):
            if r != band:
                continue
            u, v = polar(r, a)
            x, w = g.sub(rad, "Bearing %g deg" % a, pos, ray, foot, (u, v, 0.0))[:2]
            if kind == "Ring":
                q = g.sub(pen, "Hollow mark %d" % (i + 1), x, w, size, weight)[0]
            else:
                q = g.sat(
                    g.add(0.5, g.div(g.subtr(size, x), g.mult(w, 1.6))),
                    "Filled point %d" % (i + 1),
                )
            out.append(q)
    return g.done(g.maximum(*out))


def sectors():
    g = Graph(
        "Orbit sector",
        {
            "Point": "Vector",
            "Ray": "Vector",
            "Pivot": "Vector",
            "Phase": "Float",
            "Count": "Float",
            "Distance": "Float",
            "Size": "Float",
            "Variation": "Float",
        },
        {"Point": "Vector", "Ray": "Vector", "Radius": "Float"},
    )
    pt, ray, pivot, phase, n, rad, scale, variation = g.inp[:8]
    p = g.vec("SUBTRACT", pt, pivot, label="Eccentric pivot")
    d = ray
    x, y, _ = g.split(p, "Orbital coordinates")
    angle = g.math("ARCTAN2", y, x, label="Azimuth")
    step = g.div(math.tau, n, "Angular spacing")
    idx = g.math("ROUND", g.div(g.subtr(angle, phase), step), label="Nearest orbit")
    current = g.mad(idx, step, phase, "Sector center")
    local = g.vec(
        "SUBTRACT", g.rotate(p, current), g.join(x=rad), label="Local coordinates"
    )
    local_d = g.rotate(d, current)
    factor = g.mad(
        g.math("SINE", g.mad(current, 2.0, 0.42)), variation, 1.0, "Scale variation"
    )
    return g.done(local, local_d, g.mult(factor, scale), span=220)


def smallmarks(rad, pen):
    g = Graph(
        "Satellite markers",
        {
            "Point": "Vector",
            "Ray": "Vector",
            "Footprint": "Float",
            "Radius": "Float",
            "Angle": "Float",
        },
        {"Mask": "Float"},
    )
    p, d, foot, r, turn = g.inp[:5]
    p = g.rotate(p, turn)
    d = g.rotate(d, turn)
    dx, w = g.sub(rad, "Engraved circle", p, d, foot, g.join(x=r))[:2]
    ring = g.sub(pen, "Open jewel", dx, w, g.mult(r, 0.024), 1.05)[0]
    dr, ww = g.sub(
        rad, "Companion point", p, d, foot, g.vec("SCALE", (0.9971888, 0.0749297, 0), r)
    )[:2]
    dot = g.sat(g.add(0.5, g.div(g.subtr(g.mult(r, 0.008), dr), g.mult(ww, 1.38))))
    return g.done(g.maximum(ring, dot))


def firmament(rad, pen, shapes, jewels):
    sector = sectors()
    g = Graph(
        "All-sky orbits",
        {
            "Point": "Vector",
            "Ray": "Vector",
            "Footprint": "Float",
            "Sky Orbits": "Float",
            "Long Arcs": "Float",
            "Marker Gain": "Float",
            "Relative Spin": "Float",
        },
        {"Coverage": "Float"},
    )
    p, d, foot, field, arcs, gain, spin = g.inp[:7]
    rings = []
    lines = []
    for i, (name, n, radius, size, alpha, phi, origin, variation, kind) in enumerate(
        BELTS
    ):
        assert size * (1.0 + variation) * 1.045 < radius * math.sin(math.pi / n)
        q, v, scale = g.sub(
            sector,
            name + " paths",
            p,
            d,
            (*origin, 0.0),
            math.radians(phi),
            n,
            radius,
            size,
            variation,
        )[:3]
        pattern = g.sub(
            shapes[kind], name + " tracks", q, v, foot, (0.0, 0.0, 0.0), scale
        )[0]
        bearing = g.add(spin, i * 1.371 + 0.243, name + " spin")
        mark = g.sub(jewels, name + " markers", q, v, foot, scale, bearing)[0]
        trace = g.maximum(pattern, g.mult(gain, g.mult(mark, 1.32)))
        rings.append(g.mult(trace, alpha, name + " intensity"))
    for i, (name, radius, weight, alpha, origin) in enumerate(PATHS):
        pos = g.vec("SUBTRACT", p, (*origin, 0.0))
        view = d
        r, w = g.sub(rad, name + " distance", pos, view, foot, (0.0, 0.0, 0.0))[:2]
        path = g.sub(pen, name + " line", r, w, radius, weight)[0]
        bearing = g.add(spin, i * 2.43 - 0.662, name + " spin")
        mark = g.sub(jewels, name + " waypoints", pos, view, foot, radius, bearing)[0]
        lines.append(g.mult(g.maximum(path, g.mult(mark, gain)), alpha))
    return g.done(
        g.maximum(g.mult(g.maximum(*rings), field), g.mult(g.maximum(*lines), arcs)),
        span=258,
    )


def patterns():
    rad = orbit()
    pen = ink()
    shapes = {k: family(k, rad, pen) for k in PROFILES}
    markers = markerfield(rad, pen)
    jewels = smallmarks(rad, pen)
    far = firmament(rad, pen, shapes, jewels)
    g = Graph(
        "Orbital field",
        {
            "Eye": "Vector",
            "View": "Vector",
            "Height": "Float",
            "Radius": "Float",
            "Rotation": "Float",
            "Width": "Float",
            "Primary": "Float",
            "Secondary": "Float",
            "Sky Orbits": "Float",
            "Long Arcs": "Float",
            "Marker Gain": "Float",
            "Relative Spin": "Float",
        },
        {"Coverage": "Float"},
    )
    o, d, h, r, turn, k, main, satellites, sky, lines, gain, spin = g.inp[:12]
    oz = g.split(o, "Local altitude")[2]
    dz = g.split(d, "View tilt")[2]
    rise = g.subtr(h, oz, "Plane above camera")
    safe = g.floor(dz, 0.005, "Safe elevation")
    t = g.div(rise, safe, "Distance along the ray")
    hit = g.vec("ADD", o, g.vec("SCALE", d, t), label="Plane intersection")
    a = g.rotate(g.vec("MULTIPLY", hit, (1, 1, 0)), turn)
    pt = g.vec("SCALE", a, g.div(1.0, r), label="Normalized plane")
    ray = g.rotate(
        g.vec("SCALE", g.vec("MULTIPLY", d, (1, 1, 0)), g.div(1.0, safe)), turn
    )
    k = g.mult(k, g.mad(g.smooth(dz, 0.2, 0.91), 0.38, 0.62), "Fine distant strokes")
    foot = g.mult(g.mult(g.div(t, r), 0.00092), k, "Angular line weight")
    center = g.sub(
        shapes["Full"], "Concentric tracks", pt, ray, foot, (0.0, 0.0, 0.0), 1.0
    )[0]
    marks = g.sub(
        markers, "Hollow and solid marks", g.rotate(pt, spin), g.rotate(ray, spin), foot
    )[0]
    rest = []
    sp = pt
    sr = ray
    for index, (nm, (u, v), s, alpha, kind) in enumerate(FAMILIES[1:]):
        track = g.sub(shapes[kind], nm, sp, sr, foot, (u, v, 0.0), s)[0]
        local_point = g.vec("SUBTRACT", sp, (u, v, 0.0))
        angle = g.add(spin, index * 2.39996323 + 0.64, nm + " spin")
        mark = g.sub(jewels, nm + " markers", local_point, sr, foot, s, angle)[0]
        track = g.maximum(track, g.mult(gain, mark))
        rest.append(g.mult(track, alpha, nm + " falloff"))
    base = g.maximum(center, g.mult(marks, g.mult(1.18, gain)))
    secondary = g.mult(satellites, g.maximum(*rest))
    outer = g.sub(far, "Sky-spanning rings", pt, ray, foot, sky, lines, gain, spin)[0]
    # Attenuate the more distant half of the field along the tower sightline.
    sight = g.vec("NORMALIZE", g.vec("MULTIPLY", o, (-1.0, -1.0, 0.0)))
    along = g.vec(
        "DOT_PRODUCT", sight, g.vec("NORMALIZE", d), label="Alignment with tower"
    )
    depth = g.smooth(g.div(t, r), 2.37, 4.96, "Depth beyond the crown")
    contrast = g.mad(g.smooth(along, 0.69, 0.97), 0.415, 0.074)
    outer = g.mult(
        outer, g.subtr(1.0, g.mult(contrast, depth)), "Distant atmospheric veil"
    )
    mask = g.mult(main, g.maximum(base, secondary, outer))
    fade = g.mult(
        g.smooth(rise, 0.0, 18.0, "Below field"),
        g.smooth(dz, 0.046, 0.187, "Aerial haze"),
    )
    fade = g.mult(fade, g.mad(g.smooth(dz, 0.22, 0.85), 0.316, 0.684), "Depth veil")
    return g.done(g.mult(mask, fade), span=262)


def pillar():
    g = Graph(
        "Sanctum light",
        {"Eye": "Vector", "View": "Vector", "Height": "Float", "Weight": "Float"},
        {"Light": "Float", "Star": "Float"},
    )
    o, d, h, k = g.inp[:4]
    xy = g.vec("MULTIPLY", d, (1, 1, 0))
    dxy = g.vec("NORMALIZE", xy)
    length = g.vec("LENGTH", xy)
    u, v, _ = g.split(dxy, "Bearing")
    dz = g.split(d, "Elevation")[2]
    ox, oy, oz = g.split(o, "Observer")
    across = g.subtr(g.mult(ox, v), g.mult(oy, u), "Offset from axis")
    ahead = g.mult(-1.0, g.vec("DOT_PRODUCT", dxy, o), "Forward distance")
    t = g.div(ahead, g.floor(length, 0.00001), "Slant range")
    ht = g.mad(t, dz, oz, "Beam height above crown")
    start = g.subtr(ht, 2.65, "Gap to crown")
    f = g.mult(
        g.smooth(ahead, 1.4, 9.0, "Front only"),
        g.smooth(length, 0.03, 0.2, "Zenith fade"),
    )
    f = g.mult(
        f,
        g.mult(
            g.smooth(start, 0.0, 1.15), g.smooth(ht, g.mult(h, 2.42), g.mult(h, 1.14))
        ),
    )
    w = g.mult(k, g.mad(t, 0.00084, 0.022), "Fine stroke")
    core = g.mult(g.peak(across, w, "Bright center"), 0.8)
    taper = g.sat(g.mult(start, 0.33), "Tapered foot")
    ww = g.add(0.005, g.mult(taper, g.mad(t, 0.00148, 0.514)))
    skirt = g.mult(
        g.peak(across, ww, "Sheer luminous veil"),
        g.mad(g.smooth(start, 34.0, 1.0), 0.124, 0.094),
    )
    wash = g.mult(g.peak(across, g.mult(ww, 3.4)), 0.036)
    intensity = g.mult(f, g.sum(core, skirt, wash))
    # The star is a small lens-shaped highlight on the column. Its angular extent is fixed.
    look = g.vec("NORMALIZE", g.vec("SUBTRACT", g.join(z=g.mult(h, 1.375)), o))
    right = g.vec("NORMALIZE", g.vec("CROSS_PRODUCT", look, (0.0, 0.0, 1.0)))
    up = g.vec("CROSS_PRODUCT", right, look)
    a = g.vec("DOT_PRODUCT", d, right)
    b = g.vec("DOT_PRODUCT", d, up)
    delta = g.math("SQRT", g.add(g.sq(a), g.sq(b)))
    sparkle = g.sum(
        g.mult(g.peak(delta, 0.004), 0.86),
        g.mult(g.peak(delta, 0.014), 0.28),
        g.mult(g.peak(delta, 0.038), 0.076),
        g.mult(g.mult(g.peak(a, 0.056), g.peak(b, 0.00093)), 0.65),
        g.mult(g.mult(g.peak(a, 0.00078), g.peak(b, 0.038)), 0.42),
    )
    return g.done(
        intensity,
        g.mult(g.mult(f, sparkle), g.smooth(length, 0.14, 0.4, "Glancing flare")),
    )


def glint():
    g = Graph(
        "Crown diffraction", {"Eye": "Vector", "View": "Vector"}, {"Flare": "Float"}
    )
    o, d = g.inp[:2]
    tobase = g.vec("SUBTRACT", (0.0, 0.0, -6.25), o, label="Crown seam relative to tip")
    forward = g.vec("NORMALIZE", tobase)
    dist = g.vec("LENGTH", tobase)
    right = g.vec("NORMALIZE", g.vec("CROSS_PRODUCT", forward, (0.0, 0.0, 1.0)))
    up = g.vec("CROSS_PRODUCT", right, forward)
    a = g.vec("DOT_PRODUCT", d, right)
    b = g.vec("DOT_PRODUCT", d, up)
    depth = g.vec("DOT_PRODUCT", d, forward)
    mask = g.mult(g.smooth(depth, 0.7, 0.936), g.smooth(dist, 94.0, 42.0))
    mask = g.mult(
        mask, g.smooth(g.split(forward, "Angle above horizon")[2], 0.42, 0.79)
    )
    skirt = g.mult(g.peak(b, 0.035), g.peak(a, 0.226))
    line = g.mult(g.peak(b, 0.0063), g.peak(a, 0.306))
    return g.done(g.mult(g.add(g.mult(skirt, 0.23), line), mask))


def make(values):
    field = patterns()
    light = pillar()
    labels = {
        "Turns": "Clock multiplier. Zero freezes the orbits. Use integers for a seamless loop.",
        "Phase Offset": "Initial time in turns",
        "Sky Orbits": "Faint rings across four orbital belts, out to sea",
        "Long Arcs": "Continuous orbital paths across the sky",
        "Marker Gain": "Orbiting points and hollow markers",
        "Altitude": "Plane height from city datum in meters",
        "Radius": "Outer track radius in meters",
        "Orientation": "Rotation around the vertical axis in degrees",
        "Line Weight": "Filament width multiplier",
        "Main Rings": "Central track opacity",
        "Satellite Rings": "Satellite gain relative to main tracks",
        "Pillar": "Vertical light gain",
        "Starlight": "Diffraction glint intensity above the ring plane",
        "Crown Glint": "Short diffraction streak beside the crown",
        "Cloud Cover": "Blend into bright cloud banks",
        "Daylight": "Linear ring color",
        "Flare Tint": "Linear glint color",
    }
    sizes = {
        "Turns": (-12.0, 12.0),
        "Phase Offset": (-1.0, 1.0),
        "Marker Gain": (0.0, 2.0),
        "Altitude": (-10000.0, 10000.0),
        "Radius": (8.0, 1000.0),
        "Orientation": (-360.0, 360.0),
        "Line Weight": (0.25, 4.0),
    }
    controls = {
        "Sky Color": "Color",
        "View Direction": "Vector",
        "Clock": ("Float", 0.0, (0.0, 1.0), "Fraction of the master revolution"),
        "Halo Mix": (
            "Float",
            1.0,
            (0.0, 1.0),
            "Blend between the original sky and the complete effect",
        ),
        "Tower Tip": (
            "Vector",
            (0.0, 0.0, 0.0),
            None,
            "World-space crown tip, in meters",
        ),
    }
    for n, v in values.items():
        controls[n] = (
            ("Color", v, None, labels[n])
            if n in ("Daylight", "Flare Tint")
            else ("Float", v, sizes.get(n, (0.0, 1.0)), labels[n])
        )
    g = Graph("Kivotos Halo", controls, {"Sky Color": "Color"})
    g.t.color_tag = "COLOR"
    i = g.inp
    camera = node(g.t, "VectorTransform", "Optical center in world space")
    camera.vector_type = "POINT"
    camera.convert_from = "CAMERA"
    camera.convert_to = "WORLD"
    camera.inputs["Vector"].default_value = (0.0, 0.0, 0.0)
    origin = g.vec(
        "SUBTRACT",
        camera.outputs["Vector"],
        i["Tower Tip"],
        label="Relative to the tower",
    )
    ray = g.vec("NORMALIZE", i["View Direction"])
    z = g.split(i["Tower Tip"], "Crown height")[2]
    h = g.subtr(i["Altitude"], z, "Height above crown")
    radians = g.mult(
        math.tau, g.mad(i["Turns"], i["Clock"], i["Phase Offset"]), "Phase in radians"
    )
    rings = g.sub(
        field,
        "Sky rings and orbiting markers",
        origin,
        ray,
        h,
        i["Radius"],
        g.add(g.math("RADIANS", i["Orientation"]), radians, "Solar bearing"),
        i["Line Weight"],
        i["Main Rings"],
        i["Satellite Rings"],
        i["Sky Orbits"],
        i["Long Arcs"],
        i["Marker Gain"],
        # The local frame already rotates once per orbit. One extra turn
        # makes two in fixed world axes, without adding a third turn.
        radians,
    )[0]
    beam, star = g.sub(light, "Pillar and glint", origin, ray, h, i["Line Weight"])[:2]
    rgb = i["Sky Color"]
    red = g.split(rgb, "Cloud brightness")[0]
    density = g.mult(i["Cloud Cover"], g.smooth(red, 0.29, 0.91, "Bright clouds"))
    clear = g.subtr(1.0, density, "Sky transmission")
    coverage = g.sat(g.mult(clear, g.add(rings, g.mult(beam, i["Pillar"]))))
    lerp = g.vec(
        "ADD",
        rgb,
        g.vec("SCALE", g.vec("SUBTRACT", i["Daylight"], rgb), coverage),
        label="Ring color over sky",
    )
    glow = g.vec("SCALE", i["Flare Tint"], g.mult(clear, g.mult(star, i["Starlight"])))
    near = g.sub(glint(), "Light at the crown", origin, ray)[0]
    edge = g.vec(
        "SCALE", i["Flare Tint"], g.mult(g.mult(near, i["Crown Glint"]), clear)
    )
    finish = g.vec("ADD", g.vec("ADD", lerp, glow), edge, label="Light over cloud sky")
    delta = g.vec("SUBTRACT", finish, i["Sky Color"])
    return g.done(
        g.vec(
            "ADD",
            i["Sky Color"],
            g.vec("SCALE", delta, i["Halo Mix"]),
            label="Master mix",
        ),
        span=270,
    )


def build_world(scene, tip=None, height=108.2527):
    """Create an independent World without saving or changing the timeline."""
    tip = tuple(scene.cursor.location if tip is None else tip)
    if len(tip) != 3 or not all(math.isfinite(x) for x in tip):
        raise ValueError("Provide a finite three-dimensional tower tip")
    if not math.isfinite(height) or height <= 0 or abs(tip[2] + height) > 10000:
        raise ValueError(
            "Choose a positive height and a plane within 10 km of the origin"
        )
    fps = scene.render.fps / scene.render.fps_base
    world = bpy.data.worlds.new("Solar Sky")
    if world.node_tree is None:
        world.use_nodes = True
    tree = world.node_tree
    tree.nodes.clear()
    out = node(tree, "OutputWorld", "Sky output")
    lighting = node(tree, "Background", "Ambient sky")
    lighting.inputs[0].default_value = (0.46, 0.59, 1.0, 1.0)
    lighting.inputs[1].default_value = 0.62
    camera = node(tree, "Background", "Camera sky")
    rays = node(tree, "LightPath", "Camera paths")
    mix = node(tree, "MixShader", "Separate illumination")
    wire(tree, rays.outputs["Is Camera Ray"], mix.inputs[0])
    wire(tree, lighting.outputs[0], mix.inputs[1])
    wire(tree, camera.outputs[0], mix.inputs[2])
    wire(tree, mix.outputs[0], out.inputs[0])
    coords = node(tree, "TexCoord", "World direction")
    split = node(tree, "SeparateXYZ", "Elevation")
    ramp = node(tree, "ValToRGB", "Sky gradient")
    ramp.color_ramp.elements[0].color = (0.42, 0.74, 1.0, 1.0)
    ramp.color_ramp.elements[1].color = (0.026, 0.255, 0.85, 1.0)
    wire(tree, coords.outputs["Generated"], split.inputs[0])
    wire(tree, split.outputs["Z"], ramp.inputs["Fac"])
    sky = node(tree, "Group", "Kivotos | Sky Halo")
    sky.node_tree = make(dict(VALUES, Altitude=tip[2] + height))
    sky.inputs["Tower Tip"].default_value = tip
    wire(tree, coords.outputs["Generated"], sky.inputs["View Direction"])
    wire(tree, ramp.outputs["Color"], sky.inputs["Sky Color"])
    wire(tree, sky.outputs[0], camera.inputs[0])
    clock = node(tree, "Value", "Solar clock")
    wire(tree, clock.outputs[0], sky.inputs["Clock"])
    start = scene.frame_start
    duration = PERIOD * fps
    for frame, phase in ((start, 0.0), (start + duration, 1.0)):
        clock.outputs[0].default_value = phase
        clock.outputs[0].keyframe_insert(data_path="default_value", frame=frame)
    action = tree.animation_data.action
    action.name = "Solar Halo | One game hour per minute"
    curve = action.layers[0].strips[0].channelbag(action.slots[0]).fcurves[0]
    for key in curve.keyframe_points:
        key.interpolation = "LINEAR"
    curve.modifiers.new("CYCLES")
    curve.update()
    clock.outputs[0].default_value = curve.evaluate(scene.frame_current)
    world["solar_seconds_per_turn"] = PERIOD
    world["solar_frame_rate"] = fps
    arrange(tree, out, span=350, gap=260)
    sky.width = 302
    for n in tree.nodes:
        n.select = n == sky
    tree.nodes.active = sky
    return world


def install(scene, tip=None, height=108.2527):
    """Assign the new World. Keep the old World available in the selector."""
    world = build_world(scene, tip, height)
    old = scene.world
    if old and not old.library:
        old.use_fake_user = True
    scene.world = world
    scene.frame_set(scene.frame_current, subframe=scene.frame_subframe)
    return world


if __name__ == "__main__":
    install(bpy.context.scene)
