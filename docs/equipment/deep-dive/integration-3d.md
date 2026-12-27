# Several machines in one 3D scene, and moving a plate between them

Snapshot: 2026-12-26. Two copies of PyLabRobot are compared:

- **installed**: 1.0.0b1 in `.venv`, the version the project uses.
- **main d176232**: the newest code of 2026-12-24. It also calls itself 1.0.0b1.

Labels: `published` (maker), `code` (read in source), `measured` (by running code or from a 3D file),
`estimate` (our reasoning), `not found`. Paths such as `visualizer3D/server.py` are inside the
`pylabrobot` package. Lines are for the installed version unless we say main.

## 1. In short

- **It works today.** A STARlet, a Cytomat, a Cytation 5 and a MicroSpin stood in one room in the stock
  viewer of the installed version. Their 3D files came from pull request 1484, from a folder outside the
  package. No package file was edited.
- **The 3D files do not move.** Pull request 1484 contains "joints" for doors, trays and rotors, but they
  are empty markers. We must draw every moving part as our own separate piece.
- **`lh.move_plate` cannot leave the deck.** It fails after the plate is gripped, so two records disagree.
- **Best way to move a plate:** our own small hand-over function. It keeps the plate under "the arm's hand"
  while it travels and writes a journal. We ran it with failures injected; the location stayed true.
- **Three viewer faults matter.** (1) Installed: a tray that goes out and comes back stays out on screen.
  (2) Installed and main: after a plate moves to another machine, a reloaded page can stay blank. The
  project's qPCR workcell has this today. (3) Windows: two viewers can take the same port without an error.
- **Version:** all 516 tests pass on main too. Use main, pinned to the full commit hash, for the new cell project.
  Keep the qPCR project on the installed version.

## 2. How the viewer finds and draws a model

Words used here:

- **Resource**: a PyLabRobot object with a size and a place: a machine, a holder, a plate, a well.
- **Resource tree**: every resource has one parent. Move the parent and its children move too.
- **GLB**: one file that holds a 3D model. **Draco** is a way to compress it.
- **Node**: a named part inside a GLB. Only a separate node can move on its own.

### Where a model comes from

For each kind of resource the viewer tries these, in order (`visualizer3D/server.py:216-280`):

| Order | Source | Folder | Units and up axis | Use it for |
|---|---|---|---|---|
| 1 | `resource.mesh = {"path": ..., "units": "m", "up": "Z"}` | any | stated by you; missing units mean mm, missing `up` means Y | files spread over folders |
| 2 | `resource.reference_glb = "file.glb"` with `Viewer3D(models_root=folder)` | inside `models_root` | metres, Z up | **our own model folder (recommended)** |
| 3 | `<resource.model>.glb` anywhere in the installed package | package | metres, Z up | what PyLabRobot ships |
| 4 | nothing found | - | - | a plain box of the resource's size |

Rules (`code`):

- For source 3 the name must match exactly, including capitals. The whole package is searched once per
  process (`server.py:104-129`). If two files have the same name, neither is used and a warning is logged.
- A file that is missing gives a warning in the log and a box on screen. The program goes on.
- The box also shows while the file is loading.
- Origin: the left, front, bottom corner of the resource. X goes right, Y goes back, Z goes up.
  Resource sizes are mm; the GLB files are in metres.
- A resource smaller than 8 pixels on screen is drawn as its box (`static/appearance.js:323`).
- A resource with size 0 is not drawn.
- Glass and see-through materials come from the file itself.

### Proof with the installed version (`measured`)

Our scratch script put three files of pull request 1484 in its own folder and used source 2.

```text
Thermo Cytomat 2 LiN           -> {'units': 'm', 'up': 'Z', 'url': 'mesh/0dafc1eeaaf66610.glb'}
biotek_cytation_5              -> {'units': 'm', 'up': 'Z', 'url': 'mesh/7ae152d22438fc99.glb'}
HighRes Biosolutions MicroSpin -> {'units': 'm', 'up': 'Z', 'url': 'mesh/2b4539e46b2837fb.glb'}
fetched cytomat: 98008 b'glTF' same bytes: True
LOG WARNING declared mesh is no .glb file, drawing the box instead: ...\missing.glb
```

