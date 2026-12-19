# Real sealer and qPCR machine in the twin — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the twin's two made-up instrument boxes with real products at their real outer
sizes, the Hamilton Plate Sealer on the deck and a Bio-Rad CFX Opus 96 standing beside the
STARlet on its left, and have the iSWAP carry the plate to both from the left.

**Architecture:** `src/lab/workcell.py` places the instruments, opens the robot's left side and
moves the tips and the plate's home so every plate spot is reachable with the gripper facing
left. `src/twin/motion.py` turns the arm to face left (instead of front) for every carry and grips
the plate across its length. The qPCR machine stays a mock (`ThermocyclerChatterboxBackend`, 8
zones = 8 rows); its results come from the truth model, not from it.

**Tech Stack:** Python 3.10 `.venv` (Windows), pylabrobot 1.0.0b1, numpy, pytest. No new packages.

**Spec:** `docs/specs/02-digital-twin.md` (the twin), amended by Sirio's decisions of 2026-12-19
recorded in `docs/HANDOFF.md` ("What is left" item 2) and the sources in `docs/RESEARCH-NOTES.md`
→ "Real sealer and qPCR machine for a STARlet". Sirio: "keep things simple"; the goal is training
the agent, the twin only needs to be physically believable; the qPCR machine is a mock; the two
machines may stand on different height planes and be lined up in X and Y.

## Global Constraints

- Offline and simulated; **no new package installs**; PyLabRobot's files are never edited.
- Run everything as `.venv\Scripts\python.exe` from the project root; work on branch
  `02b-real-instruments` (from `main`).
- Real outer sizes only (Sirio: "reconstruct the shapes from real things, not improvise them"):
  Hamilton Plate Sealer 93005-01 **580 × 128.5 × 124 mm** (W × D × H); Bio-Rad CFX Opus 96
  **330 × 560 × 360 mm** (W × D × H). Where the plate sits inside each is **not published**: those
  positions are ours, chosen inside the arm's reach, and are labelled `ESTIMATE` in the code.
- Arm reach used (simulator, facing left, grip = elbow + (−275.5, 0, −13) in the deck frame):
  elbow X 62.2–767.4, elbow Y 178.6–627.39, elbow Z 11–299 mm.
- The picture never disagrees with the Python model.
- Append to `docs/LOG.md`, tick boxes, and commit at the end of each task. Never edit
  `docs/DECISIONS.md`. Check `git status` before committing: another session commits to `main`.

### Layout (absolute = facility frame; deck origin is (116.215, 97.8, 80.5); deck surface z 180.5)

| What | Where | Why |
|---|---|---|
| STARlet | `STARlet(simulation=True, deck=deck, extension_housing=False)` | open left side, no housing or panel in the arm's way |
| Tip carrier | rail **20** (was 1): abs x 643.7–778.7 | frees the deck's back-left for the sealer; rail 19 would touch the finger box at home |
| Plate home | `plate_carrier` site **2** (was 0): plate centre abs (554.1, 404.0) | site 0 is too far forward for a left-facing grip (elbow Y < 178.6) |
| Sealer `sealer_dock` | `ResourceHolder(580, 128.5, 124)`, deck location (−347.015, 428.5, 100) → abs x −230.8…349.2, y 526.3…654.8, z 180.5…304.5; `child_location` (442.2, 21.5, 114.0) → plate centre abs (275.3, 590.6) | back-left of the deck, overhanging the left edge, as Hamilton/QIAGEN's layout drawing shows; nest at the deck end, its floor 10 mm under the top (ESTIMATE) |
| qPCR `qpcr` | `Thermocycler(size 560, 330, 360)` (front faces the robot, +X), deck location (−676.215, 92.2, −180.5) → abs x −560…0, y 190…520, z −100…260; `child_location` (406.1, 122.3, 320.0) → plate centre abs (−90.0, 355.0), plate bottom z 220 | beside the robot, on a shelf 100 mm below the bench (Sirio: different height planes are fine); block 90 mm behind its front face, 40 mm under its top (ESTIMATE) |

Reach check (elbow = grip − deck origin + (275.5, 0, 13)): home (713.4, 306.2, …), sealer
(434.6, 492.8, 238.1), qPCR (69.3, 257.2, 163.6): all inside the ranges above.

## Review Focus

1. **Restart after a run stopped with the plate in the qPCR machine (off the deck):** Restart
   brings the plate home. → Task 2 `test_restart_after_a_stop_in_the_qpcr_machine_brings_the_plate_home`.
