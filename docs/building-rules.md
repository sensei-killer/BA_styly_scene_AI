# Building rules for a playable street

[Agent instructions](../AGENTS.md) / [Tool interface](agent-workflow.md) / [Editable example](../example/brief.json)

Start with a block small enough to inspect from both sides. Use three kinds of evidence.

- **Project decisions** define where to build, what the camera needs to see, and which details belong in the scene. Keep them in the brief.
- **Measurements** include the lot boundary, transformed openings, clearance, contact gaps and texture edges. Use the tools to check these.
- **Visual judgments** include the character of the street, silhouettes, whether a shop looks open, highlights and the readability of signs. Inspect the pictures and the mesh.

## 1. Set scale from the references

Measure at least three examples of a feature when the reference library allows it. Record the source, median, range and outliers. Divide vertical and horizontal dimensions by the same body height `H`. Measure from soles to crown without accessories. Preserve the model's relationship to the sidewalk when you change units.

The [static SD_A guide](sd-scale.md) provides a measured standing height of 0.9303 m and an eye line at 0.7474 m. Use it beside one entrance and one street fixture before duplicating a block. The [arcade comparison](../example/arcade-scale.json) checks both soles on the plaza.

This table describes the **Sunny Quay example** at one meter per Blender unit. It is a worked calibration for stylized art. Choose new ranges for another reference set. These numbers have no standing as real-world construction or accessibility standards.

| Control | Example | How to set the next project |
|---|---:|---|
| Body height H | 0.93 m | Measure a neutral body or use a documented scale stick |
| Typical shop bay | 4.00 m | Divide visible frontage by the number of distinct openings and adjust for corners |
| Ground floor to first upper floor | 2.42 m | Leave room for glass, sign, fascia and the awning |
| Upper floor pitch | 1.49 m | Compare repeated sill lines and roof height with the approved camera |
| Double door width | 1.29 m, about 1.387 H | Example range 1.30 to 1.48 H |
| Door height | 1.439 m, about 1.547 H | Example range 1.45 to 1.68 H |
| Reserved approach | Full opening width, 1.00 m deep, 1.50 H high | Extend it for a door swing, line or ramp. Test the whole path separately |
| Frontage | 4 entries and 3 activity groups in 16 m | Example minimums of 2.25 entries and 1.75 groups per 10 m |
| Frame corner and contact tolerances | 0.003 m each | Establish the scale and mesh precision first. These are separate fields |
| Lot trim allowance | 0.010 m | Use a measured tolerance. Size the lot for intended overhangs |

For this row, clear height ends just below the awning. The opening height is measured on the door itself. The two values serve different purposes. A taller character or swinging door needs a fresh clearance study.

## 2. Reserve the ground before the roof

Draw one simple site boundary in world XY meters. Omit the repeated final point. Lay out oriented lot rectangles. Their centers, widths and depths use meters. Positive yaw rotates counterclockwise around world +Z. Lots may touch along an edge. A positive area of overlap fails. The plan test includes edges crossing a concave shoreline even if all four corners lie on land.

In an [early massing study](../example/study.json), specify each future building's ID, use, center, size, yaw and height range. Use `reserves` for streets, promenades, gathering places or other no-build rectangles. They can intersect one another. The test prevents lot overlap with these areas. Carry the same reserves into the detailed brief. Inspect any detached elements or permitted trim near a path in the actual scene.

Use separate briefs for disconnected parcels or vertically stacked lots. The checker works on one horizontal layer with no holes. Keep lakes, roads, station platforms, bridges and engineered pier extensions on the project plan. Split the site into smaller legal polygons if those exclusions matter. A pier needs a footprint check at deck height.

An optional `frame` records the approved prototype origin and meters per local unit along X, Y and Z. Its axes rotate with the lot yaw. Use it for upright placements. The plan checks door proportions and the massing study shows projected approaches. If the transform is unknown, leave the frame out and mark those entries as unplaced. At audit time, a supplied frame is compared with the object's actual world origin and unit axes.

