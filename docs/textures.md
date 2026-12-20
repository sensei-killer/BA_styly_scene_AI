# Match texture scale to the street

[Agent guide](../AGENTS.md) / [Build a prototype](prototypes.md) / [Choose colors](tones.md) / [Inspect a saved scene](scene-tools.md)

Start with the surface at its final size. A small cabinet using most of a 2048 square map can look sharper than the facade behind it. The same page shared among storefronts can be too small for a wall. Compare similar roles at the same camera distance. Let small scratches, lines of type and low-contrast seams fade. Keep the door, window rhythm, sign silhouette and color divisions readable.

For existing textures, [trace a camera sample](daylight.md#find-a-surface-from-the-camera), [inspect windows and trim](daylight.md#check-glass-and-continuous-trim) and [retouch fitted charts](daylight.md#retouch-at-the-existing-resolution). The same workflow includes [AO contact repair](daylight.md#recover-linear-contact-shadows) for level surfaces on a shared page.

## Try the included scenes

Run from the repository root with Blender 5.3 on PATH or selected through `BLENDER_BIN`. The host script uses standard Python. Blender supplies NumPy.

```sh
python tools/agent.py describe textures measure
python tools/agent.py textures example/texture-measure.json
python tools/agent.py describe textures fit
python tools/agent.py textures example/texture-fit.json
```

The [measurement](../example/texture-measure.json) checks the packed arcade against a [rounded street reference](../example/street-density.json). Look for about 120 pixels per meter on the wall and 149 on the parcel locker. The [fit preview](../example/texture-fit.json) adjusts the warm enamel on a linked pair of rails and resizes their narrow page. It writes new PNGs and a manifest. Use a fresh `out` for each run.

## Choose a target

A small study of 13 daytime city scenes found a 2048 square primary page in each scene. Some scenes also used 512 square pages. The table lists area-weighted density and local contrast. These are approximate observations for this art direction. A shared page, small print and a distant landmark have different needs.

| Matching reference | P10 / median / P90 in px/m | Mean change over 25 mm |
| --- | ---: | ---: |
| StreetFacade, whole vertical faces from two main street scenes | 75 / 117 / 146 | 11.7 |
| Wall, ordinary vertical building paint | 55 / 113 / 205 | 5.5 |
| ReflectiveFacade, including frames and trim | 75 / 117 / 147 | 11.3 |
| StreetProps | 55 / 119 / 209 | 8.5 |
| Sign | 14 / 96 / 125 | 10.2 |
| Roof | 15 / 80 / 145 | 3.2 |
| Ground | 33 / 54 / 83 | 4.9 |

The study reads painted sRGB from UV0. The broad sample keeps special skyline structures, attached objects and graphics separate from ordinary walls. The two-scene subset covers numbered building meshes, including their glazing. The lights, AO and reflection maps stay separate. For a different district, collect a closer local reference. A bright research campus can keep its blue identity with warm mineral trim and darker blue-gray glass.

For a new asset start with the [prototype budget](prototypes.md#set-the-texture-budget). For an existing scene measure first, adjust the painting or layout, then measure the saved result. Inspect the same lit and unlit cameras at a distance and up close. A numerical pass cannot tell whether a sign is upside down or a panel is on the wrong wall.

## Measure only the relevant paint

Use a saved `.blend` or a directory as `source`. For one file, set `source_sha256` to check the exact revision before launch. For a directory, select files with a name pattern such as `"filter": "*_day.blend"`. Keep output outside that directory. Each scene has its own unit scale. The worker reads original mesh triangles with their world transforms. Apply procedural changes in a separate working copy before measuring their result.

- Use an active first UV layer and a direct base image on the export shader. A custom graph can designate a single image by `node_prefix` with a direct named UV0 link. This measures the selected image only.
- Choose `alpha` deliberately. `opaque` skips images with transparency. `packed` reads RGB even when the fourth channel stores separate data. `cutout` drops color samples below `cutoff` (default 128). Geometric coverage includes the complete faces in all three modes.
- List ordered `roles`. Match case-insensitive shell patterns on `object`, `mesh`, `image`, `material` and the designated node's `group`. Surface filters are `wall`, `top`, `bottom`, `slope` or `any`. The first matching rule claims a triangle. Repeating the same role name pools observations. Put narrow selectors first.
- Pair `grid` and `tiles` to select printed charts inside a regular page. Tile IDs start at zero in the top left and run across rows. Measurement uses the triangle centroid. After a fit use the original grid and IDs. Blender stores the rectangle mapping on the image.
- The default `instances` value of `unique` counts a linked mesh slot once per matching material, selector set, scale and surface orientation relative to up. Use `all` to weight repeated placements. Use `subjects: true` for per-use rows.
- Review `files[].skipped` in `footprint.json`. Set `require_complete: true` to flag unsupported slots, invalid geometry and files with no matching page. Unused slots, deliberate exclusions and deduplicated placements are reported separately. Include a final catch-all role when checking a whole file.

### Read the measurements

Density is the square root of triangle area in texture pixels divided by area in square meters, with the division inside the square root. `thin_px_m` and `wide_px_m` are the principal densities from the UV mapping. The three numbers are P10, median and P90 by world area. Collapsed UVs contribute to `collapsed_fraction` and are excluded from density quantiles. `stretched_fraction` reports the share of mapped area with an axis ratio above four.

The color sample is stratified by area. `bands_srgb` groups the paint into five equal-area brightness bands. `blue_minus_red` and `luma` summarize sRGB code values. `detail_mean` is the average largest absolute RGB channel difference across a 25 mm segment on the same triangle. `detail_25mm` lists median, P90 and P99 of this difference. Short faces may lack a valid segment. Read `detail_m2` and `detail_samples`. Strong edges, noise and large letters can all raise the score. This is a contrast measure, independent of the camera and renderer's mip selection.

### Set acceptance limits

Use the [arcade request](../example/texture-measure.json) as a starting point. To compare new artwork with a local study, set `reference` to its `footprint.json` and `reference_sha256` to the returned digest. Set `like` on each matching role. Use the same instance policy and choose a reference with measurable density and contrast. A compact reference can keep just the [numeric fields](../example/street-density.json).

| Limit | Measurement |
| --- | --- |
| `range_px_m`, `max_p90_px_m`, `min_thin_px_m` | Median density, upper density tail and thin-axis P10 |
| `max_collapsed`, `max_stretched` | Surface fractions from 0 to 1 |
| `range_luma`, `range_blue_minus_red`, `range_detail` | Median brightness, median blue minus red, mean local change |
| `range_density_ratio`, `range_detail_ratio` | Observed value divided by its matched reference |
| `max_luma_delta`, `max_bias_delta` | Absolute difference of the two medians in channel units |
| Top-level `max_page_side`, `max_texels` | Largest dimension and sum of pixel counts for matched pages, counting each scene separately |

All ranges include both endpoints. `TEXTURE_LIMIT` (exit 3) lists failed criteria. Missing roles or unavailable measurements produce `TEXTURES_INCOMPLETE` (exit 5) when no other test failed. Read both lists even on failure. `rgba8_bytes` is an uncompressed estimate for one base level. It excludes mipmaps, engine compression and residency.

## Fit opaque base pages on a copy

1. Take the scene digest from `files[].sha256` and the image name and digest from `files[].pages`. Put those values in a `fit` request. Include every intended page explicitly. The worker checks all linked uses of each selected page.
2. Preview with `apply` omitted or false. Inspect `pages.json`, the generated images under `Textures/` and any change to the surface budget. Set `preview_sha256` to the returned `pages_sha256` to require this exact result.
3. Set `apply` to true and choose a fresh `out`. The worker packs a copy, reopens it and checks geometry, normals, assignments, secondary UVs and packed images before releasing `Scene.blend`. A stale preview cannot produce a deliverable.
4. Remeasure the copy with the same role rules. Compare `matches`, surface areas and all failed or missing limits. Recheck the actual cameras and refresh any affected paint witnesses. Keep the original file for another fit.

Choose one sizing mode per page. `divide` accepts 1, 2, 4, 8 or 16 when both dimensions divide evenly. `size` specifies a smaller width and height for a continuous painting or narrow repeating strip. Both keep UVs unchanged and use an area filter in linear light. Check the remaining margin between printed regions. For regular grids use `repack` to filter each chart separately and extrude new edge pixels.

For example, this `repack` field describes an eight-column, eight-row source with eight pixels of internal padding on each edge.

```json
{
  "grid": [8, 8],
  "inner_pad": 8,
  "padding": 4,
  "px_m": 120,
  "floor_px_m": 50,
  "max_side": 2048,
  "max_texels": 4194304,
  "zones": [
    {"mesh": "School*", "tiles": [16, 17], "paint": "Classroom", "versions": 3},
    {"tiles": [48, 49], "min_size": [148, 44]},
    {"tiles": [2, 3], "trim": true, "px_m": 128}
  ]
}
```

Zone order sets priority. A rule can also filter by `shape` (portrait or landscape on the physical surface). The builder estimates full chart dimensions from the UV derivatives, using the area-weighted 60th percentile and a conservative scale across linked placements. `floor_px_m` reserves a minimum for that estimate within the source resolution. `min_size` protects individual chart dimensions. When the target cannot fit, the allocator reduces the unprotected dimensions and records `budget_fraction`. It refuses to grow a page or discard required minima. Check the resulting distribution on placed objects.

Use `trim: true` only for explicit unprinted tiles. It maps narrow strips onto the center of the painting. Keep it away from printed graphics, directional details or continuous joints. For shared glass, `versions` selects deterministic alternatives on full painted faces. Partial faces keep the default variant. One entry in `paints` might look like this.

```json
{
  "id": "Classroom",
  "ramp": ["221D25", "393644", "55596B", "898B97", "E4DACA"],
  "mix": 0.9,
  "retain_chroma": 0.12,
  "finish": "glass",
  "panes": 4,
  "surround": "D5C6AA",
  "sill": 0.22,
  "variation": 0.6
}
```

The ramp maps input luma from dark to light in five steps. `retain_chroma` keeps some source color and `mix` blends the result. Use `mask` set to `cool`, `neutral` or `all`. Whole pages support `tint`. Isolated charts can also use `glass`, `stone` or `panel`. Draw window details only on a complete, upright bay.

**Scope.** Fit accepts local, packed RGB8 sRGB PNGs bound to static mesh UV0 and a direct Principled base-color input. Leave cutouts, alpha data, other channels and AO outside the fit. Grid changes require unambiguous separate UV sets for other textures. Cross-cell triangles, repeated grids and unknown padding need a corrected layout first. Start each new grid fit from the original file. Validate the final mip chain in the target engine.
