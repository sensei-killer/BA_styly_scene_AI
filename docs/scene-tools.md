# Edit and inspect a saved scene

[Agent start](../AGENTS.md) / [Create a mesh](prototypes.md) / [Street colors](tones.md) / [Block review](agent-workflow.md)

The SceneDesk operations run in a fresh background Blender process. They share the planning tools' JSON interface. No private library, saved worker state or compiled binaries are needed. The regular checker uses Blender and its bundled NumPy. The optional C++ scanner accelerates large triangle batches.

For a painted scene, [measure the UV0 pixel budget](textures.md) before changing image dimensions or matching a facade to its neighbors. The `textures` tool can also preview a new layout and save a checked copy.

## Inspect a finished scene

Open the [station arcade](../scenes/CoralQuay_Arcade.blend) or the [book return scene](../scenes/CoralQuay_BookReturn.blend) directly in Blender 5.3. Run either check from the repository root.

```sh
python tools/agent.py check example/arcade-check.json
python tools/agent.py check example/book-return-check.json
```

Expect `CHECK_PASSED` with 21 and 19 named tests respectively. The arcade includes doorway and rail contacts. The book return scene checks a second approach, two machine supports and the custom cabinet's painted faces. The two requests identify specific saved revisions. After editing a copy, inspect it with `catalog` and update both the scene path and digest in your own check request.

For one test, run `python tools/agent.py describe check portal` for the arcade doorway or `python tools/agent.py describe check front` for the ticket machine. Pass the returned `data.request` object to `python tools/agent.py check -` on standard input.

## Learn by fixing two faults

Use Python 3.9+ and Blender 5.3. Run `python tools/agent.py doctor`. If Blender is missing from PATH, pass `--blender "path/to/blender"` on every scene operation or set `BLENDER_BIN` in the caller's environment. Use trusted files and executables. Blender automatic script execution is disabled.

```sh
python tools/agent.py practice example/practice.json
python tools/agent.py catalog build/practice/catalog.json
python tools/agent.py check build/practice/broken.json
```

The first request generates a new `CoralGate.blend` and all the JSON requests in `build/practice/`. For another run, change `out` in a copy of [the request](../example/practice.json). Use the absolute request paths returned in `data.steps`. Read the exit code at every step.

| Step | Expected result | Evidence |
|---|---|---|
| Catalog | `CATALOG_READ` | Six mesh objects, four distinct meshes, the shared ticket machine profile and source digest |
| First check | `CHECK_FAILED`, exit 3 | `RightSole` has four 0.011 m gaps. `Walk` finds the board even though all floor samples have support |
| Preview | `EDIT_PREVIEW` | Lower one instance by 0.011 m and raise the board by 0.31 m. The source stays unchanged |
| Apply | `EDIT_SAVED` | A fresh file, mesh and image fingerprints, stale AO flag and replayed tests |
| Recheck | `CHECK_PASSED` | All seven requested tests pass on the reopened scene |

```sh
python tools/agent.py edit build/practice/preview.json
python tools/agent.py edit build/practice/apply.json
python tools/agent.py check build/practice/recheck.json
python tools/agent.py ao build/practice/ao.json
python tools/agent.py tones build/practice/tones.json
python tools/agent.py view build/practice/view.json
```

![Repaired gate with two linked ticket cabinets and a clear passage](images/coral-gate.jpg)

Inspect `build/practice/fixed/Scene.blend`, `mask/Visibility.png` and the two images in `views/`. The [assembled shop](prototypes.md) exercises the same gate with new parts.

## Inspect before changing

Use `python tools/agent.py TOOL REQUEST.json` or pass `-` for one UTF-8 object on stdin. All input and output paths resolve from the caller's working directory. `catalog` and `check` can return data directly. Supply `out` to keep a local log and `result.json`. Every named output directory must be fresh.

```json
{"scene":"build/practice/CoralGate.blend","find":"Ticket","limit":8}
```

`catalog` returns the active scene mesh count, camera names, meters per unit, linked users, mesh profile, UV layers, slots, texture nodes and edit limitations. Search object or mesh names with `find`. Use `near_m` and `radius_m` together to filter by distance to a world bounding box. Use `objects` instead of these filters for exact names. Read `omitted` when a result is truncated. A catalog includes hidden mesh objects. Pass only the relevant geometry to named checks. Use `inventory` with `face_objects` for quad centers, outward normals and texel corners.

