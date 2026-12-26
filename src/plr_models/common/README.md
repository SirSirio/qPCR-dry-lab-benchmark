# Tools for the 3D models

| File | Runs in | What for |
|---|---|---|
| `blender_tools.py` | Blender 5.2 | shapes, materials, details, export of GLB files, preview pictures |
| `parts.py` | PyLabRobot | the machine as a tree of resources with sliding and turning parts |
| `check.py` | PyLabRobot | checks files against spec.json; pictures in PyLabRobot's own viewer |
| `example/` | both | a small invented machine with every kind of part. Copy it to start |

## Three commands

From the root of the repository. Only the first needs Blender.

```
blender --background --factory-startup --python src/plr_models/MACHINE/build.py -- --render
python -m src.plr_models.common.check src/plr_models/MACHINE
python -m src.plr_models.common.check src/plr_models/MACHINE --pictures OUT_FOLDER
```

Blender returns 0 even when the script fails: read its last lines, or add `--python-exit-code 1` before `--python`.

## One rule for all numbers

**Millimetres, in the frame of the machine**, everywhere: in `build.py` and in `spec.json`. Origin at the left, front,
bottom corner; X right, Y back, Z up. Draw every part where it stands in the machine. The tools do the rest: `export`
moves a part to its own corner and writes metres; `Machine` places the parts and works out pivots, also for a part on a part.

## spec.json

| Field | Meaning |
|---|---|
| `name`, `variant`, `size` | the machine and its outer size |
| `features` | `what`, `value`, `unit`, `source`, `label` (published, code, measured, estimate), `uncertainty`. `bt.load_spec(HERE)["values"]` gives them by name |
| `parts` | `name`, `glb`, `at` (corner as drawn), `size` (box as drawn), `on` (the part that carries it; leave out for the body). Parents first |
| a lamp in `parts` | `colours`: colour -> GLB, and `hide_by`: the way from its place to where an unlit colour hides in the body |
| `motions` | `part`, `kind` (slide, turn), `axis` ("x", "-y", ..., for a slide also a direction [x, y, z]), `pivot` (turns), `from`, `to`, `unit`, `seconds`, `source`, `label`. Optional: `rest` (value after the start, default `from`), `drawn_at` (value in the GLB, default `from`), `endless` (a rotor) |
| `hand_over` | `name` (not the name of a part), `on`, `at` = middle of the underside of the plate, `turn` = 0 (long side along X) or 90, `source`, `label` |
| `drawn_box` | only if something real sticks out of `size`: `min`, `max`, `why` |

A turn is counter-clockwise when the axis points at you. A lid with its hinge at the back opens upwards with axis "-x".
A part has one motion. If something slides **and** turns, make two parts, one on the other; `glb` may be left out.

## In the program

```python
from src.plr_models.common.parts import Machine

class Example(Machine):
    def __init__(self, name="example"):
        super().__init__(name, FOLDER)
        self.door, self.tray, self.lamp = (self.parts[n] for n in ("door", "tray", "lamp"))
        self.plate_place = self.nests["plate"]

machine = Example()
machine.door.open_to(0.5)       # part of the way, 0 to 1
machine.door.turn_to(90)        # degrees
machine.tray.slide_to(150)      # mm; a plate in the nest travels with it
machine.lamp.show("green")      # or None
```

Pictures at positions of your choice:

```python
async with Stage(machine) as stage:             # from src.plr_models.common.check
    machine.door.open_to(1)
    await stage.picture("open.png", "corner")   # or (azimuth, elevation); around="example_door" for a close-up
```

## Good to know

- The viewer draws a part smaller than 8 pixels, seen from above, as a box.
- It draws even a resource of height 0 as a thin sheet. The nests and lamps therefore carry `nothing.glb`, an empty model.
- Two faces on the same plane flicker. Let a label or a button stand 0.3 mm proud (`panel` and `text` do).
- A cutter for `cut` must stick out of the surface. `bt.overlaps(a, b)` counts faces that cut each other: use it for motions.
- White is 0.8, not 1.0, as in PyLabRobot's STARlet. Add a maker's colour with `bt.paint("name", bt.from_hex("#1b3a6b"))`.
- `Machine` objects cannot be copied with PyLabRobot's `copy()`; make a second one.
