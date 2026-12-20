# Bake contact shadows without parking a van in the road

[Home](../README.md) / [Surface data](03-surfaces.md) / [Audit a point](../tools/README.md#probe-ambient-occlusion)

A delivery van leaves a dark rectangle when it drives away. You change the time of day, but the rectangle stays. Check the pavement's ambient occlusion (AO) map before changing the lighting.

For a shared mask in an existing scene, use [level contact probes](daylight.md#recover-linear-contact-shadows) to locate bright leaks and excess darkness. Reserve a fresh rectangle before rebaking the named receiver on UV1.

| Van in place | Van removed, same camera |
|---|---|
| ![The delivery van has local occlusion around its windows, mirrors and wheels.](images/ao-van.jpg) | ![The empty bay stays clear. The curb and pole still meet the road.](images/ao-empty.jpg) |

The pictures show the isolated mask on the mesh. White receives full ambient light. A darker value means a more sheltered point. The mask has no sun direction. Open the PNG as linear data if you want to measure it. The screenshots have a display transform.

## 1. Decide what can leave

Define the [bake scope](scene-tools.md#bake-a-receiver) before unwrapping. List the surfaces that will receive the result and everything that may block the rays. Derive the list from the project's intended movement. A parked bike may be permanent street dressing in one shot and a movable prop in another.

| Receiver | Include | Leave out | Check |
|---|---|---|---|
| Permanent pavement | Its curb, steps, walls and bolted fixtures | Traffic, riders, loose boards, carts and thin painted stripes | Move the van and rebake |
| One fixed storefront | Window returns, awning, permanent trim and its actual support | Temporary signs and street traffic | Look under the awning and along the sill |
| Repeated prop | The assembled prototype in local space | Site-specific neighbors | The same prop should read correctly at two placements |
| Movable vehicle | Body, window seals, wheels, mirrors and fixed fittings | Road, adjacent vehicles, a fake floor and a fixed wheel shadow | Move and turn it. Check both sides |
| Planting | A permanent trunk or tree bed at the root | Wind-driven leaves and opaque rectangles around cutout foliage | Check the empty pavement around the tree |

If a lamp or planter casts into a static bake, record its location. Moving it requires a new site bake. A vehicle can still cast a real-time shadow while being completely absent from the static bake.

## 2. Inspect one corner before scaling up

1. Frame an awning, something at sidewalk level, an open patch of pavement and an empty bay. Record the camera, exposure and sun. In a reference scene, trace the actual shader inputs. A colored HDR lightmap can contain direct lighting, sky and bounced light. Its darkest pixel is a poor target for an AO mask.
2. Inspect unlit base color. Keep wear, paint chips, joints and prints. Remove any painted footprint that should move. Check both sides of the window pillars. Inward normals can make a white panel read as a black wedge.
3. Keep `UVMap` render-active on UV0. Give each receiving face space on a separate UV1 named `AO`. Include bleed in the budget. For a unique facade or ground map, separate the charts of all objects that share that image. For a repeated mesh, reuse its local mask.
4. Build a temporary scene from explicit contributors. Leave everything else out by default. Verify the evaluated contents, including collection instances, before tracing. Removing the van from camera visibility alone may still let it block rays. Never save temporary visibility changes to the source.
5. Start with a short distance for seams and feet. Add a longer distance for shelter under an overhang. Compare the open walk and the underside of the sign as a pair. Adjust radius before darkening the curve. If a thin mullion creates a black bar, check its back face, scale and overlap first.
6. Reopen the saved copy. Inspect the linear mask, then the daylight preview at the original exposure. Rotate the sun and move the van. Check small mip levels at tile boundaries and at narrow UV seams. Import the deliverable in a fresh scene and check the UV layer order again.

| Daylight, same base paint | Visibility only |
|---|---|
| ![The red machine and bakery in daylight. The metal sill and the stock remain legible.](images/ao-shop.jpg) | ![Darker returns below the trim, beside the machine and under the cafe window.](images/ao-shop-mask.jpg) |

## 3. Reproduce the Sunny Quay bake

Run [the demo](../example/README.md) with `--render`. The [builder](../example/build.py) writes `ao.json` next to the scene. It lists the actual receivers, contributors, trunk proxies, generic supports, sample settings and padding for each page. The [layout](../example/ao_layout.py) projects each hard face into a padded rectangle, then checks those rectangles again on the stored UVs. This simple strategy fits the sample's flat faces. Use continuous charts and a suitable unwrap for curved or high-density assets.

| File | Size | Padding per side | Near / far distance | Contents |
|---|---:|---:|---:|---|
| `AO_Fronts.png` | 2048 | 8 px | 0.36 / 1.45 m | Four shops and the road |
| `AO_Street.png` | 2048 | 8 px | 0.32 / 1.35 m | Walk, curb, street markings, pier and beacon |
| `AO_Fixtures.png` | 1024 | 4 px | 0.095 / 0.46 m | Seven separated prototypes. Five fixed designs have temporary support planes |
| `AO_Van.png` | 1024 | 4 px | 0.14 / 0.62 m | Van by itself in local space |

These distances are tuned to this small practice street. The road and its markings use different pages so the raised paint cannot cover the underlying road during the trace. Only the trunk sides enter the site bake. Tree foliage, water and the distant backdrop have no new UV1 bake.

The [Cycles baker](../example/occlusion.py) samples two finite hemispheres, with 64 AO samples per distance and two bake samples. An emission output carries the scalar result without lighting the scene. The baker extends chart margins, smooths single-pixel noise inside coverage and writes equal RGB values into 8-bit Non-Color PNGs. A dark floor preserves detail under a ledge.

```text
visibility = 0.58 * near + 0.42 * far
mask       = 0.10 + 0.90 * filtered_visibility ** 1.62
preview    = base_linear * (1 - strength + strength * mask)
```

The default EEVEE strength is 0.94. Change `ao_strength` in a copy of [scene.json](../example/scene.json) or edit the `AO Strength` factor in a preview material. Zero disables the preview contribution. One uses the full mask. Neither changes the original base color. The FBX carries UV1 and base color. Use `roundtrip.json` to find each material's separate mask. Assign it once in the destination renderer.

## 4. Prove that a move leaves no stain

The [checks](../example/checks.json) measure ten positions in the saved textures. The open walk measured about 0.98, the road at the curb 0.55, the cafe base 0.29 and the machine foot 0.23 on the test build. These readings are linear mask values before the preview multiplier. Pick different limits for a different scene. A covered garage should stay darker than an outdoor parking bay.

The [agent build](../example/build.json) runs this control when `self_test` is true. It writes `faults/movement.json` and returns the path in `data.movement`. With rendering enabled it also saves the deliberately bad `faults/Contaminated.png`. To repeat only the control on the clean scene, choose a new report path.

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 build/pilot/scene/clean/SunnyQuay.blend -P tests/ao_rebake.py -- build/movement.json
```

The [control](../tests/ao_rebake.py) moves the van 4.4 m, turns it 0.11 radians and rebakes all four pages. It compares decoded texels against the saved masks. It then restores the van, deliberately includes it in a throwaway road bake and requires all three bay probes to fail. This catches a test that would pass on a blank white image. The original scene and textures stay on disk unchanged.

| Linear sample | Correct bake | Deliberately contaminated |
|---|---:|---:|
| Center | 0.996 | 0.153 |
| Left | 1.000 | 0.127 |
| Right | 0.994 | 0.131 |

A failed probe is a location to inspect. Trace the obstruction. In a larger city, one parking space stayed dark after vehicles were excluded. Two yard walls crossed the marked bay. Moving the walls, clearing the driveway and rebaking the affected ground fixed the cause. Painting over the dark line would have left the car embedded in concrete.

For a local repair, include all changed faces, the full ray reach and the filter margin. Compare an unchanged strip along the boundary. If it differs, expand the region or rebake the page. Preserve the old bake for comparison.
