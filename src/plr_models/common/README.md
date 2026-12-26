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
| `hand_over`, more | `highest`: the maker's limit for the height of a plate. A higher plate is refused |
| `probes` | rays that compare numbers with the shapes, see below |
| `solid` | what stands around the hand-over place, for the collision check: `what`, `box` = [x0, y0, z0, x1, y1, z1] in the frame of the machine |
| `drawn_box` | only if something real sticks out of `size`: `min`, `max`, `why` |

A turn is counter-clockwise when the axis points at you. A lid with its hinge at the back opens upwards with axis "-x".
A part has one motion. If something slides **and** turns, make two parts, one on the other; `glb` may be left out.

## Do the numbers fit the shapes?

A number in spec.json is worth nothing if the model is drawn differently. Give every number that matters to a robot a **probe**:
a ray that is shot at the finished GLB.

```json
"probes": [
  {"what": "opening bottom", "glb": "body.glb", "from": [200, 2, 300], "towards": "-z"},
  {"what": "opening half width", "glb": "body.glb", "from": [200, 2, 300], "towards": "x", "zero": 200}
]
```

- `what` is the name of a feature. The place where the ray hits, on the axis of the ray, must be that number within 1 mm (`within`).
- `zero`: measured from this coordinate, for example the middle of the machine. `add`: a fixed difference. `index`: which number of
  a list. `value`: compare with this number and not with the feature. A slanted ray (`"towards": [1, 1, 0]`) gives its length.
- End build.py with `bt.measure(HERE)`. It writes `measured.json` with a mark of each file. `check.py` and your test then find a
  changed number, a changed shape and a file that was not built again, without Blender.

**Around the hand-over place** measure everything a gripper can touch: edges, inner lips behind them, side walls, what hangs above.
Often a lip further inside counts, not the edge that is seen. Write the boxes into `solid`, and into NOTES.md how a plate comes in
and goes out. Say how sure each number is: `uncertainty` belongs to every `measured`, and `check.py` prints a hint where it is missing.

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
- **The inside of a housing**: the viewer knows no shadow, so steel in a black chamber looks white there. Call `bt.shade(pieces, 0.3)` before
  `export`: 0.3 for a deep chamber, 0.6 just behind an open door. Look at the result in the viewer, not in the preview.
- Print in another font that comes with Blender: `bt.text(..., font="Inter.woff2")`; serif letters: `bt.text(bt.serif("Name"), ..., font="NotoSansMath-Regular.woff2")`.
- Many collision checks: keep one `BVHTree` per part and do not call `bt.overlaps` in a loop; it builds the trees again every time.
- Dark paint turns milky in the viewer. Give it less mirror effect: `bt.paint("navy", ..., shine=0.3)`.
- Machines can be saved, loaded and copied like every PyLabRobot resource, with the positions of the parts and with their plates. Two
  things to know: a class of your own that the machine creates in its `__init__` needs `BuiltByMachine` as first base class, and a class of
  your own made from `MovingPart` needs `_read_place`, the reverse of its `_place`. Do not name a class like one of PyLabRobot's
  (`Carrier`, `Lid`, `Plate`): it loads a class by its name alone.
