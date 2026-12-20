# Verification notes

[Home](../README.md) / [Sunny Quay](../example/README.md) / [Tool coverage](../tools/README.md)

## Test texture scale

Run `python tests/texture_smoke.py --blender blender` for the [texture workflow](textures.md). The test compares the bundled arcade against a reference, exercises numerical failures and missing roles, fits a synthetic grid and verifies the reopened result, including a second UV set and linked objects.

## Test the agent interface

Run `python tests/view_smoke.py --blender blender` to verify [camera previews](scene-tools.md#capture-the-result). A temporary swatch has separate EEVEE and all-engines outputs. The test reopens pixels from the renders and thumbnails, checks both engine overrides, covers a saved Workbench scene and verifies that the source files stay unchanged. It also checks a tall frame, disabled previews, byte limits, JPEG metadata and a missing unlit pass. Run `python tests/scale_smoke.py --blender blender` for paired UV0 views with temporary scale guides.

The [CLI](agent-workflow.md) uses Blender for the survey, massing study, example build, inventory and scene audit. The planner, entry calculation and record verification use standard Python.

```sh
python tests/blender_smoke.py --blender blender
```

This integration test launches the tools from a fresh directory with spaces in its name. It runs all eight operations, checks that both study renders were written, tests builds with and without an FBX export, and checks that failed measurements cannot produce a review record. It leaves a successful visual record pending. Temporary files are removed when the test exits.

| Check on the four-store block | Observed result |
|---|---|
| Early site study | Ten massing envelopes and four reservations. No door guides or production review without the full brief |
| Planned lots and approaches | Four lots sharing edges and four framed approaches. The study marks each one on the plan |
| Saved geometry | Four objects on the expected mesh IDs. Total heights of 6.273 m and 7.763 m. Each door measures 1.3871 H by 1.5473 H |
| Street activity | Three declared groups on a 16 m frontage. The approach test considers 32 objects from the two named collections |
| Recreated older geometry | Five successful contact rules, four trim overflows of 0.022 m, and four obstructed fronts. See [the vending machine section](images/approach.svg) |
| Corrected geometry | No overflows or obstructions with the same limits |
| Visual review | Five outstanding decisions covering four site views and a paired paint close-up. Verification requires views when capture is disabled. Editing the brief invalidates the first report |

## Reproduce the demo

We tested on Windows with Blender 5.3.0, Python 3.9.13 for the launcher, and the default seed of 1207. Building, auditing, and exporting run in separate background processes with factory settings and automatic script execution disabled. Use a fresh output directory each time.

```sh
python tools/run.py --blender blender --out build/repro-01 --self-test --render
```

| Check | Result |
|---|---|
| Clean scene | 72 mesh objects, 26 unique meshes, 17,108 triangles counted once per mesh, 35,966 across instances, and 6 materials |
| Doors | Five samples per shop across four shops. All pass in the clean scene. Only shop 03 moves up 0.110 m in the faulty scene |
| Lighthouse | 1,313 samples inside the disk and 164 around the rim. All pass in the clean scene. About 51.56% of the interior samples pass in the faulty scene |
| Asphalt | Both axes at five resolutions from 512 x 512 down to 32 x 32. All pass in the clean scene. Only U fails in the faulty scene |
| Painted charts | 24 named quads passed. The cooler side measured 179 px and 30.19 detail units. The kick plate measured 65 px and 9.81 units. See [the method](../tools/README.md#inspect-a-painted-face) |
| Earlier version | The previous block used 18,184 unique triangles and 36,674 across instances. The revision moves repetitive curb, sign and paving geometry into the atlas |
| UV1 | 18 receiving meshes, 4,807 padded charts on two 2048 and two 1024 pixel square pages. Each 8-bit PNG stores equal RGB channels |
| Ambient occlusion | All ten [declared probes](../example/checks.json) passed. Moving and rotating the van changed zero of 10,485,760 mask texels in this run |
| Failure controls | Including the van in the site bake failed all three bay probes. An incorrect mask, a point above the road and a false limit failed in an independent audit |
| FBX | 72 mesh objects and 26 unique meshes after reimport. Maximum differences in local position and UVs were both zero. Largest corner normal difference was about 0.0148 degrees |

Blender's FBX exporter issued 46 material index warnings for the shared meshes. We kept the log and compared slot names on every instance, mesh sharing, and base color references after import. They matched in this static, single-slot demo. If you change the prototypes, update the mesh catalog, views and expected results, then rerun the checks. Rendered pixels can vary by machine.

### AO regression controls

The [movement test](../tests/ao_rebake.py) uses the saved example and changes it only in memory. It fails on changes above one code value or changes affecting more than 0.01 percent of any page. The observed clean run was identical. The test also requires each bay probe to reject a contaminated bake. An independent build switches preview strength to zero and compares all six external PNG files with the originals. See [the readings](ambient-occlusion.md).

### Paint regression controls

The integration test saves a separate copy for the paint failures. It collapses the bottle bank UVs, binds a blank PNG over the whole pickup hatch, requests the wrong image for the service panel and supplies a nonexistent face center for the reader. The same targeted audit must return `PAINT_SPAN`, `PAINT_FLAT`, `PAINT_SOURCE` and `PAINT_TARGET` against the right IDs. The test also verifies that a rendered close-up and its unlit view differ and that the source scene stays unchanged. A fifth control maps the front grille to the tailgate. Both the UV span and the filtered detail still pass. The integration test compares the four observed UV corners in loop order with the expected rectangle from `atlas.json` and catches the swapped chart. It checks the same mapping for all 24 clean faces. The original three `--self-test` faults remain independent.

### Quick checks outside Blender

```sh
python -m unittest discover -s tests -v
node tests/entry_test.cjs
```

The Python suite covers the JSON protocol, site geometry, door placement, stale evidence, publication checks, and sample coverage. NumPy enables six image tests covering wrap, atlas padding, repeatability, ordered pixel coordinates, chart width and filtered detail. The Node.js test uses built-in modules to exercise all four calculator presets, three placement modes, custom heights, invalid inputs, and recovery. Building and auditing the Blender scene requires no Node.js installation.

## Separate checks on the private project

You can repeat the same types of checks on your own references. We ran [survey.py](../tools/survey.py) across 52 local files and counted 16,527 eligible mesh objects, including 16,488 with custom normals. Both figures matched the original project records.

We ran [review.py](../tools/review.py) through `agent.py audit` on two city revisions with the same scope. We excluded the nine mesh objects in the height guide collection. Each pass covered 20,928 city instances, 628 unique meshes, four marked lighthouse bases, and one repeating asphalt texture. Each foundation used 5,169 interior samples and 324 rim probes.

| Test | Earlier revision | After repairs |
|---|---:|---:|
| Lighthouse bases with incomplete support | 4 of 4 | 0 of 4 |
| Repeating textures flagged | 1 of 1 | 0 of 1 |
| Mean absolute difference across the left and right edges, 8-bit values | 9.51 | 3.71 |
| Mean absolute difference between interior columns | 3.94 | 3.94 |

The [postmortem](lessons.md) reports exact intersections between the projected foundations and the union of the intended deck polygons at the correct height. The general audit samples a bounding disk with downward rays. A bollard or a higher crossing deck can register as an intrusion. Both methods caught the unsupported towers. Their percentages measure different things.

## Limits

- The checks don't score visual similarity to the game or another project. They don't measure frame rate on target hardware.
- We haven't tested other major Blender versions, desktop operating systems, or the Unity Editor. Verify units, materials, alpha cutoffs, lighting, and performance in your own engine.
- The audit relies on named objects and local anchors. It leaves the geometry untouched. It can't automatically find every door or rule out every collision in a city.

## Test the merged tools

Run these commands in the repository root. Set `BLENDER_BIN` or pass `--blender` to the Blender scripts. Host NumPy and Pillow enable the additional math and PNG controls in the unit tests. The basic CLI and planning path work without site packages.

```sh
python -B -m unittest discover -s tests
node tests/entry_test.cjs
python -B tests/studio_smoke.py
python -B tests/scale_smoke.py
python -B tests/texture_smoke.py
python -B tests/daylight_smoke.py
python -B tests/blender_smoke.py
```

The [scale regression](../tests/scale_smoke.py) checks the static guide and its packed palette, both station views, failed sole contacts, linked placements, centimeter conversion and a saved review copy.

The [daylight regression](../tests/daylight_smoke.py) creates its own hall, checks the two texture layers at camera hits, and repairs a stained landing, damaged trim and a tapered window. It exercises missing samples, linked users, unmeasured charts, mobile exclusions and stale previews. The [texture regression](../tests/texture_smoke.py) covers atlas density and fitting.

The [studio regression](../tests/studio_smoke.py) invokes the CLI from a new path containing spaces. It checks both Coral Quay scenes, rebuilds the book return and runs the new cabinet's color checks. It then generates the kiosk fault, creates and assembles the three local prototypes, reads the saved file back, and checks negative controls. They include a rotated wall with an off-wall portal, a thin sign between ramp probes, duplicate bearing faces, a swapped-color PNG with unchanged detail, a wrong supporting host, an unsupported sign, stale writes and overlapping UV1. A meter prototype is appended into a centimeter scene and measured after linking and reopening. The test also moves an excluded caster, compares the masks and requires an included-caster control to differ.

For optional native parity, install a trusted C++17 compiler and NumPy on the host. Set `TEST_NATIVE=1` before running the unit suite, then run `python -B tests/studio_smoke.py --native`. The random-triangle control compares the measured lengths, areas and witnesses of the compiled and portable classifiers. The compiled library is temporary. This control covers the tested classifiers, without certifying unrelated city geometry.

## Before publishing

Stage the intended files with `git add` and run `python tools/check_release.py`. It reads the Git index, checks the allowed file types, flags local paths, follows relative links, checks CSV row widths, parses JSON and SVG, and compiles Python sources. It verifies the two station scenes and the SD_A guide against their reviewed SHA-256 digests and rejects JPEG comments and common metadata blocks such as EXIF.

Blender can write a project path into image metadata even with no visible watermark. The demo turns off render stamps. Review the images, asset sources, filenames, and commit history yourself before publishing. The script only sees the staged snapshot.