In a real browser (WebGPU) all three were drawn, with colours and texts. The installed viewer already
contains the Draco decoder these files need. So **the files work with installed 1.0.0b1**.

Minimal pattern:

```python
body = Resource("cytation", 416, 514.5, 445, category="device", model="biotek_cytation_5")
body.reference_glb = "biotek_cytation_5.glb"       # before the viewer starts
viewer = Viewer3D(room, models_root=str(OUR_MODELS), open_browser=False)
```

Set these before `viewer.start()`. The viewer keeps what it learned about a resource name. We changed
`appearance` on a drawn resource later: only an empty state message went out, no new look.

### Moving parts: what works and what does not

| Way | Works for a standing machine? | Evidence |
|---|---|---|
| Animation clips inside the GLB | No. The viewer plays none; the files have none | `code`, `measured` |
| `mesh["joints"]` + `serialize_state()["joints"]` | No. Only for parts under an `x_arm`, `arm`, `gripper`, `head` or `channel` (`static/constants.js:55`, `static/models.js:67`) | `measured`: we published a -300 mm joint; the part stayed |
| **A separate child resource, moved with `part.location = Coordinate(...)`** | **Yes** | `measured` |
| **A separate child resource, turned with `part.rotate(z=...)`** | **Yes** | `measured` |

So build a tray, door, rotor or lamp as its own `Resource` with its own small GLB. `src/twin/tips.py`
already writes a GLB in pure Python (`cone_glb`). The same method for a box took us about 25 lines.

A turn is about the resource's own corner. For a rotor, make the pivot a parent resource and place the
rotor around it, or use the `pivot_coordinate` argument of `rotate`.

## 3. The model files

Sizes are width (left-right, X) x depth (front-back, Y) x height (Z), in mm, `measured`, doors closed.
"Triangles" are the small faces of a model. More triangles are slower to draw.

| File | Where | Size | Lowest corner | Triangles | Maker's outer size | Difference |
|---|---|---|---|---|---|---|
| `thermo_cytomat.glb` (Cytomat 2 C450-LiN) | PR 1484 | 572 x 687 x 905 | 0, 0, 0 | 28,344 | 572 x 511 x 905 | Depth +176: the rear plate station is included. Cabinet alone matches |
| `heraeus_cytomat.glb` (older Heraeus Cytomat 2 C) | PR 1484 | 491 x 710 x 1101 | 0, 0, 0 | 20,676 | `not found` | - |
| `biotek_cytation_5.glb` | PR 1484 | 416 x 514.5 x 445 | 0, 0, 0 | 7,360 | 416 x 514 x 445 (source checked in `plate-reader.md`) | Depth +0.5 |
| `biotek_cytation_1.glb` | PR 1484 | 416 x 514.5 x 445 | 0, 0, 0 | 7,280 | `not found` | - |
| `biotek_cytation_microscope_module.glb` | PR 1484 | 180 x 160 x 160 | 0, 0, 0 | 42,448 | `not found` | - |
| `HighRes Biosolutions MicroSpin.glb` | PR 1484 | 406 x 406.2 x 381 | **-12.5**, 0.1, 0 | 5,816 | 406 x 406 x 381 | Size matches. PyLabRobot's class is 381 wide, so the model sticks out 12.5 on each side |
| `bmg_clariostar.glb` | PR 1484 | 450 x 510.3 x 400 | 0, 0, 0 | 7,120 | 450 x 510 x 400 | Depth +0.3 |
| `CLARIOstar.glb`, `CLARIOstarPlus.glb` | main only | 450 x 510 x 400 | 0, 0, 0 | 3,274 | 450 x 510 x 400 | 0 |
| `clariostar_plate_holder.glb` | main only | 190.8 x 225.8 x 10.1 | -43, -17.2, -4.2 | 224 | - | A real separate moving part |
| `STARlet.glb` | installed, main | 1130 x 792.6 x 903 | 0, -6.8, 0 | 15,834 | `not found`; PyLabRobot code: 1130 x 785.8 x 903 | Depth +6.8 at the front |
| `STAR.glb` | installed, main | 1667 x 792.6 x 903 | 0, -6.8, 0 | 18,644 | `not found`; code: width 1667 | Depth +6.8 |

