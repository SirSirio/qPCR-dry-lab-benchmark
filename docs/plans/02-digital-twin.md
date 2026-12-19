# Digital twin and run panel — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A browser page where the Phase 1 workcell runs a named workflow under Play / Pause /
Step / Stop / Run-to-here / speed control, with paced motion, the plate carried in the model,
box collision checks that pause the run, and a recorded timeline.

**Architecture:** A `Runner` executes a `Workflow` of `Step`s; every motion segment awaits a
`Gate` that holds the run state. `motion.py` turns each arm move into ≤ 5 mm segments on a
trapezoid profile, advances a simulated clock, moves the carried plate, and asks `collisions.py`
before each segment. `server.py` serves our page and a websocket; the page embeds PyLabRobot's
unchanged `Viewer3D` in an iframe.

**Tech Stack:** Python 3.10.9 (`.venv`, Windows), pylabrobot 1.0.0b1, numpy 2.2.6,
websockets 16.1.1, Python standard library (`http.server`, `asyncio`, `json`), pytest 9.2.0.
Plain HTML/CSS/JS for the page, no build step.

**Spec:** `docs/specs/02-digital-twin.md`. Background: `docs/RESEARCH-NOTES.md`,
`src/lab/workcell.py`, `src/lab/slowmo.py` (the pacing and plate-carrying this plan grows from).

## Global Constraints

- Offline and simulated; **no new package installs**; nothing from the reviewed repos is run.
- Run everything as `.venv\Scripts\python.exe` from the project root.
- Both servers bind to `127.0.0.1` only.
- The fast `src/lab/workcell.py::move_plate_to` and its tests stay unchanged (spec criterion 12).
- The picture never disagrees with the Python model: the browser never moves anything itself.
- Speeds allowed: 0.25, 0.5, 1, 2, 4, 8. Segment length ≤ 5.0 mm.
- Anything copied from PR #1468/#1470 (MIT), steadyhand (Apache-2.0) or hamilton_star_visualizer
  (MIT) is listed in `NOTICE` with its licence.
- Append to `docs/LOG.md` and tick boxes at the end of each task; commit after each task.
- Never edit `docs/DECISIONS.md`.

## Review Focus

1. **Pause pressed during a gripper action** (not a move): the next segment must not start. → Task 1
   test `test_pause_holds_the_next_segment_whatever_it_is`.
2. **Speed changed mid-step:** wall time changes, simulated time does not. → Task 2
   `test_simulated_time_is_the_same_at_every_speed`.
3. **The browser tab closes mid-run:** the run pauses, it does not race to the end. → Task 5
   `test_last_client_leaving_pauses_the_run`.
4. **Stop during a carry:** the plate stays in the gripper; it is not filed at the destination. →
   Task 3 `test_stop_mid_carry_leaves_the_plate_in_the_gripper`.
5. **Restart after Stop:** a fresh workcell, plate home, every step waiting. → Task 5
   `test_restart_rebuilds_everything`.

---

## File Structure

| File | Responsibility |
|---|---|
| `src/twin/__init__.py` | Package marker. |
| `src/twin/gate.py` | `RunState`, `StopRun`, `Gate`: run state, speed, pause-before target. |
| `src/twin/workflow.py` | `StepStatus`, `Step`, `Workflow`, `RunContext`, `Runner`. |
| `src/twin/timeline.py` | `SimClock`, `Timeline` (in memory + `runs/<run_id>/timeline.jsonl`). |
| `src/twin/motion.py` | Trapezoid profile, `Arm` (tracked elbow, finger offset, carried plate), paced axis moves, `carry_plate`. |
| `src/twin/collisions.py` | `Box`, static boxes from the deck, moving boxes, sweep, first hit. |
| `src/twin/steps.py` | Step factories for the workcell and `demo_workflow(workcell)`. |
| `src/twin/server.py` | `TwinServer`: static files over HTTP, websocket protocol, restart. |
| `src/twin/static/` | `index.html`, `app.css`, `app.js` — the page. |
| `src/twin/__main__.py` | `python -m src.twin`: build, start viewer + server, open the page. |
| `NOTICE` | Sources of borrowed ideas/code and their licences. |
| `tests/twin/` | One test file per module. |

---

### Task 1: Gate, workflow and runner (no robot)