2. **Something standing beside the robot on the arm's path:** it is reported like any deck
   obstacle (`static_boxes` walks the deck, and the qPCR machine is a deck child). → Task 2
   obstacle test, carry home warns.
3. **Pipetting with the tips and the plate moved:** the demo workflow still fills A1–H1. → Task 2
   (existing `test_demo_workflow_puts_liquid_and_brings_the_plate_home`).
4. **Turning left from wherever the arm stands** (park, sealer, qPCR) is never refused by the
   simulator. → Task 2 full-route tests.
5. **No instrument overlaps anything else** in the layout. → Task 1
   `test_nothing_overlaps_the_instruments`.

---

### Task 1: The workcell with the real instruments

**Files:**
- Modify: `src/lab/workcell.py`
- Test: `tests/test_workcell.py`

**Interfaces:**
- Produces: `build_workcell()` with the layout above; module constants `SEALER_SIZE = (580.0,
  128.5, 124.0)`, `QPCR_SIZE = (560.0, 330.0, 360.0)` (x, y, z as placed); `move_plate_to(wc,
  destination)` — **bookkeeping only** (refuses a destination outside the deck subtree, then
  `lh.move_plate`). `aim_gripper_at` and `_lower_fingers_to` are removed; `grip_point`,
  `_finger_offset`, `_is_under`, `GRIP_DEPTH_MM` stay.

Ruling (criterion 12 of the spec kept `move_plate_to` unchanged): its front-facing, frame-mixed arm
path cannot reach the sealer at the back or the qPCR machine off the deck (elbow Y would be 866,
elbow X −90). The twin's `carry_plate` is the one place the arm moves; `move_plate_to` keeps its
bookkeeping, which is what its callers (tests, `slowmo` demo, `__main__`) rely on. This also
retires HANDOFF "What is left" item 1 (the frame mix). Tell Sirio.

- [x] **Step 1: Write the failing tests** in `tests/test_workcell.py`:
  - `test_the_instruments_have_their_real_outer_sizes`: `(sealer_dock.get_size_x(), _y, _z) ==
    (580, 128.5, 124)` and the cycler's `== (560, 330, 360)`.
  - `test_the_left_side_is_open`: no child of `wc.star` has `"extension_housing"` or
    `"side_panel"` in its name.
  - `test_the_qpcr_machine_stands_beside_the_robot`: cycler abs x + size_x ≤ 0; its abs z < 0
    (below the bench).
  - `test_every_plate_spot_is_inside_the_arms_reach_facing_left` (replaces
    `test_both_docks_sit_inside_the_arms_reach`): for `home`, `sealer_dock`, `cycler`:
    `g = grip_point(holder, plate) - deck origin`; `62.2 <= g.x + 275.5 <= 767.4`,
    `178.6 <= g.y <= 627.39`, `11 <= g.z + 13 <= 299`.
  - `test_nothing_overlaps_the_instruments`: with `static_boxes(wc.deck, exempt={"pcr_plate"})`
    from `src.twin.collisions`, neither `sealer_dock` nor `qpcr` overlaps any other box.
  - Delete `test_the_fingers_not_the_elbow_land_over_the_plate` (the function is gone; the twin's
    `test_drawn_gripper_is_at_the_fingers` checks the fingers over the plate in the right frame).
- [x] **Step 2: Run** `.venv\Scripts\python.exe -m pytest tests/test_workcell.py -q` — Expected:
  the new tests FAIL (sizes 150/180…, housing present, reach refused).
- [x] **Step 3: Implement** the layout table above in `build_workcell()` and the bookkeeping-only
  `move_plate_to`; constants named and commented with source and `ESTIMATE` where it applies.
- [x] **Step 4: Run** the same command — Expected: all PASS. Then the twin suite
  `.venv\Scripts\python.exe -m pytest tests/twin -q`: failures expected only where the twin still
  faces front (Task 2); note them.
- [x] **Step 5: Commit** `src/lab/workcell.py tests/test_workcell.py` — "workcell: real sealer on
  the deck, CFX Opus beside the robot".

### Task 2: The twin carries from the left

**Files:**
- Modify: `src/twin/motion.py`, `src/twin/collisions.py`, `src/twin/static/overlay.js`
- Test: `tests/twin/test_collisions.py`, `tests/twin/test_motion.py`, `tests/twin/test_steps.py`