Once the building exists, the audit compares every evaluated vertex on the scheduled object with the lot and measures its total vertical span from the lowest to the highest vertex. Include the roof, projecting sign and AC box in the envelope. Measure the doorway independently. Separate attachments and undeclared background objects need their own checks. A tilted roof can fit the skyline and still cross a lot line.

## 3. Draw the entrance in section

![Original slab, supported sill and flush entry at a coastal shop](images/entry-datum.svg)

| Design | Reference evidence | Contact line | Additional review |
|---|---|---|---|
| `flush` | Continuous sidewalk or landing into the door | Same height as the door bottom | Trim overlapping pavement and check accessible width |
| `sill` | Thin raised slab with visible edge and support | Underside of the slab, below the door | Confirm that the measured rise equals the intended slab thickness |
| `stairs` | Treads and risers leading to a raised landing | First contact at grade, below the door | Trace both sides of the flight and verify the top landing meets the door |

A full flight needs its own section. The original Sanctum Tower approach had one. Several ordinary stores later acquired steps to hide a gap. Recover the pre-repair mesh before deciding which case you have. See [four measured entrances](entry-datum.md).

Run [the solid flight check](ground.md) on the saved mesh at every placement. A high first tread can still have an unsupported underside. For a raised pier edge, trace both outlines through the bend and verify the wall and cap on the same section.

### Name the right points

- In the brief, each entry has a unique `id`, a `datum`, a short `basis` and the actual bottom-left and bottom-right vertices of a rectangular opening. Set `head_z` to the top in local Blender units. Looking at the facade from outside, order the corners from your left to your right. The tangent crossed with world +Z points toward the sidewalk. Verify the reported `outward_xy`.
- The checker transforms the four corners and compares them with nearby evaluated vertices. For a beveled frame, use matching rectangular jamb corners. A nearby vertex can belong to another surface. Verify the anchors visually, especially after a topology change.
- In the contact config, give the sill rule the same `id` and `object`. If `id` is omitted it defaults to the object name. Give two doors on one building distinct IDs. Specify a support line just outside the jambs at the chosen elevation. It must span at least 80% of the opening, stay between the jambs, and have at least five samples. Keep the depth large enough to include the first step.
- Reserve the volume in front of the opening. The blocker test clips evaluated triangles from the listed obstacle collections against that volume. Include freestanding planters, columns, signs and furniture. Keep the supports and the intended stair assembly separate from those obstacles. For multiple exposed levels, inspect both sides at each elevation.
- The test misses an obstacle solid that fully encloses the volume without any triangle entering it, parts joined into the building, unlisted collections and unrealized instances. It cannot prove a continuous walking path. Trace that path and check door swings separately.

### Two different tests on the same door

![The post office threshold passes in both sections. Moving the vending machine clears the opening.](images/approach.svg)

The drawing cuts through the main cabinet at the post office in Sunny Quay. Its width is 0.844 m. The right jamb sits at world X = -4.399 m. Moving the cabinet center from -4.069 m to -3.914 m clears the opening without changing the sill height. The audit checks the actual triangles throughout the reserved height. Other objects and the rest of the sidewalk still need review.

## 4. Pick geometry by distance

| Building type | Keep in geometry | Paint on the atlas | Failure to look for |
|---|---|---|---|
| Corner store | Door recess, lintel, thick awning lip, projecting sign and bracket, shallow display shelves | Product fronts, menu, prices, opening hours, glass tint | The sign hides the entrance or a menu sits in the path |
| Apartment | Recessed lobby, balcony slab and rail, drainpipe, parapet | Repeated window divisions, seams, mailbox labels | A service pipe floats after moving the building |
| Glass office | Ground-floor mullions, entry canopy, corner returns, roof cap | Window bands, blinds and restrained tint variation | A mirrored corner has broken normals or the lobby floor floats |
| School | Entrance hall, corridor ends, porch, actual ramps and landings | Room numbers, bulletin boards, court striping | Multiple doors need different corrections |
| Landmark | Unique skyline, raised base, stairs, cutbacks and soffits | Panel joints, directional signs, fine grilles | Landscape intersects the bottom flight or a low view reveals a gap |
| Distant row | Building height, setbacks and a distinct roof profile | Floor bands and a simplified facade | A single height repeats across the horizon |

