# Handoff — where the project stands

Last updated 2026-12-18. Read this first when picking the project up in a new session, then the
tail of `docs/LOG.md`. Next step in one line: **continue `docs/plans/02-digital-twin.md` at
Task 2.**

## Working with Sirio

- Sirio does not read code and relies on Claude to do the building. Explain in plain words, show
  results visually (screenshots, the 3D viewer), keep messages short.
- Sirio uses the `learn-while-building` skill: one concept at a time, one open question, honest
  scores out of 10.
- Sirio delegated spec and plan reviews to Claude ("you check them"). Record decisions taken on
  their behalf with the alternatives (as in `docs/specs/02-digital-twin.md` §9).
- Sirio wants the twin to feel like PyLabRobot, not a separate app (see "Decisions" below).

## Branches and commits

Branch `02-digital-twin` (current) is built on `01-repo-and-workcell`. Nothing is merged into a
main branch; there is no remote.

| Commit | What |
|---|---|
| `7702f9b` | Phase 1 Task 1 — repo skeleton, pytest config, smoke tests |
| `bf983c0` | Phase 1 Task 2 — the workcell (STARlet, deck, labware, sealer dock, qPCR cycler, iSWAP route) |
| `f498664` | slow-motion demo with the plate carried; digital-twin spec |
| `7c5cd9c` | digital-twin plan |
| `5ef09bb` | twin Task 1 — gate, workflow, runner |
| `92d5c33` | twin run panel as an overlay on PyLabRobot's 3D viewer |
| `648a391` | twin Task 5 — run server (websocket) |
| `705a82e` | working twin on the Phase 1 workflow + `python -m src.twin` launcher |

Whole suite: **37 passed** (`.venv\Scripts\python.exe -m pytest`).

## What exists and works

- **Phase 1 workcell** — `src/lab/workcell.py`: `build_workcell()`, `move_plate_to()` (fast, used by
  tests), `grip_point()`, `aim_gripper_at()`. Six troughs, docks on rail 19 inside the arm's reach,
  fingers aimed with the measured offset (0, −275.5, −13.0) mm.
- **Slow-motion carry** — `src/lab/slowmo.py`: plate moves in 5 mm steps, the plate follows the
  fingers in the model, `checkpoint` hook awaited before each of its 14 actions.
- **Run control** — `src/twin/gate.py` (`Gate`: play / pause / step / stop / speed / run_to) and
  `src/twin/workflow.py` (`Step`, `Workflow`, `RunContext`, `Runner`).
- **Run server** — `src/twin/server.py` (`TwinServer`): websocket protocol documented in its
  docstring; refuses foreign Origins; pauses when the last page leaves; Restart rebuilds.
- **Run panel inside PyLabRobot's viewer** — `src/twin/overlay.py` (`OverlayServer`, `inject`,
  `ANCHORS`) + `src/twin/static/overlay.css|js`. A pass-through server adds our CSS/JS to the
  viewer's own page: run buttons in its navbar, a "Workflow" button in its left tool rail, a
  Problems / Log drawer. PyLabRobot's files are never edited. `?twin-preview` shows sample steps.
- **Interim workflow** — `src/twin/demo_workflow.py`: the Phase 1 protocol as 10 steps on the
  real simulated workcell; `reset_workcell()` for Restart.
- **Launcher** — `.venv\Scripts\python.exe -m src.twin` opens the browser on the twin.

## What is left (in order)

From `docs/plans/02-digital-twin.md`:

1. **Task 2 — simulated clock, run record (timeline), paced motion with a trapezoid profile.**
   Not started (an earlier attempt was interrupted before any file was written). Grow it from
   `src/lab/slowmo.py`. Plan's interfaces still apply; note `Timeline` needs the clock passed in.
2. **Task 3 — real workflow steps** on top of Task 2. `src/twin/demo_workflow.py` already has the
   ten steps and their labels; replace its carry with Task 2's paced motion so Pause acts per
   5 mm segment, and add the simulated clock to the panel's "Robot time".
3. **Task 4 — box collision checks** that pause the run and list the problem (plan has the
   obstacle test: a 20×20×300 mm resource at deck `Coordinate(520, 90, 0)`).
4. **Task 7 — line up the drawn gripper** with the measured fingers (~250 mm apart today). Start
   from PR #1468's `grip_centre()` approach (model `proximal_joint` + `tool_center_point`).
5. **Phase 1 leftovers** — `docs/plans/01-repo-and-workcell.md` Task 2 Step 9 ("see it in 3D") is
   unticked until Sirio confirms by eye that the plate rides with the gripper.
6. **Later** — contribute the run panel to PyLabRobot upstream (forum users asked for playback
   controls); Phase 2 (`truth.py`) per `docs/PLAN.md`.

## Decisions (see the spec §9 for alternatives)

- **Overlay, not a fork or a wrapper page** (Sirio's choice, "option B"): extend PyLabRobot's own
  viewer page at serve time so users see the interface they know and updates keep flowing.
  `tests/twin/test_overlay.py::test_the_installed_viewer_page_still_has_every_landmark_we_attach_to`
  is the tripwire for a PyLabRobot update.
- **Run control lives in Python** (`Gate`), never in the browser.
- **The plate is carried in the Python model**, so the picture never disagrees with the model.
- **No new packages**; nothing from the reviewed repos (PR #1468, PR #1470, steadyhand,
  hamilton_star_visualizer) was run. Their ideas are summarised in the spec; credit them in a
  `NOTICE` file if code is ever copied.

## Gotchas

- **Two viewers on one machine collide.** On Windows a second server can bind a port already in
  use, so a page can talk to the wrong viewer ("server not reachable"). Close old demos first, or
  start test viewers on explicit other ports (`fs_port=11338, ws_port=12122`).
- The simulated iSWAP never registers a grip (no force sensor); "held" is decided by our model.
- The chatterbox liquid handler never moves the drawn channels; pipetting shows as well volumes.
- Run everything with `.venv\Scripts\python.exe` from the project root; never edit
  `docs/DECISIONS.md`.
- Process slips to avoid repeating: the run server and the interim workflow were written before
  their tests. Write the failing test first.

## Open questions for Sirio (skipped during the session)

- When pressing Play, does the plate visibly ride with the gripper? (closes Phase 1 Step 9)
- Learning questions left unanswered: why a version-check test is worth having; why the twin must
  never show something different from the Python model.
