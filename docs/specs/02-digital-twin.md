# Spec — Digital twin and run panel

Status: draft, 2026-12-18. Written by Claude at Sirio's request and self-reviewed (Sirio delegated
the review). Decisions taken on Sirio's behalf are listed in §9 with the alternatives, so they can
be overturned. This work is inserted between Phase 1 (workcell) and Phase 2 (`truth.py`): the
PCR experiment is unchanged, it just gets a way to be watched and checked.

**Naming, honestly.** Strictly, a *digital twin* is kept in step with a real, physical robot by live
data. With no robot connected this is a **simulation model built to twin standards** (what
industry calls *virtual commissioning*): same geometry, limits and timing as the real machine, so
it can become a twin the day a real STARlet's state is fed into it. §11 says what a professional
build includes and where this one stands.

## 1. Purpose

Let someone who does not read code **validate a protocol by watching it**, the way a robot is
validated on the bench: see the arm travel at a believable speed, see it grip the plate at the
right place, see the plate carried and set down in the right place, see the protocol's steps happen
in order, and be told when something would collide. The person controls the run: start, pause,
step one action at a time, stop, change speed.

Success is judged by eye, so everything shown must match the Python model: the picture never
disagrees with where PyLabRobot says things are.

## 2. Who uses it and how

One person at a desk, offline, on Windows. They start one command, a browser page opens, they read
the workflow list, press Play, and watch. When something looks wrong they pause, step through it,
and read the step's description and any warning. No code reading is needed to use it.

## 3. Scope

**In (v1):**
- The Phase 1 workcell: STARlet, deck, tips, six troughs, PCR plate, sealer dock, qPCR cycler.
- iSWAP plate moves with the plate **carried** (pick, lift, travel, lower, release).
- 8-channel pipetting steps (pick up tips, aspirate, dispense, drop tips) as workflow steps, with
  well volumes updating in the 3D view.
- Sealer and cycler steps (seal, run PCR profile) as workflow steps.
- A workflow (named, plain-language steps) built in Python and shown in the browser.
- Run control: Play, Pause, Step, Stop, Restart, speed.
- Collision checking for the iSWAP fingers and the carried plate against the deck's contents.
- A recorded timeline of every run, written to `runs/<run_id>/timeline.jsonl`.

**Out (v1), on purpose:**
- Liquid physics, contact physics, gravity. Volumes are bookkeeping only.
- Collision checking for the 8 channels, the 96-head and the arm's links (only fingers + carried
  plate in v1; see §6.4).
- Replay and scrubbing of a finished run (the timeline is recorded so v2 can add it).
- Editing protocols in the browser.
- Real hardware, and several devices running at once (that is Phase 7, Orca).

## 4. What the user sees

One browser page, three regions. Exact visual design is done later with the `ui-ux-pro-max` skill;
this section fixes content and behaviour, not styling.

- **Left — Workflow panel.** The step list, in order. Each row: number, plain-language label
  ("Carry the plate to the sealer"), and a status icon: waiting, running, done, warning, failed.
  The running step is highlighted and kept in view. Clicking a row shows its details (what it
  does, the parameters, positions, and any warning) and offers "Run to here".
- **Centre — 3D view.** PyLabRobot's own `Viewer3D`, unchanged, embedded in the page. Its facility
  tree, camera presets and inspector stay available.
- **Top bar — Run controls.** Play, Pause, Step, Stop, Restart; a speed choice (0.25×, 0.5×, 1×,
  2×, 4×, 8×); elapsed **simulated** time; the current step's label; a connection indicator.
- **Bottom — Problems and log** (collapsible). "What stopped the run": a clickable list of
  collisions and errors that jumps to the step. Below it, the raw event log, one line per action.

Behaviour the user can rely on:
- Nothing moves until Play or Step is pressed.
- **Pause** takes effect within one motion segment (≤ 5 mm of travel or one gripper action), not
  at the end of the step.
- **Step** runs exactly one workflow step and pauses again.
- **Stop** ends the run after the current segment; the remaining steps are marked "not run". The
  deck is left exactly as the last segment left it — if the plate was being carried, it stays in
  the gripper, shown as "in gripper", as a real robot's abort would leave it. **Restart** rebuilds
  the workcell and returns to step 1.