**Files:** Create `src/twin/__init__.py`, `src/twin/gate.py`, `src/twin/workflow.py`,
`tests/twin/__init__.py`, `tests/twin/test_gate.py`, `tests/twin/test_workflow.py`.

**Interfaces — Produces:**
- `class RunState(str, Enum)`: `IDLE, RUNNING, PAUSED, STEPPING, STOPPED, DONE`.
- `class StopRun(Exception)`.
- `class Gate`: attributes `state: RunState`, `speed: float = 1.0`, `pause_before: int | None`;
  methods `play()`, `pause()`, `step()`, `stop()`, `set_speed(x: float)` (ValueError outside the
  allowed set), `run_to(index: int, current: int)` (ValueError if `index <= current`),
  `async allow()` (waits while IDLE/PAUSED; raises `StopRun` when STOPPED),
  `async at_step_start(index: int)` (pauses if `index == pause_before`, then `allow()`),
  `step_finished()` (STEPPING → PAUSED), `subscribe(callback: Callable[[], None])`.
- `class StepStatus(str, Enum)`: `WAITING, RUNNING, DONE, WARNING, FAILED, NOT_RUN`.
- `@dataclass Step`: `id: str`, `label: str`, `kind: str`, `params: dict`,
  `action: Callable[[RunContext], Awaitable[None]]`, `status: StepStatus = WAITING`,
  `problems: list[str]`.
- `@dataclass Workflow`: `name: str`, `steps: list[Step]`.
- `@dataclass RunContext`: `workcell`, `gate: Gate`, `clock`, `timeline`, `step_index: int = -1`,
  `arm = None`, `on_event: Callable[[dict], None] | None = None`.
- `class Runner(workflow: Workflow, ctx: RunContext)`: `async run() -> RunState`. For each step:
  `await gate.at_step_start(i)`, mark RUNNING, run, mark DONE (or WARNING if it has problems),
  `gate.step_finished()`. `StopRun` → current step FAILED if mid-way else untouched, the rest
  NOT_RUN, returns STOPPED. Any other exception → step FAILED with the message, rest NOT_RUN,
  state STOPPED. All steps done → DONE. Emits events via `ctx.on_event` and `ctx.timeline`.

- [x] **Step 1: Write the failing tests.** A fake step whose action loops 3 times over
  `await ctx.gate.allow(); counter += 1`. Tests (names fixed, assertions as stated):
  - `test_nothing_runs_until_play` — runner task started, gate IDLE, after `asyncio.sleep(0.05)`
    counter == 0.
  - `test_pause_holds_the_next_segment_whatever_it_is` — play, pause after the first segment;
    counter stays 1 for 0.05 s; play → finishes, counter == 3 per step.
  - `test_step_runs_exactly_one_workflow_step` — 3 steps; `gate.step()`; after settling, statuses
    `[DONE, WAITING, WAITING]`, gate PAUSED.
  - `test_stop_ends_within_one_segment` — stop after first segment; result STOPPED; statuses
    `[FAILED, NOT_RUN, NOT_RUN]`; counter == 1.
  - `test_run_to_pauses_before_the_chosen_step` — `run_to(2, current=-1)`, play; statuses
    `[DONE, DONE, WAITING]`, gate PAUSED.
  - `test_run_to_backwards_is_refused` and `test_speed_outside_the_set_is_refused` — ValueError.
  - `test_a_failing_step_is_marked_and_the_rest_not_run` — action raises RuntimeError("boom");
    statuses `[FAILED, NOT_RUN]`, `"boom" in steps[0].problems[0]`.
- [x] **Step 2:** Run `.venv\Scripts\python.exe -m pytest tests/twin -v` → FAIL (`ModuleNotFoundError`).
- [x] **Step 3:** Implement `gate.py` and `workflow.py` (asyncio `Event`/`Condition`; no threads).
- [x] **Step 4:** Run the same command → all pass; whole suite → green.
- [x] **Step 5:** LOG, tick, commit `twin: gate, workflow and runner`.

---

### Task 2: Simulated clock, timeline and paced motion

**Files:** Create `src/twin/timeline.py`, `src/twin/motion.py`, `tests/twin/test_motion.py`,
`tests/twin/test_timeline.py`.

