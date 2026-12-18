# Build and troubleshoot Sunny Quay

[Home](../README.md) / [Configure the checks](../tools/README.md) / [Island postmortem](../docs/lessons.md)

Four shops, two vending machines, a bus stop, trees, a delivery van, and a lighthouse share a small library of meshes and two base color maps. The scripts generate the geometry, signs, and textures from scratch. The distant buildings serve as scenery. The shop windows have displays, but the interiors stop short of full rooms.

![A sidewalk view of the bakery window and a vending machine with baked ambient occlusion.](../docs/images/shop.jpg)

## Build the scene

To run this exercise through the JSON interface, use [the agent workflow](../docs/agent-workflow.md). The standalone launcher below uses a different output folder.

Use Blender 5.3 and a separate installation of Python 3.9 or newer. The launcher uses the Python standard library. The scene scripts use Blender's Python and NumPy. The build runs offline without add-ons or a local asset library.

Run one of these commands from the repo root. In PowerShell on Windows, use the first one.

```powershell
python tools/run.py --blender blender --out build/session-01 --self-test --render
```

If your shell calls Python 3 with `python3`, use this version.

```bash
python3 tools/run.py --blender blender --out build/session-01 --self-test --render
```

If Blender isn't on your PATH, replace the value after `--blender` with the path to the executable in quotes. On macOS that executable lives inside the application bundle. We tested on Windows with Blender 5.3.0.

| Option | Effect |
|---|---|
| `--settings` | Supply your own compatible copy of [scene.json](scene.json). Keep four shops and the review cameras |
| `--out` | Creates a new folder. The default is `build/session-01`. The launcher refuses to overwrite an existing directory |
| `--self-test` | Builds a second scene with three intentional faults. Checks the error codes, sill height, support fraction and seam axis. Moves the van and rebakes in a temporary scene. Skips FBX export for the faulty copy |
| `--render` | Saves six site views, two paint views and four AO review views for the clean build, plus three site views for the faulty build. Omit it to run the checks without rendering |
| `--width 960` | Changes the width of the renders in pixels. Accepts 320 through 4096. Defaults to 1600 |
| `--no-fbx` | Skips the Blender FBX round trip |

### Find your files

```text
build/session-01/
  clean/
    SunnyQuay.blend       Editable scene with six packed images
    Textures/             BC_Quay.png, BC_Asphalt.png and four AO pages
    ao.json               Per-page receivers, contributors, density and preview settings
    atlas.json            Top-left pixel bounds for each named chart, excluding padding
    objects.csv           Objects, meshes, collections, origins, triangles, materials
    report.json           Scope, contact samples, texture metrics, errors
    SunnyQuay.fbx         Optional export
    roundtrip.json        Comparison after reimport into an empty scene
    Street.png            One of six optional site views
    Paint.png             Vending machine in daylight
    BaseColor.png         Same camera with the original UV0 art and no lighting or AO
    Occlusion.png         Shop with just the UV1 masks
    Bay.png               Delivery van in daylight
    VanAO.png             The parking camera with just the UV1 masks
    EmptyBay.png          Same parking camera with the van hidden
  faults/
    SunnyQuay.blend       Created with --self-test
    report.json           Expected to report "pass": false
    movement.json         Per-page texel deltas and three intentionally dark readings
    Contaminated.png      Failure control at the empty bay when --render is enabled
  *.log                   One log per Blender process
```

Open `clean/SunnyQuay.blend`. Press Numpad 0 to toggle the camera view and switch to Rendered shading for daylight. The `Review` collection contains the cameras. Open the faulty build in a second window and compare the same camera in each one. Keep the faulty copy out of your deliverables.

## Spot the problem before you open the report

| Faulty build | Clean build |
|---|---|
| ![Daylight shows under the third storefront.](../docs/images/sill-fault.jpg) | ![The door meets the sidewalk.](../docs/images/sill.jpg) |
| ![Half of the lighthouse base hangs past the pier.](../docs/images/pier-fault.jpg) | ![The base sits inside the deck perimeter.](../docs/images/pier.jpg) |
| ![A seam runs down the middle of the asphalt.](../docs/images/seam-fault.jpg) | ![The noise repeats smoothly across the road.](../docs/images/seam.jpg) |

