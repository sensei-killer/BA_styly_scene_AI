# Build a reusable painted asset

[Start here](../AGENTS.md) / [Scene editing](scene-tools.md) / [Color families](tones.md) / [Construction rules](building-rules.md)

Build one approved corner before repeating it. The three JSON recipes below demonstrate a real open door with two recessed windows, a chamfered parcel cabinet and a rail whose runs meet at shared miters. They use the same role profiles as the palette tool. No reference models are needed.

| Daylight | Unlit UV0 |
|---|---|
| ![Ticket gate and delivery cabinet beside the entrance](images/arcade-day.jpg) | ![Printed controls, pale coping, glazing, paving and rails in base color](images/arcade-color.jpg) |

## Run one recipe

From the repository root with Blender 5.3 on PATH or selected through `BLENDER_BIN`, run these commands.

```sh
python tools/agent.py describe prototype shell
python tools/agent.py prototype example/shop-case.json
python tools/agent.py check build/shop-case/check.json
python tools/agent.py textures build/shop-case/measure.json
python tools/agent.py view build/shop-case/view.json
```

The first build creates a new `build/shop-case/`. For another attempt change `out` in a local copy. The response includes the absolute output and evidence paths. Inspect the hero silhouette, service door, hinges, print, wear, corner catches and back before approving any copies.

| Output | Use |
|---|---|
| `Prototype.blend` | Editable mesh with welded corners, per-loop normals, UV0, separate UV1, packed paint and a review camera |
| `Textures/BC_*.png` | Original sRGB artwork. A packed copy travels with the mesh |
| `charts.json` | Role, recipe, body tint, padded chart rectangle, measured witness, image digest and AO chart layout |
| `measure.json` | A `textures` request pinned to this saved prototype. It checks density and the maximum page side |
| `check.json` | One actual printed texel per finish. The tool verifies these again after reopening |
| `view.json` | Matched lit and unlit proof request |
| `append-op.json` | One operation for the `ops` array of a destination `edit` request |

The local pivot stays at the recipe origin. Dimensions use meters, Z is up and the default front is -Y. Read `bounds_m` before placing a prototype. UV1 holds the unwrap. Bake AO separately once the placement and occluders are known.

## Set the texture budget

Use `texture_budget` on any recipe. The default target is 120 pixels per meter with a four-pixel gutter and a maximum page side of 2048. For example, [the book return](../example/book-return.json) limits both sides to 512 and fits a 256 by 512 page. The [arcade wall](../example/shop-wall.json) fits 512 by 1024. Read `texture_size` in the response and `width` and `height` for each entry in `charts.json`.

Read `coverage.px_m` for the measured density of the saved mesh and `charts.json` for each finish. The generated check uses an initial median range of 0.5 to 1.75 times the target. Adjust it for the intended use and a suitable reference.

The builder sizes charts from the face dimensions. Plain returns may rotate or crop a shared finish. Signs, access panels and vents reserve space for the drawing. Each source painting has at most 496 pixels per axis. Split a long facade into modules if a single chart falls below the intended density. Use [textures measure](textures.md) on the placed copy. Scaling an instance changes its actual coverage.

## Choose the geometry

### A wall with apertures

Use [shop-wall.json](../example/shop-wall.json) or `describe prototype wall`. The exterior runs along X at Y = 0. Positive Y goes into the wall. `x_m` locates the center of each opening. `bottom_m` measures from the wall base.

- A through opening omits `infill` and `recess_m`. Set its bottom to zero for a clear walk-through door. Keep material above the lintel and between neighboring openings.
- A recess specifies both the depth and the finish on the inset panel. The depth must be less than the wall thickness.
- The generator splits the wall at jambs, heads and sill heights and emits only solid-to-air boundaries. Neighboring faces share vertices. The wall has a real back, reveals and sill faces. The number of grid cells is bounded. Split a highly varied elevation into buildable modules.
- Use `opening_centers_local` in a `portal` check. These points sit halfway through the wall, where both jambs are present. Use the world positions of the actual walking surface for the separate route.