**Interfaces — Consumes:** Task 1 `Gate`, `RunContext`; `src/lab/workcell.py` `Workcell`,
`grip_point`, `GRIP_DEPTH_MM`, `_finger_offset`, `_is_under`.
**Produces:**
- `class SimClock`: `now: float = 0.0`, `advance(dt: float)`.
- `class Timeline(path: Path | None)`: `events: list[dict]`, `record(kind: str, **fields)` adds
  `t` (clock time) and `run_id`; appends a JSON line when `path` is set. `Timeline.for_run(clock,
  root=Path("runs")) -> Timeline` makes `runs/<YYYYmmdd-HHMMSS>/timeline.jsonl`.
- `PROFILE: dict[str, tuple[float, float]]` = `{"x": (200.0, 500.0), "y": (150.0, 500.0),
  "z": (60.0, 300.0)}` (mm/s, mm/s²) — **illustrative**, comment says so.
- `def trapezoid_time(s: float, d: float, v: float, a: float) -> float` — time to cover `s` of a
  move of length `d`.
- `class Arm(ctx)`: `async read()`, `elbow: dict[str,float]`, `off: Coordinate`,
  `holding: bool`, `take()`, `release()`, `follow()` (as `slowmo._Carry`), `finger_centre() ->
  Coordinate`.
- `async def move_axis(ctx, axis: str, target: float, label: str | None = None) -> None` — cuts
  into ⌈d/5⌉ segments; per segment: `await ctx.gate.allow()`, collision hook
  (`ctx.check_segment`, a no-op until Task 4), move, `ctx.clock.advance(dt)`, `arm.follow()`,
  `await asyncio.sleep(dt / ctx.gate.speed)`; records one `segment` event per segment.
- `async def gripper_action(ctx, name: str, seconds: float)` — one gated segment, clock advances.
- `async def carry_plate(ctx, destination) -> None` — the route of `slowmo.carry_plate_slowly`
  (make space, face front, raise, X then Y over source, open, lower, close + `take()`, lift,
  X then Y over destination, lower, open + `release()` + `lh.move_plate`, lift). `RunContext`
  gains `check_segment: Callable | None = None`.

- [x] **Step 1: Failing tests.**
  - `test_trapezoid_long_move` — `trapezoid_time(100, 100, 200, 500) == approx(0.9)`;
    `trapezoid_time(50, 100, 200, 500) == approx(0.45)`.
  - `test_trapezoid_short_move` — `trapezoid_time(10, 10, 200, 500) == approx(0.28284, abs=1e-4)`.
  - `test_plate_follows_the_fingers_on_the_whole_route` — carry home → sealer → cycler → home with
    the gate playing at speed 8; at every `segment` event while holding, plate centre within 1 mm
    of `arm.finger_centre()` (x and y); final `plate.parent is wc.home`.
  - `test_simulated_time_is_the_same_at_every_speed` — route at speed 8 and speed 4 (fresh
    workcells): final `clock.now` equal to 1e-9; switching speed mid-route changes nothing.
  - `test_timeline_file_matches_the_events` — `Timeline.for_run` under `tmp_path`; after a carry,
    file lines == `len(events)`, each parses, every `t` non-decreasing.
- [x] **Step 2:** Run `pytest tests/twin/test_motion.py tests/twin/test_timeline.py -v` → FAIL.
- [x] **Step 3:** Implement `timeline.py` then `motion.py`; move `slowmo.py`'s logic here and make
  `slowmo.py` a thin wrapper that runs `carry_plate` with a playing gate (it stays a demo).
- [x] **Step 4:** Tests pass; whole suite green.
- [x] **Step 5:** LOG, tick, commit `twin: simulated clock, timeline, paced motion`.

---

### Task 3: Workflow steps for the workcell

**Files:** Create `src/twin/steps.py`, `tests/twin/test_steps.py`.

