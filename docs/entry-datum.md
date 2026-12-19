# Should the building sit lower, or does it need steps?

[Postmortem](lessons.md) / [Review and delivery](04-review.md) / [Home](../README.md)

**On the island, four floating entrances were placement problems.** The earliest versions of Glass Tower 8, the waterfront department store, Apartment 07, and the main school building each had a thin threshold slab. We added one or two full steps later, while fixing gaps. For a street-level store, start with the original slab and lower the entrance to the sidewalk. Keep the main staircase at the Sanctum Tower. That flight was part of the design from the start.

All four buildings were original prototypes for this project. Their construction tells us how to fix this scene. It doesn't establish how a building in the game was built.

## Look for evidence in section

1. **Start with the source scene.** Cut vertical sections at several points across the door. Include the sidewalk, adjacent storefronts, and curb. Look for horizontal treads, vertical risers, a landing, railings, or a continuous raised base. If all you have is an isolated mesh, mark the original grade as unknown.
2. **Go back to the first version of the entrance.** Check its original transform and the geometry below grade. Snapping the lowest vertex to the sidewalk can lift a door by the full depth of the foundation. A patch added later can hide that mistake.
3. **Decide how someone gets inside.** A sidewalk cafe might open directly onto the street. An apartment can have a small raised sill. A school porch may serve several doors at different elevations. Check side entrances, ramps, basements, pipes, and skybridges before moving the whole building.

Open the [entry calculator](../tools/entry.html) in a browser after downloading or cloning the repo. Try a measured example or enter your own values. It runs offline. GitHub's file viewer shows the source code.

## Pick the surface that should meet the sidewalk

Transform the top and bottom edges of the original threshold into world space. Cast rays down to the **intended walking surface**. Exclude the building and any steps added as a repair. With Z pointing up, let `G` be the surface elevation, `B` the bottom of the slab, and `T` the top.

| Intended entry | Target | Vertical adjustment |
|---|---|---|
| Raised sill | The bottom rests on the sidewalk | `dZ = G - B` |
| Flush entry | The top meets the sidewalk | `dZ = G - T` |
| Raised platform | The first step meets the ground and the last reaches the door | Measure both ends of the flight separately |

A negative result means move down. Choose one adjustment. Adding the first two would count the same gap twice. For a flush entry, trim the old pavement at the joint and remove buried or overlapping faces.

![Cross sections of the waterfront store. A 5.25 cm air gap closes when the slab rests on the sidewalk. A 13.07 cm drop puts the top flush with the sidewalk.](images/entry-datum.svg)

The drawing uses the measured vertical offsets at the waterfront store. The frame and foundation are simplified.

## Four entrances from the island project

We reconstructed each threshold from the earliest slab dimensions, the instance's world matrix, and the final sidewalk triangles. We sampled the left, center, and right of the door, both at the entrance and beyond the first step. The slab was 0.071 local units thick. Each building had a different vertical scale.

| Entrance | Gap below slab | Top above sidewalk | Steps added later |
|---|---:|---:|---:|
| Glass Tower 8, unit 003 | 9.27 cm | 15.39 cm | 2 |
| Waterfront Store 005 | 5.25 cm | 13.07 cm | 2 |
| Apartment 07, unit 034-02 | 2.15 cm | 8.79 cm | 1 |
| Main School Building | 3.87 cm | 13.17 cm | 2 |

For Waterfront Store 005, the original measurements give the following elevations in meters.

```text
Sidewalk G     = 0.067
Slab top T     = 0.082 + 0.105 * 1.10168 = 0.1976764
Slab bottom B  = T - 0.071 * 1.10168     = 0.11945712

Keep the sill  G - B = -0.05245712 m    (lower 5.25 cm)
Flush entry    G - T = -0.1306764 m     (lower 13.07 cm)
```

These offsets apply to the **original entrance**. If you start from the repaired version, isolate the added steps first. Moving the whole assembly down would bury them.

## Check the rest of the building

- If all doors need roughly the same correction, try moving the building and its attached porch, lights, and pipes together on a copy. Leave the streets and freestanding props in place. Recheck wall bases, display windows, side doors, overhead walkways, and roof connections.
- If one entrance is off, adjust its opening, frame, slab, or landing locally. If many instances share a mesh, compare the same door on different lots before editing the prototype.
- Keep a deliberate stair flight where the design calls for one. At the Sanctum Tower the repair belonged at the edges, where the stairs met the lawn and street furniture.
- Record the chosen surface in the [support profile](scene-tools.md#reuse-a-support-profile). Recheck support, overlapping faces, collisions, and AO. Compare the same low-angle views before and after the fix.