## Preview, save and reopen

```json
{
  "scene":"build/practice/CoralGate.blend",
  "ops":[
    {"kind":"collection","name":"NewBay"},
    {"kind":"instance","object":"Ticket_A","name":"Ticket_C","at_m":[-1.22,1,0],"collection":"NewBay"}
  ],
  "tests":[
    {"kind":"marked","id":"FrontFeet","object":"Ticket_C"},
    {"kind":"front","id":"Approach","object":"Ticket_C","toward_m":[-1.22,-1,0],"max_deg":5}
  ]
}
```

1. Send this to `edit`. The default is an in-memory preview without an output folder. Review the world positions, linked users and named test results.
2. Keep the original request. Add `"apply":true`, `"out":"build/new-bay"` and `"base_sha256"` set to the actual `data.source_sha256` from the preview or catalog. Supply these fields on the **same JSON object**. A stale source returns `STALE_INPUT` with exit 3. A failed test blocks the save.
3. Read `data.scene` and `data.scene_sha256` on success. Point new requests at this revision. Save a second copy for manual changes in Blender, then run `catalog` again. Earlier checks, baked AO and visual reviews belong to their original revision.

The readback compares the in-memory edit against the saved active scene. It checks world matrices, collection membership, mesh ownership, vertex positions, polygon and loop data, corner normals, UVs, named asset rules, material slot bindings, top-level node links and packed image hashes. It leaves external image contents, arbitrary shader parameters, other scenes, animation and engine import outside its guarantee. Keep source files and external dependencies stable throughout the job. Treat any unfinished `Pending.blend` as failed output.

### Edit vocabulary

Use `python tools/agent.py describe edit KIND` for the exact fields. Operations run in order. The editor supports independent local static mesh objects. For object hierarchies, rigging, constraints, linked libraries, modifiers or shape keys, use Blender to author a suitable static copy first. Keep the editable original.

| Kind | Behavior |
|---|---|
| `move` | Use `at_m` for an absolute world position or `delta_m` for displacement. `yaw_deg` rotates about world Z at the object origin |
| `instance` | Copy an object under a fresh name and share its mesh, UVs and profile. Pick `collection` if the prototype belongs to more than one |
| `unique` | Give this object independent mesh data before changing its profile |
| `mark` | Replace the mesh profile with local `anchors`, optional `front` and `mobile`. Shared meshes require explicit `shared:true` or a prior `unique` |
| `append` | Append one trusted local mesh from a separate `library` and check its file `sha256`. Use the [generated append operation](prototypes.md). For a generic library supply `source_meters_per_unit` from its catalog |
| `texture` | Verify the PNG digest, copy the selected material to an object slot, replace one named image node and pack the new texture. Other linked users retain their materials |
| `collection`, `relink` | Create a collection, optionally below `parent`. Relinking makes the specified destination the object's sole collection |
| `rename`, `remove` | Change a name or remove an independent object from a copy. Update every name-based rule, caller and test that referred to it |

### Reuse a support profile

A wall-mounted cabinet needs a back plate and wall rather than a floor snap. For a freestanding cabinet, place multiple points inside the actual sole. A typical operation for the practice ticket machine is shown below.

```json
{
  "kind":"mark","object":"Ticket_A","shared":true,
  "front":[0,-1,0],"mobile":false,
  "anchors":[{
    "id":"Feet","kind":"ground","hosts":["Plaza"],
    "points":[[-0.2,-0.15,0],[0.2,-0.15,0],[-0.2,0.15,0],[0.2,0.15,0]],
    "direction":[0,0,-1],"tolerance_m":0.002,"embed_m":0.001,"reach_m":0.5
  }]
}
```

Points are in mesh-local Blender units. `direction` points toward the support in the same frame. World distances use meters. `ground`, `door` and `mount` record intent. `marked` checks all anchors on the requested instance. `front` compares the stored or supplied local direction with a world-space destination. Mark assets again when the destination's supporting object names change. Use `entry` and [the original section](entry-datum.md) before changing a door height.

