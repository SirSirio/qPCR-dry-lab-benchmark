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
Collision: the gripper would hit forgotten box at x 1560, y 1500, height 553 mm (up to 2 mm deep in this movement), at lab time 65 s,
while putting P1 to turn.middle (P1: incubator to centrifuge.bucket1)
```

- It stands in the terminal, as an alarm on the page, in the 3D viewer, and in the run folder (`collisions.jsonl` and `journal.jsonl`). Exit code: 3.
- **Your own obstacle:** add a line like this to an experiment: `OBSTACLES = {"box": (1560, 1500, 500, 60, 80, 120)}`. The numbers are x, y,
  height of the underside, width, depth and height in mm. The room's own numbers are in `src/cell/rooms/g.json`.
- The check is always on with `--simulated`. The mock-server version has no check yet.

## What it checks

- **What moves:** the arm's foot and column on the rail, the carriage, both links, the gripper with jaws and fingers, and the plate in it.
- **Against what:** everything in PyLabRobot's resource tree, plus walls, floor and ceiling of the room.
- **How:** turned boxes, not only upright ones. The parts follow their real arcs. Steps are 1 mm wherever something is near.
- **Two answers:** "collision" ends the trip. "Very close" (less than 5 mm) is only noted, and the run goes on.

Contacts that are meant. This is the whole list (`_meant` in `src/cell/control/collisions.py`), and it counts only for the gripper and its plate:

| Exception | Why |
|---|---|
| may touch the plate at the place | the open fingers stand 3 mm beside it |
| may touch what this plate stands on | the fingers pass 3.5 mm above it |
| may touch the picture reader at its own place | the plate stands 3 mm in front of it |
| may go into the centrifuge, only while its door is open for this bucket | PyLabRobot knows the machine only as a full box |

"May touch" switches off only the note "very close". Going into the thing is still reported.

## What it does not check

- **Boxes, not real shapes.** Only the STARlet and the arm have a real shape in PyLabRobot's viewer, and also for them the check uses boxes. The two links
  are cut into 8 short boxes each, because of their round ends. All other machines and shelves are one plain box.
- **Doors and trays.** Only the centrifuge's door is known. No door swings, no tray comes out. Inside the open centrifuge nothing is checked.
- **Only the arm moves.** The pipetting robot's own arm, the incubator's shovel and the stacker are not checked.
- **The arm against itself.** PyLabRobot refuses moves into its own column. Between other parts of the arm nobody looks.
- **Very thin things.** Two things that are together thinner than about 1 mm can pass through each other.
- **MicroSpin:** 381 mm wide in PyLabRobot, 406 mm on the maker's page. The check uses PyLabRobot's size.
- It compares drawings with drawings. It says nothing about a real arm.

## What it found in our own layout

1. **The arm hit the plate that it had just put down** at `turn.middle` (long grip). The left finger went 1 mm deep at rail 80, and 11 mm deep at rail
   160. Rail 80 was the normal way for a trip from the incubator to the centrifuge, in both rooms. The layout script had never looked at
   that plate. These two ways are taken out of the room files (`export.py`); the other four are free.
2. **PyLabRobot's STARlet stood on our two plate spots.** It comes with a housing on its left side (265 mm), unless one says no. Our design has this
   side open. The simulated room now says so.
3. **Close, but free:** the forearm passes 4.5 mm beside the STARlet's corner on the way to `robot.in`. So `tour` and `sample_and_read` end with this
   note. In room F a finger passes 3 mm beside a plate at `turn.right`, for one position of the rail.

Checked: every way to every place in both rooms, except the waste bin (`tests_cell/test_collisions_ways.py`, slow, about 2 minutes). `tour`,
`spin_rounds` and `sample_and_read` run without a collision in both rooms.

**Cost:** about 5 ms for each movement. At speed 200, `tour` takes 12 s instead of 9 s, and `spin_rounds` about 43 s instead of 31 s. The lab
times do not change.

## Could this be a contribution to PyLabRobot?

**What exists there** (read on 2026-12-26):

| | What | State |
|---|---|---|
| PR 1551 | PF400: refuses moves into its own column and foot. It knows nothing about the room | merged, we use it |
| [PR 1470](https://github.com/PyLabRobot/pylabrobot/pull/1470) | a general collision engine (`resources/collision.py`) with exact shapes, used for the Hamilton STAR, with red boxes in the 3D viewer | open draft, last change 17 October |
| PR 1652 | Biomek i7: its own box check against its deck | open |
| PR 1484 | 3D models of 71 devices, for the picture only | open |

So there is no collision check in the released code, but **PR 1470 already has the general part, and more of it than we do.** A second engine beside it
would not help anybody. New from us would be: an arm that turns and rides on a rail, in a room with several machines; "very close"; lab time and step in the report.

**The smallest useful pull requests**, in this order:

1. **A bug in the 3D viewer that we met.** If a plate has moved to a part that comes later in the tree (from a shelf into the gripper), and the page is
   opened or reloaded after that, it stays empty: `Cannot read properties of undefined (reading 'clone')` in `world.js`. `_moves` in `server.py` breaks
   the rule "parents before children". A few lines and one test. It needs nothing of our collision code. Until then we work around it
   (`fresh_scene` in `src/plr_collisions/front.py`). A smaller fault: in a window below about 1200 px the box with the numbers lies on the scale.
2. **The PF400 against its surroundings, on top of PR 1470**, after asking its author. Our arm geometry and our tests would go in, not our engine.
3. Our own small engine only if PR 1470 is given up.

**What must change for it:** two spaces and lines of 100 characters (`ruff`), types for `mypy`, tests as `*_tests.py` beside the code, no `getattr`, things
defined before they are used. `numpy` is only an optional package there, so the core would need plain Python. No file from us with somebody else's 3D model.

## Questions for the owner

1. Shall we offer anything, and under which name? PyLabRobot asks people to say on its forum first what they plan.
2. First the small viewer bug, or first a question to the author of PR 1470?
3. A contribution is under the MIT licence. This repository has no licence file yet. Which one shall it get?
4. Is 5 mm the right "very close"? Shall the STARlet or the rail move a little, so that the forearm gets more air at `robot.in`?

## Files

`src/plr_collisions/`: the general part, only PyLabRobot and numpy. `src/cell/control/collisions.py`: the connection to our lab.
