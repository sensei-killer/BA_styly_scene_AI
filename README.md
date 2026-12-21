# SceneDesk for Blender

A local toolkit for agents building Blue Archive-inspired streets. Create low-poly assets, paint their surfaces, place linked copies and check the saved scene.

The optional [solar sky halo](sky-halo/README.md) includes a Blender World generator and a Unity overlay. One real minute advances the field by one game hour.

## Explore Coral Quay

| Station arcade | Station with a book return |
| --- | --- |
| [![A glazed storefront, parcel locker and yellow handrails at the station entrance](docs/images/arcade-day.jpg)](scenes/CoralQuay_Arcade.blend) | [![A blue book return beside two ticket machines and a pedestrian gate](docs/images/book-return.jpg)](scenes/CoralQuay_BookReturn.blend) |
| [Download the arcade](https://github.com/sensei-killer/BA_styly_scene_AI/raw/refs/heads/main/scenes/CoralQuay_Arcade.blend) · [21 checks](example/arcade-check.json) | [Download the book return scene](https://github.com/sensei-killer/BA_styly_scene_AI/raw/refs/heads/main/scenes/CoralQuay_BookReturn.blend) · [19 checks](example/book-return-check.json) |

Open either `.blend` directly in Blender 5.3. Both include editable meshes, packed base color textures and a separate UV layer for AO. Press **F12** to render the saved camera.

## Check proportions

[Download the static SD_A scale guide](https://github.com/sensei-killer/BA_styly_scene_AI/raw/refs/heads/main/scenes/SD_A.blend) or [place it temporarily in a station view](docs/sd-scale.md). It stands 0.9303 m tall with an eye line at 0.7474 m. The foot origin rests at ground level.

## Run the tools

From the repository root, use Python 3.9 or later. The first command returns a short task menu. The second locates Blender.

```sh
python tools/agent.py
python tools/agent.py doctor
```

With Blender on PATH or `BLENDER_BIN` set to its executable, run the checks on either scene.

```sh
python tools/agent.py check example/arcade-check.json
python tools/agent.py check example/book-return-check.json
python tools/agent.py view example/arcade-scale.json
python tools/agent.py textures example/texture-measure.json
```

Each call returns one JSON object. To rebuild the [book return](example/book-return.json) in `build/book-drop/`, run `python tools/agent.py prototype example/book-return.json`.

## Diagnose a surface

Run `python example/repair_daylight.py` to trace a camera sample, find damaged trim and warped windows, and repair the landing's ambient occlusion in a small generated scene. The [daylight guide](docs/daylight.md) covers color studies, paired views and the checks on each saved copy.

[Agent guide](AGENTS.md) · [Modeling](docs/prototypes.md) · [Scene editing](docs/scene-tools.md) · [Street colors](docs/tones.md) · [Texture budgets](docs/textures.md) · [Workflow](docs/agent-workflow.md)