Maker's sizes are those in `docs/equipment/equipment.json`.

### Parts that can really move

| Machine | Separate moving parts available | We must make |
|---|---|---|
| STARlet | Yes: X arm, channels, iSWAP links, gripper, fingers. PyLabRobot moves them | nothing |
| CLARIOstar (main) | Yes: the plate holder. The drawer code moves it | nothing |
| Cytomat | **None** | door, shovel or tray, status lamp |
| Cytation 5 | **None** | drawer, status lamp |
| MicroSpin | **None** | door, rotor with two buckets, status lamp |

The README of PR 1484 says it: there is "one mesh per material". All white parts are one piece, all black parts another.
The `JOINT_...` nodes have no shape and no children. They hold only a turning point, an axis and limits,
and they say themselves that these are estimated or "not manufacturer verified". The values are still useful
as a first `estimate`:

| Machine | Marker | Motion | Point (x, y, z) |
|---|---|---|---|
| Cytomat 2 LiN | rear gate | slides up 0 to 62 mm | 347.5, 503, 659 |
| Cytomat 2 LiN | manual door | turns 0 to 100 degrees about Z | 538, 32, 467 |
| Cytomat 2 LiN | shovel | slides back 305.5 mm | 347.5, 310.5, 150 |
| Cytation 5 | plate drawer | slides to the front, 155 mm | 208, 85.5, 116.25 |
| Cytation 5 | upper front hatch | turns 0 to -62 degrees about X | 249.6, 8.5, 395 |
| MicroSpin | access door | turns 0 to -95 degrees about X | 190.5, 284.5, 339.1 |
| MicroSpin | rotor | turns about Z | 190.5, 154.6, 255.3 |

**Do not trust the MicroSpin shape.** The report `microspin.md` found that the real machine is a cylinder
whose door slides around the vertical axis. The file shows a square box with a hinged lid.

**Cytomat variant.** `cytomat.md` advises the Cytomat 2 C450-LiN, and this file shows that machine. Its plate
station is at 654 mm, so it is the **under-bench** version. The bench version hands over at 214 mm; for that one the
station in the file is in the wrong place. "Cytomat 2 C450 SHAKE" has no file of its own.

**Licence and author.** PyLabRobot is under the MIT licence. The GLB files carry no licence text of their
own. PR 1484 is one commit (`d0f554fa6`) by Junyu Chen. The STAR files came with commit `c1eaba428`, the
main CLARIOstar files with commit `3eda81513`, both by Camillo Moschner. We link them and do not copy them
into this public repository. The build step can fetch them from the pinned commit.

## 4. The resource tree

Use one `Facility` (a plain room) as the root. Each machine is a direct child of it.

```text
room (Facility)
 |- STARlet (STARDevice)            deck -> carriers -> sites -> plate
 |- cytomat (Incubator)             cytomat_tray <- hand-over; racks -> sites
 |- cytation (Resource, our body)   cytation_plate_holder <- from Cytation5.plate_holder; tray; lamp
 |- microspin (Centrifuge)          bucket 1, bucket 2; our rotor, door, lamp
 |- arm_hand (ResourceHolder)       the plate while it travels
 `- external arm (later)            attaches here, as one more child of the room