**Interfaces:**
- Consumes: Task 1's layout.
- Produces: `carry_plate(ctx, destination)` unchanged in signature; the arm turns with
  `rotate_to_angles(elbow_absolute_angle="left", gripper_absolute_angle="left")` and closes with
  `width=plate.get_size_x()`; announcement "turn the gripper to face left".
  `collisions.FINGER_BOX_MM = (145.0, 20.0, 40.0)` — along X across the jaws (plate 127.76 +
  ~8.6 mm per pad), APPROXIMATE.

- [x] **Step 1: Write/adjust the failing tests:**
  - `test_motion.py::test_the_gripper_reaches_into_the_qpcr_machine_from_the_left`: carry to the
    cycler; at release `ctx.arm.finger_centre().x < 0`, `wc.plate.parent is wc.cycler`, and the
    two drawn pads (`drawn_grip`'s pads) are further apart in X than in Y.
  - `test_collisions.py`: instrument heights `+124` and `+360`; obstacle (both obstacle tests)
    `Resource("obstacle", 10, 20, 400)` at deck location `(283.8, 292.2, 0)` (abs x 400–410,
    y 390–410: the gap between the trough carriers, on the home↔sealer and qPCR→home paths);
    expected `warned == {"Carry the plate to the sealer", "Carry the plate home"}`; the
    empty-approach test turns to `"left"`/`"left"` and expects
    `"travel to the plate on plate_carrier-2"`.
  - `test_steps.py::test_restart_after_a_stop_in_the_qpcr_machine_brings_the_plate_home`: run
    with `run_to` the "Run the PCR gradient" step, Stop, `reset_workcell`; plate parent is `home`,
    wells empty.
- [x] **Step 2: Run** `.venv\Scripts\python.exe -m pytest tests/twin -q` — Expected: the new and
  adjusted tests FAIL (arm faces front; fingers cannot reach x < 0).
- [x] **Step 3: Implement** the left-facing turn and grip width in `motion._carry`, the finger
  box in `collisions.py` (its comment says along X, approximate), and the limits note in
  `overlay.js` line 81: "The sealer and the qPCR machine are boxes at their real outer sizes;
  where the plate sits inside them is estimated."
- [x] **Step 4: Run** the whole suite `.venv\Scripts\python.exe -m pytest -q` — Expected: all
  PASS (normal route reports no collision; drawn gripper within 5 mm of the fingers; plate within
  1 mm). `node --check src/twin/static/overlay.js` — Expected: no output.
- [x] **Step 5: Commit** — "twin: the iSWAP carries from the left, into the qPCR machine beside
  the robot".

### Task 3: See it, and write it down

**Files:**
- Modify: `docs/LOG.md`, `docs/HANDOFF.md`, `docs/RESEARCH-NOTES.md` (layout chosen, estimates),
  `docs/specs/02-digital-twin.md` (a `## Changes` entry), this plan (ticks)

- [x] **Step 1:** Restart the twin (`python -m src.twin`; stop only the twin this session
  started) and take a screenshot of the new layout (top and perspective) for Sirio. Expected: the
  qPCR box stands left of the robot, below the deck; the sealer lies across the back-left; a full
  run plays with no collision.
- [x] **Step 2:** Docs: what was built, the estimates, the `move_plate_to` ruling, what Sirio
  checks by eye.
- [x] **Step 3: Commit** — "docs: real instruments in the twin".

## As built (2026-12-19)

- **Grip width and finger box (Task 2 ruling).** The plan said the jaws close along X facing left
  (width `size_x`, box 145 × 20). Wrong: they close *across* the way the gripper points —
  PyLabRobot's STAR backend takes `size_x` for front/back grips and `size_y` for left/right, and
  the drawn pads stand apart along Y facing left. Built with `size_y` (85.48 mm) and the
  20 × 100 mm box, which the old front-facing code had (right for left, slightly wrong for front).
- **The robot moved into the room** (`STAR_AT = (700, 300, 0)`): at the room's corner the qPCR
  machine stood outside the 3D view's room. Tests now measure "beside" from the robot.
- **Finding, not fixed:** the drawn jaws never close in the simulator (a force-sensed close with
  nothing sensed leaves them open, 140.7 mm), facing front or left. It predates this plan.
- Whole suite: 112 passed (3 min 21 s). By eye (Claude, Playwright): full run at 8×, no collision,
  step 10 of 10, robot time 51:38; the plate sits in the qPCR box beside the robot at step 8.
