# Review your own Blender scene

[Home](../README.md) / [Run Sunny Quay first](../example/README.md) / [Review and handoff](../docs/04-review.md)

Start with `python tools/agent.py` for a compact route to the tools. Use `doctor` to check prerequisites. See [the JSON contract](../docs/agent-workflow.md), [scene operations](../docs/scene-tools.md), [reusable prototypes](../docs/prototypes.md) and [color studies](../docs/tones.md). This page covers the lower-level block measurements and direct Blender scripts.

Use [run.py](run.py) with a regular Python installation to build the demo. Run [survey.py](survey.py) and [review.py](review.py) inside Blender to inspect your own files. The commands below use PowerShell from the repo root. We tested them with Blender 5.3.0.

## 1. Survey your references

Start with local Blender files you trust and have permission to use. The survey counts mesh objects in each file's active scene. It skips meshes without UVs or triangles and, by default, objects whose names contain `Cloud`. The filter is case-sensitive. The JSON contains statistics and file numbers. It omits file paths, object names, geometry, and images. **Inspect Blender's console logs before sharing them. They can include local paths.**

```powershell
$B = 'blender'
& $B -b --factory-startup --disable-autoexec --python-exit-code 12 -P tools/survey.py -- --source ./local/references --out ./build/reference-summary.json
```

Pass a file or directory to `--source`. Try `./build/session-01/clean/SunnyQuay.blend` for a small test. Use a new output filename each time.

- `totals` counts geometry once per object. An instanced mesh can contribute many times. The `distinct_meshes_in_file` total adds each file's unique mesh count.
- `over_10_degrees` compares each local corner normal with the geometric face normal using a dot product cutoff. Very short vectors may also count, so inspect `near_zero_normals` alongside it.
- The survey reads the original meshes without applying modifiers. Use the results to choose models for closer inspection. Open a few materials and compare the shading against a render.

## 2. Inventory the city without a config

```powershell
$B = 'blender'
& $B -b --factory-startup --disable-autoexec --python-exit-code 12 ./local/MyCity.blend -P tools/review.py -- --report ./build/inventory.json --index ./build/objects.csv
```

The JSON counts objects, unique meshes, triangles per mesh and per instance, custom normals, materials, and images referenced directly by material nodes. The CSV lists world-space object origins in scene units. Multiply coordinates by `meters_per_unit` in the report to convert them to meters.

The tool needs your annotations to locate a doorway, a painted face or a repeating texture. **If `named_contacts`, `named_surfaces` or `named_tiles` is zero, the corresponding check didn't run.**

## 3. Mark one doorway, one foundation, and a road texture

Copy [checks.json](../example/checks.json) to `local/checks.json`. Remove rules you don't need and substitute the exact names in your project. Names are case-sensitive. The following example assumes a collection named `City` with the listed meshes and supports, and a camera named `Cam_Walk` in the scene.

```json
{
  "root": "City",
  "exclude_collections": ["ReviewGuides"],
  "require_english_ids": true,
  "require_uv0": true,
  "require_custom_normals": true,
  "ao_meshes": ["SM_Beacon"],
  "required_cameras": ["Cam_Walk"],
  "contacts": [
    {
      "kind": "sill",
      "object": "RowA_Cafe_001",
      "left": [-0.6, -1.02, 0.0],
      "right": [0.6, -1.02, 0.0],
      "supports": ["Market_Sidewalk"],
      "samples": 5,
      "tolerance_m": 0.003
    },
    {
      "kind": "disk",
      "object": "Port_Light_001",
      "center": [0, 0, 0],
      "radius": 0.82,
      "supports": ["Port_Pier"],
      "samples": 41,
      "range_m": 0.5,
      "tolerance_m": 0.003
    }
  ],
  "tiles": [
    {"image": "BC_Road.png", "levels": 5, "ratio_limit": 1.75, "min_excess": 1.0}
  ]
}
```

```powershell
& $B -b --factory-startup --disable-autoexec --python-exit-code 12 ./local/MyCity.blend -P tools/review.py -- --config ./local/checks.json --report ./build/review-01.json --index ./build/objects-01.csv
```

### Scope and IDs

- `root` names a collection. Omit it to scan all mesh objects in the active scene. Hidden objects still count.
- `exclude_collections` lists descendants of the root. Excluding a collection removes all mesh objects in its subtree from the audit, even if they also belong to another collection. Check `excluded_mesh_objects` in the report.
- The three `require_` flags default to `false` for a targeted audit. A block audit requires `require_uv0` and `require_custom_normals`. The optional `require_english_ids` check covers the scene, collections in scope, mesh objects, mesh data and materials in mesh slots. It accepts up to 63 ASCII letters, digits and underscores. The first character must be a letter unless the name starts with a numeric prefix followed by an underscore and a letter.
- `required_cameras` checks for camera objects by name in the scene. Inspect their framing separately.
- `require_uv0` expects `UVMap` to be the first UV layer and active for rendering. For meshes in `ao_meshes`, the second layer must be named `AO`. The audit checks its coordinate range and flags a whole layer collapsed along either axis. It doesn't test island overlap or trace an entire shading network.
- `require_custom_normals` checks for custom split normals. Compare the actual directions at important corners after editing or importing the mesh.

