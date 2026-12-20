# Trace a stain, repair a window and check the result

[Agent guide](../AGENTS.md) / [Street palettes](palette.md) / [Texture density](textures.md) / [Ambient occlusion](ambient-occlusion.md)

A dark streak can come from paint, an AO chart, a gap between two strips or a shadow. Keep the camera fixed. Save the lit view, an unlit view of base color and the linear visibility mask separately. Start with the layer that contains the mark.

## Run the diagnostic example

With Blender 5.3 on PATH or selected through `BLENDER_BIN`, run this from the repo root.

```sh
python example/repair_daylight.py
```

The [example client](../example/repair_daylight.py) creates a small glass hall with a skewed bay, mismatched glazing, a chipped cap, a dark landing and a parked vehicle. It reproduces the failures, previews each operation, applies the approved fixture changes to copies and checks the saved result. It writes requests and replies to `build/daylight-run/` and the last copy to `build/daylight-run/build/ao/Scene.blend`. Use a fresh `--out` on each run. Add `--study` to include the color study if Pillow is installed in the calling Python environment.

For individual calls, generate the fixture once. The last two checks below should exit **3**. They measure the intentionally damaged original.

```sh
python example/daylight_demo.py
python tools/agent.py textures example/texture-trace.json
python tools/agent.py textures example/texture-inspect.json
python tools/agent.py textures example/texture-contacts.json
```

Use `python tools/agent.py describe textures trace` and substitute `inspect`, `fit` or `contacts` for the other schemas. Relative paths start at the caller's working directory. Keep every report alongside its input revision.

| Evidence | What to inspect next |
| --- | --- |
| The ray reaches a tower behind the arch | Check the gap from both sides, seat matching profile edges and trace again. Test for cuts and duplicate faces with [overlap](scene-tools.md). |
| Dark pixels recur on each arch segment in base color | Find the shared trim chart. Preserve the long highlight and the fasteners. Remove repeated chips on polished material. |
| A window mullion bends along a triangulation line | Compare the geometry and UV0 widths of the upper and lower rows. Inspect the return beside it. |
| Color changes between the entrance and the upper windows | Compare actual pane samples under one family. Keep separate families for warm interiors, printed panels and sky reflections. |
| A diagonal fan or a parked vehicle appears in the AO layer | Check the receiver in world space, review the casters and reserve a clean area on UV1. |
| Both texture layers are clean | Check normals, transparency, sun direction, shadow bias, camera clipping and reflections in the renderer. |

## Find a surface from the camera

[Trace request](../example/texture-trace.json) · `textures trace`

Use the full camera frame with no crop. Convert a pixel at **x, y**, measured from the upper left, to `[(x+0.5)/width, (y+0.5)/height]`. Each point has an ID, camera name and normalized `xy`. Supply `expect` for the exact intended object and `range_visibility` for optional lower and upper bounds on the AO value. The worker uses the active view layer, render aspect, camera shift and clipping planes.

`trace.json` gives the first geometric hit, world position in meters, mesh, polygon, material, UV coordinates, image digests and top-left texel addresses. Read the sRGB value and alpha from UV0 and linear visibility from UV1. The recorded sample is the nearest raw texel. Filtering, transparency, reflections, displacement and procedural light are outside the measurement. A leaf card can be the first hit even through a transparent pixel. Check its alpha and the actual render.

Use a direct base texture or set `node_prefix` for a uniquely labeled image node with a direct UV0 input. The optional second map must be a dedicated packed gray or grayscale RGB8 Non-Color PNG, connected through a named second UV layer, normally `AO`. Set `require_ao` when the mask is part of acceptance. Missing required evidence yields `TRACE_INCOMPLETE` and exit 5. A wrong object or visibility outside the requested interval yields `TRACE_CONFLICT`.

## Choose a daylight palette

![Twenty illustrative swatches for a coastal city](images/daylight.svg)

The [illustrative profile](../example/daylight-palette.json) describes **appearance under daylight**. The same wall can look almost white in the sun and cool blue in an arcade. Keep one wall paint, let the sky fill the shade and check the two conditions separately. Compare reference art with a lit render at the same viewing scale. Compare an unlit texture with source albedo at the same texel density.

- **Skyline.** Use a cool pale horizon and slightly stronger sky overhead. Soften contrast on distant blocks through the atmosphere. Leave broad light faces between windows so towers stay distinct.
- **Station and civic buildings.** Use pale porcelain, narrow dark gaskets, a common blue reflection ramp and small enamel accents. Place the brightest highlight on the face catching the sky. Keep tactile yellow clear against both paving and shade.
- **Campus.** Warm brick, chalk surrounds and a slate roof give the school its own identity. Pale classroom reflections can sit beside a stronger blue lobby. Keep technology accents local to signs, hardware and entrances.
- **Street and waterfront.** Keep the pavement quieter than the signs. Separate the sunlit shore from the water and the underside of a canopy from its leaf tips. Preserve small printed variation at arm's length and allow fine wear to fade across the street.