```

For the room size use `container-room.md`: 5718 x 2192 x 2498 mm after insulation.

| Machine | Generation | Is the object itself a resource? | Its plate place | Care needed |
|---|---|---|---|---|
| STARlet | v1 `STARDevice`; pipetting through the legacy `LiquidHandler` | yes | sites on the deck | Build order: deck, LiquidHandler, STARlet |
| Cytomat | **legacy** `Incubator(Machine, Resource)` | yes | `loading_tray`, a `PlateHolder` at the `loading_tray_location` you give | Racks have no location, see below. Give `model` or `reference_glb` yourself |
| Cytation 5 | v1 `Cytation5` | **no** | `plate_holder`, with no parent | Make a body resource and put the holder in it. The driver does not record tray in or out |
| MicroSpin | **legacy** `Centrifuge(Machine, Resource)` | yes | `bucket1`, `bucket2` | Both buckets are at 0, 0, 0 (the source has a TODO). Set their `location` |
| CLARIOstar | v1 `CLARIOstarDevice`, **main only** | yes | `plate_holder`, moved by the drawer code | Refuses a plate until the drawer is sensed open. The best example to copy |

"v1" is the new style. "Legacy" is the older style, kept under `pylabrobot/legacy`. **Both live in one
program and one tree without a problem**: our script had two of each in one event loop.

Pitfalls we hit (`measured`):

- **Racks without a location.** `Incubator` adds each rack with `location=None` (`legacy/storage/incubator.py:90`).
  A site in the rack then reports a wrong absolute place, `(11.76, 0, 17.6)`, with no error. The rack itself
  raises `NoLocationError`. The viewer draws it at the machine's corner. Fix: set `rack.location = Coordinate(...)`.
- **Cytation 5 needs a USB library just to be created.** Installed: `RuntimeError: pylibftdi is not installed`.
  Main has a `port=` argument for a serial port, and then creation works. This is a strong reason for main,
  because a mock server can stand behind a serial port.
- **Names must be unique in the whole room.**
- **A plate takes the turn of its new parent.** On a machine turned by 90 degrees, the plate is turned by 90 too.
  If the arm did not turn it, correct `plate.rotation` during the hand-over.

Hand-over places come from the machine reports. Here they are as plate **centre** points in the machine's own frame:

| Machine | Plate centre x, y, z | Label and source |
|---|---|---|
| Cytomat 2 LiN, bench version | 252.5, 616, 214 | `published`, see `cytomat.md` |
| Cytomat 2 LiN, under-bench version (our GLB) | 347.5, 616, 654 | `published`, see `cytomat.md`; x = 572 - 224.5 |
| Cytation 5, drawer out | 236, -59, 189 | `measured`, corrected 2026-12-27; see `plate-reader.md` |
| MicroSpin | 200, 130, 252 | `measured`, corrected 2026-12-27; x from the left of the 400 mm body; see `microspin.md` |
| a4S sealer, tray out | 118.5, -94, 78.3 (109 on adapter B) | `measured` / `estimate`, added 2026-12-27; see `plate-sealer.md` |
| Tecan Infinite M Plex, tray out | 233.8, -74, 60.5 | `measured`, added 2026-12-27; see `later-machines.md` |
| Freezer STX44 | 245, 541, 1000 | `published`, added 2026-12-27; see `later-machines.md` |

`holder.location` is a corner, not the centre. For a plate with its long side along X, subtract half of
127.76 and half of 85.48. **The Cytation 5 tray holds the plate the other way** (long side front to back), but
PyLabRobot's holder is drawn with the long side along X. Turn the holder by 90 degrees and correct its corner.
Our test scene did not do this; its places were only good enough to test the software.

## 5. Moving a plate between machines

### The refusal, reproduced

```text
lh.move_plate(plate, cytation_holder)
ValueError: Resources 'cytation_plate_holder' is not in the subtree of 'deck'.
            This operation is not currently supported.