**Interfaces — Consumes:** Tasks 1–2. **Produces:** step factories, each returning a `Step` with a
plain-language label: `move_plate_step(dest_name: str, label: str)`, `pick_up_tips_step(column:
int)`, `aspirate_step(trough: str, volume: float)`, `dispense_step(column: int, volume: float)`,
`drop_tips_step(column: int)`, `seal_step(temperature: int = 170, duration: float = 2.0)`,
`run_pcr_step(annealing: list[float])`; and `demo_workflow(wc) -> Workflow` = pick up tips col 1,
aspirate 20 µL mastermix, dispense col 1, drop tips, carry to sealer, seal, carry to cycler, run
PCR (gradient 48–69 °C), carry home. Pipetting and instrument steps each take one gated segment
with a fixed simulated duration (`PIPETTE_SECONDS = 4.0`, `SEAL_SECONDS = 2.0` + duration,
`PCR_SECONDS` = the profile's total, documented as bookkeeping only).

- [x] **Step 1: Failing tests.**
  - `test_demo_workflow_order_is_the_order_run` — labels in `demo_workflow` == labels of
    `step_started` events after a full run at speed 8.
  - `test_demo_workflow_puts_liquid_and_brings_the_plate_home` — A1 used volume ≈ 20.0; plate
    home; sealer backend calls contain `seal`.
  - `test_stop_mid_carry_leaves_the_plate_in_the_gripper` — stop the gate after the first
    `segment` event of "Carry the plate to the sealer" that has `holding: true`; result STOPPED;
    `wc.plate.parent is wc.deck`; that step FAILED, later steps NOT_RUN; timeline records
    `plate_in_gripper`.
- [x] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Pass + suite green.
- [x] **Step 5:** LOG, tick, commit `twin: workflow steps for the workcell`.

---

### Task 4: Collisions

**Files:** Create `src/twin/collisions.py`, `tests/twin/test_collisions.py`; modify
`src/twin/motion.py` (wire `check_segment`), `src/twin/workflow.py` (collision → pause + problem).

**Interfaces — Produces:**
- `@dataclass(frozen=True) Box`: `name: str`, `lo: np.ndarray`, `hi: np.ndarray`;
  `overlaps(other) -> bool` (strict, with `CLEARANCE_MM = 1.0` shrink to avoid touching faces).
- `def static_boxes(deck, exempt: set[str]) -> list[Box]` — rules: a resource with no children is
  solid; `Plate` and `TipRack` solid as a whole; wells/tip spots skipped; a resource with children
  (deck, carriers, holders) solid only from its bottom to its lowest child's bottom;
  `INSTRUMENTS = {"sealer_dock", "qpcr"}` solid as their full box; the carried plate never static.
- `def moving_boxes(arm) -> list[Box]` — `fingers` (`FINGER_BOX_MM = (20.0, 100.0, 40.0)` centred
  on the finger centre, top at the finger centre — **approximate**, comment says so) and, while
  holding, `pcr_plate` at its current location.
- `def sweep(a: Box, b: Box) -> Box` — axis-aligned union.
- `def first_hit(before: list[Box], after: list[Box], statics: list[Box]) -> tuple[str, str] | None`.
- `class CollisionError(Exception)` with `moving: str`, `hit: str`, `step_index: int`.
- `carry_plate` sets the exempt set: source holder and its ancestors' "frames", destination
  holder, the plate. On a hit: the segment does **not** run; runner marks the step WARNING with
  `"<moving> would hit <hit>"`, emits `{"type": "problem", ...}`, pauses the gate; Play continues
  (warning kept).

- [x] **Step 1: Failing tests.**
  - `test_boxes_overlap_and_sweep` — unit cases: touching faces do not overlap; 2 mm overlap does;
    sweep of two 10 mm boxes 50 mm apart spans 60 mm.
  - `test_the_normal_route_has_no_collision` — `demo_workflow` at speed 8: no `problem` events;
    result DONE.
  - `test_an_obstacle_in_the_carry_path_pauses_the_run` — add
    `Resource(name="obstacle", size_x=20, size_y=20, size_z=300)` to the deck at
    `Coordinate(520, 90, 0)`, `ignore_collision=True`; run; gate PAUSED during "Carry the plate to
    the sealer"; that step's problems mention `obstacle`; the problem event names both objects.
- [x] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** Pass + suite green.
- [x] **Step 5:** LOG, tick, commit `twin: box collision checks that pause the run`.

---

### Task 5: Run server and websocket protocol

**Files:** Create `src/twin/server.py`, `tests/twin/test_server.py`.

**Interfaces — Consumes:** Tasks 1–4. **Produces:**
- `class TwinServer(make_run: Callable[[], Awaitable[tuple[Runner, RunContext]]], viewer_url: str,
  host="127.0.0.1", http_port=8765, ws_port=8766, static_dir=Path(__file__).parent / "static")`:
  `async start()`, `async stop()`, `url: str`.
- Server → page messages (JSON): `{"type":"hello","workflow":[{"id","label","kind","status"}],
  "state","speed","sim_time","viewer_url","ws_port","problems":[...]}`;
  `{"type":"step","index","status","problems"}`; `{"type":"state","state","speed","sim_time",
  "current"}`; `{"type":"problem","step_index","text","objects":[a,b]}`; `{"type":"log","text"}`.
- Page → server: `{"cmd":"play"|"pause"|"step"|"stop"|"restart"}`, `{"cmd":"speed","value":x}`,
  `{"cmd":"run_to","index":n}`. Unknown or invalid → `{"type":"error","text"}`, nothing changes.
- Websocket accepts only `Origin` `http://127.0.0.1:<http_port>` or `http://localhost:<http_port>`.
- Last client disconnecting while RUNNING → pause. Restart → stop current run, `make_run()`
  again, broadcast a new `hello`.

- [x] **Step 1: Failing tests** (headless `websockets` client, ports 0/free ports):
  `test_hello_lists_the_workflow`, `test_play_pause_step_stop_over_the_socket`,
  `test_bad_command_is_answered_and_ignored`, `test_foreign_origin_is_refused`,
  `test_last_client_leaving_pauses_the_run`, `test_restart_rebuilds_everything` (plate home,
  all WAITING, sim_time 0), `test_static_page_is_served`.
- [x] **Step 2:** FAIL. **Step 3:** Implement (`http.server.ThreadingHTTPServer` in a thread for
  the static files; `websockets.serve` on the asyncio loop). **Step 4:** Pass + suite green.
- [x] **Step 5:** LOG, tick, commit `twin: run server and websocket protocol`.

---

### Task 6: The page

**Files:** Create `src/twin/static/index.html`, `app.css`, `app.js`, `src/twin/__main__.py`,
`NOTICE`.

- [x] **Step 1: Design** with the `ui-ux-pro-max` skill, from spec §4: left workflow panel, centre
  iframe for `viewer_url`, top run bar, bottom collapsible problems + log. Record the chosen
  palette, type and spacing at the top of `app.css`. Accessibility: keyboard shortcuts (Space
  play/pause, → step, Esc stop), visible focus, status shown by icon **and** text, not colour alone.
- [x] **Step 2: Build** the page against Task 5's protocol; it never computes robot state itself.
- [x] **Step 3:** `src/twin/__main__.py`: build `make_run` from `build_workcell` + `demo_workflow`,
  start `Viewer3D(open_browser=False)`, start `TwinServer`, open its URL in the browser, wait.
  `VERIFY:` the viewer accepts being framed from `127.0.0.1:8765`; if not, fall back to opening
  the viewer beside the panel and say so in the page.
- [x] **Step 4: By eye** — run `.venv\Scripts\python.exe -m src.twin`; check spec criteria 10 and
  11 and that each control does what §4 says; record what was seen in `docs/LOG.md`.
- [x] **Step 5:** Whole suite green; LOG, tick, commit `twin: run panel page`.

> **As built (2026-12-18/19):** Sirio chose to put the panel inside PyLabRobot's own viewer page
> instead of a separate page with an iframe, so `src/twin/overlay.py` + `static/overlay.{css,js}`
> replace `index.html`/`app.*`, and Step 3's iframe `VERIFY:` no longer applies. The final review
> added three spec items (collision outline in 3D, limits help text, current step in the top bar);
> built 2026-12-19. By eye: see `docs/LOG.md` 2026-12-19.

---

### Task 7: Line up the drawn gripper (spec §6.1) and the channels (§6.3)

Last, because nothing above depends on it: the model, the tests and the carried plate are already
correct; this is about the drawing.

- [x] **Step 1:** Read how PR #1468 places the grip (`proximal_joint` + `tool_center_point`,
  `grip_centre()`) and compare with `request_pose()` in our simulator; write down the frames.
- [x] **Step 2:** If they reconcile, add `test_drawn_gripper_is_at_the_fingers` (model gripper
  centre within 5 mm of `request_pose().gripper_center_location`) and fix the reading. If not,
  record the offset as a known limit in the page's help text and in `RESEARCH-NOTES.md`.
- [x] **Step 3:** Check whether the STAR device's pipette channels can be moved directly; if yes,
  animate the pipetting steps' channel moves through `move_axis`; if not, record it.
- [x] **Step 4:** LOG, tick, commit `twin: drawn gripper and channels`.

## Out of scope

Replay and scrubbing, mesh collisions, arm-link and channel collisions, condition breakpoints,
step preconditions, real hardware — all v2 or later (spec §3, §11).