- **Run to here** (from a step's details) plays until that step is reached, then pauses before it.
- **Speed** changes take effect on the next segment.
- On a collision the run **pauses itself**, the step is marked failed, the colliding objects are
  outlined in the 3D view, and the problem appears in "What stopped the run". The user can Stop or
  continue (continue is allowed, so a false alarm does not end a session; the warning stays).
- Closing the browser tab pauses the run; reopening the page shows the current state.

## 5. Architecture

```
browser page (ours)          left: workflow   centre: <iframe> Viewer3D   top: controls
   │  websocket (ours): step list, step status, run state, problems   ▲  commands: play/pause/step/stop/speed
   ▼                                                                   │
run server (ours, Python)  ──  Runner ── Gate ── Workflow (Steps)
                                   │
                                   ├── Motion: paced, interpolated moves; plate follows fingers
                                   ├── Collisions: box sweep per segment (numpy)
                                   └── Timeline recorder → runs/<run_id>/timeline.jsonl
                                   │
                         Workcell (Phase 1: STARlet sim, LiquidHandler, sealer, cycler)
                                   │
                         Viewer3D (PyLabRobot) draws the model's state on its own websocket
```

### 5.1 Workflow and steps
A `Workflow` is an ordered list of `Step`s built in Python. A step has an id, a plain-language
label, a kind (`move_plate`, `pick_up_tips`, `aspirate`, `dispense`, `drop_tips`, `seal`,
`run_pcr`, `wait`), its parameters, and an `async run(ctx)` that performs it. Steps are the unit
the user sees; **segments** inside a step (one interpolated move, one gripper action) are the unit
the Gate controls. The Phase 1 route (home → sealer → cycler → home) plus one column of pipetting
is the demo workflow.

### 5.2 Gate (run control) — in Python, not in the browser
Every segment awaits `gate.allow()` before it runs. The gate holds the state (`idle`, `running`,
`paused`, `stepping`, `stopped`), the speed, and an optional "pause before step N" target (for Run
to here). The browser only sends commands to it. This is the
gap all four reviewed projects share: run control in the place that actually executes the run
works whether or not a page is open, and cannot be skipped by a stalled or hidden browser tab.

### 5.3 Motion
- Our own paced interpolation, grown from `src/lab/slowmo.py`: each axis move is cut into segments
  of ≤ 5 mm, each followed by a sleep, so the viewer sees motion instead of a jump.
- Speed profile: trapezoid (accelerate, cruise, decelerate) per axis. Default speeds and
  accelerations are illustrative and labelled so; where PR #1468's measured STAR timings can be
  read and attributed, they replace the defaults (`VERIFY:` that the figures are usable).
- iSWAP travels X then Y (a finding PR #1468 reports from real traces).
- **The plate is carried in the Python model**: after the jaws close it is re-parented to the deck
  and its `location` set after every segment to sit under the fingers; at release `lh.move_plate`
  hands it to the destination. The browser never moves anything on its own (PR #1468 keeps the
  carried plate only in the browser; we do not).
- Simulated time advances by the profile's duration, not by the wall clock, so speed changes and
  pauses do not change the recorded times.

### 5.4 Collisions (v1)
- Geometry: axis-aligned boxes from each resource's absolute location and size, the approach
  steadyhand and PR #1470 both use as a base. Containers that hold things (deck, carriers) are
  solid only up to their lowest child (PR #1470's "frame" rule). The sealer dock and the cycler get
  **explicit solid boxes** (PR #1470 shows the frame rule misses instrument walls).
- Moving parts: the two finger pads (sized from the iSWAP's configuration, `VERIFY:` source of the
  pad size) and, while carried, the plate.
- Check: each segment's swept box (union of start and end boxes, segments are ≤ 5 mm) against all
  static boxes. Plain numpy; no MuJoCo, no new install.
- Exempt: the plate's source holder while picking, the destination holder while placing, the plate
  itself, and the gripper's own parts.
- On a hit: report both objects, the step, the segment and the position; pause the run (§4).
- Honest limits shown in the UI's help text: boxes, not shapes; fingers and plate only; the arm's
  links and the channels are not checked in v1.

### 5.5 Timeline
Each event (`step_started`, `segment`, `step_finished`, `collision`, `run_state`) is appended as one
JSON line with the simulated time and the run id. A run id is a timestamp. The file is the record
of the run and the input for v2's replay.

### 5.6 Run server and page
- Our page is served by our own small server (Python standard library HTTP for the files, the
  already-installed `websockets` package for the live channel). No new packages.
- `Viewer3D` runs unchanged on its own ports; our page embeds its URL (with its token) in an
  iframe. `VERIFY:` that the viewer's Host/Origin checks accept being embedded from our page on
  127.0.0.1; if not, use `allowed_hosts` or open the viewer beside the panel instead.
- Both servers bind to 127.0.0.1 only.
- One command starts everything: `.venv\Scripts\python.exe -m src.twin`.

## 6. Known problems to settle first

1. **The drawn gripper is ~250 mm from the measured fingers.** PR #1468 places the grip from the
   model's own joint points (`proximal_joint` + `tool_center_point`), not from `request_pose()`.
   Check that first: if the model and the pose use different frames, fix our reading so the drawn
   gripper and the carried plate line up. If they cannot be reconciled, draw the plate at the
   measured fingers (correct physics) and record the drawing offset as a known limit.
2. **The simulated grip never registers** (no force-sensor model). Accepted: "gripped" is decided by
   our model when the fingers are at the grip point with the jaws closing on the plate's width.
3. **Channels in the 3D view.** The legacy chatterbox backend does not move the STAR's drawn
   channels. `VERIFY:` whether the new STAR device's pipette channels can be moved directly, as the
   iSWAP is; if not, pipetting steps show as well-volume changes and step highlights only.
4. **Collision exemptions near docks.** The docks were assigned with `ignore_collision=True` and sit
   close together; make sure the normal route reports no collision before trusting any warning.

## 7. Acceptance criteria

Each is checked by an automated test unless marked "by eye".

1. The workflow list in the page matches the order the steps actually run.
2. With the gate paused, no segment runs; Play resumes from the next segment.
3. Step runs exactly one workflow step, then the state is `paused`.
4. Stop ends the run within one segment: no further segment runs, remaining steps are `not run`,
   and a plate stopped mid-carry is reported "in gripper".
4a. Run to here pauses before the chosen step, with every earlier step done.
5. While carried, the plate's centre is within 1 mm of the finger centre at every segment.
6. The normal Phase 1 route reports **no** collision.
7. A deliberately placed obstacle in the carry path reports a collision at the right step, names
   both objects, and pauses the run.
8. Every run writes a timeline file whose step events match the steps run.
9. Simulated time for the Phase 1 route is the same at 1× and 8× speed.
10. Nothing moves until Play or Step (by test on the gate; by eye in the page).
11. The plate visibly rides with the gripper from carrier to sealer to cycler and back (by eye).
12. The whole existing test suite still passes; the fast `move_plate_to` is unchanged.

## 8. Tests

- Gate: unit tests with a fake step that counts segments (criteria 2–4, 10).
- Motion: plate-follows-fingers check over the full route (5); simulated-time equality (9).
- Collisions: clean route (6), obstacle route (7), unit tests of box sweep and exemptions.
- Timeline: file contents vs executed steps (8).
- Server: a headless websocket client sends play / pause / step / stop and reads step status (1);
  no browser in the test suite.
- By eye: 10 and 11, recorded in `docs/LOG.md` with what was seen.

## 9. Decisions taken on Sirio's behalf

| Decision | Alternatives | Why |
|---|---|---|
| Build our own run panel and motion, borrowing ideas, not install PR #1468/#1470 | Patch PyLabRobot with the unmerged PRs | They are unreviewed, stacked, patch site-packages, and drive animation from the browser; our setup uses the chatterbox path they do not animate |
| Run control (Gate) in Python | Control in the browser | Works with no page open; a hidden or stalled tab cannot skip steps |
| Plate carried in the Python model | Carried only in the browser (PR #1468) | The picture must never disagree with the model; collisions need the plate's real position |
| Box collisions in numpy, fingers + plate only in v1 | MuJoCo (steadyhand); full PR #1470 engine | No new install; covers the moves this project makes; honest limit shown |
| Simulated time from the motion profile | Wall-clock time | Pause and speed must not change the record |
| Our page embeds the unchanged `Viewer3D` | Fork or modify the viewer | Keeps PyLabRobot untouched and upgradable |
| Replay deferred to v2, timeline recorded now | Build replay now | Keeps v1 small; nothing is lost |
| Insert this before Phase 2 (`truth.py`) | Build it after the whole PCR experiment | Every later phase moves the plate and pipettes; being able to watch and check them pays off at once |

## 10. Attribution

Ideas and, where copied, code from: PR #1468 and #1470 (PyLabRobot, MIT), steadyhand (Apache-2.0),
hamilton_star_visualizer (MIT). Anything copied keeps its notice; a `NOTICE` file lists sources.

## 11. How a professional builds a robot twin, and where this one stands

What an industrial twin of a robot normally has, from virtual-commissioning practice (robot
simulation suites, ROS/Gazebo and Isaac-style simulators, the ISO 23247 digital-twin framework for
manufacturing). This list is general practice, not taken from one source.

| Layer | Professional practice | This project, v1 | Gap and how to close it later |
|---|---|---|---|
| **Geometry** | CAD-derived meshes, one model of record, versioned | PyLabRobot's resource boxes + its STAR model | Meshes for collision (PR #1470 fits convex shapes; v2) |
| **Kinematics** | Joint model with the real link lengths and limits; inverse kinematics | PyLabRobot's STAR simulator: real reach limits, real joint answers | Already professional-grade for the iSWAP; channels to check (§6.3) |
| **Motion and timing** | The controller's own motion profiles; timing validated against logs from the real machine | Trapezoid profiles, illustrative defaults | Adopt PR #1468's trace-fitted timings; compare against a real STARlet log if one is ever available |
| **Collision** | Swept-volume checks on meshes, with clearance margins, before every move | Box sweep, fingers + plate | Arm links, channels, clearance margin (v2) |
| **Process model** | The protocol as discrete steps, with states and preconditions | Workflow of named steps | Preconditions per step (e.g. "plate must be sealed before cycling") — easy v2 win |
| **Run control** | Play / pause / single-step / abort; breakpoints | Play, Pause, Step, Stop, Run to here | Breakpoints on conditions (v2) |
| **State sync** | Live data from the physical robot keeps the twin in step | None (no robot) | The day a robot exists, feed its firmware replies into the same model |
| **Validation of the twin itself** | Measured agreement between twin and machine: positions, timings, faults | Tests against PyLabRobot's simulator; by-eye checks | Record "twin vs reality" error when real data exists; until then, claim no accuracy beyond the simulator's |
| **Fault injection** | Simulated faults to test recovery | Phase 6 of this project (failed tip pickup, etc.) | Planned already |
| **Record and replay** | Every run logged, deterministic, replayable | Timeline recorded | Replay UI (v2) |

The honest summary for an interview: v1 matches professional practice on **kinematics, run control
and the process model**; it is deliberately simpler on **geometry, collisions and timing**; and it
cannot claim **accuracy** until it is compared with a real robot.

## Changes

- **2026-12-19 — real instruments (plan `docs/plans/02b-real-instruments.md`).** The placeholder
  sealer dock and cycler (§3, §5.4) are now real products at their real outer sizes: the Hamilton
  Plate Sealer (580 × 128.5 × 124 mm) across the deck's back-left, and a Bio-Rad CFX Opus 96
  (330 × 560 × 360 mm, a mock) beside the robot on its left, on a lower shelf. Where the plate sits
  inside each is estimated. Every carry now grips from the left (§5.3 said nothing of direction).
  Criterion 12 is superseded: the fast `move_plate_to` is now bookkeeping only, because its
  front-facing arm path could not reach either instrument.

## 12. Build order (for the plan)

1. Settle §6.1 (gripper drawing vs fingers) and §6.3 (channels) by measurement.
2. Gate + Workflow + Steps, with tests, no UI.
3. Motion with trapezoid profile and simulated time; plate carrying; timeline.
4. Collisions.
5. Run server + websocket protocol, with a headless test.
6. Page: design with `ui-ux-pro-max`, then build; by-eye checks.
