# Run an environment task from an agent

[Start here](../AGENTS.md) / [Building rules](building-rules.md) / [Measurement details](../tools/README.md) / [Worked example](../example/README.md)

The interface is a local command. A caller needs to launch a process, read JSON, and open local files. Python 3.9 or later runs the CLI without packages. Blender 5.3 runs the scene operations. No service or installation inside Blender is required.

## Start without prior context

Run `python tools/agent.py` for the short task menu, then `python tools/agent.py doctor`. For a small schema request try `python tools/agent.py describe check path`. The original full `describe` catalog remains available. Read [the scene guide](scene-tools.md) for the generated repair exercise and [the prototype guide](prototypes.md) to author a new part. All command families share the JSON response below.

## Pick the shortest route

| Assignment | Calls in order | Stop and review |
|---|---|---|
| Repair an existing placement | `catalog`, `check`, preview `edit`, apply `edit`, `check`, `view` | Check linked users, stale AO and unaffected neighbors |
| Compare a character with the street | `catalog`, [`view` with `scale_guides`](sd-scale.md), `check` | Inspect the sole contact, eye line, doorway and control heights |
| Author a mesh | `prototype`, `view`, `edit`, `check`, `ao` | Confirm source units, bearing surfaces, printed charts and UV1 |
| Derive a local color profile | [tones](tones.md) for scenes or [palette](palette.md) for PNGs | Confirm UV0, coverage, alpha use, sampling bias and role selection |
| Learn from a reference library | `survey`, then inspect a representative set | Record proportions, shading and source limitations |
| Build a new street | `plan`, `blockout`, author a corner, `audit`, `verify` | Check the site before detailing. Check the pilot before repeating it |
| Fix a floating entrance | `inventory`, `entry`, edit a copy, `audit` | Stop for a section if evidence is missing |
| Check an existing asset | `inventory`, `audit` without a brief | Report the tested subjects, supports, tiles, painted faces and AO points |
| Rehearse the full review | `plan`, `blockout`, `build`, `audit`, inspect views, `verify` | See the failure controls below |

Run from the repository root. All paths in requests resolve against the caller's **working directory**, even when the request file lives elsewhere. Use local files you trust. Keep private data under `local/` or outside the repo. Give each run a new output directory under `build/`. The tools leave earlier results intact. Choose the Blender binary in the calling environment with `BLENDER_BIN` or pass `--blender "path/to/blender"`. The flag wins over the environment.

## Rehearse on Sunny Quay

```sh
python tools/agent.py describe
python tools/agent.py plan example/brief.json
python tools/agent.py entry example/entry.json
python tools/agent.py blockout example/blockout.json
python tools/agent.py build example/build.json
python tools/agent.py audit example/audit.json
python tools/agent.py verify example/verify.json
```

The last command should return `REVIEW_PENDING` and exit 5 the first time. Check that outcome explicitly in a script. Keep the output folders in [build.json](../example/build.json), [audit.json](../example/audit.json) and [verify.json](../example/verify.json) in sync when you rerun. A machine without rendering support can omit `width` and set `capture` and `render` to false in their respective requests. Verification then reports `VIEWS_REQUIRED`.

| File | What to inspect |
|---|---|
| `build/massing/Blockout.blend` and `layout.json` | The planned footprint, height interval midpoint, and positions of any entry guides |
| `build/pilot/scene/clean/SunnyQuay.blend` | The actual editable scene, with original meshes and materials |
| `build/pilot/scene/clean/atlas.json` | PNG path, padding and artwork rectangles in top-left pixel coordinates |
| `build/pilot/scene/clean/ao.json` | Returned as `data.ao`. UV1 pages, receivers, contributors, padding, distances and preview settings |
| `build/pilot/scene/faults/movement.json` | Returned as `data.movement` when `self_test` is enabled. Per-page differences after moving the van and a deliberate contamination control |
| `build/pilot/scene/clean/Occlusion.png` | Isolated mask on the shop. Compare `VanAO.png` with `EmptyBay.png` at the parking camera when rendering is enabled |
| `build/pilot/scene/faults/report.json` | Expected failures at the third shop, the beacon, and the asphalt wrap |
| `build/pilot/scene/clean/roundtrip.json` | Import comparison when FBX is enabled |
| `build/review/report.json` and `objects.csv` | Measurements, counts, exceptions, object and material IDs |
| `build/review/views/` | Four site views and two matching close-ups. Inspect all six images and cover any hidden areas |
| `build/review/manifest.json` and `review.json` | Input and output fingerprints, then the editable visual record |