### Probe ambient occlusion

A targeted audit can use just `ao_probes`. Here is a complete checks file for the demo. [The bake walkthrough](../docs/ambient-occlusion.md) shows how to choose points and run a separate movement test.

```json
{
  "ao_probes": [
    {
      "id": "BayCenter",
      "object": "Market_Road_01",
      "point": [3.08, -3.71, 0],
      "normal": [0, 0, 1],
      "image": "AO_Fronts.png",
      "range": [0.97, 1]
    }
  ]
}
```

- Use a point inside one original polygon. Supply a unit geometric normal in mesh-local space. Keep clear of UV seams. The test finds a triangle within 0.00001 local units of the point and interpolates UV1 with barycentric weights. It rejects ambiguous faces.
- The assigned material must use a connected, flat Non-Color image with an explicit `AO` UV input. The tool samples equal RGB channels bilinearly at level zero. Limits apply to the linear texture before the preview factor or display transform. A value of one means open sky at the sampled range.
- Read `ao_probes` in the report for the face index, UV, visibility and pass flag. `AO_SOURCE` identifies a bad point, material, UV input or data format. `AO_VISIBILITY` reports a measured value outside the requested range.
- This check covers declared points and direct image nodes. It cannot infer whether every node reaches the final shader, trace a packed channel inside a group or evaluate a displaced mesh. Use separate evidence for those cases. The sample builder also checks its own material paths and padded UV1 rectangles.

### Contact points

Set `left`, `right`, `center`, and `radius` in the subject's **local coordinates**. For a raised sill, sample the bottom of the slab. For a flush entrance, sample the top. Offset the line slightly toward the sidewalk. See the [cross sections](../docs/entry-datum.md) or try the [offline calculator](entry.html). Recheck the anchors after changing a mesh. A targeted test trusts those points. A block audit also compares the declared frame corners to evaluated vertices and checks probe coverage. Neither test can identify the type of surface from its appearance.

List only the mesh objects that can support this entrance or base in `supports`. If the building and ground share one mesh, supply a separate copy of the support surface. The audit casts along world -Z from `range_m` above the sample to the same distance below it. The default is 0.5 m on each side. It takes the first hit per support object, keeps hits whose normal has Z greater than 0.5, and selects the highest remaining surface. Check for reversed normals, overhead obstructions, and overlapping deck levels.

| Report field | Interpretation |
|---|---|
| `min_gap_m` and `max_gap_m` | Positive means a gap. Negative means the sample is below the hit surface. No usable hits yield null values |
| `ray_misses` | Number of probes without a qualifying hit |
| `samples` | Points along the sill or inside the disk. For a disk, the input sets the grid width and the output counts the points inside the circle |
| `support_fraction` | Fraction of line or interior samples within tolerance. The rim is measured separately |
| `perimeter_failures` | Failed probes among `4 * samples` rim points, using the configured grid width |
| `first_bad_local` | First failing point in the subject's local coordinates |

Both `range_m` and `tolerance_m` use meters. The audit reads `scene.unit_settings.scale_length`. Choose an integer sample count from 2 through 256. Use at least five for a declared entry in a block audit. Use `requested_samples` in the report for the original setting. Assign each rule a unique `id` if you check the same object more than once. Every sample, including the rim, must meet the tolerance. A disk estimate can differ from an exact polygon intersection.

### Repeating textures

Use an 8-bit sRGB or Non-Color image in a direct image texture node on an in-scope material. Refer to the image by its Blender data-block name. Use a whole repeating tile. Atlas cells need a different test.

At each level the tool compares the mean absolute RGB difference across the wrap with the mean between adjacent pixels inside the image. U compares left to right, V compares top to bottom. A level fails only when both tests are true.

```text
edge / max(inside, 0.001) > ratio_limit
edge - inside > min_excess
```

Each additional level averages 2 x 2 pixel blocks. Downsampling stops if either dimension is odd or smaller than 4. For flagged images, [inspect a tiled preview](../docs/03-surfaces.md) and the actual surface in the scene.

### Inspect a painted face

