# Kivotos street color study

[Agent guide](../AGENTS.md) / [Palette tools](palette.md) / [Paint a surface](paint-workflow.md) / [Build a prototype](prototypes.md)

A color family is useful when you know **where it came from**. A sunny render mixes base paint with lighting, shadows, haze and reflection. This study reads the actual UV0 base texture at surface points. It leaves those other effects out of the samples.

![Street color families with dark, middle and light bands](images/street-tones.svg)

The [street profile](../example/street-tones.json) contains all 24 rounded band means. This unofficial study describes a limited set of street surfaces. It cannot establish an official palette for the game. The [Sunny Quay profile](../example/palette.json) offers 24 separately authored colors for signs, light walls, glazing, hardware and planting.

For sizing and detail, use [the separate texture study](textures.md). Its measurements weight surfaces by area. The color families below give each contributing scene equal weight.

## Choose a color for a real surface

- **A pale wall.** Start near `BuildingVertical_Light`. Put the dark return inside a recess, then use a small bright stroke along the exposed corner. The vertical group includes dark painted trim. Using its middle value over the entire facade can make a sunny street look dull.
- **A window.** Test `ReflectiveVertical_Body` against `BuildingVertical_Light`. Paint a lighter upper pane, two or three interior divisions and a controlled dark seal. Keep the reflected sky adjustable. The reflective group includes frames and opaque trim. Its light band is only a reference for relative brightness.
- **A pavement joint.** Begin with `GroundTop_Body` and a lighter curb. Keep the darkest value to the drain or a short joint. Separate contact AO from painted color. Check the route again after adding tactile strips.
- **A small machine.** Use an enamel body and a recessed opening, a lighter edge at hand height and a little wear near the shoe line. The mixed street prop group covers many materials. Select a narrower role before treating one of its values as a paint formula.
- **A sign.** Dark surroundings increase the contrast of small type. Sample printed ink and the panel separately for exact color work. The banner group has only 37 samples. Treat both graphics groups as exploratory.

Compare proposed colors against selected roles from the repository root. Save this as `local/compare.json` and run `python tools/agent.py palette local/compare.json`.

```json
{
  "kind": "starter",
  "profile": "example/street-tones.json",
  "roles": ["GroundTop_Body", "ReflectiveVertical_Body", "BuildingVertical_Light"],
  "colors": ["A4ACBC", "275686", "CEC4B2"]
}
```

This returns the nearest design roles and errors without modifying an image. The exact-set `palette check` workflow is for discrete swatches. Running it on a detailed painted facade will correctly find many other colors. Use `check` with named `color` points to protect exact printed marks. Inspect lit and unlit views for the textured regions.

## How the street study was measured

The broad reference survey covered 23 daytime scenes. The focused pass considered 13 urban scenes. Five contained matching city objects. The eight groups contributed 47,970 samples after deduplication by scene, role, image and pixel address. Repeated instances that hit the same image coordinate in the same group count once. A texture shared across scenes can contribute to each scene. Two samples from different coordinates can have identical RGB bytes.

We selected the directly UV0-bound base image inside the designated material group. Each triangle contributes its UV centroid, including hidden faces. The role rules use object families, material or node group names and world-space face orientation. First matching rule wins. Graphics take precedence over general prop or building roles. The orientation labels describe surface direction. A vertical wall group may still include painted trim. The procedure does not weight by surface area or screen coverage.

The street textures store independent data in alpha. The explicit `packed` policy retained 9,614 samples with alpha zero. A separate cutout pass used a threshold of 128. Choose the policy for your assets before sampling. Opaque, transparent and packed images may require separate runs.

1. Within each role give each contributing scene equal weight, then divide that weight equally among its unique texels.
2. Sort by a brightness index computed on encoded sRGB bytes, `0.2126 R + 0.7152 G + 0.0722 B`. This orders the samples without claiming physical luminance.
3. Intersect each sample's cumulative weight interval with the 5–15%, 45–55% and 85–95% bands. Use the intersecting mass to average RGB in each band. A sparse scene retains its weight even if one sample spans a whole band.
4. Keep the nearest real texel inside each band for local inspection. Round each mean channel to the nearest multiple of eight and cap at 255 for the shared guide. Labels `Shade`, `Body` and `Light` indicate the three bands of base color. They contain no baked light values.

Only rounded statistics and original example artwork ship here. No reference images, source names, coordinates, geometry or private reports are included.

## Measure another library locally

Try `python tools/agent.py tones build/practice/tones.json` after [creating the practice gate](scene-tools.md). For your own scenes, edit a request like this.

```json
{
  "source": "local/references",
  "filter": "*_day.blend",
  "alpha": "packed",
  "roles": [
    {"role": "Pane", "material": "*Glass*", "surface": "wall"},
    {"role": "Wall", "object": "Shop_*", "surface": "wall"},
    {"role": "Paving", "object": "Walk_*", "surface": "top"}
  ],
  "out": "build/tones-01"
}
```

- `source` accepts one trusted file or a directory. For a directory, `filter` matches filenames recursively. Duplicate file hashes count once. Use a new output folder outside the library.
- The default requires an active Principled base color directly linked to a flat 8-bit sRGB file texture on UV0. To study a custom shader, supply `node_prefix` for one identified image node. The tool follows node groups and requires a unique match with a direct UV0 link. Check the graph yourself. An explicit prefix designates a source texture and does not certify the shader's final output.
- Matching uses case-insensitive filename-style patterns on `object`, `material` and `group`. Supply specific rules first. `surface` takes `wall` for absolute world normal Z below 0.2, `top` above 0.9, `bottom` below -0.9, `slope` for the remaining orientations and `any` by default. The tool reads authored mesh data. Modifiers, procedural copies and camera visibility are outside the study.
- `opaque` requires fully opaque data. `packed` reads every RGB. `cutout` skips samples below `cutoff`, default 128. Repeat textures wrap. Other out-of-range samples are skipped. Use local packed assets for repeatable revisions.
- `TONES_INCOMPLETE` returns exit 5 when a requested role has no samples. `TONES_MEASURED` means every requested group had evidence. Check `contributing_files`, `ambiguous_triangles`, `collapsed_roles` and the per-file skipped counts before drawing conclusions.

| Output | Use |
|---|---|
| `study.json` | Private evidence with scene and atlas hashes, triangle IDs, top-left pixel coordinates, alpha bytes, counts and band means |
| `profile.json` | Measured representative swatches, each from a real texel. Bound to the study by `evidence_sha256` |
| `bands.json` | Rounded band means. Review role names and reuse rights before sharing any derived data |

To use measured paint, set a [prototype](prototypes.md) request's `profile` to the local profile and its `profile_sha256` to the returned digest. Replace every role reference in its finishes with IDs in that profile. Record the lighting, intended view distance and any art-directed changes separately.
