# Paint a low-poly street at eye level

[Agent instructions](../AGENTS.md) / [Building rules](building-rules.md) / [Surface audit](../tools/README.md#inspect-a-painted-face)

## Start with the same camera and take the light away

| Earlier base color | Revised base color |
|---|---|
| ![An empty red cabinet with a few strips of colored blocks.](images/cooler-before-base.jpg) | ![The same camera shows individual products, a payment panel, instructions and a worn hatch.](images/cooler-base.jpg) |

Both images come from the same corner of Sunny Quay with sunlight and AO bypassed. In the earlier version, a large side panel used a four-pixel swatch. The cabinet had a silhouette and the shop had a name, but very little told you how either one worked. Increasing the size of that texture file would still leave the side blank.

The revised cabinet uses **48 quads**. Products, slots, lettering, fasteners, scuffs and the vent pattern live in the base color. Only the hood, housing, display, reader, ad panel, pickup bin, lip and foot need depth. Two instances share the same mesh, UVs and self-occlusion.

## 1. Read a reference at three distances

Use a storefront, a prop and a piece of paving from the project's own references. Inspect the actual mesh in wireframe, the UV islands and the base color alone. Measure the intended view on screen. Save a local crop and notes alongside the [surface measurements](../tools/README.md#inspect-a-painted-face). Keep the source material private.

| At this distance | Ask | Example |
|---|---|---|
| Across the road | What is the business? Where do I enter? | A cafe has a warm scalloped canopy. The post office has a shorter blue hood. Protect the shape of the door. |
| At the curb | What could a visitor do here? | Choose a drink, compare prices or read the hours. A fruit stand should have a produce board. |
| Within reach | Where does a joint close, a hand pull or a shoe strike? | Recess the reader, mark the return slot, scuff the lip. Let most of the painted panel stay quiet. |

Give each visible side a short description before painting. An example for a vending machine side panel is *red folded steel, citrus ad above a louvered service door, light chips at hinge screws and dust below the vent*. If a description would fit any other surface unchanged, inspect the object again.

## 2. Budget the pixels where the viewer looks

1. Establish the real dimensions of the visible face and its largest intended size on screen. Start the UV island at the same aspect ratio. Give a narrow leg or a handle its own strip. Split a long sidewalk into repeated bays.
2. Model the edge that changes the silhouette, the recess that exposes a return, or the ledge that touches a second object. Draw shelf stock, panels, seals, labels and surface wear within those shapes. Check an oblique angle before choosing a flat display.
3. Assign the front, back and each side deliberately. Compare letters at both ends of a vehicle. Mark the up direction on a cylindrical wrap. Put cuts behind the object where possible. Keep broad visible surfaces out of the solid-color palette.
4. Give small high-contrast details enough pixels to survive the intended distance. Move an unreadable detail to a separate chart or simplify it. For the cafe kick plate, 0.562 by 0.168 meters fits a 224 by 66 pixel chart. The screws and scrapes can now be seen from the low camera.
5. Extend the actual edge colors outside each island. The demo reserves eight pixels on every side at 2048 square. Inspect the intended mip levels and compression on the target renderer. A margin that works in a near view can disappear at a distance.

## 3. Paint material, construction and use in that order

![The lip, painted payment panel, broken edge coating and air slots of a drink dispenser.](images/hatch.jpg)

| Part | Underlying material | Construction and information | Evidence of use |
|---|---|---|---|
| Coated steel | Broad enamel color with a restrained shift at the fold | Dark return, thin light lip, seam, hinge and fastener | Small groups of chipped paint at corners. A short primer edge beside exposed steel. Fewer marks high on the side. |
| Door and display | A cool transparent-looking field with room for a dark interior | Frame, seal, pull, sticker, hours and a counter behind the glass | Rubs at the latch and bottom plate. A corner of a taped poster curls away. Leave the view through the center clear. |
| Glazed tile | Small hue and value changes between tiles | Narrow grout and an occasional pale edge, aligned to the wall | A chip at a base or a short fracture that starts at a joint. Reduce contrast before the grid competes with signage. |
| Bench | Distinct grain bending around knots on each slat | Heads of bolts over the actual supports | Rubbed front edge where people sit. Vary grain and wear between boards. |
| Fabric | Separate fields of faded and saturated dye | Seam, hem, stitch line and a thin underside | Tension along the fold, softer lip at the valance. Keep bare metal chips off the cloth. |
| Pavement | Aggregate or pavers at a consistent scale | Drain, utility cover, tactile strip and repaired line paint | Interrupt the marking in a few places. Keep routes readable. Let uncovered asphalt repeat across the boundary. |

Distribute marks according to exposure. Paint a few larger shapes first, then a cluster of small cuts. Check the object after each pass at normal viewing size. If it looks dusty everywhere, remove the all-over grain first. A clean replacement panel beside an older handle is often enough to explain a repair.

## 4. Connect the prop to a place

| Bakery | Market |
|---|---|
| ![A bakery menu, pastry case, opening hours and chipped enamel machine.](images/shop.jpg) | ![Fruit, juice, refrigeration and a matching specials board.](images/market.jpg) |
| [The van](images/van.jpg) shares the gull on the sign, and a labeled carton waits at the loading shutter. | [The service wall](images/service.jpg) connects each condenser to a meter with brackets and conduit. |

Follow one use from the road to the back of the shop. Check how customers approach, how staff receive packages and where water drains. Keep a clear patch in front of each door. Use the same language of materials on a [bench](images/bench.jpg) and a [curb](images/drain.jpg) while giving each its own wear pattern.

## 5. Walk around the prototype and look down the row

| Loading side | Street crossing |
|---|---|
| ![A delivery hatch with hinges, a recessed handle and a lock. The cafe name reads forward.](images/van-rear.jpg) | ![Paint worn back to asphalt at several edges with short cracks in selected stripes.](images/crosswalk.jpg) |
| Check where the driver enters, where parcels go and where the indicators face. | Follow one mark across the row. A copied scratch quickly turns into a distracting pattern. |

We originally used the front grille again at the back of the van. It had a good UV span and strong contrast, so the numerical checks passed. The revised rear panel leaves room for the raised plate and tail lamps. The two sides put the handle next to the cab. To draw the opposite side, reverse the door hardware first, then draw the lettering and emblem upright. Compare both directions against the [front view](images/van.jpg).

Keep shared forms when a detail comes from manufacturing. Vary the traces left by use. On this short crossing each stripe has its own chart. Three stripes have only worn edges and scattered chips. On a longer road, mix a few quiet variants with sparse damage and check for a repeating rhythm. Keep paint continuous where a stripe spans several UV islands. Windows can share mullions while books, laundry, blinds or plants change the view inside.

## 6. Check what reaches the exported base color

Run `build`, `audit` and `verify` with the [example requests](agent-workflow.md). For another scene, ask `inventory` for `face_objects` and copy the local center, normal and expected image for the faces you intend to protect. Set limits from approved controls for that project. See the [measurement method](../tools/README.md#inspect-a-painted-face).

| Daylight | Same camera, base color only |
|---|---|
| ![Sun and indirect fill on the cabinet.](images/cooler.jpg) | ![Only sRGB image color through an emission shader, including wear and label art.](images/cooler-base.jpg) |

Inspect the ordered `corners_px` values against the expected atlas rectangle. The [integration test](../tests/blender_smoke.py) does this for the 24 named faces in this example. Recalculate from the new layout after every repack. This check catches a misplaced UV even when both regions use the same image and similar colors. It cannot catch a drawing error inside a correctly mapped rectangle.

Review the images side by side at the target size. In the paint observation, identify a working detail, a plausible mark and a quiet area. For example, *The cold buttons line up below the bottles. The lower lip has short chips and the upper red strip stays clean. Lettering on the right side reads upright.* Record problems with the face, camera and fix. Leave the decision pending when an angle is missing.

Reject a surface that relies on cast light to show its construction, repeats an identical scratch along the whole curb, mirrors text, floats a bolt off its mounting point or uses one noise texture for steel, wood and glass. A numeric pass can still have all of those defects. Correct the source art or UVs, save a new revision and repeat the same views.

Sunlight, view-dependent highlights, scene reflections and fog stay adjustable. Draw graphic tints and broad marks on opaque stylized glass. Keep [ambient occlusion](ambient-occlusion.md) in a separate linear map on UV1. Inspect the lettering, vent slats and metal edge wear under the darker contact shading. Recheck the unlit image after export, then compare the shaded result with a different sun direction.