Check a reference-facing facade, the side visible along the street, and the back reached from the next block. A single-sided backdrop belongs only in a declared scenic area.

## 5. Dress the street with a reason for each group

Record the user of each group and the direction of approach. A bus stop needs a route sign, a timetable and somewhere to wait. A bakery can have a menu, baskets and a return crate. Keep an empty stretch between groups. Two copies of the same planter in different rows do little to explain what happens there.

The density test counts unique, declared groups with at least two named objects each. A prop can count toward one group only. The block audit checks membership in the obstacle collections. Inspect the spacing, visibility and purpose yourself. The frontage length is supplied by the artist and excludes the invisible backs of buildings.

Instance a small family of asymmetric trees with forked trunks and gaps in the canopy. Check the root perimeter on slopes. Inspect vehicles from the front, rear, side and front three-quarter view. Give the windshield its own opening, seal and UV region. Check wheels against the ground and keep the boarding edge open.

## 6. Require painted detail on visible surfaces

Inspect the material in daylight, in base color, and from the nearest permitted camera. Use [the paint workflow](paint-workflow.md) and [named surface checks](../tools/README.md#inspect-a-painted-face) before repeating a kit. A colored wall, a product silhouette and a legible shop name alone do not finish a facade.

| Area | Required evidence | Return for correction when |
|---|---|---|
| Front and corner return | Material rhythm, base course, recess, storefront information and one clear rest area | A joint stretches, a wall uses a tiny swatch or every bay contains the same poster |
| Operated object | Identify the controls, where the item comes out and how the object is serviced | An empty black rectangle replaces a hatch or every edge gets the same scratch |
| Street and curb | Paving scale in meters, a draining edge and a coherent road marking | The near curb smears across a block or the same crack repeats on every stripe |
| Vehicle and street furniture | Readable glazing, seals, plate and fasteners over supports | The back repeats the front art or wood grain crosses the slat |

Inspect one known-good and one deliberately degraded face before adopting a numeric threshold. A low contrast score on a clean painted field may be intentional. Choose meaningful inspection faces in advance and explain any exceptions. Use a separate visual review to decide whether the marks suit the reference.

### Separate the surface data

Give each prototype a stable mesh ID. Keep flat walls, rounded columns, caps, glass, leaves and cutouts distinct where their normals or materials differ. After mirroring, welding or triangulating, compare corresponding face corners. A custom-normal flag only establishes that data exists.

Use sRGB base color on UV0. Use separate, padded UV1 islands and linear AO where the prototype needs it. Keep sun shadows, fog, reflected sky and view-dependent highlights out of base color. Verify a shadow moves when the sun rotates. Check atlas padding at smaller mip levels and tile roads in both directions. See [surfaces](03-surfaces.md) and [delivery](04-review.md).

Classify every object that could move. Bake permanent ground without vehicles, temporary signs or loose merchandise. Test an empty parking space and the same space after moving the vehicle and rebaking. Keep the vehicle's own mask in local coordinates. Check both sides of every mirrored pillar for outward normals. See the [AO example](ambient-occlusion.md).

## 7. Retest the affected work

| Change | Rerun and inspect |
|---|---|
| Lot, road, orientation, body guide | Plan, building envelopes, door ratios, clearances and fixed views |
| Shared door, foundation or stairs | Every affected instance, tread ends, face overlaps, walking path and AO |
| Sign, bench or planting | Approach volume, sight lines, roots and sidewalk path |
| Atlas or corner normals | Named face spans, filtered base color, UVs, mip levels, matched close-ups and import check |
| Repacked file, changed config or revised camera | Fresh audit, views and review record |

In the original demo, five samples on each door all met the sidewalk. The new volume check still found three planters and a vending machine in the four approaches. The trim extended 0.022 m past each lot. Moving the props and centering the fascia fixed both issues without changing the limits. Keep a [negative control](../tests/blender_smoke.py) so this stays testable.
