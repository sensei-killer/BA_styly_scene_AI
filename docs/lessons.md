# What we had to rebuild on the island

[Home](../README.md) / [Case study](case-study.md) / [Reproduce three failures](../example/README.md)

Every time a fix creates another problem, save the view that caught it. Add a test that fails on the old version and passes on the repair. The three rows marked **Demo** have working examples in Sunny Quay. A separate [smoke test](../tests/blender_smoke.py) reproduces four blocked entrances and four overhanging storefronts. Some of the other problems need visual inspection or a project-specific test.

| What we saw | What we missed | What to do next time |
|---|---|---|
| The city looked like a small town | A handful of landmarks stood in for side streets, back lots, and continuous storefronts | Lock the plan and panorama. Compare gaps, roof heights, and storefront widths along the same section. Fill in the island's street network and the blocks behind the first row |
| The city spread across the water | We treated a bridge and distant background in a generated image as buildable land | Close the shoreline polygon. Name the piers and approaches that can cross it. Test each new footprint against the boundary |
| Overhead concepts disagreed | A new viewpoint gave the generator another chance to invent streets and hidden geometry | Render each new view from one approved blockout. Use it to guide local changes. Reject images that move the landmarks |
| **Demo** Store, tower, and apartment doors floated | We aligned the bottom of the mesh and overlooked buried foundations and separate entrances | Record each door's local elevation, width, facing, and support. Sample across the sill and follow the whole path from the first step |
| Level doors were still obstructed | Sampling the sill missed nearby street furniture | [Reserve a volume](images/approach.svg) in front of the door. Test the triangles of nearby props and walk the full path |
| The fascia crossed into neighboring lots | A centered wall hid the offset on the trim above | Test all evaluated vertices against the approved lot and review detached attachments |
| Added steps left black patches or flicker | The new stair assembly occupied the same space as the old wall base and pavement | Isolate base color, AO, and face orientation. Cut away the superseded faces. Rebuild one outer shell in the prototype, fix UVs and normals, then rebake |
| The Sanctum Tower stairs cut into grass and benches | A centerline check missed the footprint of treads, beds, and seats | Trace the outer stair profile. Set the lawn back and check the seat and all bench legs. Identify the original sloped approach before removing a dark patch |
| Columns cut through shop windows and signs | Uniform spacing ignored changes in recess depth and sidewalk equipment | Lay out columns along the setback line. Filter pairs by bounds, test triangle intersections, and allow only documented joints |
| **Demo** Half a lighthouse hung in midair | The center landed on the pier but the rim extended beyond it. A crossing deck at the third tower was 8 cm higher | Measure the whole footprint at the intended elevation. Include steps, doors, piling caps, cargo, and nearby boats in the visual review |
| Crowns looked like balls and roots floated on hills | Repeated spheres hid the branching structure. A single sample at the trunk missed the slope | Build a silhouette with gaps between branches. Shape the leaf normals. Check the center and perimeter of the root mass on each slope |
| A windshield was missing or looked like office windows | We skipped the head-on view and reused the wrong atlas region | Save front, rear, side, and front three-quarter views. Unwrap the recessed glass along the actual vehicle opening |
| The hills looked like a different scene | Terrain patterns, values, and edges had their own scale and palette | Compare the roadside, canopy shade, steep slopes, and skyline in one view. Unify base colors, soften transitions, and look for flipped UVs |
| **Demo** A straight line appeared beside the crosswalk | The UVs were continuous, but the noise and brush marks stopped at the edge of the tile | Compare the seam location to the repeat period. Tile each layer separately. Recheck both axes at smaller mip levels |
| Export reduced object names to numbers | A cleanup script stripped the descriptive parts of the names | Assign descriptive IDs by district, block, prototype, variant, and instance. Keep a rename map and reconcile builds by stable ID |
| The editable scene and the export drifted apart | Scene files, maps, indexes, and archives could each go stale independently | Build both versions from one source in a fresh folder. Verify the import, then package the matching index and previews |

## A full atlas can hide an empty machine

The first Sunny Quay prototype passed its geometry and UV checks. In the [original view](images/shop-before.jpg), a red side panel and rectangular merchandise relied on size and color alone. UV0 existed, but large faces sampled tiny palette squares. The same display served several businesses. A lit render made the lack of information easy to overlook.

We reserved separate charts for the cabinet, payment unit, hatch and display. We removed small boxes that duplicated painted features and put that budget into supports and silhouette changes. The [revised view](images/shop.jpg) shows where to put a coin, how the customer collects a drink and what the next shop sells.

