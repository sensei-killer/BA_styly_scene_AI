# Working on a Blue Archive-inspired environment

## Start a new session

1. Run `python tools/agent.py` from the repo root for a compact menu. Run `python tools/agent.py doctor` for local prerequisites. Use `--blender` or `BLENDER_BIN` to select a trusted Blender 5.3 executable. No service, add-on, skill or game library is required.
2. Read `python tools/agent.py describe TOOL`. For an individual operation use `describe edit instance`, `describe check portal`, `describe prototype wall`, `describe textures measure` or `describe palette extract`. Use the large `describe` response only when you need the entire catalog.
3. Send `python tools/agent.py TOOL REQUEST.json` or one UTF-8 object to `python tools/agent.py TOOL -`. Resolve paths from the calling directory. Read `status`, `code`, `data` and `next` together. Exit 2 means invalid input, 3 a failed measurement or stale data, 4 a runtime error and 5 a pending review.
4. Choose a first run from the table below.

| Goal | Command | Expected result |
| --- | --- | --- |
| Try the CLI without Blender | `python tools/agent.py plan example/brief.json` | `PLAN_CHECKED` |
| Inspect the station arcade | `python tools/agent.py check example/arcade-check.json` | 21 checks pass |
| Inspect the station with a book return | `python tools/agent.py check example/book-return-check.json` | 19 checks pass |
| Compare street proportions | `python tools/agent.py view example/arcade-scale.json` | Temporary [SD_A](docs/sd-scale.md), sole gaps, lit and unlit views |
| Check texture scale | `python tools/agent.py textures example/texture-measure.json` | Measured UV0 density, color and local contrast by role |
| Practice surface repair | `python example/repair_daylight.py` | Reproduced faults, pinned previews, a saved copy and three fresh measurements |
| Rebuild the cabinet | `python tools/agent.py prototype example/book-return.json` | A new asset under `build/book-drop/` |
| Practice a repair | `python tools/agent.py practice example/practice.json` | Follow `data.steps`. The first check should flag `RightSole` and `Walk` |

See [the example client](example/assemble.py) for a complete build and repair.

## Choose the tool for the current task