![An orthographic view of four stores, a crosswalk and the end of the pier](images/plan.jpg)

## Call and parse

Run `python tools/agent.py TOOL REQUEST.json` or send a single UTF-8 JSON object to `python tools/agent.py TOOL -`. Use a process argument list. Check the exit code and parse the single JSON object on stdout. Blender writes diagnostics to local log files. Keep responses and logs private because they can contain machine paths.

```python
import json
import subprocess
import sys

def call(tool, request):
    run = subprocess.run(
        [sys.executable, "tools/agent.py", tool, "-"],
        input=json.dumps(request).encode("utf-8"),
        stdout=subprocess.PIPE,
        check=False,
    )
    response = json.loads(run.stdout)
    if response["version"] != "1.0" or response["tool"] != tool:
        raise RuntimeError("Unexpected response")
    return run.returncode, response

code, answer = call("entry", {"datum": "unknown"})
if code == 5:
    print(answer["next"])
```

`describe TOOL` returns one input schema, prerequisites and a guide. `describe TOOL VARIANT` gives a focused subset for a single kind of prototype, edit, check or palette operation. `describe` returns `data.tools` with each name, description and `inputSchema`. `data.file_schemas` describes the early study, detailed brief, check configuration, palette profile and practice settings. These use JSON Schema 2020-12. Semantic checks such as distinct IDs, measured ranges and matched door rules also run in Python. Reject unsupported protocol versions and avoid treating an empty result as a pass.

A compact response to a request for an unknown section looks like this.

```json
{
  "version": "1.0",
  "tool": "entry",
  "status": "needs_review",
  "code": "MEASURE_SECTION",
  "data": {"decision": "MEASURE_SECTION", "offset_m": null},
  "next": "Recover the original section. Check both sides of the landing, the first riser and the top tread in world space."
}
```

| Exit | Status | Caller action |
|---:|---|---|
| 0 | `ok` | Read `code` to learn what actually passed |
| 2 | `invalid` | Fix the request, unsupported field, input path, or configuration |
| 3 | `failed` | Keep the report. Correct the design, stale evidence, or rejected view |
| 4 | `error` | Inspect `data.log` or `data.message`. Check the local Blender process and files |
| 5 | `needs_review` | Get the missing measurements or inspect the views. Avoid an automatic retry loop |

## Connect your own project

### 1. Survey and inventory

Save each of the next three requests as a separate JSON file and use the indicated tool. The paths work after building Sunny Quay. Substitute your own paths for a real project.

**Survey one trusted file** with `python tools/agent.py survey local/survey.json`. A directory recursively includes its Blender files. Keep the output outside the source tree.

```json
{"source":"build/pilot/scene/clean/SunnyQuay.blend","out":"build/survey-01"}
```

Inspect `survey.json`. Cross-check several meshes and source renders. The statistics omit paths and object names. Inspectors still need to identify the original entrance, unwrap and normal treatment.

**Index a saved scene** with `python tools/agent.py inventory local/inventory.json`.

```json
{"scene":"build/pilot/scene/clean/SunnyQuay.blend","out":"build/index-01"}
```

Use `objects.csv` to identify the correct collection, meshes and supports. The index reports world origins in scene units. Multiply by `meters_per_unit`. `INVENTORY_ONLY` has no contact or site coverage.

**Run selected tests** with `python tools/agent.py audit local/targets.json`.

```json
{
  "scene": "build/pilot/scene/clean/SunnyQuay.blend",
  "checks": "example/checks.json",
  "out": "build/targets-01"
}
```