tree says: plate_carrier-2     liquid handler says: still holding plate_1
next move: RuntimeError: Resource plate_1 already picked up
```

- The text is raised in `resources/resource.py:409`, in `get_location_wrt`: "where is A, seen from B?"
  It only answers when A is below B in the tree.
- The caller is `drop_resource` in `legacy/liquid_handling/liquid_handler.py:2449-2480`.
- The pick-up has already happened. So the arm holds the plate, the tree shows it on the carrier, and the
  next move fails too. On a real machine a plate would hang in the air.
- Main behaves the same (`liquid_handler.py:2495`). The new v1 CO-RE grippers refuse too, through
  `lib/pick_and_place/locations.py:115`. They check **before** the arm moves, and `return_resource()` worked.
- STARlet to simulated CLARIOstar on main: with the drawer closed, the reader refuses first
  (`the drawer has not been sensed; open it first`). With the drawer open, the subtree error appears.
- The print-only backend hides a second limit. It accepts a pick-up from **outside** the deck. The real STAR
  backend asks for the place relative to the deck (`STAR_backend.py:3898`), so by reading the code it would refuse.

### Options and their price

| Option | Tested | Price |
|---|---|---|
| A. Make the machine a child of the deck (what `src/lab/workcell.py` does for sealer and qPCR) | in the project | The tree is not true to the room. One machine can hang under only one deck. Only for machines the STAR's own arm reaches |
| B. A **proxy**: an empty holder on the deck at the same spot in space. `move_plate` to it, then re-file the plate in the real holder | yes, both places were equal to 0.001 mm | A second record of the same place. If the machine moves, the proxy must move |
| C. A transfer station on the deck, and an external arm from there | station part only | Needs an arm. This is how many real labs work |
| **D. Our own hand-over: drive the arm, then change the plate's parent ourselves** | **yes** | We write reach and collision checks. Works for every machine and every arm |
| E. `move_plate` to a plain `Coordinate`, then re-file | yes, **wrong place** | The plate was filed 116.2, 97.8, 80.5 mm off, exactly the deck's own offset in the STARlet. Avoid |
| F. Fix `get_location_wrt`: when both are in the same room, subtract the absolute places | yes, about 5 lines, both versions | A patch to PyLabRobot, or a pull request and a wait. Ours refuses a turned deck |

Option F showed something useful. With the patch, the v1 grippers no longer complained about the tree. They
gave the true reason: `x must be between 95.0 and 800.2 mm, is 1219.665`. The reader was simply out of reach.

**Recommendation: D for all moves between machines, normal `lh.move_plate` inside one deck.** Offer F upstream.

Changing the parent:

- Installed: `plate.unassign()` first, then `holder.assign_child_resource(plate)`. Without the first call:
  `ValueError: Resource with name 'plate_1' already exists in the tree.`
- Main: the second call alone is enough. Doing both works in both versions.
- `resource_state.place_resource` exists only in the installed version. Do not use it.

### Keep the location true when a step fails

Rule: **the plate's parent changes only when something physical has happened.** While it travels, its parent is
the hand. If we do not know, we say so.

| Moment | Parent of the plate | Journal line |
|---|---|---|
| Before the arm moves, all checks passed | source | `planned` |
| Jaws closed and lifted | hand | `in_hand` |
| Jaws open, and the machine's sensor sees a plate | destination | `placed` |
| Any error in between | unchanged | `uncertain`, with the two possible places |

We ran this with failures on purpose (`measured`):

```text
grip fails         tree: plate_carrier-2        planned, uncertain            maybe: carrier or hand
release fails      tree: arm_hand               planned, in_hand, uncertain   maybe: hand or cytation
sensor says empty  tree: arm_hand               planned, in_hand, uncertain   maybe: hand or cytation
all good           tree: cytation_plate_holder  planned, in_hand, placed
```

```python
async def hand_over(plate, hand, dest, grip, release, sense, note):
    source = plate.parent
    if dest.children: raise HandoverError("destination is occupied")
    dest.check_can_drop_resource_here(plate); note("planned")
    try: await grip()
    except Exception: note("uncertain", source, hand); raise
    plate.unassign(); hand.assign_child_resource(plate); note("in_hand")
    try: await release()
    except Exception: note("uncertain", hand, dest); raise
    if await sense(dest) is False:
        note("uncertain", hand, dest); raise HandoverError("sensor sees no plate")
    plate.unassign(); dest.assign_child_resource(plate); note("placed")
