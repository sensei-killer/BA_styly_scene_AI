# Solid entrance stairs and raised deck edges

A doorway can have the right elevation while its first step hangs above the street. Two dock arms can be clear of one another and still leave a notch, an exposed side or a missing curb at the turn. Compare the finished surfaces to an independent section. Then check for unwanted intersections and walk the route.

## Run the small example

Use a trusted Blender 5.3 installation on PATH or set `BLENDER_BIN`. Run from the repository root with a fresh output directory.

```sh
python example/ground_demo.py
python tools/agent.py check build/ground/good.json
python tools/agent.py check build/ground/bad.json
python tools/agent.py describe check flight
python tools/agent.py describe check edge
```

The [generator](../example/ground_demo.py) makes one small scene and two requests. The first passes both checks. The second exits 3 with `CHECK_FAILED`. Both stair profiles reach the same height, but the damaged first tread is just 0.5 mm thick. Its underside is 59.5 mm above the paving. The damaged curb consists of two short runs with no connection. No external assets or C++ compiler are required. For a new run, use `--out` on the generator and pass the JSON files from that folder.

## Choose the ground reference

1. Recover the original sill, jambs and approach. Choose a flush doorway, a supported sill or an intentional stair from the [entrance section](entry-datum.md). A flush entrance uses contact and opening checks.
2. Measure the walking surface immediately outside the toe and under the flight, including the left and right returns. Distinguish the finish from buried foundations, painted stripes, raised curbs and nearby planted beds. Give each flight a local foundation datum. Convert the site heights through each object's actual transform, including its vertical scale.
3. For a solid flight use one closed section with a front return to grade, tread edges, side cheeks and a bearing surface. Keep the rear landing level with the sill. For several linked users compare their required local bases. If the highest and lowest sites cannot share a footing within the allowed embed, separate the foundation or use an independently fitted variant.
4. Verify the saved mesh at each placement. Include a near-ground view across the toe, a three-quarter view showing the door and a plan showing the route. Check for an open base, a step concealed by a path, exposed backfaces and duplicate top faces.

## Check a solid flight

```json
{
  "scene":"build/ground/Sections.blend",
  "tests":[{
    "id":"Entrance", "kind":"flight", "object":"Stairs", "hosts":["Walk"],
    "toe_m":[0,0,0], "sill_m":[0,0.5,0.12], "width_m":1.4,
    "runs_m":[0.2,0.3], "threshold":"StairsSill"
  }]
}
```

All lengths and positions are in world meters. Put the first point on the finished pavement directly below the leading edge. Put the second at the rear of the upper landing. Each run includes its horizontal tread depth. Runs must sum to the plan distance. Rises default to equal divisions of the elevation difference. Use `rises_m` for intentional unequal rises, one per run. Include the full landing depth. Supply the independent pavement meshes as `hosts`. Use a separate, narrower test with `threshold` for a jamb or sill that covers only part of the width. A threshold on the same object is supported. Its front face must extend above the landing at twice the tolerance.

Across the declared usable width the tool probes the grade 25 mm ahead, the paving and underside at three depths per tread, three heights on every riser, the walking surfaces and the rear edge. The optional sill witness checks for a vertical receiving face. The default maximum transverse spacing is 0.12 m. Tighten `spacing_m` to resolve narrow pavers or posts. The default tolerance is 2 mm and the allowed below-grade embed is 10 mm. Select these from real construction details. Diagnose failures before changing a limit.

| Failure | Inspect |
|---|---|
| `GRADE_EARLY`, `PAVEMENT_EARLY` | A high apron, a raised stripe, the wrong support layer or a grade change |
| `FOOT_LATE`, `FOOT_MISSING` | Air under the intended solid section or a missing sole |
| `FOOT_EARLY` | Excess depth below grade within the search band |
| `RISER_MISSING` | A thin lip, a missing vertical face or a sample outside a taper |
| `TREAD_LATE`, `LANDING_LATE` | A low surface or an incorrect run or rise |
| `SILL_MISSING`, `SILL_LATE` | A gap at the door or a witness outside the actual sill face |

For a tapered stair use the common clear span, then inspect each outer return separately. Open stairs, suspended flights, stepped subgrades and integral ground slabs require their own supports and sections. Use `contact`, `joint` and `path` on those assemblies.

## Turn a deck corner

Intersect the two inner outlines and the two outer outlines separately. Resolve sharp tips with explicit chamfers and check the space needed by a beacon base or carts. A continuous deck needs a shared section through the turn. Keep the elevation continuous or design a deliberate slope. End plank fields on a closing board. Sweep one curb profile along the boundary, mitre its returns, and seat each post on the top strip. Keep access openings clear.

```json
{
  "scene":"build/ground/Sections.blend",
  "tests":[{
    "id":"Pier", "kind":"edge", "object":"Curb", "deck":"Deck",
    "boundary_m":[[-0.8,2,0],[2,2,0],[2,3.8,0]], "inside":"left",
    "width_m":0.1, "height_m":0.08, "inset_m":0.09
  }]
}
```

Follow the exterior deck wall at walking height. Looking along this line, choose the side carrying the walking area. Mark every corner, chamfer endpoint and change of grade. Inset is the perpendicular distance to the curb center. Use the same object for deck and border if their faces share a mesh. Split intentional openings into separate tests.

The check constructs offset mitres and samples both side faces, the lower outer return, the cap, the exposed deck and its outer wall. It expects a straight-sided section with a flat cap, at least 25 mm of fascia depth, and clear probe lines. The cap sample lies 40.7 percent of the width inboard from center, outside a narrow central post. Default spacing is 40 mm and tolerance is 3 mm. Keep cap bevels narrower than the sampling margin. Add breakpoints at short returns. A gap smaller than the sampling interval may escape detection.

`CURB_MISSING` and `CAP_MISSING` identify an interrupted return. Check `FASCIA` and `DECK` for a notch, a ledge or a wrong elevation. Check `TOE` for a lifted lower edge. `EARLY` and `LATE` describe distance along the probe direction. A `BACKFACE` calls for a normal or obstruction review.

## Use the results

Keep the checks in `edit.tests` to block a bad save. After an external change run `check` against the new scene with its current digest. Each row includes counts by probe, signed offset ranges in meters and a few failure locations. Missing objects or unsupported geometry return `UNMEASURED`. A pass applies to the named sampled sections. Supplement it with topology inspection, [overlap, joint and path checks](scene-tools.md), post supports, boat clearance, matched renders and a fresh UV1 bake on revised surfaces.