The [configuration](../example/checks.json) names the actual subjects and supports. Include at least one contact, repeating texture or painted quad. Use `id` for multiple contacts on one object. The [measurement guide](../tools/README.md) covers units, sampling, ray direction, coordinate systems, UV and normal checks, and limits. `TARGETS_CHECKED` cannot substitute for a block review.

### 2. Lay out the site, then measure a pilot block

**Early study.** When only the land and proposed volumes are known, start with [study.json](../example/study.json). It marks an irregular shoreline, ten envelopes, a public street, a promenade, a square and a pedestrian path. No mesh IDs, human-scale dimensions or entry count are required.

```sh
python tools/agent.py plan example/study.json
python tools/agent.py blockout example/study-build.json
```

Expect `MASSING_CHECKED` with `data.not_checked`, then `BLOCKOUT_BUILT`. Inspect `build/campus/plan.png`, `overview.png` and the editable scene. The optional `reserves` array defines rectangular no-build zones. Gray-blue areas in the study show these reservations. A lot cannot overlap a reserve. Reserves can intersect each other at crossings or extend past the parcel. The tool does not test street connectivity, terrain or land ownership.

**Detailed brief.** Carry the approved lot fields, boundary and reserves forward. Use a new revision. Remove the early `stage` field and add the opening, mesh, camera, obstacle and activity data. Supplying an early study to `audit` returns `INVALID_REQUEST`. Copy [brief.json](../example/brief.json) and [checks.json](../example/checks.json) to your project. Set the project, revision, boundaries, lot IDs, cameras and limits from measured references. Record decisions and unknowns in your project notes. Use a fresh revision when any approved decision changes.

- Each lot corresponds to one direct mesh object, with a separate expected mesh ID. Specify its world XY center, size, yaw in degrees and allowed total height range in meters. Assign actual rectangular door corners in object-local units. See the [geometry rules](building-rules.md).
- Optionally give a lot a `frame`. Its origin uses world meters. Each positive scale component is meters per local unit along that axis. The prototype follows the lot yaw with local +Z upright. The plan can then check proposed door dimensions before modeling. The audit compares the measured origin and three transformed unit axes against this frame with the anchor tolerance. Omit the frame when its transform is unknown. The audit still checks the actual geometry.
- Use `plan` with the brief itself. A passing result is `PLAN_CHECKED`. Inspect `entries`, `framed_entries` and density. Preserve the approved frontage length and list each usable group once.
- Run `blockout` with a request like [blockout.json](../example/blockout.json). This works with your own valid brief. It produces a level massing study at Z = 0. Blue and green envelopes fill the lots up to the midpoint of each approved height range. Orange polygons show the XY projection of framed approaches. See `unplaced_entries` in `layout.json` for missing transforms. Flat plan graphics cannot resolve stairs or grade changes.
- For the plan view in Blender, show `02_Plan`, hide `03_Envelopes` and use `Study_Plan`. Reverse the collection visibility for `Study_Overview`. When rendering, change both viewport and render visibility. Set `capture` to true to save both PNGs automatically. These study cameras are separate from the final four cameras.

### 3. Author and measure one real corner

Build in a separate production scene. Use the study for alignment. Finish one entrance, a side wall and a change of grade before duplicating a prototype. `build` is a reproducible four-shop exercise. It takes an optional `settings` path to a compatible copy of [scene.json](../example/scene.json). Keep one of each shop sign, six site camera roles and one to twelve upper floors. An optional `Paint` camera defaults to the demonstration close-up. Update your project brief to match any intended changes. A custom brief alone never generates finished architecture.

Use `entry` with [a measured section](../example/entry.json) for level, upright entrances. A negative offset means lower the original assembly. Pick one datum. For an unknown section or original stair flight, send `{"datum":"unknown"}` or `{"datum":"stairs"}`. Never insert invented dimensions. See [the four worked cases](entry-datum.md).

Run `audit` with [a block request](../example/audit.json). Enable `require_uv0` and `require_custom_normals`. Enable `require_english_ids` only if your project uses the sample naming convention. Match every declared entry to a sill rule on the correct object and supply at least five probes. Assign the obstacle collections, distinct group members and four cameras. Use `capture: true` and optionally `width` from 320 to 4096 for 16:9 EEVEE views.

