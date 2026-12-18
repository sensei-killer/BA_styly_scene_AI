# Building a city on one island

[Home](../README.md) / [Layout](01-layout.md) / [Postmortem](lessons.md)

Our brief called for an entire city on one island, with a recognizable skyline from the air and storefronts worth stopping at on foot. The final object index covered 15 districts. The most useful number during review was often much smaller. How many doors did we actually check? Did our camera show the end of the pier?

Use the figures below to estimate work on a similar project. They come from one independent, Blue Archive-inspired build. Sunny Quay has its own measurements in the [verification notes](verification.md).

## How the references shaped the build

We rendered an inspection view of each of 52 Blender scenes. The panorama set the framing and the relationship between landmarks. A near-overhead view set the road network. The models showed how artists handled material slots, doors, windows, trees, and street furniture. A figure gave us a consistent height reference.

We also tried several image generators and output resolutions. The biggest problem was that streets and landmarks moved between views. We picked one master plan, then used other images to fill in local details. A higher-resolution image helped with signs and awnings while leaving the placement problem unsolved.

### What the mesh survey showed

We counted mesh objects with UVs and triangles in the active scene of each file and skipped names containing `Cloud`. An instanced mesh contributes once per object. The [survey tool](../tools/survey.py) records the results without copying source geometry.

| Observation | Count |
|---|---:|
| Eligible mesh objects | 16,527 |
| Objects with custom normals | 16,488 |
| Faces marked smooth | 6,264,454 of 6,264,454 |
| Face corners | 18,793,362 |
| Corner normals more than 10 degrees from the face normal by the dot product test | 6,909,717 |
| Near-zero corner normals | 580 |
| Objects with a second UV set | 16,152 |

The angle test assumes unit normals. Near-zero vectors can also trip it. Inspect those separately. A second UV set alone tells you little about what the material does with it. We checked the shading on individual models before choosing a [normal and texture strategy](03-surfaces.md).

We spent triangles on silhouettes, door recesses, visible end caps, and structures that cast a distinct shadow. We painted window bands, posters, products, striping, and subtle color changes into atlases. Trees, benches, and vending machines shared meshes. Shore rocks needed UV variants because the tide line depended on world height.

## Two reviews and one blind spot

| Review | What we checked | What remained open |
|---|---|---|
| Ground contact and surfaces | 350 buildings, 397 entrances, 1,985 threshold samples, 111,800 path samples, 3,302 trees on slopes, and 770 rock checks | Pier foundations outside the checklist |
| Shopping street | 14 columns and 12 hanging signs, plus nearby objects. We examined 5,886 pairs among 109 objects and identified 11 intentional connections | Intersections outside the selected group |

The 14 column bases were part of two combined structures. Counting columns, signs, and objects as separate items would inflate the total. For 109 objects the number of unordered pairs is `109 * 108 / 2 = 5,886`.

After the entrance review passed, a camera just above the water exposed **four lighthouses hanging over the ends of their piers**. We added a separate footprint test for foundations. The [review checklist](../templates/review.csv) now puts the scope, camera, failure evidence, and retest trigger on the same line.

## What shipped

| Item | Count | How to read it |
|---|---:|---|
| Districts with city objects | 15 | Distinct second-level paths in the object index. District numbering has gaps |
| City objects / grouping nodes | 20,928 / 1,825 | Excludes cameras, lights, and the hidden scale guide |
| Editable prototypes / meshes in the base color build | 572 / 628 | Location-dependent surfaces such as tide lines added UV variants |
| Unique triangles / triangles across instances | 762,299 / 14,555,070 | Neither total predicts what the GPU draws in a given frame |
| Material slot names / base color maps | 145 / 68 | Several materials can share a texture |
| Meshes with a second UV set | 449 | Six 4096 x 4096 prototype AO atlases and one 8192 x 8192 terrain AO map |
| Other maps | 3 masks and 1 environment map | 79 PNGs in all, including base color and AO |

A district breakdown shows why it helps to count both meshes and instances.

| Area | Instances | Unique meshes in the area | Triangles across instances |
|---|---:|---:|---:|
| Shopping street | 2,229 | 178 | 678,905 |
| Terrain | 4,079 | 76 | 6,706,208 |
| South harbor | 398 | 66 | Not recorded |

The terrain used fewer mesh designs than the shopping street yet accounted for nearly ten times as many triangles across instances. Meshes can appear in multiple districts. Deduplicate them again when computing citywide totals.

## What survived export

We imported the city's FBX into an empty Blender scene and used ufbx separately to compare face corners, hierarchy, UVs, positions, and texture paths. Across 2,286,897 triangle corners, the largest normal difference was about 0.038 degrees. The largest position difference was about 0.0462 mm. We found no missing textures, slot mismatches, or changes in triangle counts per instance.

The project stopped before Unity materials, bindings, or editor testing. This repo includes a [smaller Blender round trip](verification.md) for Sunny Quay. The private city assets and the city-specific ufbx checker stay outside the repo.