With Pillow installed, run `python tools/agent.py palette example/palette-study.json` after creating the fixture. See [the study request](../example/palette-study.json). Use opaque 8-bit sRGB PNGs. Studies recognize the compact sRGB ICC profile written by Blender 5.3. Convert other tagged inputs to sRGB without an embedded profile. Label several clean regions for each role. Keep people, interface text, bloom, cast shadows and mixed silhouettes outside the sample unless that feature is the intended role. Region rectangles use **left, top, right, bottom** with exclusive right and bottom bounds.

The sampler ranks retained pixels by sRGB luma and measures median RGB in the 6–16%, 42–58% and 84–94% bands. It excludes pure black and white by default, accepts optional `luma` and `min_chroma` filters and requires 12 retained pixels per region. Each region votes within one frame. Each distinct decoded frame votes once per role. Repeated files with conflicting labels require a merged region list.

`study.json` retains the sampled areas, frame counts, low, middle and high swatches and blue-minus-red values. `profile.json` contains the middle swatches and a digest of the study. To compare a lit render, use matching role names and pass the first profile as `target_profile` with its `target_sha256`. Read `deltas` as measured minus target in sRGB bytes. Add `limits` such as `[{"role":"TowerGlass","max_channel_delta":28}]` only for a defined art target. A breached limit produces `APPEARANCE_LIMIT` with the measured report. A single frame offers weak evidence for a citywide rule.

## Check glass and continuous trim

[Facade request](../example/texture-inspect.json) · `textures inspect`

1. Select packed opaque base pages by `image`, optionally narrowed by `mesh` and `material`. Select original tile IDs on fitted pages, or name the exact packed rectangles for individual variants. On a regular atlas, add `grid` as columns and rows, with zero-based tiles in reading order. On an irregular page use `charts` as top-left **x, y, width, height** in pixels. Keep selections disjoint. An unpartitioned page counts as one chart.
2. Each glass rule samples 81 points per triangle. The tool retains cool panes with sufficient coverage and weights their colors by sampled physical area on the surface. It screens for cool pixels and ignores very pale trim. Review skipped triangles and the matched sample counts. Warm, dark or transparent glazing needs a separate visual check.
3. Compare panes sharing a `family` on each mesh. The first matching instance supplies the physical dimensions. For one building split over several meshes, also pass `"buildings":[{"id":"Hall","meshes":["Lobby","EastWing","Roof"]}]`. Use exact mesh names. A missing peer cannot pass this check. Only declare a separate family when a different function or material justifies it.
4. Read `facades.json` for each pane's measured color, chart, contributing polygon IDs and failing pairs. Defaults are 15 degrees of hue separation, 45 luma levels, 48 chroma levels and 0.25 square meters per chart on a mesh. Hue is ignored below 25 chroma levels. Calibrate these review thresholds on known good bays.
5. For a tapered planar bay, `straighten` compares horizontal UV density at the ends of two coplanar triangles along a shared diagonal. Above 5% relative variation, the preview projects U across the full width, cropping the narrower row inside its existing bounds. V stays fixed. An actual seam, rotated art, a folded surface, a curved pane or a polygon selected only in part needs individual review. Check every side where the image meets a return.
6. For trim, the default check looks for at least 3 unusual pixels in a 5-pixel margin on a chart used by 8 or more polygons, with a channel contrast above 44. Inspect the locations and faces. For a continuous polished strip at least three times as long as it is wide, `polished:true` extends the transverse profile check through the interior. Use `min_uses:1` and `min_pixels:1` to investigate a single stretched speck. Reserve this for confirmed continuous material. Screws, joints and intentional end caps can trigger the same signal.

Resolve `FACADE_CONFLICT` by correcting the offending surfaces. `FACADES_INCOMPLETE` calls for a coverage check. Review `coverage`, `unmatched`, `skipped` and `buildings` before signing off. One matching pane alone cannot establish color consistency.

Every rule reports its physical rectangles separately from the original tile IDs. In `coverage`, `unused_rectangles` have no selected whole triangles. `unmeasured_rectangles` have geometry but fail a measurement requirement such as the use count, area or chroma threshold. Each entry records the page name and rectangle. Set `"require_all_charts":true` on a narrow rule to require a measurement on every selected rectangle, including each packed variant of a tile. Broad inventory rules can leave this off. A missing requested tile ID or a rule with no measurements still requires review.