A failed audit includes the first 20 errors in the response. Read the complete `report.json`. Keep the scope and time of the failure. See `data.repairs` for where to restart. Use a new output folder after the fix. An error detected before Blender starts may leave no files.

### Inspect surfaces before you expand the block

To discover which parts of an object use each image, pass the exact IDs in `face_objects` to `inventory`. This example reads the scene produced by `build`.

```json
{
  "scene": "build/pilot/scene/clean/SunnyQuay.blend",
  "face_objects": ["Market_B04_Soda_01", "Market_B04_Shop_03"],
  "out": "build/faces"
}
```

To check a static bake, pick local surface points from the mesh. Add `ao_probes` to the checks. Include open and sheltered points, an expected image and a linear range for each. Inspect `report.json` for `AO_SOURCE` or `AO_VISIBILITY`. The [AO procedure](ambient-occlusion.md) covers a second bake with the van moved. These extra controls remain separate from the five visual decisions.

Open `data.faces`. Match the local center and normal against the model. Select a visible panel, a working part and a large material field. Copy their anchors into `surfaces`, set a meaningful ID and choose limits from good and bad samples. Run a targeted audit first. [The full method](../tools/README.md#inspect-a-painted-face) explains the two measurements and the supported material graph.

For a block review, set `paint_camera` in the checks to a fixed close-up and turn on `capture` in the audit request. The standard four site views stay intact. The additional `paint.png` and `base_color.png` share a camera. They require one extra decision, `paint`. Both files participate in verification. Configurations without a paint camera keep the original four decisions. When no paint rules were supplied, report that omission explicitly.

| Code | Repair |
|---|---|
| `PAINT_TARGET` | Look up the local quad again. The specified center and normal must match exactly one face in scope. |
| `PAINT_SOURCE` | Reconnect the export shader, image and UV0. For an unsupported graph, provide a direct export copy or record a separate manual inspection. |
| `PAINT_SPAN` | Check for a palette lookup, folded UVs or a chart too small for the selected part. |
| `PAINT_FLAT` | Examine the unlit image. Restore the intended material, mechanical or product detail. Avoid adding noise to raise the score. |

### 4. Record the visual review

`BLOCK_MEASURED` means the configured tests passed. Start with the small local JPEGs in [`data.previews`](scene-tools.md#keep-image-requests-small). Inspect each original PNG in `views/` locally before recording the review. Enter your own reviewer name or handle in `review.json`. Change only `reviewer`, each view's `status` and its `observation`. Leave a view pending until you actually inspect it. A new record contains entries like this.

```json
{
  "camera": "Cam_Sill",
  "question": "Check the original threshold section, risers, grass edges, support and flicker.",
  "status": "PENDING",
  "observation": ""
}
```

Use `PASS` with a concrete observation for a satisfactory view. Use `FAIL` with a location, symptom and needed correction for a defect. If a door is hidden, add a close-up to the evidence before deciding. Never change a pending review to make a command exit successfully.

Run `verify` with the audit **directory** as shown in [verify.json](../example/verify.json). It checks SHA-256 fingerprints for the scene, brief, checks, tracked external image and library files, report, index and captured views. Missing or changed evidence returns `STALE_EVIDENCE`. A missing render set returns `VIEWS_REQUIRED`. A rejected view returns `REVIEW_REJECTED`. A blank name, blank observation or pending view leaves `REVIEW_PENDING`.

`BLOCK_REVIEWED` means the record is complete for this revision. Hashes detect accidental changes. They cannot establish reviewer identity, image quality or project owner approval. The audit does not expand collection or Geometry Nodes instances, track all nested resources, discover unmarked entrances, prove a continuous route, or test a game engine.

## Close the task

Return the project and revision, the editable result, measured scope, actual counts, exclusions, evidence directory, failures repaired, remaining decisions and importer tested. Include the next action for every open item. Follow the [handoff guide](04-review.md) for larger projects. Rerun the affected tests after any change to geometry, materials, cameras or exports.

For reproducible positive and negative controls, run [the Blender smoke test](../tests/blender_smoke.py) as described in [verification](verification.md).