1. **`SILL_GAP`** appears at shop 03. Raising the shop by 0.11 m lifts all five samples off the sidewalk. The other three shops stay put. Restore the original elevation and the door opens flush with the ground again. The sample points are in [checks.json](checks.json).
2. **`PARTIAL_SUPPORT`** catches a lighthouse with a base radius of 0.82 m and a center just 0.04 m inside the pier. Of the 1,313 samples inside the disk on a 41 x 41 grid, about 51.56% pass. The audit also checks 164 points on the rim. Move the center back onto the wider part of the deck. The lighthouse has two intentional steps at the door. Inspect them separately because the test covers only the disk.
3. **`TILE_SEAM`** catches a brightness ramp added across an otherwise periodic asphalt texture. At full resolution the average difference across the U boundary is 35.96 on an 8-bit scale. Inside the tile it's about 4.23. Remove the ramp and wrap the neighboring samples in each noise octave. The V axis should pass in both builds.

An exception in `faults_review.log` and exit code 12 from that Blender process are expected. The launcher checks the error codes and measurements before it prints `DONE`. An unrelated crash won't count as a successful test.

## Compare an early pass with the finished artwork

| Early daylight view | Revised daylight view |
|---|---|
| ![Flat cabinet, repeated displays and plain doors.](../docs/images/shop-before.jpg) | ![Distinct shop windows, stitched fabric, a payment panel and metal kick plates.](../docs/images/shop.jpg) |

Open `Paint.png` and `BaseColor.png`. Count the rows of drinks, look for the price buttons, then follow the worn lip around the pickup opening. The [paint workflow](../docs/paint-workflow.md) walks through a material and the [surface check](../tools/README.md#inspect-a-painted-face) explains how to protect that detail. The example tests 24 authored faces in addition to the contacts and asphalt.

Compare `VanAO.png` and `EmptyBay.png`. The dark patches around the mirrors should leave with the van. The curb should stay in place. With `--self-test --render`, also check `faults/Contaminated.png` for the dark rectangle that would remain after baking with traffic present.

## Make it your own

| File | What to change |
|---|---|
| [scene.json](scene.json) | Seed, shop colors, floor counts, and cameras. Each shop entry lists its sign key, accent, wall color, and number of upper floors. Start with the existing palette and sign keys |
| [district.py](district.py) | Lots, sidewalks, road, storefronts, and prop locations. The four shops run left to right. Each shop's origin is at ground level along the front wall |
| [paint.py](paint.py) | A 2048 x 2048 atlas with 134 padded regions, including a small palette. The repeating 512 x 512 asphalt map is separate |
| [brush.py](brush.py) and [graphics.py](graphics.py) | Drawing primitives, lettering, four original shop emblems, displays, machine controls and vehicle graphics |
| [finishes.py](finishes.py) and [details.py](details.py) | Grout, wood grain, chipped coatings, localized scuffs, fans, meters, drains and shutters |
| [kit.py](kit.py) | Low-poly faces, boxes, tapered forms, shared mesh data, and corner normals |
| [props.py](props.py) and [harbor.py](harbor.py) | Leaf clusters, vehicle glass, vending machines, pier, and lighthouse |
| [occlusion.py](occlusion.py) | A temporary Cycles scene per page, short and long AO distances, separate local vehicle pass and EEVEE preview |
| [ao_layout.py](ao_layout.py) | Projects hard faces, packs UV1 and checks the padding across every receiving mesh |
| [build.py](build.py) | Lighting, cameras, image packing, saving the scene, and rendering |
| [roundtrip.py](roundtrip.py) | Export and reimport of single-slot static meshes. Compares instance sharing, slots, transforms, corners, UVs, normals, and base color images |

For a first exercise, change the color of one shop. Next, change the thickness of its sign. Finally, move it to a lot at a different elevation and update the support surface, sill anchors, and cameras. Color changes alone don't require a new AO bake. Geometry that changes occlusion does. For simplicity, this launcher rebuilds the entire scene each time.

## What the FBX carries

The scripts draw the base color maps directly into PNGs. The [occlusion workflow](../docs/ambient-occlusion.md) adds four linear masks to 18 meshes. Set `ao_strength` between 0 and 1 in [scene.json](scene.json) to change EEVEE preview strength. The default is 0.94. The FBX uses the original base color and retains UV1. See `separate_ao` in `roundtrip.json` for the material assignments. The export contains the selected meshes in a flat list. The Blender file retains the collections and cameras.

The Blender 5.3 exporter logged `Cannot register a valid material index` for 46 additional instances of shared single-slot meshes. We kept the warnings and checked each imported slot and base color reference. All matched in this example. Expand the checks if you add modifiers or multiple material slots.

The round trip runs on one machine. We haven't tested Unity or automatic material setup in other engines. Generated Blender files, FBX files, and logs can contain local paths. Inspect them before sharing. This repository contains source files, documentation, templates, and selected renders.