## Choose a check

```json
{
  "scene":"build/practice/CoralGate.blend",
  "tests":[
    {"kind":"footing","id":"RightBase","object":"Ticket_B","hosts":["Plaza"]},
    {"kind":"path","id":"Walk","start_m":[0,-1.2,0],"end_m":[0,1.2,0],
     "width_m":0.92,"height_m":1.32,"spacing_m":0.2,"hosts":["Plaza"],"obstacles":["PierBoard"]}
  ]
}
```

Use `python tools/agent.py describe check KIND` to inspect one test. Each test needs a unique ID. A failed measurement or `UNMEASURED` row prevents the batch from passing. Inspect `data.checks.rows` for actual names and witnesses. A pass covers the listed tests and named inputs only.

| Test | What it establishes | Remaining decision |
|---|---|---|
| `contact`, `marked` | Local points lie on the subject. Signed rays meet named host faces between permitted embed and positive gap. Competing `obstacles` can reveal a wrong host | Check that the chosen anchors carry the load. No hit, a back face, excessive embed and a floating sole are distinct findings |
| `footing` | Samples downward horizontal triangles within `band_m` of the lowest vertex. Checks three inset corners and a centroid per triangle | For solid stairs use a flight section. For hidden skirts and accessories mark the actual support points |
| [`flight`](ground.md) | Sample a solid flight from finished grade to the door, including the underside, return faces, treads and optional sill | Keep the pavement separate. Open stringers require explicit supports |
| [`edge`](ground.md) | Follow a deck outline through its turns and check the raised curb, cap, deck and fascia at each station | Mark the true inner side and use separate runs beside intentional openings |
| `front` | Horizontal angle to `toward_m` is within `max_deg` | Check the real approach, sight line and readable signage |
| `portal` | At a local **mid-depth** threshold point, confirm both jambs and a lintel 1 mm to each side of the section. Then check a corridor including the frame itself | Set the test rectangle inside the actual opening. `frame_search_m` bounds the extra search per side. Slanted frames and archways may require a separate section |
| `path` | Clip triangles continuously against a straight or sloping walking strip. Sample its floor on a separate grid. Detect a closed shell enclosing the strip center | Include all relevant blockers, steps and neighboring paving. Use `segments` for multiple [start, end] pairs. Test turns, landings and the space between strips separately |
| `overlap` | Distinguish transverse cuts, same-facing coplanar overlaps and opposed contacts. `between` is the default. Use `within` for one asset or `all` for both | Inspect opposed faces, cutouts, hidden geometry and disconnected enclosures. A single inside witness supplements section tests for closed hosts |
| `joint` | Require a minimum summed area of opposing surfaces across two members. Scan both for duplicated finishes or transverse cuts first | Choose a threshold from the real joint. A skin, an internal landing and a structural bearing can require different rules |
| `assembly` | Build a graph of touching triangle components. Every part must reach one of the declared roots | Inspect the root supports separately. Point contact can connect a graph. Use `joint` when the contact area matters |
| `color` | Resolve a named local point and unit normal through the active UV0 and material slot to the underlying sRGB texel | Use an exact `hex` or a `role` in a profile, explicit `alpha` and optional `max_delta` in channel bytes. A single mark cannot judge a mural |

### Interpret contacts carefully

- **Supported faces.** Opposite normals on a post end and a floor form a possible seat. Report their measured area. An open decorative sheet may still flicker against its backing. Review its depth and purpose.
- **Conflicting surfaces.** Same-facing coincident material and transverse penetrations above the configured tolerance fail. Prefer a shared reveal, joined profile or cutout over two superimposed faces. Check the whole member after changing it.
- **Intentional allowances.** A small anchor embed can be declared in meters. A path's `floor_margin_m` allows low surface relief in the volume test. The independent grade check still uses `tolerance_m`. With the defaults these limits are 20 mm and 5 mm respectively. Preserve the original values when comparing repairs. Record any different project threshold and why it applies.
- **Scope.** An absent wall, terrain mesh or sidewalk cannot act as a host. Declare adjacent ground explicitly. The overlap scan uses triangle surfaces. It cannot prove arbitrary solid containment or infer the physical role of a transparent material. The containment supplement samples the first triangle centroid when a member fits inside a closed host's bounds. It does not inspect all detached islands for containment.