The new check measures the bound image on a named quad. Its [negative controls](verification.md) include a collapsed UV and an unmarked full-sized chart. Always [inspect the art without sun or AO](paint-workflow.md) as well. A colorful but unrelated decal can pass a contrast test.

## 1. Pick the right reference point for the door

See [Should the building sit lower, or does it need steps?](entry-datum.md) for four measured thresholds and the distinction between a thin slab and a full flight of stairs.

Suppose the lowest point of a building is at local Z `-0.25`, its door sill is at `+0.12`, and the sidewalk is at world Z `0.08`. At unit scale, aligning the lowest point with the sidewalk lifts the sill to `0.45`. That leaves a gap of `0.37`. For a flush entry, the origin belongs at `0.08 - 0.12 = -0.04`, provided the other entrances and the foundation allow the move.

1. Record both endpoints of the sill and the outward direction in local space. Apply the full world matrix to the sample points, including rotation and nonuniform scale.
2. Sample both ends, the quarter points, and the center. Offset slightly toward the sidewalk and cast downward. Allow only the intended walking surfaces or steps to support the door. A canopy, mat, or the door itself can otherwise produce a false hit.
3. Compare the offsets at every entrance. A consistent offset suggests moving the building. Different offsets call for a local change to the opening, landing, or steps. Size any new steps against the height guide. Check both ends of the flight and both sides on a slope.
4. Extrude a continuous stair profile or cut the pavement and join the new faces. Inspect end caps, normals, texture direction, overlaps, and the new AO. Save ground-level views from both sides.

The island review covered 397 entrances, 1,985 sill samples, and 111,800 path samples. We used a tolerance of 0.0016 **local units** at the threshold endpoints. Sunny Quay specifies tolerances in world-space meters. Check the instance scale before comparing those numbers.

## 2. Measure what's under the lighthouse

Project the base onto the deck. Take the union of all valid support polygons at the same elevation to avoid double-counting overlapping decks. Divide the area where that union intersects the footprint by the full area of the footprint. Then measure the shortest distance to the outer edge.

We measured the original base first. After each repair, we included the stairs in the footprint.

| Lighthouse | Original coverage | Repair | Final minimum clearance |
|---|---:|---|---:|
| 01 | 52.70% | Added a stone platform with clipped corners to clear the yacht | 0.305 m |
| 02 | 55.39% | Joined a wider end platform to the original deck | 0.341 m |
| 03 | 55.39% | Moved the tower to a crossing deck 0.08 m higher. Relocated a piling cap and cargo | 0.481 m |
| 04 | 52.70% | Extended the platform. Moved the umbrella and float back onto the sand | 0.305 m |

All four footprints fit inside their supporting surfaces after the repairs. We checked again from the water, the pier entrance, and overhead. The water view helped catch a leftover white piling cap near the third tower.

The demo estimates coverage with a grid and checks the rim separately. It can catch a half-supported base while missing a crack narrower than the sampling interval. Use a polygon test or denser sampling for critical structures.

## 3. Separate a black patch from flicker or a shadow

| Change one thing | What you see | Where to look next |
|---|---|---|
| Show only base color | The patch stays black | Material slots, unused atlas cells, vertex colors, UVs, missing images |
| Show only AO | A hard-edged black shape appears | Overlaps, wrong UV islands, inward normals, enclosed shells, ray offsets |
| Move the camera slowly | Two colors alternate | Group nearby faces by normal and plane distance. Project onto the dominant plane and measure the overlap |
| Turn off backface culling | The surface reappears | Transform determinant, winding, negative scale |
| Rotate the sun | The shadow moves | Position and thickness of the object casting it. Preserve any intentional ramp |

A joined mesh can contain overlapping faces inside a single object. An object-pair test will miss them. A shared edge is expected. A shared patch of visible surface needs a closer look.

## 4. Remove traffic before baking the street

| Symptom | Test | Repair |
|---|---|---|
| Dark rectangle on an empty road | Isolate AO and compare after relocating a vehicle and rebaking | Remove movable contributors from the site pass. Keep a local mask on the assembled vehicle |
| One bay stays dark | Inspect the overhead view without cars, then the wall section | Separate walls that cross the stall, clear the driveway and rebake the affected ground |
| White pillar turns gray on one side | Inspect normals on the mirrored window returns | Reverse the inward faces and rebake the vehicle |
| Detail disappears when the contact shadow deepens | Compare the original paint with an unlit render and a linear mask | Remove duplicate multiplication. Adjust near and far reach before changing strength |

See [the van control](ambient-occlusion.md#4-prove-that-a-move-leaves-no-stain) for a reproducible failure and the clean result.
