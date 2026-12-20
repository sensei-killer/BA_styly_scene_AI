# Check street scale with SD_A

[Download SD_A.blend](https://github.com/sensei-killer/BA_styly_scene_AI/raw/refs/heads/main/scenes/SD_A.blend) · [Local Blender file](../scenes/SD_A.blend) · [Building rules](building-rules.md) · [Scene tools](scene-tools.md)

Use the same standing figure beside the entrance, ticket machine and handrail before repeating a building. Check the proportions from the street camera and again at eye height. SD_A is a static fitting model in an arms-out pose. The body and facial parts share one selectable mesh with a packed 512 × 512 palette. The file contains no rig, weights or animation.

## Read the measurements

| Reference | Meters | Use |
| --- | ---: | --- |
| Soles to crown, H | 0.930307 | Divide feature heights by H. Use 0.93 for an initial layout |
| Eye line above soles | 0.747414 | Midpoint of the iris height range, about 0.8034 H |
| Width across the posed hands | 0.666863 | Allow room to see both hands when framing the figure |
| Front-to-back extent | 0.270879 | Check the silhouette against projecting trim |

The origin sits on the sole plane. Local +Z is up and −Y is forward. The file uses one meter per Blender unit. Set a standing camera's world Z to the local floor elevation plus the eye height. For example, use 1.1114 m on a landing at 0.364 m. Recheck the step rise from the lower walking surface. The arm span depends on the pose. Measure walking clearance with your own collision envelope and [portal or path tests](scene-tools.md#choose-a-check).

## Render a temporary comparison

From the repository root, select Blender 5.3 with `BLENDER_BIN` or `--blender`. Each [arcade](../example/arcade-scale.json) or [book return](../example/book-return-scale.json) request puts the guide into a disposable render process. The input scenes stay unchanged.

```sh
python tools/agent.py describe view
python tools/agent.py view example/arcade-scale.json
python tools/agent.py view example/book-return-scale.json
```

Start with [the local thumbnails](scene-tools.md#keep-image-requests-small) in `data.previews`. Inspect the originals `lit.png` and `base_color.png` under `build/arcade-scale/` or `build/book-return-scale/` for fine detail. Keep the engine, camera and framing fixed when comparing a revision. Choose a fresh `out` for a second run.

| Coral Quay feature | Height in meters | Relative to SD_A |
| --- | ---: | ---: |
| Arcade handrail, top | 0.553 | 0.59 H |
| Ticket machine, top | 1.020 | 1.10 H |
| Return cabinet, top | 1.265 | 1.36 H |
| Overhead sign, lower edge | 1.410 | 1.52 H |
| Arcade doorway, clear opening | 1.650 | 1.77 H |

These measurements describe the two station examples. Compare the screen, slot and controls with the eye line separately. The height of a cabinet alone cannot establish reach. Use the ratios from your approved reference when a project has a different style.

For your own saved scene, use `catalog` to find the camera, floor mesh and revision. Set the scene path and `base_sha256` in a copy of the example. Add one to 32 entries to `scale_guides`.

```json
{
  "scale_guides": [
    {"id": "SD_Entrance", "at_m": [0, 0.16, 0], "yaw_deg": 15, "hosts": ["Plaza"]}
  ]
}
```

- Use a fresh object name for each `id`. `at_m` is the foot origin in world meters, even in a centimeter scene. Positive `yaw_deg` rotates counterclockwise about +Z. Omit `height_m` to retain the supplied size. An override scales all dimensions uniformly.
- List the intended floor meshes in `hosts` to run a [footing check](scene-tools.md#choose-a-check) before rendering. A failed check returns `CHECK_FAILED` with its witnesses and no image. With no hosts, support is untested. Membership in the camera frame and clearance from other geometry still need review.
- Read `data.guides` for the effective height, world eye elevation, pose width and depth. Read `data.checks.rows` for the sole gaps. Use a guide ID in `frame_objects` to include it when fitting a static orthographic camera.

## Place an editable copy

In Blender, use **File → Append → SD_A.blend → Object → SD_A**. Select the correct unit scale before placing it. For manual appends, verify the resulting height in meters. The second UV layer, `UV_Paint`, is a paint layout. Keep it out of AO workflows.

Agents can preview [an append request](../example/sd-append.json) with `python tools/agent.py edit example/sd-append.json`. It creates a separate `ScaleReview` collection, checks the soles and verifies facing. To save a review copy, follow [preview and readback](scene-tools.md#preview-save-and-reopen). The editor converts the recorded source units to the destination units. Keep the guide out of final exports, geometry counts and static bakes. Its mobile flag excludes it from SceneDesk static caster lists. Other exporters and bakers may ignore that flag.
