# 1. Turn a panorama into a buildable plan

[Home](../README.md) / [Build a street](02-street.md)

For the first review, bring an orthographic plan with a grid in meters, a blockout from the main camera, and a street you can walk from end to end. Keep the discussion focused on roads, silhouettes, elevations, and building mass.

Use [the agent workflow](agent-workflow.md) to check a brief and generate a level massing study. Review the proposed heights and setbacks before adding roofs, doors or signs. Plan and inspect roads, terrain and landmark relationships separately.

## Give each reference a job

| Reference | Use it for | Leave open |
|---|---|---|
| Approved panorama | Skyline, depth, the tower's relationship to the shore | Hidden streets and exact lot widths |
| Near-overhead concept | Bends in the coast, station orientation, neighboring districts | Survey coordinates. If you can see facades, the camera is still tilted or using perspective |
| Maps and models you can use | Sills, steps, floor heights, crowns, material slots, corner normals | The size of the new city |
| Height guide | How a door, countertop, railing, or car seat reads against the same body | Accessories, weapons, and halos that extend beyond the body |
| AI-generated variations | Options for hidden facades, displays, and colors | New landmarks, moved intersections, a different shoreline, or traffic rules |

Give each reference an ID in your project notes. Record its source, the decisions it can inform, and where you can use it. When two images disagree, put both claims on one line and record the decision.

On the island project, the city had to stay on the island, and the SCHALE office had to be near the Sanctum Tower. Those were art direction decisions for this build. A generated bridge to a new district across the water didn't change them.

## Calibrate three things before you trace

1. **Body height.** Measure from the soles of the shoes to the top of the head. The island project uses the [SD_A scale guide](sd-scale.md) at 0.9303 m with an eye line at 0.7474 m. Keep the figure, a neutral measuring stick, and review cameras in a collection you can exclude from export.
2. **Everyday objects.** Measure a storefront door, an upstairs window, and a vehicle against that same guide. Divide widths, heights, and offsets above the ground by body height H. Record the median and keep the range and outliers. A full-scale residential door can look enormous next to a stylized figure.
3. **Street rhythm.** Pick a stretch between two corners. Count entrances, distinct signs, projecting awnings, furniture clusters, and clear stretches per 10 meters of visible frontage. Compare equivalent lengths across references.

## Set the scale

Suppose two curb faces are 6 m apart and measure 120 pixels on a plan. That gives `s = 6 / 120 = 0.05 m per pixel`. Put north at the top. Pixel coordinates start at the upper left, and the city origin falls at pixel `(800, 450)`.

```text
X = (u - 800) * s
Y = (450 - v) * s
Z = elevation of the supporting surface

Pixel (920, 390) lands at (6, 3) m.
```

Check a second street running perpendicular to the first. A mismatch between axes may mean someone stretched the image. If streets taper toward the top, use the image to map connections. Tracing every roof would bake perspective distortion into the plan. Only rectify a plane when you have enough control points on that plane. Roofs and hilltops sit above it.

## Freeze the blockout in four passes

| Pass | Draw | Ready for review when... |
|---|---|---|
| 1. Boundary | Shore, lakes, foot of each slope, water level, buildable area | The outline closes. All lots fit inside it. Piers and other exceptions have names |
| 2. Connections | Station, tracks, major roads, bridges, walking paths, ramps | You can follow a route from the station through the market to the pier. Bridges and intersections have distinct elevations |
| 3. Landmarks | Tower, neighboring office, track field, station hall, harbor | The fixed panorama matches the tower tip, sky gap, track direction, and overlap of three key landmarks |
| 4. Blocks | Footprints, setbacks, service alleys, planting strips, loading and parking | The island has depth behind the first row of shops. Sight lines and sidewalks stay open |

Use bounding boxes to shortlist possible collisions, then intersect the rotated footprints. Check the vertical ranges too. A road under an elevated track can overlap it in plan. Reserve an approach rectangle in front of each door. Keep it clear when placing trees, posts, and signs.

## When a city still feels like a small town

Match the framing, camera height, and focal length. Then compare the largest discrepancies first.

- **Coverage.** Divide the union of roof footprints by buildable area. Exclude open water. If most gaps line the main road, add connecting streets and complete blocks behind it.
- **Depth.** Cut three sections through the foreground, middle distance, and background. Mark heights and gaps. Three rows of identical heights or an abrupt strip of ocean behind a station can flatten a city.
- **Variety.** Count readable ground-floor entrances per 10 m. Count consecutive uses of the same facade. Vary bay widths, setbacks, and rooflines before repainting walls.
- **Scale.** Keep door heights and street widths fixed. Scaling up the entire scene makes the bus signs bigger along with the city, leaving every visual comparison unchanged.

## Save four cameras

| Camera | Purpose |
|---|---|
| `Cam_Plan` | Look straight down with an orthographic camera to check the coast and connections |
| `Cam_Overview` | Match the approved panorama |
| `Cam_Walk` | View signs, entry depth, and displays from the character's eye level |
| `Cam_Low` | Skim the curb to catch gaps below thresholds, tires, and foundations |

Record position, rotation, lens or orthographic scale, sensor size, clipping, and output dimensions. Keep exposure fixed across revisions. Label each view with its build ID.

Shrink the blockout to about 320 pixels wide. Can you still pick out the main tower, the transit hub, and the waterfront? This is a good time to move a street. Once the layout is approved, add the constraints to the [AI task briefs](ai-briefs.md) and limit new variations to a specific area.
