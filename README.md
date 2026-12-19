# Blue Archive-inspired environments for Blender agents

Plan a street, build reusable low-poly parts, paint their surfaces and inspect a saved Blender scene. The local JSON interface brings SceneDesk's placement and editing tools into the original Sunny Quay art workflow. The examples build from source. No game files, background server, AI account or Blender add-on are required.

**[Agent instructions](AGENTS.md)** / [Edit and repair a scene](docs/scene-tools.md) / [Make a prototype](docs/prototypes.md) / [Street colors](docs/tones.md) / [Building rules](docs/building-rules.md)

![Coral Quay. A ticket machine and a parcel locker flank a walk between yellow rails. The glazed wall has an open doorway.](docs/images/arcade-day.jpg)

## Start in a new session

Use Python 3.9 or newer from the repository root. These commands work with the standard library alone.

```sh
python tools/agent.py
python tools/agent.py doctor
python tools/agent.py describe edit instance
python tools/agent.py plan example/brief.json
python tools/agent.py palette example/palette-demo.json
```

The first command returns a compact task menu. `describe TOOL` gives the input schema for one operation. `describe TOOL VARIANT` narrows it to one kind of edit, check, prototype or palette task. `describe` still returns the complete catalog. Pass a JSON file or `-` for UTF-8 stdin. Each request returns **one JSON object**. Paths resolve from the caller's working directory.

For scene work, choose a trusted Blender installation. We tested Blender 5.3. Use `--blender "path/to/blender"`, set `BLENDER_BIN`, or put `blender` on PATH. `doctor` lists candidates without executing them. Pillow is optional for PNG palette operations. A C++17 compiler is optional for accelerated surface checks.

## Try an actual repair

```sh
python tools/agent.py practice example/practice.json
python tools/agent.py check build/practice/broken.json
```

**Expect exit 3 on the second command.** The right machine floats by 11 mm. An 18 mm sign cuts through the walking strip between floor probes. The generated requests include a preview and a source-pinned repair.

```sh
python tools/agent.py edit build/practice/preview.json
python tools/agent.py edit build/practice/apply.json
python tools/agent.py check build/practice/recheck.json
python tools/agent.py view build/practice/view.json
```

Expect `EDIT_PREVIEW`, `EDIT_SAVED`, `CHECK_PASSED` and `VIEWS_RENDERED`. Open `build/practice/fixed/Scene.blend`. The source stays unchanged. The [repair guide](docs/scene-tools.md) explains the measurements, AO and limitations. For a second run, change `out` in a copy of the initial request and use the returned `data.steps`.

## Build the storefront shown above

```sh
python example/assemble.py --out build/arcade
```

This [example client](example/assemble.py) calls the same JSON tools. It repairs the gate, builds a [wall](example/shop-wall.json), a [parcel cabinet](example/shop-case.json) and a [return rail](example/shop-rail.json), places linked copies and measures the result. Inspect `build/arcade/joined/Scene.blend` and both images in `build/arcade/views/`. All requests and replies stay in the new output folder. Add `--no-render` to skip images.

