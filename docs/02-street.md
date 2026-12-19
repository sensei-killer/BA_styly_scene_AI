# 2. Build a street that feels lived in

[Layout](01-layout.md) / [Home](../README.md) / [Surfaces and shading](03-surfaces.md)

Choose a corner with a setback and a change in grade. Finish one shop, a stretch of pavement, a tree, a vehicle, and a place to sit. Bake and reimport that block before you replicate it across the city.

## Break down a storefront

| Distance | What the viewer should read | Model it | Paint it |
|---|---|---|---|
| Skyline | Height, use, dominant color | Roof profile, parapet, large equipment, tower cap | Window bands, wall color shifts |
| Across the street | What the shop sells and where to enter | Recessed door, awning thickness, sign box, AC unit, drainpipe | Stripes, menu, window dividers, shutter slats |
| At the door | Signs of daily use | Handle, sill, two or three shelf levels, railings, planters, exposed side panels | Packaging, hours, address numbers, a cool tint along the top of the glass |

**Decide with two screenshots.** Take one from across the street and one looking along the facade. Model features that change the silhouette, reveal side thickness, touch another surface, cast a noticeable shadow, or shift against the background as the camera moves. Put fine lines and color changes on a shared texture atlas. When simplifying a distant shop, keep the sequence of bay widths and color bands.

## Build the ground floor in three layers

1. **Behind the glass.** Darken the interior slightly. Add a few horizontal shelves, posters, or warm light strips. Draw building windows and vehicle glass separately. Office reflections on a windshield read as a second facade.
2. **At the wall.** Set a rhythm with frames, doors, and signs. Reserve the darkest colors for seals, recesses, eaves, and tires. Start walls in cool off-white, highlight the lip of the awning, and darken the base. Change sign bands, awning heights, and bay widths from shop to shop.
3. **Along the sidewalk.** Put movable props in recesses and the furniture strip. Keep the walking path continuous. For each cluster, decide who uses it and which side they approach from.

| Place | Group these together | Keep clear |
|---|---|---|
| Breakfast shop | Awning, menu board, bread baskets, stacked empty crates | Door swing and space for a line |
| Transit stop | Route sign, schedule, vending machine, trash can, bench | Tactile paving, boarding edge, transfer signs |
| Residential alley | Meters, drainpipe, AC bracket, narrow planter rack, parked bike | Bottom stair and window clearance |
| Pier | Bollards, coiled rope, packages, handcart, life ring | Boarding point, beacon entrance, mooring space, changes in deck height |
| School | Bulletin board, ball netting, bike racks, trash pickup area | Gate axis, track boundary, entry ramp |

Leave quiet stretches between busy groups. A crowded counter, an open patch under a tree, a clear corner, and a busy bus stop create a readable sequence. A handcart turned slightly away from a half-unloaded stack of crates hints at a person who just stepped inside.

## Earlier city study

This early six-color sketch predates the [measured street bands](tones.md) and the [role-based starter profile](palette.md). Check them under neutral lighting before adding a sunny sky. Give each district an accent color, a paving material, and a characteristic roof profile.

| Wall | Coping | Shaded trim | Window frame | Wayfinding | Warm accent |
|---|---|---|---|---|---|
| `#F6F6F4` | `#E3E9F2` | `#657897` | `#354265` | `#2C7DD2` | `#E4AC62` |

Let glass, sky, distant buildings, and shadows supply most of the blue. Keep cream, wood, and small red-orange accents in the foreground. If a wall looks too blue, compare its base color with the lit preview after turning off reflections and fog.

## Give trees, vehicles, and slopes their own review

- **Trees.** Start with a forked trunk and an asymmetric crown. Build overlapping sprays of leaves with gaps and a few tips that break the silhouette. Bias the light toward the top and cool the underside. Cutout cards work for small clusters. Mix two to four profiles, rotations, and modest scale changes on shared meshes. Look up from the sidewalk for patches of sky, then check the root perimeter against the slope.
- **Vehicles.** Save front, rear, side, and front three-quarter views of each prototype. Define an opening in the body, then use the same perimeter for the rubber seal and inset glass. Give the windshield a dark dashboard band and an upper tint. Keep its UV orientation and proportions independent from the building atlas. Check tire contact at curbs and on grades.
- **Hills.** Start with one grass base. Use slope and elevation to transition into exposed rock and cooler ground under trees, then add small painted marks. Lower contrast in the distance. Check that pavement, roots, and rocks all meet the same terrain and that a photorealistic patch doesn't appear at the curb.

## Record the prototype before you duplicate it

Fill out the [prototype sheet](../templates/prototypes.csv). Record the origin, local front direction, sill endpoints, supporting surface, allowed scale range, atlas, materials, and review cameras. In the sample, local +Z points up and doors face -Y.

Let objects control placement and rotation while instances share mesh data. Create a mesh variant when the shape, UVs, or a location-dependent detail such as the tide line changes.

```text
City
  03_Market
    Market_B04_SouthRow
      Market_B04_Architecture
      Market_B04_Frontage
      Market_B04_StreetFurniture
  04_Harbor
    Harbor_P02_Beacon
Review
  Cameras
  Guides
```

Use stable names from day one. `Market_B04_Bench_Oak_003` identifies a specific bench, `SM_Bench_Oak` identifies its shared mesh, and `M_StreetTrim` identifies a material. Keep search aliases in the index. Record the object origin and the center of its bounding box in separate fields. Preview bulk renames, check for collisions, save the mapping, and run the rename again. The second pass should have nothing to do.