## Retouch at the existing resolution

Use [textures fit](textures.md) on an approved opaque page. Pin the page's original PNG bytes with `sha256`. A page can use a digest-pinned same-size RGB8 PNG replacement through `replacement` and `replacement_sha256`, or `retouch` jobs on existing chart bounds. Review all linked uses before editing a shared page.

```json
{
  "id": "Sea",
  "finish": "skyglass",
  "mask": "cool",
  "ramp": ["172446", "314974", "5488B6", "98C9E2", "EEF9FF"],
  "variation": 0.3
}
```

Use that paint in a page entry such as `"retouch":[{"tiles":[4,7],"paint":"Sea","seed":37}]`. The original tile IDs and padding come from the stored fitted layout. A tile selects every packed variant. To paint just one variant, pass its exact packed rectangle in `charts`. When using explicit unfitted rectangles, declare the available padding in pixels. Never allow regenerated bleed to cover a neighboring chart.

- `skyglass` keeps existing luminance detail and adds a restrained reflection. Use `mask:"all"` only for a dedicated glass bay. Use zero variation to disable the additional streak and cloud.
- `clean` repairs local damage at chart edges. Keep hardware away from the chosen margin and check the result. Use `mix:0` with a five-stop ramp to keep the original paint before cleaning.
- `ribbon` carries a median cross-section along a continuous strip while retaining slight longitudinal variation. Use only for confirmed unprinted trim. It will remove printed labels and repeated bolts.

After a color adjustment, repeat `textures inspect` on the saved copy with the original chart selection, depth and contrast limits. Nonlinear color changes can bring existing marks above the contrast threshold without changing their positions. Compare flagged rectangles in both raw UV0 pages and match them to the same camera. Group repeated findings by image and rectangle before deciding what to edit. For low-use trim run a separate diagnostic with `min_uses:1`. Check fasteners and authored chips against the source before applying any cleanup. Verify padding, linked uses and the independent AO mask after repair.

## Recover linear contact shadows

[Contact request](../example/texture-contacts.json) · `textures contacts`

Choose a packed linear grayscale PNG on the second UV layer. Specify the object and top-surface elevation in **world meters**, and check the selected face IDs. A level includes all upward triangles on that mesh at the given height using the named page. The measurement compares bilinear visibility with hemisphere rays at seven interior points per triangle. It reports both excess darkness and missing shade, weighted by triangle area. The reported square meters are sample estimates. Read `data.levels` for both directions on each receiver. Use the report for the worst sample positions, caster list and projection bounds.

The defaults use 64 cosine-weighted directions, 0.61 m radius, 0.006 m origin bias, power 2.08 and a minimum visibility of 0.175. Tune radius, bias and strength against a known contact and open pavement before judging an existing bake. By default an absolute visibility error above 0.17 on more than 2% of a level in either direction produces `CONTACT_RESIDUE`. Review both extremes and the actual lighted image. Small raised route markers should not leave a wide black print.

Check the recorded nearby static casters and mobile exclusions. List any additional traffic by exact object name in `mobile`. The ray model treats triangles as opaque. Use a separate bake for cutouts, translucent casters, complex hierarchies and non-horizontal receivers. Linked receivers require `shared_self_only:true`. That bake uses the selected object's own geometry for all copies. Check the reported scale ratios and use unique receivers when neighboring shadows or scales differ significantly.

Set `repair:true` for a preview. The worker reserves a planar chart at 22 pixels per meter with 8 pixels of padding by default. It first tries the upper unused band. To search the full page, set `free_space:true` for a conservative four-pixel occupancy grid around every current UV1 triangle and its guard. Old islands remain reserved. A full page needs new space or a revised allocation. Inspect `Contacts.png`, projected rectangles and the before and after values.

## Save and verify

Pin the **source scene** with `base_sha256`. Start each operation in a fresh `out` folder. For a repair, review the preview, then repeat the same request with another fresh folder, `apply:true` and `preview_sha256`. Use `data.pages_sha256` from `fit` or `data.report_sha256` from `inspect` with `straighten:true` or `contacts` with `repair:true`. A stale preview or remaining conflict blocks saving. A successful apply reopens the copy before publishing its `Scene.blend` path.

Use the returned scene path and digest as the next input. Rerun the original measurements without repair flags. Keep camera, light and thresholds fixed. Recheck linked copies, secondary UVs, atlas bounds and the engine's mip levels. Compare the final result at the scale of a doorway, a street and the skyline.
