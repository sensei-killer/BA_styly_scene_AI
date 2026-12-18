# Working on a Blue Archive-inspired environment

Use this file as the starting point for a scene task. The artist's brief defines the project. The numbers in the example apply to one practice block. Keep this repository and its commit messages in English. Keep private reviews, source art, game assets, and generated builds out of Git.

## Choose the tool for the current task

Run `python tools/agent.py describe` from the repo root to get the operations, JSON input schemas, exit codes, and repair guidance. Call `python tools/agent.py TOOL REQUEST.json` or send one UTF-8 object to `python tools/agent.py TOOL -`. Specify a trusted installed Blender with `--blender` or `BLENDER_BIN`. Read the single JSON response. Use `status`, `code`, `data`, and `next` together.

| Task | Start with | What to return |
|---|---|---|
| Study references | `survey`, then examine representative meshes and renders | Source roles, measured ratios and uncertainty |
| Lay out a site before modeling | `plan` with [study.json](example/study.json), then `blockout` | Land boundary, clear roads and plazas, massing and unresolved work |
| Plan a detailed block | `plan` with a copy of [brief.json](example/brief.json) | Approved boundary, lot envelopes, frontage and camera assignments |
| Inspect planned massing | `blockout` with [blockout.json](example/blockout.json) | Editable building envelopes, numbered plan, entrance guides and unresolved transforms |
| Troubleshoot an entrance | `entry` using the unpatched section | Datum choice, offset in meters or a request for a section |
| Practice the workflow | `build`, then `audit` with the supplied requests | Sunny Quay, four site views, a daylight/base color pair and the separate AO proofs |
| Bake or revise occlusion | [Classify receivers and contributors](docs/ambient-occlusion.md), then `audit` with `ao_probes` | Mask locations, contact and open readings, empty bay, move and rebake comparison |
| Finish a painted prototype | `inventory` with `face_objects`, then `audit` with `surfaces` and `paint_camera` | [Surface worksheet](templates/surfaces.csv), short UV spans, filtered detail, matched close-ups and visual findings |
| Inspect an existing scene | `inventory`, mark the supports, then `audit` | Exact scope, measurements, failures and excluded work |
| Check a reviewed block | `verify` with the audit directory | Stale evidence, outstanding visual decisions or a reviewed block |

`blockout` turns your brief into editable study volumes. `build` creates the four-shop example. For original work, model the requested geometry in Blender or a project-specific generator. Use the same planning and review tools on the saved result. Read [the interface](docs/agent-workflow.md) for complete requests and [the building rules](docs/building-rules.md) before changing geometry.

## Work in this order

1. **Measure.** Preserve the original files. Log which reference controls the plan, skyline, construction and scale. Measure the body without accessories. Mark unknowns. Use a fresh folder under `local/` for private inputs and `build/` for results.
2. **Plan.** Work in meters for the site. Reserve lots, walks, service access and entry clearances. Draw the approved land boundary and identify permitted overwater structures separately. Fix the plan, overview, street and low cameras. Review the study at the intended angles. Resolve plan failures before duplicating buildings.
3. **Build one corner.** Start with the shop wall, opening, roof and sidewalk. Model silhouette, thickness, recesses and contact surfaces. Paint fine divisions, packaging, decals and small color shifts. Use district, block and function in English IDs. Separate the building, furniture and planting collections. Keep one prototype per reusable design.
4. **Check the entrance.** Find the original section before adding steps. Use the top for a flush entry and the bottom for a supported sill. Preserve an intentional stair flight and check both ends. Never snap the building to its lowest vertex. Compare all doors and attachments before moving the assembly.
5. **Dress and shade.** Give each prop group a use. Leave the door swing, boarding area and walking strip clear. Check tree roots and canopy gaps, four vehicle angles and both ends of every pier. Keep custom corner normals, sRGB base color on UV0 and separate linear AO on UV1 where used. Leave sunlight and reflections adjustable.
6. **Test.** Save a copy. Measure it against the brief and named checks. Inspect the same four views and any additional close-ups the task needs. A changed prototype affects all its instances. Recheck the affected blocks and rebake occlusion when geometry changes.
7. **Expand and hand off.** Repeat only the reviewed pattern. Recheck each site's ground, approach, lot envelope and visibility. Reimport an export into an empty scene. Report the tested importer, missing coverage, warnings and outstanding work. Keep helper figures, private files and logs out of the package.

## Before repeating a storefront

Follow the [paint workflow](docs/paint-workflow.md) on one corner first. Inspect at least one reference mesh, its UVs, and its base color in isolation. Write down what the viewer should see across the road, at the curb, and at arm's length. Budget dedicated UV space for the visible face, its exposed side and any part a person operates. Keep palette swatches for caps and small accents.

- Paint material and construction before distressing the surface. Match joints to the mesh, fasteners to supports and printed information to the shop. Vary the contents of windows and keep text upright on both sides.
- Compare the assigned UV corners with the intended art before duplicating anything with a front and back. An intact grille mapped onto a tailgate can score well on a detail test. Inspect the four vehicle views and scan repeated windows, paving and street markings from above for identical damage.
- Give each wear mark a cause. Show exposed metal at a struck return, shoe scuffs near the ground and grain along a board. Leave quiet areas. Reject uniform grime, noisy flat swatches and a fully shaded prop that loses all its features in base color.
- Use `inventory` to find the actual quads and `audit` for the [named measurements](tools/README.md#inspect-a-painted-face). Provide matching daylight and unlit close-ups where the graph supports them. For a custom shader, capture equivalent base color evidence separately and state what the tool missed. Retain a human assessment of the reference match. A passing number cannot establish visual quality.

## Before signing off on ambient occlusion

- Fill in the [bake sheet](templates/occlusion.csv). Keep moving traffic, temporary props and their shadows out of the site bake. Use an isolated local pass for the vehicle itself. Preserve the saved visibility of every object.
- Check the raw linear mask and a daylight pair with identical framing. Measure an open patch, a sheltered contact and several points under a removable object. Move that object and rebake. Compare the actual maps before accepting the result.
- If a dark shape remains, inspect the real geometry and normals at the failed probe. Correct the obstruction or UVs and repeat the test. Keep base color and real-time sun shadows independent. Follow [the worked example](docs/ambient-occlusion.md).

## Interpret results conservatively

- `MASSING_CHECKED` covers the site and declared lot envelopes. Carry the protected areas into the full brief. `PLAN_CHECKED` concerns the detailed declarations. `INVENTORY_ONLY` counts objects. `TARGETS_CHECKED` covers just the named tests.
- `BLOCK_MEASURED` leaves visual decisions open. Inspect the images. Record only observations you actually made, using your own reviewer identity. Never impersonate the project owner or mark a required human sign-off on their behalf.
- `BLOCK_REVIEWED` applies to that scope and revision. It says nothing about other districts, engine performance or publication approval.
- On failure, preserve the first report. Identify the failing object, anchor, actual measurement, limit, and camera. Correct the cause on a copy. Use a new output path and rerun. Do not loosen a limit or exclude a failing object to make a test pass.
- End the task with the project and revision, paths to the work and evidence, counts and exclusions, issues fixed, tests still open, and the next concrete action. Keep missing evidence explicit.

For the full workflow, see [layout](docs/01-layout.md), [street design](docs/02-street.md), [surfaces](docs/03-surfaces.md), [delivery](docs/04-review.md), and [the postmortem](docs/lessons.md).