```

This is the shape we tested; our test wrote each journal line as a small dictionary. Add these when building it:

- Write each journal line to disk before the next action. After a crash, the last line tells where to look.
- After `uncertain`, block that plate and both places until a sensor or a person confirms.
- `sense` may return "no sensor". Then record `placed, not confirmed`. This is honest for silent faults.
- The iSWAP gripper is already a resource (`STARlet_iswap_gripper`). A plate placed under it moved with the
  arm in our test. Use it as the hand for STAR moves.
- `Incubator.take_in_plate` already follows the rule. With a time-out, the plate stayed on the tray in the tree.

PyLabRobot has an **event bus** (`pylabrobot/events`, both versions): a place where code announces what
happened. It gave us `resource.unassigned` and `resource.assigned` for each parent change. Use it to feed the
timeline. It is not the journal: errors in listeners are swallowed.

## 6. Showing live state from mock servers

Path of one fact, for example "door open":

```text
mock server -> machine's own protocol -> PyLabRobot driver -> our small adapter -> resource tree -> viewer
```

The screen must show what the **driver knows**, not the mock's secret truth. Otherwise a hidden fault is visible.
A separate teacher's view may show both.

| Fact | How to draw it | Tested |
|---|---|---|
| Door open, tray out | `part.location = ...` on our own part; also move the plate holder | yes |
| Rotor spinning | `rotor.rotate(z=...)` a few times per second, and show the speed as text | yes, 112 updates in 3 s |
| Plate on the shovel, in a drawer, in a hand | change the plate's parent | yes |
| Fault lamp | a red block that is moved from inside the body to the front. The viewer has no colour from state | yes |
| Text and numbers (temperature, fault code) | add them in `serialize_state()`; the stock panel shows them when you click. Or use our own panel | yes, for the panel |

Do not add and remove a lamp. A **new name** makes the viewer send the whole scene again: 1.7 MB and about
0.5 s for our room. Create all parts and plates first, and only move them.

| | Stock `Viewer3D` | Our `src/twin` server and overlay |
|---|---|---|
| Draws the scene | yes | uses the stock viewer |
| Location, turn, parent, volume | yes, by itself | no |
| Steps, pause, speed, problems | no | yes |
| Fault list, operator's answer | no | easy to add as new messages |
| Second source of truth? | no | no, it only shows the run |

**Recommendation:** reuse both. The scene stays with `Viewer3D`. Alarms, plate journal and buttons go in our
overlay panel, one card per machine. Do not write a new 3D viewer.

### Three faults in the viewer

**1. A part that returns home stays away on screen (installed only).** The tray went out (y = -130) and back
(y = 25, its first place). The second message had no location in it. The browser still showed it out:

```text
installed  back: {"states": [{}], "of": {"tray": 0}, "locations": {}}
main       back: {"states": [{}], "of": {"tray": 0}, "locations": {"tray": {"x": 138, "y": 25, ...}}}
```

Cause: `_placed_as_kept`, `server.py:370-375`. Main fixed it in commit `4cf4dc630`. Workaround for installed:
return to a place 0.1 mm away. That worked in the browser.

**2. Blank page after a hand-over (installed and main).** Steps: a page is open, a plate moves to a machine that
comes later in the tree, someone opens or reloads a page. The page says "Connected" but draws nothing.
Browser error: `TypeError: Cannot read properties of undefined (reading 'clone') at buildWorld (world.js:55)`.

- Cause: the page expects every parent before its children. After a move, `_moves()` updates the parent but
  keeps the old order.
- **The project's qPCR workcell has it now.** With the plate on `sealer_dock` or `qpcr`, a new page gets the plate
  before its parent. Back on the carrier, all is good again.
- Tested workaround: send a full scene when the order is wrong. It costs one full rebuild per such move.

```python
class RoomViewer(Viewer3D):
    def _moves(self):                       # private method: check it at every update
        moves = super()._moves()
        if moves and any(p >= i for i, p in enumerate(self._scene.parent_of_instance)):
            return None                     # None means: build and send the scene again
        return moves
