# Collision reports in PyLabRobot

2026-12-26. First version. The simulated lab looks at every movement of the arm **before** it begins. If something is in the way, the arm
stops before the contact and the run says what, where and when. PyLabRobot is not changed.

## Try it

Windows PowerShell, in the main folder of the repository:

```powershell
.venv-cell\Scripts\python -m src.cell run forgotten_box --simulated --viewer
```

PyLabRobot's 3D viewer opens. Press **Play** there. A red box (the gripper) and an orange box (the forgotten
box) appear, with the report beside them. **Look at it** brings the camera there, **Show its step** opens the step in the list. Ctrl-C in the terminal ends everything. The report:

```text
Collision: the gripper would hit forgotten box at x 1560, y 1500, height 558 mm, at lab time 0:01:05, while putting P1 to turn.middle
(P1: incubator to centrifuge.bucket1)
The arm has stopped before the contact. It stays there for the rest of this run.
P1 hangs in the jaws of the arm. Somebody has to take it out.
What to do: Take forgotten box away. In the simulated lab it stands in your file, under OBSTACLES. Then start the run again.
```

- It stands in the terminal, as an alarm on the page, in the 3D viewer, and in the run folder (`collisions.jsonl` and `journal.jsonl`). Exit code: 3.
- **Your own obstacle:** add a line like this to an experiment: `OBSTACLES = {"box": (1560, 1500, 500, 60, 80, 120)}`. The numbers are x, y,
  height of the underside, width, depth and height in mm. The room's own numbers are in `src/cell/rooms/g.json`.
- **What was no collision** ("very close", "touches") opens no window. It is a remark at its step in the list on the left. **Look at it** there
  brings the camera to the place and marks it for 12 seconds.
- The check is always on with `--simulated`. The mock-server version has no check yet.

## What it checks

- **What moves:** the arm's foot and column on the rail, the carriage, both links, the gripper with jaws and fingers, and the plate in it.
- **Against what:** everything in PyLabRobot's resource tree, plus walls, floor and ceiling of the room. A rack counts with its tips or tubes.
- **The plate in the jaws also against the arm itself:** its column, foot, carriage and links. PyLabRobot forgets that, see below.
- **How:** turned boxes, not only upright ones. The parts follow their real arcs. Steps are 1 mm wherever something is near.

| The report says | Meaning | The arm |
|---|---|---|
| would hit | collision | stops before it |
| stands in ... already | it was in contact before this movement began, and does not go deeper | goes on, so it can get out |
| would touch | no air between them | goes on |
| comes very close | less than 5 mm | goes on |

Contacts that are meant. This is the whole list (`_meant` in `src/cell/control/collisions.py`). It counts only at the place itself:

| Who | May come near to | How near | Why |
|---|---|---|---|
| fingers | the plate at the place | touch | they stand 3 mm beside it, and then close on it |
| plate | what it stands on | touch | it is put down there |
| plate | corners and pins around the place | touch | they hold it, with 0.4 mm of play |
| fingers | the same | 1 mm | they pass above them, 2 mm at the capper |
| plate | higher parts of the machine at this place | 1.5 mm | it stands right in front of the machine, 1.9 mm at the freezer |
| hand | the opening of the centrifuge, while its door is open for this bucket | 0.4 mm | it goes in 5 mm beside its sides |
| fingers | the two round ends of the centrifuge's lip | touch | the bar of the fingers and the lip are both 17 mm above the seat. The model of the machine is right to 1.5 mm |

Nothing may go *into* anything. Everything nearer than this is reported. Each line has a test that fails if the exception becomes wider.

## What it does not check

- **Boxes, not real shapes.** What you see and what is checked are two things. The machines and racks look real in the viewer; for the check each one is a
  small number of boxes: its housing, and what stands around the plate. They come from `solid` in the `spec.json` of the 3D models
  (`src/cell/control/machine_models.py`). The two links of the arm are cut into 8 short boxes each, because of their round ends, and a
  finger into three: only its last 4 cm, with the two pads, reach down to the plate.
- **Inside the centrifuge:** its walls, its floor, the rotor's beam and the plates are known. The buckets are not.
- **Doors and trays.** The check knows only the centrifuge's door as open or shut. All trays count as out all the time, also while the picture shows them inside.
  The doors for people count as shut.
- **Only the arm's movements are looked at while the lab runs.** While the pipetting robot's own gripper (iSWAP) carries a plate outside the robot, all the space
  that it needs there counts as full, so the arm would stop before it. The gripper's own ways were tried once, against all machines beside it
  (`tests_cell/test_collisions_gripper.py`). Not checked: the gripper inside the robot, its channels, the incubator's shovel and the stacker.
- A movement is looked at before it begins: what another machine puts into the way after that is not seen. For the arm and the gripper the locks take care of
  that: they never have the same place at the same time.
- **The arm without a plate against itself.** PyLabRobot refuses moves into its own column. Between other parts of the arm nobody looks.
- **Very thin things.** Two things that are together thinner than about 2 mm can pass through each other.
- **Only turns about the vertical.** A door on a horizontal hinge or a swinging bucket cannot be described as a movement.
- It compares drawings with drawings. It says nothing about a real arm.

## What it found in our own layout

1. **The arm hit the plate that it had just put down** at `turn.middle` (long grip). The left finger went 1 mm deep at rail 80, and 11 mm deep at rail
   160. Rail 80 was the normal way for a trip from the incubator to the centrifuge, in both rooms. The layout script had never looked at
   that plate. These two ways are taken out of the room files (`export.py`); the other four are free.
2. **PyLabRobot's STARlet stood on our two plate spots.** It comes with a housing on its left side (265 mm), unless one says no. Our design has this
   side open. The simulated room now says so.