| Task | First action |
|---|---|
| Author a new object | [Change a prototype recipe](docs/prototypes.md), check the painted faces, then insert its `append_op` into an edit |
| Inspect a real street | [Catalog nearby meshes](docs/scene-tools.md), declare supports and roads, preview edits and check a new copy |
| Study a game-inspired palette | Compare [24 measured color bands](docs/tones.md) with [24 original design colors](docs/palette.md), or measure authorized local sources |
| Bake AO | [Preview one receiver](docs/scene-tools.md#bake-a-receiver) or [rebuild the Sunny Quay pages](docs/ambient-occlusion.md) |
| Plan and review a larger project | Follow the [full agent workflow](docs/agent-workflow.md) and [surface guidance](docs/paint-workflow.md) |

## Review a complete block

```sh
python tools/agent.py entry example/entry.json
python tools/agent.py blockout example/blockout.json
python tools/agent.py build example/build.json
python tools/agent.py audit example/audit.json
python tools/agent.py verify example/verify.json
```

Expect `BLOCK_MEASURED` from the audit. The first verification returns `REVIEW_PENDING` with exit 5. Inspect the four site images and the matched pair of close-ups in `build/review/views/`. Record five decisions in `build/review/review.json`. Verify again. A changed scene or stale image invalidates the review.

**Starting a new design before you have meshes?** Copy [the Harbor Campus study](example/study.json). Set the boundary, building uses, height ranges and space reserved for streets and plazas. These two commands create a numbered site plan and editable massing study without inventing door or prop names.

```sh
python tools/agent.py plan example/study.json
python tools/agent.py blockout example/study-build.json
```

| Harbor Campus lot plan | The same lots in Blender |
|---|---|
| ![Ten numbered building envelopes and four public reservations.](docs/images/campus-plan.jpg) | ![Angled bird's-eye view of a tower and surrounding buildings.](docs/images/campus-overview.jpg) |

Open `build/campus/Blockout.blend`. Author one real corner in a separate scene. Use the full [block brief](example/brief.json) once you can measure the doors. The `build` command generates the fixed Sunny Quay exercise.

**For an existing project**, use `catalog` for linked users and source identity. Use `inventory` to count objects and inspect selected quads. Adapt the [example checks](example/checks.json) and brief to the actual objects, cameras and site. Run `audit` with just the checks for a targeted inspection or add a brief for a full block review.

## The practice block

How do you make a city feel big from the air and lived in at eye level? Start with a block small enough to finish. Give it a storefront, a path to the water, and a reason for someone to stop along the way. Then check the scene from the sidewalk before you repeat it across the map.

This unofficial field guide grew out of a single-island city project. **Sunny Quay**, the original practice scene below, builds from scratch in Blender. All of its geometry, signs, textures, and camera views come from the code in this repo. You don't need game files, an image generator, an API key, or a particular AI assistant.

![Sunny Quay in Blender. A yellow delivery van outside Salt Cafe and Mint Market, with a lighthouse on the pier.](docs/images/street.jpg)

[Plan a city](docs/01-layout.md) / [Build the demo](example/README.md) / [Troubleshoot a scene](docs/lessons.md) / [Audit your own files](tools/README.md)

## What survives when you turn off the lights?

| Earlier base color | Current base color |
|---|---|
| ![Large solid panels on the vending machine.](docs/images/cooler-before-base.jpg) | ![Product labels, controls, a louvered service panel and wear on the steel lip.](docs/images/cooler-base.jpg) |

The revised machine has 48 quads. The shelf stock, warning labels, control panel graphics and edge wear live in the PNG. The whole block uses 708 fewer triangles across instances than the earlier version. See [how to design the artwork](docs/paint-workflow.md) and [check the pixels a face actually uses](tools/README.md#inspect-a-painted-face).

## What stays on the road when the van leaves?

| The same shop with deeper contact shading | Isolated ambient occlusion |
|---|---|
| ![Daylight preserves the printed prices and worn metal beside the bakery.](docs/images/ao-shop.jpg) | ![Dark contact at the machine base, tree root, window returns and sidewalk.](docs/images/ao-shop-mask.jpg) |

[The AO walkthrough](docs/ambient-occlusion.md) separates permanent surfaces from moving traffic. It includes UV1 layout, a Cycles bake, ten measured points and a test that deliberately burns a vehicle footprint into a temporary road map. Run the [probe check](tools/README.md#probe-ambient-occlusion) on your own block.

## Run the standalone Blender demo

From the repo root, run the following command with Python 3.9+ and Blender 5.3. If Blender isn't on your PATH, replace the second `blender` with the quoted path to the executable. Pick a new output folder for each run.

```sh
python tools/run.py --blender blender --out build/session-01 --self-test --render
```

Open `build/session-01/clean/SunnyQuay.blend` and compare it with `build/session-01/faults/SunnyQuay.blend`. Each folder contains an object index and a JSON audit. The clean build also exports an FBX, imports it into an empty scene, and writes `roundtrip.json`. Leave off `--render` to skip the EEVEE stills on a machine without a display.

| The center clears the edge | The full base is supported |
|---|---|
| ![The lighthouse hangs over the end of the pier.](docs/images/pier-fault.jpg) | ![The pier extends past the base of the lighthouse.](docs/images/pier.jpg) |

The lighthouse on the left would pass a center-point test. Only **51.56%** of the samples inside its footprint have support at the right height. The [other two comparisons](example/README.md) show a floating storefront and a seam in the asphalt. The self-test expects all three errors in the faulty build and prints `DONE` when the results match.

## Take a scene from reference to handoff

| Stage | Key decision | What to keep |
|---|---|---|
| [1. Layout](docs/01-layout.md) | Which reference sets the coastline, street grid, and skyline? | [Project brief](templates/brief.md), approved plan, fixed cameras |
| [2. A block at eye level](docs/02-street.md) | Which details need depth, and which can you paint? | [Prototype sheet](templates/prototypes.csv), entry points, street furniture and tree variations |
| [3. Surfaces and shading](docs/03-surfaces.md) | How do you keep walls flat, tree canopies soft, and sunlight adjustable? | Base color on UV0, separate ambient occlusion on UV1, corner normals |
| [4. Review and delivery](docs/04-review.md) | How do you catch gaps, intersections, and export changes? | [Review checklist](templates/review.csv), object index, before-and-after views, import results |

**Working with AI?** The [task briefs](docs/ai-briefs.md) split the job into reference analysis, blockout, street dressing, and review. Lock the 3D layout and cameras before asking for variations on a storefront or roof.

**Already have a scene?** [Survey your references](tools/survey.py) for aggregate mesh and shading statistics. Use the [read-only scene audit](tools/review.py) to check naming, shared meshes, UVs, normals, marked contact points, painted faces, and repeating textures. The [tool guide](tools/README.md) explains what each check covers.

## What went wrong on the island

- [Should the building sit lower, or does it need steps?](docs/entry-datum.md) Four ordinary entrances picked up extra steps during repairs. Learn how to spot a misplaced doorway and when to keep a staircase. Download the repo and open the [entry calculator](tools/entry.html) to compare four measured cases.
- [How did four floating lighthouses survive a door inspection?](docs/lessons.md) The postmortem also covers storefront columns, overlapping stairs, hillside trees, windshields, texture seams, and names that lost their meaning.
- [How large was the original project?](docs/case-study.md) We reviewed 52 reference scenes and built 15 districts with 20,928 city objects. The teaching block uses 72 mesh objects so you can follow one change all the way through export.

## Scope

This is an independent project with no official affiliation. The repository includes the guide, scripts, templates, and renders from the original demo. The game models, characters, third-party concept art, private reference files, and full city project stay outside the repo. Use references and assets you have permission to use.

See the [verification notes](docs/verification.md) for test results and limits. The example stops at Blender's FBX round trip. It includes no Unity materials or bindings and hasn't been tested in the Unity Editor. No license has been added.