```

**3. Two viewers, one port (Windows).** See section 8.

## 7. Reusing `src/twin`

### Reusable as it is

| File | What |
|---|---|
| `gate.py` | Pause, step, run to a step. One gate stops the whole room, which is what we want |
| `overlay.py`, `static/` | Our panel inside the stock page |
| `server.py` | Message channel to the panel; add machine and plate fields |
| `timeline.py`, class `Timeline` | Event log on disk; add a `machine` field |
| `workflow.py`, classes `Step` and `Workflow` | A list of steps; good for one plate |
| `collisions.py`: `Box`, sweep and `hits` | The box geometry works in any room |
| `motion.py`: `trapezoid_time` and the pacing | Speed-up, steady, slow-down timing |
| `tips.py`: the GLB writer | Template for our own simple parts |

### What assumes one robot or one plate

| Place | Assumption | Change |
|---|---|---|
| `workflow.py:47,52,80` | One `step_index` and one `current_step` for the run | One context per plate task |
| `timeline.py:18-25` | `advance` adds times. Two tasks at the same time would count twice | One shared clock with a queue of wake-up times |
| `motion.py:70,96` | One `Arm`, origin at the deck | An arm interface: `grip`, `release`, `hand`, reach |
| `motion.py:111,119,232,249` | `wc.plate`: one plate, filed on the deck | Pass the plate; file it under the hand |
| `motion.py:233,239` and `src/lab/workcell.py:206` | Destination must be under the deck | Use `hand_over` from section 5 |
| `motion.py:262` | Ends with `lh.move_plate` | Keep only for moves inside the deck |
| `motion.py:38,271` | The gripper always faces left | Direction per hand-over place |
| `collisions.py:29-30` | Fixed names of instruments and of the STARlet arm | Read them from the machine list |
| `collisions.py:36` | One finger box | One per arm |
| `collisions.py:97` | `arm.wc.plate` | The plate in the hand |
| `collisions.py:143` | Looks only below the deck. **Other machines are not seen** | Start at the room |
| `steps.py:56-63` | Destination is a fixed field name of the workcell | A dictionary of places |
| `steps.py:122,145,153,191` | One plate, one sealer, one cycler | New steps per machine |
| `server.py:117,131-143` | One current step | A list of tasks |
| `src/lab/workcell.py:89-102` | Fixed fields for each machine | A dictionary of machines |

Two robots also need **locks**: a plate place belongs to one task at a time, and two arms may not enter the
same space. Nothing in `src/twin` does this. A simple `asyncio.Lock` per place and per shared zone is enough
to start (`estimate`).

The box check from the room root found 57 boxes in 5.3 ms, against 20 boxes in 1.9 ms from the deck
(`measured`, median of 5). It is now rebuilt for each path segment. Build it once per carry instead. It first
crashed with `NoLocationError` because of the Cytomat racks, so give them a location.

## 8. Speed and Windows pitfalls

Test room: four machines, 28 plates, 5 tip racks, 3,883 resources, 181 draw calls. Computer: Windows 11, 16
logical cores. All `measured`. Runs were single, so read them as sizes, not as exact values.

| What | Value |
|---|---|
| Build the tree (3,781 resources) | 0.27 s |
| Start the viewer | 0.28 s |
| First scene message | 1.7 MB |
| Page ready in the browser | 1.8 s |
| One location change | about 150 bytes, 0-2 ms to a client on the same computer |
| One plate hand-over | about 195 bytes, 63-78 ms (the viewer waits 50 ms to collect changes) |
| New resource name | full scene, 0.4-0.65 s |
| Browser frame while the rotor turns | median 17.6 ms, 95 % under 27.4 ms (about 57 per second) |
| Python load while the rotor turns | 4 % of one core |

Pitfalls:

- **Two viewers can share port 1338 without an error.** Two processes started together both said 1338, and one
  answered 404 for the other's models. PyLabRobot tries the next port only after an "in use" error. Python's
  `http.server` sets `allow_reuse_address`, and Windows then allows a second program on the port. A 15-line
  script showed the same. `src/twin/overlay.py:61` uses the same server class. Give each program its own
  `fs_port` and `ws_port`, and test that the port is free before starting.
- **Short sleeps are long.** `asyncio.sleep(0.001)` took 15.4 ms in one run and 7.9 ms in another. Pace by the
  clock, not by counting sleeps. `src/twin/motion.py` already does.
- **A browser without a graphics card is slow.** Our first headless browser showed 1 frame per second.
- **Full scenes grow with wells and tip spots.** Add only the plates that are needed.
- After a scene fault, the page keeps saying "Connected". Look at the browser console.

## 9. Installed version or main d176232?

Method: the same 516 tests, in 6 parallel processes, without changing `.venv`. For main we set `PYTHONPATH` to
an extracted copy. We printed `pylabrobot.__file__` in each case, and it was the intended copy.

| Part | Installed | Main |
|---|---|---|
| Agent runner | 81 passed | 81 passed |
| Agent workspace, guard, isolation | 138 passed | 138 passed |
| Command line, run, state | 62 passed | 62 passed |
| Twin: motion, collisions, steps | 29 passed | 29 passed |
| Twin: the rest, workcell, smoke | 48 passed | 48 passed |
| All others | 158 passed, 1 deselected | 158 passed, 1 deselected |
| **Total** | **516 passed, 221 s** | **516 passed, 221 s** |

**Nothing breaks.** One limit: `src/agent/launch.py:67` removes `PYTHONPATH` for the programs it starts, so some
child processes in the agent tests may have used the installed copy.

| Difference that matters | Installed | Main |
|---|---|---|
| Tray returning home on screen | wrong | fixed |
| CLARIOstar v1 device, simulator and 3D model | no | yes |
| PreciseFlex arm simulator | no | yes |
| Cytation 5 over a serial port (`port=`), heating | no | yes |
| Cytomat 2 LiN protocol | older | newer |
| Re-file a plate in one call | no | yes |
| `resource_state.place_resource` | yes | removed |
| Blank page after a hand-over | yes | yes |
| `move_plate` outside the deck | refused | refused |

**Recommendation:** pin the new cell project to the full commit hash `d17623222b13e44484bda24b2a2cac8581fb6c35`, in its own environment. A
version number is not enough, because both say 1.0.0b1. The qPCR project can stay as it is.

## 10. Recommendation, open questions, sources

### Build in this order

1. A new package beside `src/twin`, on pinned main, with a `Facility` of the size in `container-room.md`.
2. One small "machine view" per machine: body with GLB, plate holder, moving parts, lamp, and the function that
   turns driver state into locations. Copy the idea of the CLARIOstar drawer (main,
   `bmg_labtech/clariostar/driver/features/drawer.py`).
3. `RoomViewer` with the blank-page workaround, fixed ports, all parts and plates created at the start.
4. `hand_over` with the journal, tested with failures at each step, before any arm is added.
5. Our own simple GLB parts: Cytomat door and tray, Cytation drawer, MicroSpin body, door and rotor.
6. Clock, tasks and locks for several plates.
7. Report the blank page, the port and the `get_location_wrt` limit to PyLabRobot. A person must decide this.

### Where this differs from existing project documents

- `docs/plans/13-cell-workcell-brief.md` says 3D models for four of our machines wait in PR 1484. True, but
  their doors, trays and rotors cannot move, and the MicroSpin shape is wrong.
- `docs/equipment/equipment.json` says `CLARIOstar(simulation=True)`. On main this raises
  `ValueError: a simulated reader needs declared_configuration_json`. `CLARIOstarPlus(simulation=True)` works.
  It also lists the reader as `v0`; on main it is a v1 device, and the installed version does not have it.
- `docs/RESEARCH-NOTES.md` says the viewer tries up to 20 ports. On Windows this does not protect the file port.
- `docs/equipment/equipment.json` gives the MicroSpin 406 mm width. PyLabRobot's class uses 381 mm.

### Open questions

- Is the Cytomat the bench or the under-bench version? The 3D file shows the under-bench one.
- True tray height of the Cytation 5 and true bucket places of the MicroSpin: measured in pictures since 2026-12-27, see their reports. A real machine must still be taught.
- A 24 deep-well plate is 44.24 mm high; the Cytation 5 takes 25.4 mm (`plate-reader.md`). So the plate that travels to
  the reader may have to be another plate. The scene can show both, but the workflow must decide.
- Which arm serves the machines the STAR cannot reach? Not researched here, as agreed.
- Will PR 1484 be merged, and with separate moving parts? Since 2026-12-27 we have our own models with moving parts in `src/plr_models`.
- Not tested: a rotated STAR deck, two decks in one room, a scene with real mock servers, runs of many hours.

### Sources

- Installed package: `.venv/Lib/site-packages/pylabrobot`, files and lines as given.
- PyLabRobot main d176232 and its history: <https://github.com/PyLabRobot/pylabrobot>
- 3D models: <https://github.com/PyLabRobot/pylabrobot/pull/1484>, commit `d0f554fa6`
- Project: `docs/equipment/equipment.json`, `docs/plans/13-cell-workcell-brief.md`, `src/twin`, `src/lab`
- Sister reports in this folder: `container-room.md`, `cytomat.md`, `plate-reader.md`, `microspin.md`
- Our measurements: throwaway scripts, run on 2026-12-26, outside the project
