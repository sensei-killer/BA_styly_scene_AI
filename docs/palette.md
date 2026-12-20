# Choose and check street colors

[Agent workflow](agent-workflow.md) / [Painting a storefront](paint-workflow.md) / [Starter profile](../example/palette.json)

Use the local **palette** operation to choose colors by role, sample known pixels or check an image against an exact set. A wall, a window seal and a bus marker need different amounts of contrast. Choose the broad wall first. Reserve the darkest tones for small joints and keep the strongest colors near decisions such as a door or a stop.

![Twenty-four original Sunny Quay swatches grouped by facade, hardware, glazing, signs, shop fittings and planting.](images/palette-roles.svg)

Use [daylight studies](daylight.md#choose-a-daylight-palette) for lit reference art. Label sun, shade and glazing separately. Each distinct frame contributes one vote per role. Compare a render to a pinned profile before revising base color.

## Try the swatches with Python alone

Run from the repository root with Python 3.9 or newer.

```sh
python tools/agent.py palette example/palette-demo.json
python tools/agent.py describe palette extract
```

The [first request](../example/palette-demo.json) compares four proposed colors with five selected roles. Expect `PALETTE_READY`. In `data.nearest`, `E0E9F6` is an exact match for `CoolPanel` and `304B68` is about 4.12 byte values from `WindowFrame`. Use six hex digits without the hash sign. A request containing only `{"kind":"starter"}` returns all 24 roles in `data.profile.swatches`.

For a second profile with aggregated surface measurements, see the [street color study](tones.md). The [starter profile](../example/palette.json) uses the original Sunny Quay palette chart. It is an illustrative starting point for a Kivotos-inspired street. It carries no claim of official colors or measurements from the game.

| Profile provenance | What the values represent |
|---|---|
| `illustrative` | A set of design choices. Each role has a hex color and can include a group and intended use. |
| `sampled` | Exact RGB at recorded pixel positions in one base color PNG. The profile records the source digest, dimensions, channel layout and alpha policy. |
| `measured` | Representative colors from a separate study, such as `tones`. Keep the study and its selection criteria with the profile. An optional `evidence_sha256` identifies that record. |

Use `profile` to select a different local JSON file. Paths in requests resolve from the calling directory. A profile supports 1 to 256 unique role names. Case alone cannot distinguish two names. Select exact names with `roles` or omit it to use the whole profile. Two roles may share a color. The first selected role wins a distance tie.

## Rehearse the PNG workflow

The `study`, `extract`, `check` and `map` operations need Pillow. Install it in the Python environment that runs the command if `doctor` reports it missing. Blender and NumPy are unnecessary for these requests.

```sh
python -m pip install Pillow
```

Make a tiny original test chart with this command. Use a fresh `build/palette-demo` folder. The left column holds the intended colors. Two neighbors differ by one channel value, and the upper right pixel is transparent.

```sh
python -c "from pathlib import Path; from PIL import Image; d=Path('build/palette-demo'); d.mkdir(parents=True); p=Image.new('RGBA',(3,2)); p.putdata([(32,154,154,255),(33,154,154,255),(10,17,33,0),(255,253,245,255),(255,252,245,128),(32,154,154,255)]); p.save(d/'tiles.png')"
```

1. **Extract two colors.** [The sampling request](../example/palette-extract.json) reads the left column and creates `build/palette-demo/samples/profile.json`. The response contains `data.profile_path`, `data.profile_sha256` and the sampled values `209A9A` and `FFFDF5`.

   ```sh
   python tools/agent.py palette example/palette-extract.json
   ```

2. **Check the original.** [The read-only check](../example/palette-check.json) should return `PALETTE_MISMATCH` with exit code **3**. It checks five pixels, skips one and reports two unmatched pixels. Look at `data.examples` for coordinates and nearby roles. The source remains unchanged.

   ```sh
   python tools/agent.py palette example/palette-check.json
   ```

3. **Map a new copy.** [The mapping request](../example/palette-map.json) permits an RGB distance of one. Expect `PALETTE_MAPPED`. Open `build/palette-demo/repaint/report.json` and compare `before.unmatched_pixels` (2) with `after.unmatched_pixels` (0). The PNG is reopened and compared with the intended result in every channel. Alpha and excluded pixels retain their original bytes.

   ```sh
   python tools/agent.py palette example/palette-map.json
   ```

4. **Check the new file independently.** Pass the following object to `python tools/agent.py palette -` on stdin. Expect `PALETTE_CHECKED`. The first image still fails the original check.

   ```json
   {
     "kind": "check",
     "image": "build/palette-demo/repaint/mapped.png",
     "profile": "build/palette-demo/samples/profile.json",
     "alpha": "cutout",
     "cutoff": 128
   }
   ```

## Sample a project texture

Choose an authorized UV0 base color file. Look at the material binding and confirm the picture contains color in sRGB. Keep screenshots, lit previews, normal maps and linear AO out of the sample set. Use a static 8-bit RGB or RGBA PNG with at most 16,777,216 pixels. Convert other color spaces to sRGB first. The reader assumes untagged inputs are sRGB. It rejects embedded ICC profiles, incompatible gamma, transparency keys and unsupported formats.

Use integer pixels measured from the **top left**. The first texel is `(0, 0)`. A UV0 texel center maps to `x = u * width - 0.5` and `y = (1 - v) * height - 0.5`. Check that the point is inside the face and away from atlas padding. For a textured material, sample separate roles for the broad face, joints and returns. Record why those samples represent the part. A single bright edge tells you little about the rest of a wall.

Choose `alpha` explicitly for each image.

| Mode | Sampling and membership |
|---|---|
| `opaque` | Every pixel must have alpha 255. RGB files imply 255. |
| `cutout` | Include alpha at or above `cutoff`, an integer from 1 to 255, default 128. A sample below it or an empty selection is invalid. |
| `packed` | Read every RGB triple, including pixels at zero alpha. Use this only when the channel is independent data and those RGB values are meaningful. |

For repeat work, supply the recorded `sha256` for the input PNG and `profile_sha256` for a saved profile. A mismatch returns `STALE_INPUT`. When a target matches the recorded source digest, the tool also checks each recorded pixel and its alpha. A check against another image relies on the supplied profile. Keep private images, paths and study records local.

## Decide when to map

Exact membership works well for discrete signs, labels, test strips and swatch charts. A shaded drawing can include thousands of intermediate values from strokes, antialiasing and wear. Mapping a full shop atlas to six colors can erase its print and material grain.

- `check` counts distinct unmatched RGB values separately from unmatched pixels. It returns up to eight examples. It writes no files.
- `map` uses the nearest selected swatch by Euclidean distance in the three encoded sRGB bytes. This simple metric does not model perception. The report gives the mean, lower median and maximum distance over included pixels, including exact matches at distance zero.
- Set `max_distance` to stop large shifts before writing. `PALETTE_DISTANCE` leaves the destination absent. Inspect `before.worst` for the pixel with the largest shift. Mapping supports up to 262,144 distinct unmatched colors and 16,777,216 comparisons between new colors and selected distinct swatches. For larger jobs, isolate a smaller chart.
- A successful map writes `mapped.png` and `report.json` in a fresh directory. It keeps the dimensions, channel layout and alpha bytes. The new PNG carries an sRGB tag and omits the original metadata. Review the result before assigning it to a material.

## Apply a role to Sunny Quay

Copy [scene.json](../example/scene.json) under `local/` and point the `settings` field in a fresh [build request](../example/build.json) at that copy. Each shop row contains the sign key, accent hex, wall tint hex and upper floor count. For a controlled trial, change only Mint's wall tint from `ebf6fd` to `c7dfeb` and keep the seed fixed.

The [paint recipes](../example/paint.py) preserve tile joints, grain and wear. Each wall receives 82 percent of the RGB difference from a fixed reference tint. The requested tint controls a shift across the painted surface. Exact swatches remain available in the small `Palette` chart. A finish can have no pixels equal to its tint.

Check the actual material slot, UV0 corners and the intended color role. A reversed pair of channels can keep the same [detail score](../tools/README.md#inspect-a-painted-face), and a swapped chart can still contain only allowed colors. Compare unlit and daylight views with the same camera. Preserve linear UV1 occlusion separately. Finish with a visual review of the printed details and nearby colors.