| Task | Start with | What to return |
|---|---|---|
| Build a reusable mesh | [prototype](docs/prototypes.md), then `view` | Welded geometry, painted UV0, unbaked UV1, chart witnesses and append operation |
| Match texture density and detail | [textures](docs/textures.md) with `measure` and a reference report, then `fit` | Compare roles, pin the preview and remeasure the saved scenes at matching scale |
| Investigate a streak or a seam | [Daylight](docs/daylight.md) with `textures trace`, then `inspect` or `contacts` | First hit, chart and raw values, changed faces and a readback of both layers |
| Match a lit reference | `palette study` on labeled opaque PNG regions | Frame votes, appearance profile and measured differences from an optional target |
| Study color | [tones](docs/tones.md) for a local scene library or [palette](docs/palette.md) for PNGs | Source scope, alpha policy, measured or illustrative profile and exclusions |
| Modify a saved scene | [catalog, check and edit](docs/scene-tools.md) | Source digest, preview, new copy, readback and rerun of the affected tests |
| Inspect a connection | `check` with named `contact`, `joint`, `assembly`, `overlap`, `portal` or `path` | Support faces, units, signed gaps, conflicts and unmeasured subjects |
| Inspect painted color | `check` with a `color` test, then `view` | Actual UV0 texel, role, channel error and matched lit and unlit views |
| Preview one AO mask | `ao` with explicit casters and mobile exclusions | Linear visibility, coverage and readback. Use a separate bake for other receivers |
| Study references | `survey`, then examine representative meshes and renders | Source roles, measured ratios and uncertainty |
| Lay out a site before modeling | `plan` with [study.json](example/study.json), then `blockout` | Land boundary, clear roads and plazas, massing and unresolved work |
| Plan a detailed block | `plan` with a copy of [brief.json](example/brief.json) | Approved boundary, lot envelopes, frontage and camera assignments |
| Inspect planned massing | `blockout` with [blockout.json](example/blockout.json) | Editable building envelopes, numbered plan, entrance guides and unresolved transforms |
| Verify solid steps or a quay turn | [ground sections](docs/ground.md) with `describe check flight` or `describe check edge` | Grade, riser and sill witnesses or a continuous raised border with deck support |
| Troubleshoot an entrance | `entry` using the unpatched section | Datum choice, offset in meters or a request for a section |
| Practice the workflow | `build`, then `audit` with the supplied requests | Sunny Quay, four site views, a daylight/base color pair and the separate AO proofs |
| Bake or revise occlusion | [Classify receivers and contributors](docs/ambient-occlusion.md), then `audit` with `ao_probes` | Mask locations, contact and open readings, empty bay, move and rebake comparison |
| Finish a painted prototype | `inventory` with `face_objects`, then `audit` with `surfaces` and `paint_camera` | [UV spans and filtered detail](tools/README.md#inspect-a-painted-face), matched close-ups and visual findings |
| Inspect an existing scene | `inventory`, mark the supports, then `audit` | Exact scope, measurements, failures and excluded work |
| Check a reviewed block | `verify` with the audit directory | Stale evidence, outstanding visual decisions or a reviewed block |

`blockout` turns your brief into editable study volumes. `build` creates the four-shop example. For new geometry, use a prototype recipe, Blender or a project-specific generator. Preview edits before applying. Set `apply` to true only with the matching `base_sha256` and a fresh `out`. Check how a change affects linked users. The local editor handles static objects and refuses unsupported hierarchies. Use the same planning and review tools on the saved result. Read [the interface](docs/agent-workflow.md) for complete requests and [the building rules](docs/building-rules.md) before changing geometry.

## Work in this order

For camera checks, use the saved engine unless the task calls for an override. Read [the preview settings](docs/scene-tools.md#capture-the-result). Open one or two local `data.previews` thumbnails first. Keep other views on disk. Use the original `data.images` files for actual color measurements and inspect specific details at full resolution. Avoid attaching whole batches of renders to a request.

1. **Measure.** For the bundled SD scale, use [SD_A](scenes/SD_A.blend) at 0.9303 m high with eyes at 0.7474 m above the soles. Use `view` with `scale_guides` and named floor `hosts` at one entrance and one fixture. Keep review figures out of static bakes and final exports. Preserve the original files. Log which reference controls the plan, skyline, construction and scale. Measure the body without accessories. Mark unknowns. Use a fresh folder under `local/` for private inputs and `build/` for results.
2. **Plan.** Work in meters for the site. Reserve lots, walks, service access and entry clearances. Draw the approved land boundary and identify permitted overwater structures separately. Fix the plan, overview, street and low cameras. Review the study at the intended angles. Resolve plan failures before duplicating buildings.
3. **Build one corner.** Start with the shop wall, opening, roof and sidewalk. Model silhouette, thickness, recesses and contact surfaces. Paint fine divisions, packaging, decals and small color shifts. Use the district, block and function to give each object a stable ID. Separate the building, furniture and planting collections. Keep one prototype per reusable design.
4. **Check the entrance.** Find the original section before adding steps. Use the top for a flush entry and the bottom for a supported sill. Preserve an intentional stair flight and check both ends. Never snap the building to its lowest vertex. Compare all doors and attachments before moving the assembly.
5. **Dress and shade.** Give each prop group a use. Leave the door swing, boarding area and walking strip clear. Check tree roots and canopy gaps, four vehicle angles and both ends of every pier. Keep custom corner normals, sRGB base color on UV0 and separate linear AO on UV1 where used. Leave sunlight and reflections adjustable.
6. **Test.** Save a copy. Measure it against the brief and named checks. Inspect the same four views and any additional close-ups the task needs. A changed prototype affects all its instances. Recheck the affected blocks and rebake occlusion when geometry changes.
7. **Expand and hand off.** Repeat only the reviewed pattern. Recheck each site's ground, approach, lot envelope and visibility. Reimport an export into an empty scene. Report the tested importer, missing coverage, warnings and outstanding work. Keep helper figures, private files and logs out of the package.

## Before repeating a storefront

Follow the [paint workflow](docs/paint-workflow.md) on one corner first. Set the [pixel budget](docs/textures.md) in world meters. Compare detail against similar surfaces at the intended camera distance. Fine wear should fade before panel divisions and large lettering. Inspect at least one reference mesh, its UVs, and its base color in isolation. Write down what the viewer should see across the road, at the curb, and at arm's length. Budget dedicated UV space for the visible face, its exposed side and any part a person operates. Keep palette swatches for caps and small accents.

- Paint material and construction before distressing the surface. Match joints to the mesh, fasteners to supports and printed information to the shop. Vary the contents of windows and keep text upright on both sides.
- Compare the assigned UV corners with the intended art before duplicating anything with a front and back. An intact grille mapped onto a tailgate can score well on a detail test. Inspect the four vehicle views and scan repeated windows, paving and street markings from above for identical damage.
- Start a reported stain with a camera ray and a layer comparison. Test a sightline through a suspected gap with `expect`. For glazing split across wings, declare the building and its mesh names. Keep printed trim and fasteners out of continuous-strip repairs.
- After grading a painted atlas, repeat the same trim and glazing checks on the saved copy. Compare new marks with the old chart before editing. Inspect the linked users and padding, then verify the AO page independently.
- Give each wear mark a cause. Show exposed metal at a struck return, shoe scuffs near the ground and grain along a board. Leave quiet areas. Reject uniform grime, noisy flat swatches and a fully shaded prop that loses all its features in base color.
- Use `inventory` to find the actual quads and `audit` for the [named measurements](tools/README.md#inspect-a-painted-face). Provide matching daylight and unlit close-ups where the graph supports them. For a custom shader, capture equivalent base color evidence separately and state what the tool missed. Retain a human assessment of the reference match. A passing number cannot establish visual quality.

## Before signing off on ambient occlusion

- List receivers and casters in the [AO request](docs/scene-tools.md#bake-a-receiver). Keep moving traffic, temporary props and their shadows out of the site bake. Use an isolated local pass for the vehicle itself. Preserve the saved visibility of every object.
- Check the raw linear mask and a daylight pair with identical framing. Measure an open patch, a sheltered contact and several points under a removable object. Move that object and rebake. Compare the actual maps before accepting the result.
- For existing level floors or canopy tops, run [contact probes](docs/daylight.md#recover-linear-contact-shadows) before reserving a new UV1 patch. Compare both dark and bright residuals against unchanged thresholds. Review the caster list for each area.
- If a dark shape remains, inspect the real geometry and normals at the failed probe. Correct the obstruction or UVs and repeat the test. Keep base color and real-time sun shadows independent. Follow [the worked example](docs/ambient-occlusion.md).

## Interpret results conservatively

- `MASSING_CHECKED` covers the site and declared lot envelopes. Carry the protected areas into the full brief. `PLAN_CHECKED` concerns the detailed declarations. `INVENTORY_ONLY` counts objects. `TARGETS_CHECKED` covers just the named tests.
- `BLOCK_MEASURED` leaves visual decisions open. Inspect the images. Record only observations you actually made, using your own reviewer identity. Never impersonate the project owner or mark a required human sign-off on their behalf.
- `BLOCK_REVIEWED` applies to that scope and revision. It says nothing about other districts, engine performance or publication approval.
- On failure, preserve the first report. Identify the failing object, anchor, actual measurement, limit, and camera. Correct the cause on a copy. Use a new output path and rerun. Do not loosen a limit or exclude a failing object to make a test pass.
- End the task with the project and revision, paths to the work and evidence, counts and exclusions, issues fixed, tests still open, and the next concrete action. Keep missing evidence explicit.

For the full workflow, see [layout](docs/01-layout.md), [street design](docs/02-street.md), [surfaces](docs/03-surfaces.md), [delivery](docs/04-review.md), and [the postmortem](docs/lessons.md).