3. **The machines as they really are** (their 3D models came later than the layout) brought three more findings:
   - The fingers hit pins and corners that hold a plate in the Tecan reader, the capper and the sealer. The arm now grips 25 mm above the seat of the plate,
     not 20: the pads end 8.5 mm above it, and the bar behind them 16.6 mm. The pads hold the upper 5.7 mm of a flat plate.
   - The stacker's robot lays a plate along the room, not across. The arm now takes it by its long sides there.
   - The corners of the sealer's adapter are 13 mm high, and the lip of the centrifuge 17 mm at its ends. The arm goes in above them, and then down.
4. **Close, but free:** with the rail at -760 the forearm passed 4.5 mm beside the STARlet's corner on the way to `robot.in`, and this note came in every run. In room F,
   with the rail at 1000, a finger passed 3 mm beside a plate at `turn.right`, and the forearm 4.9 mm beside the freezer. These two positions are taken out as well: at the
   next ones, 40 or 80 mm away, there is more than 5 mm of air. Now no way of the arm comes nearer than 5 mm to anything, except the contacts that are meant.
5. **The arm and the pipetting robot's gripper could have met** in room G. The arm reaches `robot.out` over `robot.in`, and the lab allowed the gripper to take a plate from
   `robot.in` at that moment. Now taking in locks both places. At `robot.out` the gripper is not in the way of the arm at `robot.in`.
6. **The gripper carried a plate through a corner of the picture reader** in room F: the rim of its housing stands 5 mm in front of the plate, and is too high to pass over. Now it goes
   15 mm beside it.

Checked: every way to every place in both rooms, except the waste bin (`tests_cell/test_collisions_ways.py`, slow, about 2 minutes). `tour`,
`spin_rounds` and `sample_and_read` run without a collision in both rooms.

**Cost:** about 15 ms of computing for each movement, measured on a very busy laptop. For the first version, on a quieter one, it was 5 ms: at speed 200 `tour`
took 12 s instead of 9 s, and `spin_rounds` about 43 s instead of 31 s. The lab times do not change.

## Could this be a contribution to PyLabRobot?

**What exists there** (read on 2026-12-26):

| | What | State |
|---|---|---|
| PR 1551 | PF400: refuses moves into its own column and foot. It knows nothing about the room | merged, we use it |
| [PR 1470](https://github.com/PyLabRobot/pylabrobot/pull/1470) | a general collision engine (`resources/collision.py`), used for the Hamilton STAR, with red boxes in the 3D viewer. Boxes, and exact hulls for six parts | open draft on top of PR 1468, last change 17 October |
| PR 1652 | Biomek i7: its own box check against its deck | open |
| PR 1484 | 3D models of 71 devices, for the picture only | open |

So there is no collision check in the released code, but **PR 1470 already has the general part, and more of it than we do**: turning about a joint, a carriage
that carries others, two things that move at the same time, "nearer than" a distance, and when and where they meet. A second engine beside it would not
help anybody. New from us: a chain of several turning joints, the plate in the hand of an arm in a room with several machines, a point where the arm can
still stop, and speed (some milliseconds for a movement; PR 1470 writes 1.7 to 2.2 s for the check of one plan).

**A hole in PyLabRobot's own rule, still open in its main version.** The PF400 driver refuses a move that brings its fingers or its forearm to its own
column. It does not look at the plate in the jaws, which stands out 47 mm beyond the fingers. Example, from the incubator with a plate held by its long
sides, to shoulder -22.6, elbow 233.2, wrist -90.6: the driver finds 42 mm of air and allows the way, and the plate goes into the column. Our check stops it
(`src/plr_collisions/hand.py`, test `test_the_plate_and_the_arms_own_column`). The ways of our lab do not come near it.

**The smallest useful pull requests**, in this order:

1. **A bug in the 3D viewer that we met.** If a plate has moved to a part that comes later in the tree (from a shelf into the gripper), and the page is
   opened or reloaded after that, it stays empty: `Cannot read properties of undefined (reading 'clone')` in `world.js`. `_moves` in `server.py` breaks
   the rule "parents before children". A few lines and one test. Until then we work around it (`fresh_scene` in `src/plr_collisions/front.py`).
   A second one in the same file: for 0.05 s after a plate has changed its carrier, `_flush` holds back new locations but not rotations, so a turning rotor or
   link is drawn beside its axis. Our way around it: `SteadyViewer` in the same file. A smaller fault: in a window below about 1200 px the box with the numbers lies on the scale.
2. **The plate in the jaws of the PF400 against its own column and foot.** It needs no collision engine: `_get_column_clearance` in the driver compares outlines, and
   the held plate is one more outline. One function and its tests.
3. **The PF400 against its surroundings, on top of PR 1470**, after asking its author. Our arm geometry and our tests would go in, not our engine.

**What must change for it:** two spaces and lines of 100 characters (`ruff`), types for `mypy`, tests as `*_tests.py` beside the code, no `getattr`, things
defined before they are used. `numpy` is only an optional package there, so the core would need plain Python. No file from us with somebody else's 3D model.

## Questions for the owner

1. Shall we offer anything, and under which name? PyLabRobot asks people to say on its forum first what they plan.
2. First the small viewer bug, or first the plate in the jaws? Both stand alone.
3. A contribution is under the MIT licence. This repository has no licence file yet. Which one shall it get?
4. Is 5 mm the right "very close"?

## Files

`src/plr_collisions/`: the general part, only PyLabRobot and numpy. `src/cell/control/collisions.py`: the connection to our lab.
`src/cell/control/names.py`: what the things of the room are called.
