# 3. Put detail where it pays off

[Street design](02-street.md) / [Home](../README.md) / [Review and handoff](04-review.md)

## Plan the visible detail first

Read the [worked paint example](paint-workflow.md) and [measure a painted face](../tools/README.md#inspect-a-painted-face). The storefront below uses the same camera in both versions. Lighting and AO are bypassed. Look at the machine's exposed side, the shelves, the kick plates and the transition from wall to sidewalk.

| Earlier storefront | Revised storefront |
|---|---|
| ![Solid cabinet sides and repeated stock.](images/shop-before-base.jpg) | ![Product art, painted hardware and several scales of paving detail.](images/shop-base.jpg) |

## Save four views from one camera

Capture the silhouette, base color, ambient occlusion (AO) alone, and the final daylight preview.

- A bad silhouette points back to the mesh.
- A streetlight shadow in base color points back to the bake.
- A solid black patch in AO calls for a look at normals, overlapping faces, interior shells, and UVs.
- If only the composite looks wrong, check lighting and reflections.

## Preserve corner normals

Of 16,527 eligible mesh objects in our reference survey, 16,488 had custom normals. See the [case study](case-study.md) for the sampling rules. Two faces can share a vertex position while their corners carry different normals. Smoothing a whole building in one pass can erase those transitions.

| Surface | Starting point | Check |
|---|---|---|
| Walls, frames, eaves | Use the face direction on broad planes. Split normals at corners and under overhangs | Look along the wall for dark triangles |
| Columns, tapered towers, curved canopies | Smooth radially around the sides. Add an axial component for taper and separate the caps | Check the gradient around the rim and make sure the cap stays flat |
| Leaf clusters | Blend outward directions from the crown center with an upward bias. Shade trunks separately | Check the crown from above and below for dead black cards |
| Existing assets | Preserve the relationship between corners, UVs, and material indices | Compare again after merging, mirroring, welding, or triangulating |

For a linear transform `A`, transform a normal with `normalize(transpose(inverse(A)) * n)`. When applying a transform with a negative determinant, verify face winding and reorder the matching corner data. After a topology change, map old corners to new corners. Equal positions alone don't tell you which seams to weld.

For unit normals, compute the angle with `atan2(length(cross(a, b)), dot(a, b))` and convert to degrees. Report the largest angle and the objects over the limit. One bad eave can disappear into a citywide average.

## Keep color, occlusion, and reflections separate

| Data | Storage | Sharing | Common failure |
|---|---|---|---|
| Base color | UV0 / `UVMap`, sRGB | Repeat doors, windows, floors, and paint | Fog, cast shadows, and highlights baked into the color |
| AO | UV1 / `AO`, linear grayscale | Reuse self-occlusion for instances of a prototype | Multiplying AO into base color and applying it again at runtime |
| Cutout or transparency | Base color alpha or a separate mask | Record the meaning per material slot | Applying a fence cutoff to a glass pane |
| Reflection mask | UV0, linear | Share across similar materials | Treating a reflected blue sky as the color of the glass |
| Preview | Separate shading branch | Share lighting and atmosphere | Needing the preview graph to recover the original colors |

### Prepare base color

1. Freeze the mesh and atlas layout. Keep an editable source and make a separate export copy. Reserve regions for walls, windows, signs, paving, and vehicle glass. Mark which edge is up.
2. Reserve swatches for small caps and accents. Give visible walls, panels and props their own charts. For gradients, evaluate the original UVs, corner colors, and blend weights at each output pixel. Multiply colors in linear space, then encode the output as sRGB. Round-trip a white, gray, and colored test swatch.
3. For complex materials, duplicate the node tree. Feed just the color you want to keep into an emission shader at strength 1 and bake that output. Another option is to rasterize the target UV triangles and interpolate the source UVs and material parameters with barycentric weights. Leave view-dependent highlights, fog, sunlight, and shadows out.
4. Dilate the edges of each cell. Check spacing at the smallest visible mip level and inspect the compressed result from a distance. Extend the visible RGB under transparent leaf edges to prevent black fringes.
5. Repeating UV0 can extend beyond the unit square. AO island rules don't apply to repeated windows or roofs. For moss or a tide line based on world height, make a UV variant or evaluate the effect at runtime.

### Bake AO

Use [the worked AO example](ambient-occlusion.md) to choose contributors, compare open pavement with contact points and prove that moving a van leaves no shadow in the road. Keep each page's receiver list, caster list and settings with its AO mask.

- Bake objects that move together as one prototype. Give the terrain a separate world-space map. Exclude neighboring vehicles, temporary props, and directional sunlight from a building's self-occlusion.
- Reserve space between UV1 islands. Look for collapsed triangles, overlaps, border leaks, and inconsistent texel density. Include new steps and door frames before unwrapping. After a local rebake, check that other atlas regions didn't change.
- Offset the ray origin slightly along the surface normal and sample the outward hemisphere. Choose a radius that resolves the recesses under the eaves or around the door frame. Debug with a small map and few samples. The city lighthouse repair used a 512 x 512 tile with 128 rays per covered pixel, written back into a 4096 x 4096 AO atlas.
- Write AO separately, with white for unoccluded surfaces. Adjust strength in the preview. Leave unused slots empty. Rotate the sun to confirm that only the dynamic shadows move.

## The straight line beside the crosswalk

The asphalt used world XY divided by 7. The seam was at `x = -154 m`, exactly `-22 * 7 m`. That was the first clue that it followed the texture period.

1. Look at base color alone. If the line is still there, set lighting and AO aside. Substitute a known continuous checker and compare UV offsets and scale across the line.
2. Repeat the texture in a 3 x 3 grid. If the line appears every 7 m, check every noise octave and every stroke for cracks, grass, and gravel. Matching the outermost pixels can still leave a sharp change in slope.
3. Generate noise on a periodic lattice. Wrap every neighbor the interpolation kernel needs. Continue marks across the opposite edge and handle both axes at the corners. Blurring a band around the edge removes the fine grit.
4. On each axis, divide the mean absolute difference across the wrap by the mean absolute difference between adjacent pixels inside the image. Test at full resolution and after repeated box filtering. A ratio near 1 suggests a typical edge. Strong motifs and atlases can fool the metric, so always revisit the original camera.

| Asphalt, edge / interior in 8-bit channel values | Before | After |
|---|---:|---:|
| 1024 x 1024, left to right | 9.51 / 3.94 | 3.71 / 3.94 |
| 1024 x 1024, top to bottom | 8.45 / 4.15 | 4.36 / 4.15 |
| 64 x 64, left to right | 7.63 / 2.37 | 2.55 / 2.36 |
| 64 x 64, top to bottom | 5.77 / 2.42 | 2.38 / 2.41 |

These measurements come from the island's original asphalt texture and its replacement. Sunny Quay generates its own road, so the demo produces different values.
