# Solar sky halo

One real minute advances the halo by one game hour. The field moves through **15 degrees per minute** and returns to its starting position after **24 minutes**. All companion rings, arcs and markers share one bearing. The tower beam stays fixed.

## Blender 5.3

1. In a working copy, put the 3D cursor at the tip of a landmark. Use meters and an upright Z axis.
2. Open [solar_halo.py](blender/solar_halo.py) in the Text Editor and run it once. It creates and assigns a new World. A previous local World stays available in the selector. The script never saves a scene.
3. Use a perspective camera below the ring plane and look up. Enable Rendered shading and Scene World. Turn off Film transparency for a normal background render.
4. Open the Shader Editor in World mode and select **Kivotos | Sky Halo**. Adjust **Tower Tip**, **Altitude** and **Radius**. Altitude is the absolute plane elevation. The initial plane is 108.2527 m above the cursor.

The example supplies a blue gradient and ambient lighting. For an existing environment, use its background color as **Sky Color** and retain its own lighting branch. The effect belongs on the camera branch only. The generated World uses native nodes and linear keyframes with a Cycles modifier. No texture, driver script or add-on is required after generation.

The script uses the current frame rate and start frame. It leaves the playback range alone. At 24 fps with a start of 1, set the end to 34560 for a complete loop. At 30 fps use 43200. If you change the frame rate later, regenerate the World or retime its action.

## Unity

Copy [Assets/KivotosHalo](unity/Assets/KivotosHalo) into the project's Assets folder. Attach **Kivotos > Sky Halo** to a perspective Game camera. Assign an empty Transform at the top of your landmark to **Tower Tip**. Keep the shader inside Resources. Use **Bearing** and **Units Per Meter** to match the scene. The overlay uses the current skybox. Hide any previous ring mesh separately.

Leave **Revolution Seconds** at 1440, **Speed** at 1 and **Use Unscaled Time** on. Clear **Animate** to pause. To synchronize with a game clock, pause, reset the internal phase and assign elapsed game hours divided by 24 to **Phase Offset**.

This is a source example for the Built-in pipeline and URP forward rendering. It has not been tested in Unity. Use one perspective camera with a skybox. Orthographic cameras, HDRP, XR and camera stacks are outside this example.

## Timing

| Real time | Game time elapsed | Angle | Blender frame at 24 fps |
|---|---|---:|---:|
| Start | 0 hours | 0° | 1 |
| 1 second | 1 minute | 0.25° | 25 |
| 1 minute | 1 hour | 15° | 1441 |
| 6 minutes | 6 hours | 90° | 8641 |
| 12 minutes | 12 hours | 180° | 17281 |
| 24 minutes | 24 hours | 360° | 34561, equivalent to frame 1 |

Blender **Turns** and Unity **Speed** use the same multiplier. A negative value reverses motion. Set **Phase Offset** to 0.25 for an initial six-hour shift. This clock only moves the halo. Sunlight, clouds, shadows and exposure remain under scene control.
