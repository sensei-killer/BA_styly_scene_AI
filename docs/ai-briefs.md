# Task briefs for an AI-assisted scene

[Home](../README.md) / [Project brief](../templates/brief.md) / [Postmortem](lessons.md)

Replace the bracketed fields and use one prompt at a time. Match the task to the assistant's access to files, images, and Blender. Confirm which references you can share before sending anything to an external service. Keep private scene files local.

## 1. Read the references and list decisions

> I'm building an original coastal school district on a clear summer day. Reference A sets the panorama. B sets the road network and shore. C is a street model I have permission to use. D is the height guide. List the landmarks that A and B agree on, the contradictions, and the areas neither image shows. Measure at least three examples of doors, windows, and street furniture in C against body height H from D. Identify each sample and its units. Separate measurements, inferences, and open decisions. Deliver a project brief and prototype sheet. Keep the existing layout.

Spot-check one door. Did the measurement come from its threshold? If the assistant couldn't access the file or didn't actually measure the mesh, the result should say "unknown."

## 2. Establish the layout before choosing new views

> Build a blockout from [approved plan ID]. Keep the city inside the shoreline. Place [A] next to [B]. Face the station toward [road]. Run the shopping street from [intersection] to [pier]. Use [units] and leave [width] of clear sidewalk at entrances. Render a straight-down orthographic plan, the main panorama, a pedestrian view, and a curb-level view from the same scene. Flag blocked sight lines, broken connections, misplaced landmarks, and out-of-bounds lots. Hold off on materials.

For an image-only tool, use a request like this to fill in reference details. Treat the result as a concept sketch.

> Use the attached overhead blockout to control the composition. Keep the aspect ratio and centers of all three landmarks. Point the orthographic camera straight down. Show roofs, tree crowns, and ground, with no visible facades, sky, or horizon. Preserve the existing street count, directions, shoreline, and bridge locations. Add rooftop equipment, tree pits, and pavement markings only in [target area]. Use bright anime background colors and lower contrast in the distance. Leave out labels, interface elements, characters, and additional landmarks.

Overlay the three landmarks and intersections before choosing a version. If an unrelated block moved, go back to the 3D blockout. Higher resolution can clarify a sign or a paving pattern. To change the viewpoint, render a new control image from the same 3D scene.

## 3. Finish one corner before expanding

> Work only on [lot ID]. Preserve the curb line and approved entrance elevations. Separate the shelf layer, window layer, and sidewalk props. Give signs, awnings, door recesses, and seating low-poly geometry. Paint window dividers, price tags, packages, and paving detail into an atlas. Explain the use of each prop cluster. Keep doors, tactile strips, and boarding areas clear. Instance tree prototypes with visible gaps in the canopy. Give each vehicle a distinct windshield, rear window, and side windows. Return a local inventory with English IDs, shared mesh counts, matching before-and-after cameras, and items still needing visual review. Work on a copy.

### Request a surface pass

> Choose one shop, a prop its customers use and the pavement in front. Inspect the reference mesh and its base color separately. Record material, construction, wear locations and deliberate clean space on the [surface worksheet](../templates/surfaces.csv). Budget UV space using each face's aspect ratio and nearest camera. Paint the exposed side as carefully as the front. Connect controls to product slots and fasteners to real supports. Show the same area in daylight and with base color alone. Use the [surface checks](../tools/README.md#inspect-a-painted-face) on identified faces and report what still requires judgment. Revise any prop that reads only as a colored block.

## 4. Inspect independently, then export

> Run a read-only review using [checklist version]. For each failure, give the object ID, local anchor, world position, support surface, measurement, tolerance, camera, and screenshot. Check thresholds, base perimeters, walking routes, columns, signs, overlapping faces, roots, vehicle windows, both texture axes, and smaller mip levels. State which objects were outside the test. When fixing a shared fault, correct the prototype, rebake the affected AO, save a new version, and verify the reimport. Keep AO separate from base color. Leave sunlight, reflections, and fog out of the bake. Mark untested engines as untested.

## Handoff

Include the approved plan revision, seed, tool versions, editable and export files, atlas manifest, object ID mapping, audit results, and matching views. Prompts alone don't preserve scale and cameras. A screenshot alone won't identify the failing instance.
