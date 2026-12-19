"""Run the texture CLI from a fresh directory. The host Python needs no packages."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = r"""
import bpy,sys
import numpy as np
from pathlib import Path
folder=Path(sys.argv[-2])
sys.path.insert(0,sys.argv[-1])
from paint import png
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
d=bpy.data
rgb=np.zeros((256,512,3),np.uint8)
rgb[:,:256]=[68,99,177]
rgb[:,256:]=[221,194,160]
rgb[::21]=[120,128,136]
png(folder/"Panel.png",rgb)
png(folder/"Other.png",np.full_like(rgb,222))
mesh=d.meshes.new("Bays")
verts=[(x,0,z) for base in [0,1] for x,z in [(base,0),(base+1,0),(base+1,.5),(base,.5)]]
mesh.from_pydata(verts,[],[(0,1,2,3),(4,5,6,7)])
uv=mesh.uv_layers.new(name="UVMap")
mesh.uv_layers.new(name="AO")
uv=mesh.uv_layers[0]
uv.active_render=True
for idx in range(8):
    a,b=[(4.5,4.5),(251.5,4.5),(251.5,251.5),(4.5,251.5)][idx%4]
    uv.uv[idx].vector=((a+256*(idx//4))/512,b/256)
    mesh.uv_layers[1].uv[idx].vector=(idx/9,.2)
o=d.objects.new("Wall",mesh)
s.collection.objects.link(o)
v=o.copy()
v.name="Linked"
v.location.x=3
s.collection.objects.link(v)
mat=d.materials.new("Paint")
mat.use_nodes=True
mesh.materials.append(mat)
tree=mat.node_tree
nodes=tree.nodes
tex=nodes.new("ShaderNodeTexImage")
tex.name="Baked varnish"
tex.image=d.images.load(str(folder/"Panel.png"))
tex.image.pack()
uvmap=nodes.new("ShaderNodeUVMap")
uvmap.uv_map="UVMap"
tree.links.new(uvmap.outputs["UV"],tex.inputs["Vector"])
shader=next(t for t in nodes if t.type=="BSDF_PRINCIPLED")
tree.links.new(tex.outputs["Color"],shader.inputs["Base Color"])
spare=nodes.new("ShaderNodeTexImage")
spare.image=d.images.load(str(folder/"Other.png"))
spare.image.pack()
spare.image.colorspace_settings.name='Non-Color'
second=nodes.new("ShaderNodeUVMap")
second.uv_map="AO"
tree.links.new(second.outputs["UV"],spare.inputs["Vector"])
bpy.context.view_layer.update()
def persist(name):
 bpy.ops.wm.save_as_mainfile(filepath=str(folder/(name+".blend")),copy=True)
persist("Panels")
second.uv_map="UVMap"
persist("SharedUV")
second.uv_map="AO"
tree.links.new(tex.outputs["Alpha"],shader.inputs["Alpha"])
persist("Alpha")
tree.links.remove(shader.inputs["Alpha"].links[0])
mesh.uv_layers[0].uv[0].vector=(.65,.2)
persist("Seam")
mesh.uv_layers[0].uv[0].vector=(4.5/512,4.5/256)
v.scale=(.65,1.2,2)
s.unit_settings.scale_length=.5
bpy.context.view_layer.update()
persist("Scaled")
"""
INSPECT = r"""
import bpy,numpy as np
from pathlib import Path
s=bpy.context.scene
o=s.objects["Wall"]
assert s.objects["Linked"].data==o.data
m=o.data
assert [u.name for u in m.uv_layers]==["UVMap","AO"]
assert np.allclose([list(z.vector) for z in m.uv_layers[1].uv],[(i/9,.2) for i in range(8)])
img=bpy.data.images["Panel.png"]
assert img.packed_file and "studio_atlas_v1" in img
assert Path(bpy.path.abspath(img.filepath)).resolve()==Path(bpy.data.filepath).parent/"Textures/Base_000.png", img.filepath
assert bpy.data.images['Other.png'].packed_file
assert m.materials[0].node_tree.nodes["Baked varnish"].image==img
"""


def require(b, detail):
    if not b:
        raise AssertionError(detail)


def read(path):
    return json.loads(Path(path).read_text("utf8"))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def exercise(path, blender):
    def call(request, code="TEXTURES_MEASURED", error=0):
        cmd = [
            sys.executable,
            "-B",
            "-S",
            str(ROOT / "tools/agent.py"),
            "textures",
            "-",
            "--blender",
            blender,
        ]
        p = subprocess.run(cmd, cwd=path, input=json.dumps(request).encode(), capture_output=True)
        require(not p.stderr and len(p.stdout.splitlines()) == 1, (p.stderr, p.stdout[-600:]))
        reply = json.loads(p.stdout)
        require((p.returncode, reply["code"]) == (error, code), str(reply)[:1200])
        print(request["out"], code, flush=True)
        return reply["data"]

    def sample(op):
        request = read(ROOT / "example" / ("texture-" + op + ".json"))
        for k in ("source", "scene", "reference"):
            if k in request:
                request[k] = str(ROOT / request[k])
        return request

    measure = sample("measure")
    original = call(measure)
    require(original["pages"] == 4 and original["texels"] == 868352, original)
    require(0.98 < original["matches"]["Storefront"]["density_ratio"] < 1.06, original)
    low = copy.deepcopy(measure)
    low["out"] = "limits"
    low["roles"][0].update(range_px_m=[185, 280], max_bias_delta=1, range_detail=[25, 55])
    bad = call(low, "TEXTURE_LIMIT", 3)
    require(len(bad["failed"]) == 3 and Path(bad["report"]).is_file(), bad)
    extra = copy.deepcopy(measure)
    extra["roles"].append({"role": "Absent", "object": "Missing"})
    extra["out"] = "missing"
    require(call(extra, "TEXTURES_INCOMPLETE", 5)["missing"] == ["Absent"], "No missing role")
    dry = sample("fit")
    receipt = call(dry, "TEXTURES_PREVIEW")
    require(not receipt["saved"] and not list(Path(receipt["out"]).glob("*.blend")), receipt)
    altered = dict(dry, out="altered", apply=True, preview_sha256="0" * 64)
    call(altered, "STALE_PREVIEW", 3)
    require(not list((path / "altered").glob("*.blend")), "Stale preview saved a scene")
    fixed = call(
        dict(altered, out="warm rail", preview_sha256=receipt["pages_sha256"]), "TEXTURES_FITTED"
    )
    require(fixed["changed"] == ["packed"] and fixed["untouched_packed"] == 3, fixed)
    require(sha(dry["scene"]) == dry["base_sha256"], "Showcase file changed")
    call(dict(dry, out="stale", base_sha256="f" * 64), "STALE_INPUT", 3)
    require(not (path / "stale").exists(), "Stale input made an output")

    fixture = path / "fixture.py"
    fixture.write_text(FIXTURE, "utf8")
    flags = [blender, "-b", "--factory-startup", "--disable-autoexec", "--python-exit-code", "12"]
    p = subprocess.run(
        [*flags, "-P", str(fixture), "--", str(path), str(ROOT / "example")],
        cwd=path,
        capture_output=True,
    )
    require(p.returncode == 0, p.stdout[-1000:] + p.stderr[-1000:])
    raw = path / "Panels.blend"

    def job(src, folder):
        return dict(
            kind="fit",
            scene=str(src),
            base_sha256=sha(src),
            out=folder,
            paints=[
                dict(
                    id="Pane",
                    ramp=["171825", "30384B", "616F89", "A1ABA9", "E6DACA"],
                    finish="glass",
                    panes=3,
                    surround="D9C9B3",
                    variation=0.6,
                )
            ],
            pages=[
                dict(
                    image="Panel.png",
                    sha256=sha(path / "Panel.png"),
                    repack=dict(
                        grid=[2, 1],
                        inner_pad=4,
                        padding=4,
                        px_m=120,
                        max_side=256,
                        zones=[
                            dict(tiles=[0], paint="Pane", versions=2),
                            dict(tiles=[1], min_size=[90, 46]),
                        ],
                    ),
                )
            ],
        )

    rules = [
        dict(role=n, grid=[2, 1], tiles=[i], surface="wall")
        for i, n in enumerate(["Glass", "Frame"])
    ]
    before = dict(kind="measure", alpha="opaque", roles=rules, source=str(raw), out="before")
    old = call(before)
    require(old["roles"]["Glass"]["area_m2"] == 0.5 and old["roles"]["Glass"]["px_m"][1] > 340, old)
    all_uses = call(dict(before, instances="all", out="all"))
    require(all_uses["roles"]["Glass"]["area_m2"] == 1, all_uses)
    scaled = call(dict(before, source=str(path / "Scaled.blend"), out="scaled"))
    require(abs(scaled["roles"]["Glass"]["area_m2"] - 0.2875) < 1e-5, scaled)
    preview = job(raw, "preview")
    p = call(preview, "TEXTURES_PREVIEW")
    run = call(
        dict(preview, out="result", apply=True, preview_sha256=p["pages_sha256"]), "TEXTURES_FITTED"
    )
    require(run["changed"] == ["packed", "uv"] and run["untouched_packed"] == 1, run)
    require(
        run["before_texels"] > run["after_texels"] and run["pages_sha256"] == p["pages_sha256"], run
    )
    copyfile = run["scene"]
    require(
        sha(copyfile) == run["scene_sha256"] and sha(raw) == preview["base_sha256"],
        "Unexpected file digest",
    )
    p = subprocess.run([*flags, copyfile, "--python-expr", INSPECT], cwd=path, capture_output=True)
    require(p.returncode == 0, p.stdout[-1000:] + p.stderr[-1000:])
    for rule in rules:
        rule["range_px_m"] = [115, 135]
    report = call(dict(before, source=copyfile, out="after"))
    for k, row in report["roles"].items():
        require(
            row["area_m2"] == old["roles"][k]["area_m2"] and row["stretched_fraction"] == 0, row
        )
    require(
        report["roles"]["Glass"]["blue_minus_red"][1] < old["roles"]["Glass"]["blue_minus_red"][1],
        "Unchanged glass",
    )
    require(report["roles"]["Frame"]["blue_minus_red"][1] < 0, "Swapped chart")
    for name in ("Alpha", "SharedUV", "Seam"):
        q = job(path / (name + ".blend"), name + " test")
        result = call(dict(q, apply=True), "INVALID_REQUEST", 2)
        require(result.get("message") and not list(Path(result["out"]).glob("*.blend")), result)
    drift = job(raw, "wrong png")
    drift["pages"][0]["sha256"] = "1" * 64
    call(drift, "INVALID_REQUEST", 2)
    repeated = job(Path(copyfile), "already packed")
    repeated["pages"][0]["sha256"] = read(run["pages"])["pages"]["Panel.png"]["sha256"]
    call(repeated, "INVALID_REQUEST", 2)
    print("Texture checks passed", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--blender", default="blender")
    exe = shutil.which(parser.parse_args().blender)
    if not exe:
        parser.error("Select a Blender executable")
    with tempfile.TemporaryDirectory(prefix="scene textures ") as folder:
        exercise(Path(folder), exe)