Use `inventory` with [a list of object names](../docs/agent-workflow.md#inspect-surfaces-before-you-expand-the-block) to get `faces.json`. The list accepts up to 32 distinct objects per call. For each mesh the report counts non-quads separately and sorts authored quads by descending local area. It records centers, normals, visible image bindings where supported, short spans and UV corners. A polygon number is only a hint for navigating this version. An `unsupported` message means the face needs another inspection method.

Both the inventory and the surface audit return `corners_px` for supported charts. Each pair gives the pixel coordinates of one UV0 corner in mesh loop order. The center of the upper left pixel is (0, 0), with X increasing to the right and Y increasing down. To compare an upright quad with an atlas rectangle (x, y, w, h), match the lower left, lower right, upper right and upper left corners, ending at x + w - 1 and y + h - 1 on the far edges. Adjust the expected order to the source mesh. Preserve fractions for UVs between pixel centers.

The generic audit measures coverage and detail. A project that knows which artwork belongs on each face can compare these coordinates with its own layout, as [the sample test](../tests/blender_smoke.py) does. An unrelated picture in a correctly sized chart can pass the generic test.

The following is a complete checks file for a targeted inspection of one side of the soda machine. Run it through `audit` with the scene and a new output directory.

```json
{
  "surfaces": [
    {
      "id": "ServicePanel",
      "object": "Market_B04_Soda_01",
      "center": [0.422, 0, 0.757],
      "normal": [1, 0, 0],
      "image": "BC_Quay.png",
      "min_span_px": 145,
      "min_detail": 15
    }
  ]
}
```

The [implementation](paint_checks.py) checks the authored mesh before modifiers. Use one nonrepeating quad within UV space [0, 1]. The local center must be within 0.0001 scene units and the unit normal must have a dot product above 0.9999. Exactly one face must match. Use a unique identifier per rule.

1. Follow the object's material slot from the active all-engines output through the Principled shader's Base Color input to the image's Color output. The supported path uses a flat 8-bit sRGB file image and render-active UV0, implicit or via a direct UV Map node. Check the actual Blender image ID. Generated images, UDIMs, transformed coordinates, node groups and shader mixes need a different inspection path.
2. In pixel space, at each corner divide the absolute cross product of the two incident edges by the longer edge length. Report the smallest altitude as `span_px`. A folded or collapsed chart returns zero. This catches a long sliver whose bounding box looks large. A mirrored chart can pass. Inspect labels on the model.
3. If the span passes, sample the UV quad on a deterministic jittered grid. Average 12 by 12 samples per cell in a 16 by 16 grid, discard its outer ring and fit a bilinear color field. Report the residual RGB root mean square as `detail` in 8-bit channel units. This reduces the effect of borders, smooth ramps and fine noise. It cannot tell a picture of fruit from a random logo. These samples approximate a chart, without perspective, filtering by the renderer or Blender's triangulation.
4. Compare each metric with its declared minimum. On the supplied side panel the short span is 179 pixels and filtered detail is about 30.2. A kick plate or paver needs different limits. Test a reference, a blank chart and a tiny swatch. Set thresholds before measuring a batch. Keep intentional empty fields outside the detail sample and explain their role.

For a block with `capture` enabled, add `"paint_camera": "Cam_Paint"` alongside `surfaces` in the checks. The scene must contain the named camera. After the four standard renders the tool captures daylight, then sends the original image directly to emission with Standard color management and zero exposure. It changes only the disposable process in memory. The proof expects direct, opaque image materials on all render-enabled mesh objects in the scene, including those outside the numeric audit scope. Check transparency, volume, modifiers, instances, non-mesh content and any specialized shaders separately. A copy with only the intended objects is often easiest.

Compare [the two views](../docs/paint-workflow.md) and record a single `paint` decision. Include a specific functional detail, wear location, quiet area and any mapping error. The metrics alone cannot grant a visual pass.

### Read the result

The scripts create new reports and indexes and refuse to overwrite existing files. Exit code 0 means the configured checks passed. With `--python-exit-code 12`, an audit failure or a Python exception returns 12. Look for `errors` in the report. A bad configuration or runtime error may stop the script before it writes JSON. Unknown keys, missing objects, and an empty scope need attention.

## 4. Know what the audit missed

The structural scan reads the original meshes. Contact tests use evaluated supports and the subject's evaluated world transform. The local anchors don't follow mesh deformation. The audit covers direct mesh objects. It doesn't expand collection instances, Geometry Nodes instances, or image nodes nested in groups.

Review stair access, occlusion, intersections, normal angles, color shifts, and engine import settings separately. For a false alarm, save a minimal scene, the local points, thresholds, expected values, and a screenshot.

On the island we ran identical checks on two revisions, excluding the height guide each time. Each run covered 20,928 city objects, four lighthouse bases, and one repeating road texture. The earlier build returned four `PARTIAL_SUPPORT` errors and one `TILE_SEAM`. All five targeted checks passed after the fixes. Other buildings still needed their own contact checks. See the [verification notes](../docs/verification.md).