### A continuous body

Compare [the parcel locker](../example/shop-case.json) with [the book return](../example/book-return.json). Run `python tools/agent.py describe prototype shell` for the schema. Each horizontal ring defines width, depth, center, bevel and height. Keep the heights increasing. Put one band between each pair. Offset or resize the next ring for a shoulder or toe kick. The body has a single top and bottom. The bands have no internal lids. Select separate front, side, back and bevel finishes where they differ.

### A continuous rail

Use [shop-rail.json](../example/shop-rail.json) or `describe prototype sweep`. Draw a planar centerline with flat end bearings. Choose a normal perpendicular to that plane. The tool cuts each shared ring on the elbow bisector and checks that the tube can fit between bends. Increase the spacing or reduce the radius if the inside of a bend folds. `end_centers_local` contains the two bearing centers. Test the actual end contacts, lateral clearance and finish.

All three builders check edge pairing, winding, positive volume and surface intersections. These checks have a limited scope. A correctly closed wall can still face a service alley or bury its threshold. Place and measure each instance in its destination.

## Design each finish

The `finishes` list defines chart IDs. Geometry references these IDs. Each finish specifies a `role` from a profile. The default is the [Sunny Quay starter](../example/palette.json). Choose a different profile and optional digest with `profile` and `profile_sha256`. All named color references must exist in that file.

| Style | Suggested use |
|---|---|
| `plain` | A printed control chip, a tiny contact cap or a quiet trim |
| `enamel` | Coated edges, subtle directional variation and localized chips |
| `stone` | Pale plaster, two narrow course lines and a darker splash zone |
| `glass` | A painted pane with seals, interior blocks, horizontal lines and a few sky strokes |
| `timber` | Grain along a board, narrow joints, fasteners and scuffed ends |
| `vent` | A recessed louver panel with screws and repeated slot edges |
| `access` | Hinges, a service slot, contact pad, label, lower grille and wear at hand height |
| `sign` | A short uppercase label on a wide, shallow fascia |

Use optional `edge`, `ink` and `accent` roles for separation. `wear` ranges from zero to one. Choose a cause for wear and inspect the result. `seed` controls the brush variation. Check text length against the physical panel. A recipe is a starting point for an individual prop. Important silhouettes, deep service openings, brackets and moving pieces may require new geometry in Blender.

The body tint guides the paint. Fine grain, sheen strokes and edge colors change most texels. Use exact matches for printed marks and a tolerance for a textured patch. See [the palette guide](palette.md).

## Assemble a site with an agent

```sh
python example/assemble.py --out build/arcade
```

The [client](../example/assemble.py) starts from a repaired practice gate. It replaces the right ticket machine with a parcel cabinet, appends a wall and creates two shared rail instances. Read the generated `preview.json` and `apply.json` for the operation order. The client checks the doorway, walking strip, bearing areas, geometry, service marks and three prototype paint jobs before saving, on readback and once more in a new process. It keeps the human view decision open.

For an existing project, run `catalog` on the destination. Take `append_op` from the prototype response. Set `at_m`, `name` and an optional `collection`. Put the operation into `ops`. Add further copies with `instance` and include named `tests` in the same request. Run `edit` in preview first. Use the destination source digest for the outer request and the library digest for each append. The [editing guide](scene-tools.md) covers unit conversion, linked profiles, test limits and fresh writes.

## Scope of the public port

The public interface uses SceneDesk's static mesh editing, assembly checks, section math, swept routes and art recipes with the planning, drawing, AO and review tools in this repository. The optional native scanner builds from source. It does not require a local editor server. The live workshop, signed project snapshots, city-specific batch repairs and private asset libraries stay outside this distribution. Use `.blend` copies for interchange and revision control. The original Sunny Quay workflow also tests its own FBX export. Validate other import pipelines separately.