To accelerate `overlap` and `joint`, add `--native` on `check` or `edit` with a trusted `g++` or `clang++` on PATH. The launcher builds only the bundled [C++ source](../tools/native/sections.cpp) in a temporary directory for that invocation. No binary path is accepted in JSON. Batch related tests to amortize compilation. The default portable path works without a compiler.

## Bake a receiver

```json
{
  "scene":"build/practice/fixed/Scene.blend","out":"build/plaza-mask",
  "object":"Plaza","casters":["Ticket_A","Ticket_B","EastPost","WestPost","PierBoard"],
  "mobile":[],"radius_m":0.7,"power":1.4,"size":512,"samples":32,"margin":2
}
```

`ao` uses only the receiver and declared opaque casters in a temporary Cycles scene. Review the static list. Declare traffic and temporary objects in `mobile` or mark them on the asset. Common vehicle names are also recognized as a fallback. A movable receiver is isolated. For a prop library use `self_only:true`. Translucent materials, foliage cutouts and glass require a considered proxy or exclusion.

The receiver needs UV0 active for rendering and a non-overlapping UV1 named `AO` by default. The tool combines two ray distances, leaves a small visibility floor, applies `power` and reads the PNG back as linear Non-Color data. It never bakes the sun into the base color. `Visibility.png` covers one receiver only. Verify island spacing, bleed, contact darkness and the empty bay before binding a page. For larger bakes follow the [worked AO example](ambient-occlusion.md).

## Capture the result

Use [SD_A](sd-scale.md) for a temporary height comparison. Run `python tools/agent.py view example/arcade-scale.json` to check the soles against the plaza and render the station. The scale guide exists only for that call.

`view` uses a named camera or the active camera. The default `"engine":"SCENE"` keeps the engine saved in the file. Check `catalog` for `data.engine` before comparing scenes. A material can have different outputs for EEVEE and Cycles, so switching engines can change the appearance of glass, atmospheric shading and contact shadows.

```json
{
  "scene": "scenes/CoralQuay_Arcade.blend",
  "out": "build/arcade-preview",
  "camera": "GateView",
  "width": 1280,
  "samples": 12,
  "base_color": true,
  "preview_max_edge": 480,
  "preview_max_bytes": 49152
}
```

Save the request to a local JSON file and run `python tools/agent.py view REQUEST.json` from the repository root. Read `data.saved_engine`, `data.engine` and `data.samples` in the reply. An explicit `BLENDER_EEVEE` or `CYCLES` override lasts for this call only. Explicit Cycles uses CPU rendering with denoising. Both engines use 12 preview samples by default. Omit `samples` for other saved engines. The worker disables compositing, sequencer output, borders, multiview and stamps in memory. It never saves these changes.

Add `frame_objects` to fit static meshes in an independent orthographic camera. The full scene remains visible. `base_color:true` requests a matching unlit image from direct Principled UV0 textures on the all-engines output. An unsupported graph or engine returns `BASE_COLOR_UNAVAILABLE` with the lit image and a reason.

### Keep image requests small

- Inspect one or two entries from **`data.previews`** first. Each contains a local JPEG path, dimensions, byte count and SHA-256 digest. The reply never embeds image bytes. For many cameras, keep the full set local and send only the views needed for a decision.
- The default longest edge is 640 pixels and the default total is 98,304 bytes per call. `view` accepts `preview_max_edge` from 128 to 1024 and `preview_max_bytes` from 8192 to 262144. Passes share the byte limit equally. Quality and then dimensions decrease as needed. Set `"preview":false` and omit both limits to skip derivatives.
- `data.images` retains the full local PNG or JPEG files and their digests. Use originals for palette measurements, seams and fine wear. A smaller preview leaves the render resolution untouched. JPEG output omits render comments.
- `blockout` and `audit` with capture enabled use the same default thumbnail budget per request and retain their fixed EEVEE cameras. Audit verification continues to check the original PNGs. The separate `ao` operation still bakes in Cycles.

Keep all evidence local unless reviewed for release. Rendering alone leaves visual review open.
