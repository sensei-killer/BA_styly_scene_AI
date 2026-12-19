# 4. Review the scene and verify the handoff

[Surfaces](03-surfaces.md) / [Home](../README.md) / [Reproduce a failure](../example/README.md)

## What to approve at each stage

| Stage | Bring to the review | Keep as evidence | If it fails, revisit |
|---|---|---|---|
| References | Asset sources, framing, fixed landmarks | Brief, scale guide, conflicting references | Layout decisions |
| Blockout | Editable boundaries, roads, and massing | Plan, panorama, walking view | Blocks and sight lines |
| Test block | A storefront and a change in grade | Mesh catalog, palette, texture and normal samples | The prototype before duplicating it |
| Expansion | A test block that survived export and reimport | Shared instances, collections, stable IDs | Distribution or prototype geometry |
| Ground contact | Final pavement, slopes, and steps | Reports for entrances, posts, foundations, roots, and overlaps | Placement versus intentional elevation |
| Export | Approved geometry | Editable copy, base color copy, separate AO, image list, object index | Affected atlases and instances |
| Delivery | A clean copy of the inputs | Independent import results, matching views, open issues | The specific object and slot in the report |

Use the [audit report and visual record](agent-workflow.md) to track the evidence for each decision. Keep `NOT_RUN`, `PASS`, `FAIL`, and `N/A` distinct. Give a reason for every `N/A`. A pass needs a count, a camera, and evidence. If you sampled four lighthouses, that's the scope of the result.

## Connect the tools to a new project

1. Run the [inventory scan](../tools/README.md) without a config. Inspect the collection and prototype names. Explicitly exclude helper collections that won't ship.
2. Record the sill's **local** coordinates in Blender. If a mat, landing, or slope sits outside, list the surfaces allowed to support that entrance. Use the full world transform, including parents. [Choose the top or bottom of the threshold](entry-datum.md) before measuring.
3. Add perimeter checks at the ends of piers. Measure the center and edge. If you need extra clearance, test a larger radius as a separate rule. Where surfaces overlap, the tool uses the highest qualifying hit in range across the specified objects. Move the test object deliberately past the edge once and confirm it fails.
4. Add only complete repeating textures to `tiles`. Skip trim sheets and skies. A continuous source image can't fix a discontinuity in the mesh UVs.
5. Use `surfaces` for painted faces on an atlas. Compare a normal render and base color with the camera locked. The [paint procedure](paint-workflow.md) explains where the material should be clean, worn or marked. Review the latches, fasteners and printed information at the intended scale.
6. Review what the script doesn't cover. Test mesh intersections separately. Walk the approach, swing the door, and look for blocked signs. Check transparent sorting, leaf backs, and readability from the approved views.

### Tell a joint from a collision

- Shortlist pairs by bounding box and height. Test candidate triangles with a bounding volume hierarchy (BVH). A mesh can sit completely inside another without a surface crossing, so add a containment test where appropriate.
- Report both instance IDs and the location of the overlap. Allow a specific joint between a sign and its bracket. Avoid blanket exceptions for a whole object type.
- Check for overlapping faces inside a single mesh. Group candidate planes by direction and distance, drop the dominant normal axis, and measure the shared area in the region of interest. A shared edge has zero area. A visible patch with positive area needs investigation.
- After moving a column, revisit the pavement inlay, mounted signs, canopy beams, and walking clearance. Do the same after changing the grade.

## Reconcile the FBX with the source

For a full city, give the editable project and the delivery package separate directories. This example keeps the export, textures, indexes, and review materials together.

```text
work/City_Editable.blend
delivery/City_BaseColor.blend
delivery/Models/City.fbx
delivery/Textures/BaseColor/
delivery/Textures/Occlusion/
delivery/Textures/Masks/
delivery/Objects.csv
delivery/Materials.csv
delivery/Review/
```

Use a fresh directory for each build. Keep source files, generation outputs, test screenshots, and deliverables separate. A change to one door frame can affect prototype counts, maps, the object index, and thumbnails. Check file contents even when image names haven't changed.

- **Geometry.** Compare instance names, mesh sharing, triangle counts, transforms, parents, units, winding, and normals. Match triangulation and corner order before comparing UVs and normals. If an importer reorders indices, rebuild the face-corner correspondence.
- **Materials.** Check slot order on each object, face assignments, base color references, and intentionally empty slots. Matching slot names alone can't establish that the right image landed on the right UVs.
- **Paths.** Test a relocated copy or a clean machine. A source directory that still exists can hide a broken relative path. Preserve UV1 on meshes with AO. Allocate another channel if a second lightmap needs its own unwrap.
- **Package.** Read every file against the manifest. Check archive CRCs, hashes, and relative paths. Leave out private references, character guides, caches, and unrelated installers.
- **Engine.** Check orientation, scale, glass, foliage cutouts, dynamic shadows, AO, and performance in the target engine. Mark anything you didn't run as untested. Sunny Quay verifies the Blender round trip only.

## Where to look when the city gets expensive

Instancing reduces duplicate mesh storage. It doesn't tell you how much work the GPU does every frame. Track unique triangle counts and visible instance totals separately. Then look at occlusion, transparent overdraw, and material changes.

Profile a busy intersection, the view under a canopy, a distant hillside, and an aerial view. Split loading by block or distance. Start simplifying distant crowns and the backs of repeated buildings. Set the actual budget on the target hardware.
