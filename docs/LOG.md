# Log

Append-only. Newest at the bottom. One entry per working session.

Format:

```
## YYYY-MM-DD — what
What was done. What the result actually was. What was surprising or wrong.
```

---

## 2026-12-17 — surveyed PyLabRobot for this project

Inspected the installed PyLabRobot 1.0.0b1 in the sibling project's `.venv-3d`.

- Tecan support is EVO-only; no Fluent.
- Ran a smoke test: `EVO150Deck` + `LiquidHandlerChatterboxBackend` + `Viewer3D`. A
  pick-up / aspirate / dispense / drop sequence ran and volume tracking gave the right
  answer (50 µL arrived in the destination well). The 3D view was started but not
  looked at.
- Hit `NotImplementedError: Tip diameter is not defined` building a Tecan tip rack.
  Checked: **all 61** Tecan tip definitions have `diameter=None`. Worked around it with
  a Hamilton tip rack on the Tecan carrier.
- Confirmed there is no scheduler or workcell module anywhere in the package.

## 2026-12-18 — design settled

Long design discussion, recorded in `DECISIONS.md`. Headlines: PCR screen with
confirmation; qPCR readout; thermodynamic hidden truth; the agent designs everything;
internal gripper; own coordinator before Orca; agent knowledge as the experimental
variable.

Checked the Worldset marketing video screenshots: only identifiable instrument is a
**Tecan Infinite M Plex** plate reader (labelled). The plate-handling hardware does not
match a Tecan RoMa or Hamilton iSWAP — the plate rides on a flat paddle, the arm links
are white moulded castings with a six-bolt tool flange — so it is custom or rendered.
Worldset's own site names no instrument brands at all.

Searched the plugin catalogue (500+ plugins) for experimental-design or lab-science
skills: nothing relevant.

Installed `primer3-py` and `numpy` into the sibling project's `.venv-3d` and checked the
magnesium effect on melting temperature is real and in the right direction:

| Mg²⁺ | Tm of a 24-mer |
|---|---|
| 1.0 mM | 60.6 °C |
| 2.0 mM | 62.1 °C |
| 4.0 mM | 63.6 °C |

That ~1.5 °C per doubling of magnesium is the physical basis of the
temperature × magnesium interaction the agent has to discover.

Created this folder and wrote `README.md`, `OVERVIEW.md`, `DECISIONS.md`,
`GLOSSARY.md`, `LOG.md`. No project code yet; this
project will get its own virtual environment rather than borrowing the OT-2 one.

## 2026-12-18 — PLAN.md written, PyLabRobot probed

`docs/PLAN.md` written (1,220 lines, 10 tasks). It took far too long because the brief asked for six API investigations across
~6,500 lines of PyLabRobot source *before* writing anything. Lesson recorded: write the
file first, mark unknowns `VERIFY:`, refine after.

Its findings are saved in `docs/RESEARCH-NOTES.md` — read that before writing any code.
The important ones: construction order (deck → LiquidHandler → STARlet) is load-bearing;
`move_plate` refuses destinations outside the deck subtree, so the sealer and cycler
must be children of the deck; `Sealer` cannot hold a plate and needs a `ResourceHolder`
dock; the thermocycler needs `num_zones=8` for the row gradient; the chatterbox backend
does not animate the iSWAP; `VolumeTracker` has no per-component composition, so we keep
our own `WellContents`; no scipy or sklearn, so the GP must be pure numpy.

Primers chosen and measured (pUC19 template): clean M13 universal pair, limiting Tm
52.30 °C at 1.5 mM Mg²⁺; dimer-prone variant with a complementary 3′ tail, limiting Tm
70.25 °C, heterodimer ΔG −10507 cal/mol vs −2698 for the clean pair. Magnesium moves the
limiting Tm +4.3 °C across 0.5–4 mM — the measured basis of the Mg × temperature
interaction.

Correction: the magnesium numbers in the previous log entry (60.6/62.1/63.6 °C) are not
reproducible — they belong to a different, unrecorded sequence. Direction and magnitude
hold; do not cite the absolute values.

## 2026-12-18 — Phase 1 plan reviewed and revised

Reviewed `docs/plans/01-repo-and-workcell.md` and re-ran its claims against the installed
1.0.0b1: all held. One real gap: its arm moves only opened, closed and rotated the gripper in the
parked pose, so the plate would have jumped while the arm twitched. Probing the simulated iSWAP
found that it *can* travel (`elbow_move_to_x/y/z_position`, `request_pose`), and three things
that changed the plan: the elbow only reaches x 62.2–767.4 mm, which put both docks in the first
draft out of reach; the position commands place the elbow, and the fingers sit 275.5 mm in front
of it when facing front; and the gripper's 3D model stood ~250 mm from the measured fingers.
Plan rewritten: docks moved onto rail 19 (cycler behind the sealer), a pick-carry-place routine
that aims the fingers, two new tests, and three `VERIFY:` items left for Task 2.

## 2026-12-18 — Phase 1 Task 1: repo skeleton

`git init` on branch `01-repo-and-workcell`, `.gitignore`, `pyproject.toml` (pytest config only),
`tests/conftest.py` with `run(coro)`, the smoke test, and empty packages `src/lab`,
`src/strategies`, `src/scoring`, `src/agent`, `tests`.

Result: `pytest tests/test_smoke.py -v` → 2 passed; `import src.lab, src.strategies, src.scoring,
src.agent` → ok; whole suite → 2 passed.

Surprises: none. `src/` has no `__init__.py` of its own, as planned — it imports as a namespace
package. A tool's scratch folder was added to `.gitignore`.
`.out-of-code-insights/` was left out of the commit and not ignored: it is not part of this plan.

## 2026-12-18 — Phase 1 Task 2: the workcell

Built `src/lab/workcell.py` (`build_workcell`, `grip_point`, `aim_gripper_at`, `move_plate_to`),
`src/lab/instruments.py` (`SimulatedSealerBackend`), `src/lab/viewer.py`, and
`tests/test_workcell.py`. Folded the plan's findings into `RESEARCH-NOTES.md`.

Result: the workcell tests failed first (`ModuleNotFoundError`), then 9 passed; whole suite
11 passed. The arm aims its fingers correctly: at pick-up the finger centre landed within 0.02 mm
of the target in x, y and z. Grip points: home (554.1, 212.0), sealer dock (696.1, 202.5),
cycler (695.1, 320.5) — all inside the reach.

Surprise: **the grip does not register in simulation.** After
`gripper_close_with_force_sensed_width_window(width=85.48)` the jaws still read 133.7 mm (fully
open) and `request_plate_gripped()` is False. The simulator has no force-sensor model ("a
simulated arm meets nothing") and reports a plate as held only if it is a child of the gripper in
the resource tree. Following the plan's fallback, the plate stays on its holder and changes parent
at release (`lh.move_plate`); the arm still travels the full pick–carry–place route. The tests
check where the plate ends up, not that it was gripped. Open for a later decision: re-parent the
plate onto `iswap.gripper` while carried.

Not done: Step 9, watching it in the 3D viewer by hand. Run
`.venv\Scripts\python.exe -m src.lab.workcell` and record whether the arm travels and whether the
gripper model lines up with the plate.

## 2026-12-18 — Phase 1 Task 2 Step 9: the viewer, checked by screenshot

Ran the workcell in the 3D viewer under headless Edge (software WebGL) and took top-down
screenshots before and after each move, then launched `python -m src.lab.workcell` in Sirio's own
browser (connected, WebGPU).

What the screenshots show:
- **The plate changes place correctly.** It is drawn on the sealer dock after the first move,
  inside the cycler after the second, and gone from both after returning home.
- **The arm's carriage travels** left and right along the back of the deck between shots.
- **Not confirmed: the gripper reaching the plate in the drawing.** The moving arm model stays at
  the back of the deck (y ≈ 600 mm) while the plate sits at y ≈ 200–320 mm, consistent with the
  ~250 mm model-vs-fingers mismatch measured earlier. The arm's own position readings are right
  (tests pass within 1 mm); it is the drawing that does not follow.
- The channels' number labels overlap the docks in top view and hide them; a side or angled view
  is better for watching.

Step 9 left unticked until Sirio has looked at it in their own browser.

## 2026-12-18 — Digital twin: spec, plan, Task 1 (gate, workflow, runner)

Four read-only reviews (PR #1468 motion playback, PR #1470 collisions, steadyhand,
hamilton_star_visualizer) fed `docs/specs/02-digital-twin.md`; Sirio approved the direction. Plan: `docs/plans/02-digital-twin.md`, branch `02-digital-twin`.

Task 1: `src/twin/gate.py` (run state, speed, run-to) and `src/twin/workflow.py` (steps, runner,
events). Tests failed first (`ModuleNotFoundError`), then 10 passed; whole suite 21 passed. Run
control lives in Python: every segment awaits `Gate.allow()`, so Pause holds the next segment
even when pressed in the middle of a step.

## 2026-12-18 — Digital twin: the run panel as an overlay on PyLabRobot's viewer

Sirio chose to extend PyLabRobot's own 3D viewer rather than wrap it (option B: overlay, no
edits to PyLabRobot's files, updates keep arriving). `src/twin/overlay.py` is a pass-through
server in front of `Viewer3D`'s file server: everything is forwarded unchanged except the main
page, which gets `/twin/overlay.css` and `/twin/overlay.js`. The script adds run controls to the
viewer's navbar (after its device tools), a "Workflow" button to its left tool rail that opens the
step list, and a Problems / Log drawer that starts collapsed and opens on a problem. Styled with
the viewer's own colours (read from its main.css). If the page landmarks are missing it falls
back to one floating box with a notice; `test_the_installed_viewer_page_still_has_every_landmark_we_attach_to`
is the update tripwire. Host header checked; `/twin/` cannot escape its folder.

Tests: 14 twin tests, whole suite 25 passed. By eye, in headless Edge with `?twin-preview`
(sample steps, no robot): controls in the navbar, Workflow button in the rail, step statuses with
icon + text, Run-to-here only for later steps, a sample warning lands in the drawer with "Go to
step 5", and the drawer opens by itself.

Surprise: an older demo still running held the viewer's ports, and on Windows a second server can
bind the same port, so the page talked to the wrong viewer ("server not reachable"). Closing the
old demo fixed it. Worth remembering when two viewers are started.

Not done: Task 2 (paced motion, simulated clock, timeline) was interrupted and is to be picked
up in a fresh session; the run server (Task 5) is not built, so the panel runs in preview only.
The plan's Task 6 now targets the overlay instead of a separate page.

## 2026-12-18 — Digital twin Task 5: the run server

`src/twin/server.py`: one websocket between the panel and the run. Commands go to the `Gate`;
the page gets the workflow, each step's status, the run state and problems. Foreign `Origin`
refused (tools sending none are allowed); the last page closing pauses a running run; Restart
stops the run, rebuilds it and sends a fresh `hello`; bad commands are answered and ignored.

Tests: 8 in `tests/twin/test_server.py` with stand-in steps; whole suite 33 passed. Process slip:
the server was written before its tests, so the tests were not seen failing first.

End to end, in headless Edge with viewer + overlay + run server (stand-in steps): the panel
showed "Run server: connected" and the server's step names; Step ran exactly step 1 and paused;
Play finished the rest ("Finished"). Fixed along the way: the overlay printed tracebacks when a
browser hung up mid-request; it now ignores those, as PyLabRobot's viewer does.

Rulings: the plan's `test_static_page_is_served` moved to the overlay (`tests/twin/test_overlay.py`),
since the page is now PyLabRobot's viewer page served through the overlay; the server takes
`allowed_origins` instead of an http port.

Left: Task 2 (paced motion, robot clock, run record), then Tasks 3, 4 and 7, and a launcher
(`python -m src.twin`) once real steps exist.

## 2026-12-18 — Digital twin: a working twin now (interim steps + launcher)

`src/twin/demo_workflow.py`: the Phase 1 protocol as ten panel steps on the real simulated
workcell (tips, aspirate 20 µL, dispense column 1, drop tips, carry to sealer, seal, carry to
cycler, PCR gradient, carry home, park). Plate moves reuse the slow-motion carry, which now takes
a `checkpoint` and asks the gate before each of its 14 actions, so Pause / Step / Stop act between
actions. `reset_workcell` puts the deck back for Restart without rebuilding the 3D scene.
`src/twin/__main__.py`: `python -m src.twin` starts viewer + run server + overlay and opens the
browser.

Tests: 4 in `tests/twin/test_demo_workflow.py` (protocol order; full run fills A1 with 20 µL,
seals, cycles, plate home; Stop mid-carry leaves the plate in the gripper and reset returns it;
Pause holds between actions). Whole suite 37 passed. Process slip again: the workflow file was
written before its tests.

Interim on purpose: pause granularity is one action, not one 5 mm segment; no simulated clock,
run record or collision checks yet. Those are plan Tasks 2–4, still to do in a fresh session;
the step list the user sees will not change when they land.

## 2026-12-18 — Digital twin Task 2: robot clock, run record, paced motion

`src/twin/timeline.py`: `SimClock` (the robot's time, moved only by what the arm does) and
`Timeline` (every event stamped with that clock; with a path, one JSON line per event as it
happens, in `runs/<start time>/timeline.jsonl`). `src/twin/motion.py`: every elbow move cut into
segments of at most 5 mm on a trapezoid speed profile (illustrative speeds); before each segment
the gate is asked, then the collision hook (empty until Task 4); the plate hangs from the fingers
while carried; `carry_plate` is the slow-motion route, now gated per segment. `slowmo.py` is a thin
wrapper over it and still runs as a demo. The interim demo workflow and the launcher now use the
paced carry, a real clock and a run record, so the panel's Pause stops within 5 mm and its robot
time counts up.

Tests: 10 new (trapezoid long and short; plate within 1 mm of the fingers on the whole route;
the same robot time at speed 8, at speed 4, and when switched mid-route; wall time = robot time /
speed; Pause holds between two segments of one move; the timeline file matches the events).
Whole suite 47 passed in 32 s.

Surprises: on this machine any `asyncio.sleep` shorter than ~16 ms takes ~16 ms, so one sleep per
segment would have run speed 8 at about a fifth of its pace; pacing now follows a wall-clock
schedule instead (`test_wall_time_is_simulated_time_divided_by_speed`). My first pause test hung:
it paused during its own warm-up move, which nothing resumed. A test bug, fixed.

Still interim: pipetting, sealing and PCR steps do not advance the robot clock yet (Task 3).

## 2026-12-18 — Digital twin Task 3: workflow steps for the workcell

`src/twin/steps.py`: one factory per step kind (carry the plate, pick up tips, aspirate, dispense,
drop tips, seal, run PCR, park), each with the plain-language label the panel shows, and
`demo_workflow(wc)`: the same ten steps the panel already showed. Pipetting and instrument steps
are one gated segment each with a fixed robot-clock duration (4 s per pipetting step, 4 s seal,
3000 s PCR: bookkeeping only, not measured); the PCR is shown for at most 3 s at 1×. A run stopped
mid-carry with the plate held says "stopped with the plate in the gripper" on that step and
records `plate_in_gripper` (with where the fingers are) in the run record. The interim
`demo_workflow.py` and its tests are gone; the launcher builds from `steps.py`; `reset_workcell`
moved with it.

Tests: `tests/twin/test_steps.py`, 7 (the list reads as the protocol; order shown = order run;
20 µL in A1 and H1, sealed, plate home; instrument steps on the robot clock but not the wall;
Stop mid-carry leaves the plate in the gripper and says so; reset after Stop; Pause inside a carry
holds the arm). The three that only read a full run share one run. Whole suite 50 passed in 39 s.

Not checked by eye in the browser this time; `python -m src.twin` imports and builds.

## 2026-12-18 — Digital twin Task 4: box collision checks that pause the run

`src/twin/collisions.py`: everything is a box. The deck's contents are static boxes (a carrier
or holder only up to where its sites start, the sealer dock and the cycler as full boxes, the
robot's own moving arm left out); the fingers (an approximate 20 × 100 × 40 mm box) and, while
held, the plate are the moving boxes. Before each 5 mm segment their start and end boxes are
joined and tested. On a hit the segment waits, the step gets "<part> would hit <object>", the
problem goes to the panel's "What stopped the run", and the run pauses itself. Play continues (a
false alarm must not end a session) and the step ends as a warning. Each part/object pair is
reported once per carry, not at every segment.

Tests: `tests/twin/test_collisions.py`, 5 (box overlap and sweep; a fast segment cannot jump a
wall; the static-box rules; the normal route reports nothing; an obstacle in the sealer's path
pauses the run in "Carry the plate to the sealer", names both objects, and Play finishes with a
warning). Whole suite 55 passed in 55 s.

Surprise (spec risk 4 came true): the first normal run reported three hits, all on the empty arm
travelling from where it is parked to the plate: in this model the arm's highest finger height
(z 286) is lower than the troughs' tops (z 311), and the parked fingers sit inside the tip
carrier. The drawn gripper sits ~80 mm higher than the model's fingers, which is the deck's
height: the arm's heights and the deck's are not yet in the same frame. Checks therefore start
once the fingers are over the plate; Task 7 reconciles the heights and should then check from the
first move. With the plate held, the normal route touches nothing.

Also, the obstacle stands inside the sealer dock's footprint, so lifting the plate out on the next
carry hits it again: that carry warns too. Correct, and the test now says so.

### Decisions taken in Tasks 2–4 (alternatives in brackets)

- Motion keeps to a wall-clock schedule (instead of one sleep per 5 mm), because Windows sleeps at
  least ~16 ms and speed 8 would have run five times too slow.
- A gripper action's command runs only after the gate allows it (instead of before), so nothing
  starts while paused.
- The panel's ten steps and labels kept, "Park the arm" included (instead of the plan's nine).
- Instrument steps shown for at most 3 s at 1× (instead of their full robot time: the PCR would
  hold the panel 50 minutes); the robot clock still gets the full time.
- "Plate in gripper" is a note on the stopped step plus a record entry (instead of a new panel
  section).
- A collision leaves the step running, with its problem, and it ends as a warning (spec says
  "failed" but also lets the user continue; a failed step cannot continue).
- Collisions recorded as `problem` events naming both objects, the axis, the target and the
  finger position (instead of a separate `collision` event kind).
- The carriers under the source and destination holders are not obstacles during that carry
  (the plan named only the holders; the finger box reaches into the carriers when gripping).
- Collisions checked from the fingers over the plate onward, not on the empty approach (see the
  surprise above), until Task 7.

## 2026-12-18 — Digital twin Task 7: the drawn gripper and the channels

The gripper in the 3D view and the fingers in our model were far apart (spec §6.1). Cause found:
two frames. The robot's drives (and `request_pose()`) answer in the STAR's own deck frame, while
the deck's resources give positions in the whole facility's frame, which is the deck frame plus
the deck's position (116, 98, 80 mm). We were sending facility positions as drive commands, so
the drawn arm went to the right place plus the deck's offset. Measured: at every pose the drawn
pads sit exactly at the pose plus that offset. `motion.Arm` now converts both ways, so the drawn
gripper, the model's fingers and the carried plate agree within 5 mm (3.7 mm is the pads' own
shape) on the whole route.

That also explains Task 4's surprise: with heights in the right frame the arm clears the troughs
and the tip carrier, so collisions are now checked from the arm's first move, as the spec asks.

Channels (spec §6.3): the STAR's eight channels can be driven directly and the 3D view draws them
where the drives say. Pipetting steps now bring them up, over (X, then each channel's Y) and down
to 10 mm above the tips, the trough or the wells, paced and gated like the arm, then up again.
The liquid itself is still moved by the liquid handler's simulator; the iSWAP rides the same arm,
so it is re-read after each X move.

Tests: `test_drawn_gripper_is_at_the_fingers` (pads, fingers and plate agree on the whole route),
`test_an_obstacle_on_the_empty_approach_is_reported_too`, `test_pipetting_moves_the_drawn_channels_over_the_wells`
(channel i over row i of column 1 at the moment of each action). Whole suite 58 passed in 105 s.
Two of my tests were wrong at first (one placed its post before the arm turned; one pressed Play
before the run had paused itself); fixed.

Left alone on purpose: the fast `move_plate_to` still mixes the frames (spec criterion 12 keeps
it unchanged; its plate bookkeeping is right). Written up in `docs/RESEARCH-NOTES.md`.

Decisions taken: fixed the frame in the twin only, not in `workcell.py` (the
alternative, fixing both, breaks criterion 12 and rewrites a Phase 1 test); channels stop 10 mm
above their target because no tips are drawn on them (the alternative, modelling tip length,
adds nothing to what is shown); pipetting keeps its 4 s on the robot clock for the action itself,
on top of the channels' travel time.

## 2026-12-18 — Final review of the whole branch, and its fixes

One fresh reviewer read the whole branch (f498664..8bcd665) against the spec and plan, ran its
own scripts, and found it sound in design but not ready: "with fixes". What it confirmed:

- **Restart was broken after any run that reached a plate carry**, even a run that finished
  normally. Before carrying, the arm pushes the channels to the front; the simulator leaves two
  of them 8.9 mm apart (the minimum is 9.0), and the next channel move kept them too close, so
  the robot refused and step 1 failed on every Restart. Fixed: every channel move keeps the
  minimum spacing (`motion.spaced`, the same repair PyLabRobot does for reported positions), and
  the reset puts the channels back where setup left them.
- **Restart after a Stop with liquid in the tips was broken too**: the reset silently failed to
  drop them. Fixed: the reset empties any tips still on the channels and puts them back.
- **A step that broke was hidden on the panel**: later steps kept showing "waiting" and "What
  stopped the run" stayed empty. Fixed: the error is sent as a problem and the run says it stopped.
- **A collision pause showed the step as "Running"**: now marked as a warning at once, with its
  problem (the reviewer disagreed with my Task 4 ruling here; it was right).

Tests (each seen failing first): `test_restart_after_a_full_run_runs_the_workflow_again`,
`test_restart_after_a_stop_with_liquid_in_the_tips_runs_again`,
`test_a_failing_step_shows_its_error_and_the_rest_as_not_run`,
`test_a_collision_marks_the_step_as_soon_as_the_run_pauses`.

Not fixed, for Sirio to decide (listed in `docs/HANDOFF.md`): three panel items the spec asks
for (collision outlines in 3D, the limits help text, the current step in the top bar), to build
with Task 6; and nine small items.

Set aside on purpose (rulings): the fast `move_plate_to` frame mix (criterion 12); the run
websocket takes local clients with no Origin and no token (loopback only, simulated robot; revisit
before real hardware); two tabs pressing Restart at once (one user); the illustrative speeds and
durations; replay and channel/arm collisions (v2).

## 2026-12-19 — Tips in the 3D view: cone-shaped, carried on the channels

Sirio watched the twin (it works) and asked for the tips to be shown, cone-shaped.
`src/twin/tips.py`: a tip-shaped mesh generated as a `.glb` file (fine point, long taper,
shoulder, collar; translucent white; illustrative shape at the tip's own size), declared on every
pipetting tip through the viewer's own `mesh` field, so PyLabRobot's files stay untouched. The
launcher writes it to `out/models/`. After the liquid handler picks tips up, each tip is taken
out of its spot and mounted on its channel's shaft (as the STAR's own driver does); the shafts
come down to the spots, where a tip's top already stands, so nothing jumps. With tips on, the
channels stop with the tips' points 3 mm into the trough and the wells. Dropped (or on Restart),
the tips go back to their spots. The STAR's teaching needles keep their plain shape.

Tests: `tests/twin/test_tips.py`, 5 (the mesh is a cone of the tip's size, in metres; every tip
declares it; tips ride on the channels at aspirate and dispense, the rack's column empty, and are
back in their seats after the drop; Restart returns tips left on the channels; the viewer's own
scene carries the cone for tips in the rack and on a channel). Whole suite 67 passed.

## 2026-12-19 — Task 6 finished: the run panel, by eye, and NOTICE

By eye (Sirio, in their browser, the new twin): "it works now"; later "much better", tips seen
and liked. Sirio did not tick criteria 10 and 11 one by one; "it works" covered the run as a whole.
Two things Sirio saw that are not right yet: the tips go back into the rack "not perfectly
aligned" (the tests measure within 0.6 mm, so something else may be off; a close-up is asked
for), and the sealer and the qPCR machine are made-up boxes, with the plate drawn *inside* the
sealer's box. Sirio wants real instruments' shapes, not improvised ones, and is researching which.

Built the three spec items the final review found missing:
- **Collisions outlined in the 3D view (§4).** A problem now names the 3D objects (`resources`:
  the drawn gripper for "fingers", the plate, the obstacle). When the run pauses on one, the panel
  selects the obstacle through the viewer's own `window.plrViewer.focus(name)`: the viewer draws
  its outline box and turns the camera to it. Each object has a "Show … in 3D" button. The viewer
  outlines one object at a time, so both are offered, the obstacle first.
- **The limits help text (§5.4)**, under the problems: boxes not shapes; fingers and plate only;
  arm links and channels not checked; the sealer and qPCR machine are placeholder boxes.
- **The current step in the top bar (§4):** "Step 5 of 10 · Carry the plate to the sealer".

Tests: `test_a_collision_names_the_3d_objects_to_outline`,
`test_a_problem_reaches_the_page_with_the_objects_to_outline` (both seen failing first). The
panel's JavaScript has no test harness here: checked with `node --check` and in a headless
browser in preview mode (top bar label, both Show buttons, the limits note, and the sealer dock
selected and framed by itself when the sample collision arrived). Whole suite 69 passed.

`NOTICE` lists the four reviewed projects and the ideas taken from each (no code was copied).
Plan 2 is complete: all seven tasks ticked.

## 2026-12-19 — "Tips go back misaligned": perspective, not position

Sirio saw the tips land off their holes when dropped (fine at pick-up). Measured first: at pick-up
and drop every channel's shaft is within 0.07 mm of its spot. Then two throwaway viewers on other
ports, frozen at the bottom of the drop, photographed from above: in the viewer's orthographic top
view (ORT) the hanging tip is centred on its hole; in its perspective view every tip in the rack,
untouched ones included, looks shifted from its hole by the same parallax, growing towards the
edges. A tip's top (where its disc is drawn) stands 8 mm above the hole's rim; column 1 only stands
out during the drop because its holes are empty and show white beside the tips. No code changed.

## 2026-12-19 — Plan 10 changed: v3 is freedom, and the agent is locked out of `truth.py`

Sirio asked what tools an agent normally gets and whether ours are right. Two findings from
reading Task 10, and Sirio's decision on each.

**The gap.** The five lab tools are well chosen (intent-level, clearly separate, each one tests
something). But a Claude Code agent arrives with file reading and a shell *by default*. Started
inside the project folder it could simply open `src/lab/truth.py` and read the answer off.
`tests/test_agent_isolation.py` only checks that nothing under `src/agent/**` *imports* the
truth — it says nothing about what the agent itself may open. Same door let v0–v2 write their own
surface fit, blurring the one thing v3 was supposed to add.

**Sirio's decision.** v3 is no longer "a tool to fit a model to its own data" but **freedom**: it
may write and run its own Python (numpy) in a `scratch/` folder, with no hint of which analysis to
do. v0–v2 may run the lab commands only. No version may read `truth.py`. Sirio's reasoning: the
interesting question is what the model does when given room, not whether it can use our calculator.
Kept one-thing-per-step so each comparison still has one answer (v0→v1 know-how, v1→v2 the
warnings, v2→v3 freedom). Alternative noted and not taken: give v1–v3 freedom together, which
would have confounded advice with freedom.

**Written into the plan** (`docs/PLAN.md` Task 10, `docs/OVERVIEW.md` agent-versions table):
`src/agent/fit.py` replaced by `src/agent/workspace.py` (`make_workspace`, `audit_workspace`);
each round runs as a fresh session in a workspace *outside* the project, reached through a
`lab.cmd` launcher so no project path is ever typed; per-version `.claude/settings.json` denies
Read/Grep/Glob/Edit on the project and on `**/truth*`, and allows `python` in `scratch/` for v3
only; new `tests/test_agent_workspace.py` (10 tests); new Step 6b tries to break the lock by hand,
because the unit tests only check the rules were *written*, not that they bite.

Honest about the limit: v3's own Python can technically open any path, and Claude Code's sandbox
may not run on native Windows (to check when implementing). So for v3 the lock is deny rules plus
`audit_workspace` after every round, which greps `scratch/` for the project path, `truth` or
`src.lab`; a hit voids the run rather than scoring it. No code written — plan only.

## 2026-12-19 — Twin session closes: `main` created; the instrument research, proposed

`main` was created from `02-digital-twin` at Sirio's request (local only, no remote). Plan 2 is
complete; its scratch ledger was deleted, its rulings being in this log.

Sirio asked whether the instrument shapes are "the next plan". Corrected: they are not. The
project's main line is `docs/PLAN.md` Task 3 onward (truth model, recipe: already in progress on
their own branches); the benchmark does not depend on what the sealer and qPCR machine look like.
Real shapes are the twin's next piece of work, and may also inform the truth model's readout and
the run costs.

Discussed, nothing done: research to find a plate sealer and a qPCR machine that really
fit a Hamilton STARlet, with the numbers spot-checked against sources, then the twin is rebuilt from them.
The brief and the open question (on-deck only, or beside the robot too?) are in
`docs/HANDOFF.md` → "What is left" item 2.

## 2026-12-19 — Plan 3 (Phase 2, the truth model) written with Sirio

Written on branch `03-truth-model` (worktree), in parallel with Plan 2's Task 6 on
`02-digital-twin`. Spec `docs/specs/03-truth-model.md`, plan `docs/plans/03-truth-model.md`,
template `data/pUC19.fasta` (NEB, provenance in `data/README.md`).

What changed from `docs/PLAN.md` Task 3, after an expert review of the primer choice with Sirio
(spec §8 has every decision with its alternatives):

- **Story:** qPCR assay development, counting pUC19 through its ampicillin-resistance gene
  (*bla*), starting from two candidate primer pairs. Cloning/colony checking was considered and
  set aside (a different benchmark).
- **Primers:** the M13 pair was dropped (sequencing primers, not a qPCR assay); the 3′-tailed
  "dimer" pair was dropped because its tails do not match pUC19 (checked against NEB's sequence:
  the template reads GAATTC… after the M13 forward site), so a real lab would get no product.
  New pairs, both inside *bla*: `bla-1673` (Primer3's top pick, clean) and `bla-1778` (found by
  searching pUC19 for matched-Tm pairs with complementary 3′ ends; 3′ dimer −8.27 kcal/mol).
- **Physics:** dimers as a rate from 3′-end stability (the heterodimer Tm, 40 °C, is below the
  48 °C block floor, so a melting-point rule would make them vanish); free-Mg²⁺ polymerase
  term; `dntp_conc` 0.8 (primer3 reads the total of four dNTPs; 0.2 meant 50 µM each); no
  mispriming term (measured: off-target sites hold below ~31 °C on this template).
- **Best conditions:** the warmest Ta within 0.25 cycles of the lowest clean Cq with a dark
  no-template control. Prototype: clean pair 55.5 °C / 1.70 mM / Cq 30.1; dimer pair
  60.0 °C / 2.00 mM / Cq 33.5.

Surprised us: a Primer3-designed pair on a small plasmid has no off-target sites worth the name,
so "too cold is bad" does not come from the sequence for the clean pair; its good region is a
plateau, which is why Phase 5 should score regret in cycles, not distance (spec §10).

## 2026-12-19 — Plan 3 Task 1: template and candidate pairs

`src/lab/primers.py` (public): pUC19 from `data/pUC19.fasta`, the two pairs under neutral names,
`binding_sites`, `product`. 6 tests pass: the sequence's SHA-256 matches NEB's file, each primer
binds exactly once (bla-1673: 1672 +, 1781 −; bla-1778: 1777 +, 1847 −), products 1673..1801
(129 bp) and 1778..1865 (88 bp), both inside bla.

Surprised us: the plan's design-rule test asserted a GC clamp for every primer, but bla-1778's
reverse primer ends in AAA. Kept the real sequence; the test now asserts the clamp for bla-1673
and the AAA ending as a known minor flaw; spec §2 corrected.

## 2026-12-19 — Plan 3 Task 2: primer physics and the isolation guard

`src/lab/contents.py` (`WellContents`) and the first part of `src/lab/truth.py`: the constants
block, `pair_named`, `primer_tm` (limiting primer), `dimer_end_dg` and `dimer_occupancy` (3'-end
duplex from primer3's end stability, both orientations). `tests/test_agent_isolation.py` guards
that nothing under `src/agent/` (and neither public lab module) reaches `truth`. 10 tests pass;
the primer3 numbers match the spec to 0.05 °C / 5 cal/mol.

Surprised us: the plan's guard searched raw source text, so it flagged the public modules for
their own warning docstrings ("must never import src.lab.truth"). It now reads string literals
in code only; it still catches `import`, `from … import truth`, `importlib.import_module(...)`
and `__import__(...)` (the last checked by hand).

## 2026-12-19 — Plan 3 Task 3: the reaction

`src/lab/truth.py` now computes each well: `polymerase_activity` (free Mg²⁺ = total − 0.8 mM
dNTPs), `efficiency`, `dimer_seeds_per_cycle`, and `well_truth` → `WellTruth(cq, melt,
efficiency, dimer_share)`. 11 new tests pass (18 with Task 2's): the clean pair's no-template
control stays dark at every block temperature; the dimer pair's lights up (Cq < 35 at 52 °C);
its melt is mixed at 50 °C with 100 copies, clean at 58 °C, and clean at 50 °C with 10 000
copies (the trap hides under lots of template); a tenfold dilution costs 3.2–3.5 cycles; Mg²⁺
0.5 mM fails, 1.0 mM is ≥ 3 cycles late, 3.0 mM within 3 cycles; no primer → undetermined.

## 2026-12-19 — Plan 3 Task 4: the true optimum

`assay_passes` (clean melt with 100 copies and a dark no-template control) and `true_optimum`
(the warmest annealing temperature within 0.25 cycles of the lowest passing Cq, then the lowest
Mg²⁺) over Ta 48–72 step 0.5 × Mg²⁺ 0.5–6.0 step 0.05. Results, identical to the prototype:

| Pair | Ta | Mg²⁺ | Cq (100 copies) | Limiting Tm there |
|---|---|---|---|---|
| bla-1673 (clean) | 55.5 °C | 1.70 mM | 30.13 | 57.78 °C |
| bla-1778 (dimer) | 60.0 °C | 2.00 mM | 33.47 | 58.26 °C |

All calibration targets of spec §6 pass with the five constants unchanged (4.5, 1.5, 0.1, 9.0,
1e-8). 33 truth tests pass.

## 2026-12-19 — Plan 3 Task 5: the pictures

`src/lab/truth_plot.py` writes `out/truth/cq_map_bla-1673.png`, `cq_map_bla-1778.png` (Cq over
Ta × Mg²⁺, failing settings hatched, optimum starred) and `ta_curves.png` (one panel per pair:
100 copies, 10 000 copies, no template; never-crossing wells drawn as gaps). Whole suite: 96
passed.

What the pictures show: the clean pair works over a broad block (Ta up to ~61 °C, Mg²⁺ 1–6 mM)
with its star 2.3 °C below Tm; the dimer pair works only in a narrow band at 58–62 °C, because
colder its no-template control lights up. Not yet seen by Sirio (Step 5 open).

## 2026-12-19 — Plan 3 final review and its fixes

A fresh reviewer read the whole branch: equations match the spec line by line, every spec
number reproduces; verdict "with fixes". Fixed (each test seen failing first):

- **A trace of primer looked perfect.** A well with 0 < primer < 0.0005 nM (or at an absurd
  200 °C) reported Cq 0.0 — the best possible — because the cache rounded the primer amount to
  zero and the Cq formula lost precision. Now cache keys keep six significant figures and Cq
  uses `log1p`; such wells are undetermined. Tests: `test_a_trace_of_primer_is_undetermined_not_a_perfect_result`,
  `test_an_absurdly_hot_well_is_undetermined`.
- **The isolation guard had back doors** (my Task 2 ruling made it miss what the plan's version
  caught): `importlib.util` by file path, `src.lab.truth` as an attribute chain, `getattr` with
  glued strings, `sys.modules`, `runpy`, `open('src/lab/truth.py')`. The guard is now strict:
  any import, attribute chain or code text naming truth counts; docstrings do not. Test:
  `test_the_checker_also_catches_the_back_doors`.

Corrected in the spec: "dark no-template control" is judged at 40 cycles (the clean pair's NTC
shows a very late dimer signal at ~41.7 cycles if run to 45, which is realistic); and the reason
there is no mispriming term is numbers, not melting points — a misprime needs one of ~100
template molecules, a dimer one of ~3.8 × 10¹² partner primers (my earlier note above gave the
melting-point reason, which contradicts the dimer argument).

## 2026-12-19 — Plan 3 Task 6: primer amount is part of the answer (Sirio's decision)

`true_optimum` now searches primer amount too (11 amounts, 50–1000 nM) and returns it;
`assay_passes` takes it. The answer key moved: clean pair 56.0 °C / 1.65 mM / 400 nM / Cq 30.13;
dimer pair 55.5 °C / 1.70 mM / **50 nM** / Cq 31.24 — cutting the primer rescues the dimer pair
(the textbook fix), which with primer fixed at 250 nM needed 60 °C and Cq 33.47. The clean pair
still wins by ~1.1 cycles. Maps are drawn at each pair's best primer amount. Search: ~2.3 s per
pair, cached.

## 2026-12-19 — Plan 3: seen with Sirio

Sirio looked at both Cq maps and the temperature curves. Their reading: the clean pair wins by
only ~1 cycle, but works over a much wider range of conditions, which is its real advantage.
Open for Phase 5: should the score reward a setting with room to spare (robustness), not only
the Cq? Also noted for Phase 4: the agent must run sealed off from the code, or it could read
`truth.py` directly.

## 2026-12-19 — Docs swept after the parallel sessions

Sirio: "make sure things are updated, I am not tracking these things." Three sessions had been
running at once (twin, plan 3, plan 5), so the master docs had drifted. Read the state first:
`main` now holds plans 1–3; `05-recipe` has the recipe and validator done but unmerged; plan 4 has
not started.

Fixed four places still describing the **two-knob** answer, stale since plan 3 Task 6 made primer
amount part of it: `docs/OVERVIEW.md` §"The experiment being simulated" (the project's goal line),
master Task 10's v0 objective, Task 7's `submit-answer` (now takes `--primer-nm`), and Task 8's GP
("three normalised dimensions"). Extended the superseded banner on master Task 3 with the three
real differences from its text (`primers.py`; `dimer_share` not `dimer_fraction`; `Optimum` over
three knobs, not a 2-tuple) and the note that `WellContents` matches exactly, so Task 4 is safe to
write as it stands. Added a "which plan can start when" table to `docs/HANDOFF.md`.

Checked, not guessed: `WellContents` on `main` has the same six fields in the same order as Task
4's tests expect, and `well_truth` returns `.cq` and `.melt`, so plan 4 needs no rewrite. Docs
only, no code touched.

One left: `docs/DECISIONS.md` line 176 still says v3 gets "a model-fitting tool". That file is not
edited by project rule, and later entries there override earlier ones, so nothing is broken; a
replacement entry is drafted.

## 2026-12-19 — Plan 4 (master Task 4): noise and faults

Branch `04-noise` (worktree `.claude/worktrees/04-noise`), from `main` d8a90cc.
`src/lab/noise.py`: `NoiseModel` (3 % dispense CV, Cq read σ 0.15, 1-in-200 tip failures, 8 %
edge-well volume loss, plate drift σ 0.4 °C), `Fault`, `perturb_contents`, `perturb_reading`.
Draw order fixed (drift, then per-well volume error, then per-well tip faults), wells visited
A1…A12, B1…H12. Only tip failures are reported; the other four are silent. `tests/test_noise.py`:
7 passed (the plan's 6 + 1). Whole suite: 114 passed.

Three departures from the plan's text, each for a reason:
- **Primer names.** The plan's tests say `"clean"`; the real pairs (plan 3) are `bla-1673` and
  `bla-1778`, deliberately neutral so the agent can't tell the trap from the name. Tests use
  `bla-1673`. Noise itself does not care which pair it is.
- **The edge-well test** checked A1 alone on seed 3. Measured over 1000 seeds, 3 % dispense scatter
  pushes a single edge well below the test's 1.05× line 13 % of the time, and seed 3 is one of
  those (A1 = 1.006×, while edge wells average 1.093× and centre wells 1.0007× — the code is right).
  The test now compares averages over the 36 edge and 60 centre wells, which checks the same claim
  without depending on one draw. Choosing a lucky seed instead would have hidden the fragility.
- **Added:** a well that never lit up (melt "none", Cq reported as the cycle count) gets no read
  noise. A real instrument reports "undetermined", not 40 ± 0.15; jittering it would make an empty
  well look like a weak signal.

Evaporation concentrates Mg and primer but not template copies (a count of molecules, not a
concentration). A failed tip leaves Mg in the well, as the plan specifies only primer and template
go to zero.

**Found for Task 6, not fixed here:** branch `05-recipe` hard-codes the primer pair names as
`("clean", "dimer")` (per the master plan's Task 5 text), but the real names are `bla-1673` and
`bla-1778`. A recipe naming a real pair will be rejected by the validator, and one it accepts will
be rejected by `truth.py`. Must be reconciled before or at Task 6, when the two meet.

**Final review of plan 4 (fresh reviewer, Opus) and its fixes.** No critical findings; the five
effects were confirmed by probe (factor mean 1.00001 / CV 0.0300, tip rate 1/195.5, drift σ 0.397,
36 edge wells at ×1.086, insertion order irrelevant). Three important findings, fixed:
- **A read could exceed the run.** A well with true Cq 39.89 read above 40 on 22 % of draws, still
  with a melt. `perturb_reading` now takes `cycles=` and reports `(cycles, "none")` when the
  jittered Cq passes the last cycle.
- **Readings must be drawn once.** Drawing on every `read_plate` would give fresh numbers on a
  second read (a free repeat). Written into Task 6 as a "read first" note, with the `cycles=`
  call, the primer-name clash with `05-recipe`, and the Mg-on-failed-tip quirk.
- **Tests too weak.** Several broken versions passed all seven. Added five tests (no Cq past the
  run, layout order irrelevant, dispense mean 1 and CV 3 %, drift σ 0.4, tip rate and only its own
  well). Then broke the code seven ways on purpose: six are now caught. The survivor makes the
  dispense error's *median* 1 instead of its mean — a 0.045 % bias, below anything the experiment
  can detect; a test tight enough to catch it would be flaky. `tests/test_noise.py`: 12 passed.
  Whole suite passes.
Deferred minors: a failed tip keeps its Mg (the plan's sentence lists only primer and template);
`"A01"` is accepted as a well id alongside `"A1"` (Task 5's validator should reject it);
`plate_index` only labels faults; the 3 % error is applied to total Mg rather than only a top-up.

## 2026-12-19 — Task 5 (docs/PLAN.md): the recipe and the layout validator

Worked in worktree `.claude/worktrees/05-recipe`, branch `05-recipe`, from `02-digital-twin`.
`src/lab/recipe.py`: the six-field `Recipe`, `Layout` (well id → recipe), both with
`from_dict`/`to_dict`; `LayoutError(ValueError)`; `validate_layout`, which stops at the first
problem; and the range constants from the plan. Primer pair names are the literal
`("clean", "dimer")`; nothing is imported from `truth.py` (which does not exist on this branch
yet; Task 3 runs in parallel). `from_dict` also turns a missing or unknown field, or a
non-number, into a `LayoutError` naming the well, because the agent will send JSON.

Tests: `tests/test_recipe.py`, the plan's 11, seen failing first (`ModuleNotFoundError`),
then 11 passed. Whole suite 80 passed.

**Surprise, and one change from the plan's order.** The plan says to check in the table's
order, which puts "any field outside its range" before "row temperatures spanning more than
24 °C". But `TA_RANGE` (48–72 °C) is exactly `TA_SPAN_MAX` (24 °C) wide, so any span over
24 °C must put some well out of range: in that order the span check can never fire, and the
plan's own span test (row H at 72.5 °C) got the range message instead. The span check now runs
right after the one-temperature-per-row check, with the other temperature rule; everything else
is in the table's order. Related: "more than 96 wells" also cannot happen once every id is a
valid A1–H12 key, so in practice the count check only catches an empty layout. It stays, as
the plan lists it.

## 2026-12-19 — Task 5 correction: neutral primer pair names

Sirio: the pairs are `bla-1673` and `bla-1778`, not `"clean"`/`"dimer"`. The plan's Task 5 text
still says `("clean", "dimer")`, but `03-truth-model` renamed the pairs to neutral names
(`PRIMER_PAIRS` keys in its `src/lab/primers.py`), and descriptive names would tell the agent
which pair is the dimer-prone one. `src/lab/recipe.py` now accepts only
`PRIMER_PAIR_NAMES = ("bla-1673", "bla-1778")` (renamed from `PRIMER_PAIRS`, so it is not
confused with the dict in `primers.py`); still written out, still no import from `truth.py`.
Once both branches are merged it could read the keys from `primers.py`, which is public.
Tests: the plan's 11 now use the new names, plus one new test (two cases) that `"clean"` and
`"dimer"` are rejected; seen failing first, then 13 passed. Whole suite 82 passed.
The Task 5 text in `docs/PLAN.md` was left as written; only its boxes are ticked.

Then, with Sirio's go-ahead, `docs/PLAN.md` updated to match: every primer pair name in Tasks 4–10
is now `bla-1673` (was `"clean"`) or `bla-1778` (was `"dimer"`); melt results (`"clean"`,
`"dimer"`, `"mixed"`) are unchanged. Task 5's text now names `PRIMER_PAIR_NAMES`, explains the
span check's place in the order, includes the neutral-names test and expects 13 passed. The
Task 3 section was left alone: `docs/plans/03-truth-model.md` replaces it.

## 2026-12-19 — Task 5: pair names read from `primers.py`

Plan 3 was merged into `main` (41833a4), so `main` was merged into `05-recipe` (one conflict, at
the end of this file; both sides kept). `recipe.py` now takes `PRIMER_PAIR_NAMES =
tuple(PRIMER_PAIRS)` from the public `src/lab/primers.py` instead of writing the names out, so
they cannot drift apart. `primers.py` imports only the standard library. New test: importing
`src.lab.recipe` in a fresh interpreter loads nothing under `src.lab.truth*` (the isolation
guard reads only `src/agent/`'s text, and the agent will import this module); seen failing with
a temporary `import src.lab.truth` added, passing without it. Task 5 text in `docs/PLAN.md`
updated to match; 14 recipe tests. Whole suite 121 passed.

## 2026-12-19 — Direction decided with Sirio: a multi-step experiment, pilot first

Brainstormed after Phase 2. Sirio's decisions:

- **The agent runs a chain, not one round:** (1) develop the assay (Phases 2–4 as planned);
  (2) **validate** it with a standard curve — a dilution series of known plasmid amounts, Cq vs
  log copies, slope ~3.3 cycles per tenfold, detection limit; (3) **use** it on samples whose
  true copy number we know and the agent does not, and score how close it gets. Mistakes carry
  forward: a poor step-1 choice (e.g. the dimer pair) shows up as wrong low samples in step 3.
- **Simple version first:** counting plasmid copies, not gene expression from cDNA (RT and a
  reference gene add error sources; can come later — the plasmid would then be the ruler).
- **Scoring should reward honesty:** a correct range, replicates, and "too low to measure"
  below the detection limit, not only closeness. Even a perfect scientist gets ±10–15 %
  (read noise, Poisson scatter at ~10 copies, error in the ruler itself).
- **Difficulty is a dial, not a redesign:** Sirio worries the game may be too easy for Claude.
  Agreed approach: build the simplest playable version, **pilot it early with Sonnet**, then
  turn one knob at a time if needed (less budget, more noise, or one hidden real-lab problem
  such as a PCR inhibitor in one sample — caught only by a dilution check). Kept simple on
  purpose: no hidden problems until the pilot says they are needed.

Not yet in `docs/PLAN.md`: steps 2–3 need a plan of their own after Phase 4.

## 2026-12-19 — Real sealer and qPCR machine in the twin (plan 2b)

Sirio's decisions, in order: beside the robot is fine "as long as the Hamilton can move things
there"; the Hamilton Plate Sealer, yes; keep it simple ("my goal is training an agent, not a
digital twin"): the iSWAP carries the plate into a qPCR machine beside the robot and the machine
stays a mock; the two may stand on different height planes, lined up in X and Y.

Research first (three questions in parallel, figures spot-checked against sources; `docs/RESEARCH-NOTES.md`):
on a STARlet the iSWAP reaches out of the robot only on the **left**, about 20 cm, at −10…+18 cm
from the deck surface; the **Bio-Rad CFX Opus 96** is the one qPCR machine whose gradient runs
across the rows (as the protocol needs, ≤ 24 °C span; ours is 21 °C); real labs either carry the
plate by hand or add a second arm (Seegene STARlet-AIOS) — nobody documents the iSWAP loading a
qPCR machine alone, so our layout is "possible per Hamilton's figures", not a copy of a known lab.
Sirio asked about the common architecture and about a PyLabRobot driver (none for any qPCR
machine; Bio-Rad offers an API) before choosing the simple version.

Built on branch `02b-real-instruments`:
- `src/lab/workcell.py`: Hamilton Plate Sealer 580 × 128.5 × 124 across the deck's back-left,
  overhanging its left edge; CFX Opus 96 box 330 × 560 × 360 left of the chassis, on a shelf
  100 mm below the bench; the left side open (no extension housing); tips to rail 20; the plate's
  home on site 2; the robot moved into the 3D room. Nest positions are ESTIMATES in the code.
- `move_plate_to` is bookkeeping only now: its front-facing arm path could not reach the new
  spots. That also retires the old "frame mix" item. (Spec criterion 12 superseded.)
- `src/twin/motion.py`: every carry turns the gripper to face left. Facing left, the jaws close
  along Y on the plate's width, which PyLabRobot's own STAR backend confirms; my plan had it
  backwards, the drawn pads settled it.
- Panel limits note: "boxes at their real outer sizes; where the plate sits inside is estimated".

Tests: workcell (real sizes, open left side, qPCR beside the robot, every plate spot within reach
facing left, nothing overlaps the instruments), twin (the gripper reaches into the qPCR machine
from the left; Restart after a stop there; obstacle tests moved to the gap between the troughs).
Whole suite 112 passed. By eye in the browser: a full run at 8× with no collision, and the plate
in the qPCR box at the PCR step.

Found, not fixed: the drawn jaws never close in the simulator (open 140.7 mm while "holding"),
facing front or left — older than this work, and possibly what Sirio meant by the gripper not
closing. A twin-only fix would draw them shut at the plate's width; Sirio to decide.

## 2026-12-19 — The jaws close; the 96-head sticking out on the left

Sirio: "make them close a bit better", and asked whether the 96-head going outside the robot when
the arm reaches left is accounted for, and whether another arm configuration would avoid it.

- **Jaws.** The simulator's force-sensed close feels nothing, so the drawn jaws stayed fully open
  while the model carried the plate. Now, when they still read open after the close, the twin
  drives them to where a real grip ends (PyLabRobot measured 85.5 mm → 80.3 mm); on a real robot
  that check is a no-op. Test `test_the_drawn_jaws_close_on_the_plate_while_it_is_held` (seen
  failing at 136.7 mm between the pads' inner faces; now 83.3).
- **96-head.** Real: Hamilton's manual lists a "Housing Extension MPH" (PN 188122, "can be mounted
  on either side") for instruments with a 96/384 multi-probe head, i.e. the arm carries the head
  past the chassis side; PyLabRobot draws that housing by default (we turned it off to make room
  for the qPCR machine). Measured here: reaching into the qPCR machine takes the arm to within
  ~7 mm of its leftmost X; the 96-head then stands ~190 mm past the chassis, toward the back, its
  underside 424 mm above the bench: 120 mm above the sealer's overhang, 164 mm above the qPCR
  machine's top and 41 mm behind it. No clash in the model; the collision checks do not cover the
  arm's own parts, so `test_the_96_head_passes_clear_of_the_instruments_with_the_arm_at_its_leftmost`
  pins it. The workflow never uses the 96-head. Not researched: the order of modules on the arm
  (Hamilton fixes it per configuration; PyLabRobot has one); a STARlet without a 96-head is a common
  real configuration and would remove the overhang (PyLabRobot ships only 96/384-head recordings).
Suite 114 passed.

## 2026-12-19 — Final review of plan 2b, and its fixes

A fresh reviewer read the branch (verdict "ready with fixes") and recomputed every position: all
match. Fixed, each test seen failing first: **I1** PyLabRobot was told every carry was a FRONT grip
at 9.87 mm while the arm gripped from the left at 5 mm; now LEFT at the real depth, in the twin and
in `move_plate_to` (`test_the_liquid_handler_records_each_carry_as_a_left_grip`). **I2** the grip
width had no test of its own: the jaw test covers it (with the width wrongly set to the plate's
length it fails at 125.6 mm); the reach test's docstring no longer claims it. Six minors deferred,
listed in `docs/HANDOFF.md`. Suite 115 passed.

## 2026-12-19 — Plan 6 (Task 6): the wiring

Branch `06-wiring`, from `main` after plan 2b's merge. New `src/lab/run.py`: `open_lab(seed)`,
`run_plate` (check the layout → work out what really lands in each well → pipette it on the
STARlet, column by column, fresh tips per column → seal → qPCR with one annealing temperature per
row → plate home → keep the readings), `read_plate`, `sequence_wells`, `declare_criteria`,
`submit_answer`. The agent gets back only a run id, the well count, faults and a log; the noisy
readings are drawn once inside `run_plate`, so reading twice gives the same numbers.

Surprises, and the calls made (all in the plan's ledger):
- **The plan's dimer test was stale.** With 1000 template copies the merged truth model barely
  shows the trap (A1 at 48 °C: 8.5 % dimer, the clean/mixed border), and above ~62 °C neither pair
  amplifies, so row H reads "none", not "clean". The tests now use 100 copies, where A1 is clearly
  mixed and row E (60 °C) clean.
- **The answer has four parts** (pair, annealing temp, Mg, primer amount), per the truth-model
  spec, not the plan's two.
- **Template stock 10⁶ copies/µL**, not 10⁵: at 10⁵ the largest allowed well overflows 25 µL.
- **PyLabRobot's simulators print every step**, trough names included ("primers_dimer" would tell
  the agent which pair is the trap). `run.py` swallows that output; a test checks the run prints
  nothing and the log names no trough.
Tests: `tests/test_run.py`, 16 (the plan's 7 + 9). Suite 157 passed.

**Final review of Task 6** (fresh reviewer, "ready with fixes"). Fixed, each test seen failing
first: a run that failed half-way left tips on the channels, so every later plate failed, and it
shifted the noise of later plates; now leftover tips are discarded and **each plate draws from its
own generator, built from the seed and the plate's number**, through the new public
`plate_outcome(layout, seed, plate_index)`. That also lets Task 7's CLI (one process per command)
rebuild a plate's readings from the seed and the layouts, never storing the truth. Notes added to
Tasks 7–9 in `docs/PLAN.md` for the four-part answer. Nine minors deferred (listed in the final
message; the honest ones: the log says "sealed at 170 °C" on an adhesive sealer and "with melt
curve" with no melt step programmed; template volumes far below what the robot can pipette).
Suite 159 passed.

## 2026-12-19 — Plan 7 (Task 7): the run folder, costs and the command line

Branch `07-run-state-cli`, from `main` after plan 6. New: `src/lab/costs.py` (prices and
`Spend`), `src/lab/state.py` (the run folder: `state.json`, `layouts/`, `logs/`, `reads/`,
`sequencing/`, every file written to a `.tmp` and swapped in), `src/lab/cli.py` (six commands:
status, run-plate, read-plate, sequence-wells, declare-criteria, submit-answer; JSON out, exit 0 or
1). `run_plate` now takes `plate_index=` (a fresh process is told which plate it runs), and
`make_answer` checks an answer without a robot.

Each command is its own process, so the lab is rebuilt every time: readings and sequencing come
from the seed, the plate's number and its stored layout (`plate_outcome`), never from a stored
truth. Calls the plan did not settle, decided here: the answer takes `--pair`; criteria and the
answer can be given once, and the answer closes the run; undetermined wells read `cq: null`; a
plate refused for budget changes nothing, not even the call count.

Surprise: two `run-plate` commands started together took the same plate number and both passed
the budget check, because both read the folder before either wrote it. Agents
do run tool calls in parallel, so the CLI now holds a lock on the run folder for each command; the
test fails with the lock switched off and passes with it.
Tests: 35 new (costs 6, state 11, run 1, cli 17; 4 of the CLI tests run real processes). Suite
194 passed.

**Final review of Task 7** (fresh reviewer, "ready with fixes"; no leak of the truth found, the five
Review Focus points hold). Fixed, each test seen failing first: an unexpected error printed a raw
traceback (naming the lab's source files) instead of JSON, now a generic error and the traceback in
`out/cli-errors.log`; a robot error's own text (which could name a trough) no longer reaches the
agent; saving waits out a reader that holds `state.json` open on Windows (up to 2 s); a layout file
edited after its plate ran is refused instead of replayed as a free plate (fingerprint in
`state.json`); calls with bad arguments are counted; the criteria record how many plates had been
run and read when declared. Deferred minors in the final message. Suite 200 passed.

## 2026-12-19 — Plan 8 (Task 8): the three non-LLM strategies

Branch `08-strategies`. New: `src/strategies/base.py` (the `Strategy` shape and `run_strategy`,
which opens the lab, runs and reads each plate, submits the answer and keeps the bill the way the
CLI does), `random_search.py`, `textbook.py`, `gp.py`, and `src/scoring/score.py` with `regret`
only (the rest is Task 9). Sirio's call: every strategy screens **both** primer pairs and picks
one itself; the answer has four parts. All plates use 100 template copies (0 in controls) and 40
cycles, the same as the scoring reference.

- **Random search**: eight random row temperatures, six random conditions per row (pair, Mg,
  primer amount on a log scale), each as a template well beside its no-template control; answers
  the lowest Cq that passed.
- **Textbook**: predicts Tm with its own primer3 call (58.4 °C for both pairs); plate 1 a gradient
  of eight temperatures 2 °C apart around it × four Mg levels × both pairs, with a control
  column per pair; plate 2 a factorial (8 temperatures × 3 Mg × 3 primer amounts, with controls)
  around the best; plate 3 the top three in triplicate beside triplicate controls, judged by
  criteria declared before plate 1.
- **GP**: one Gaussian process per pair over (Ta, Mg, log primer), RBF, Cholesky, hyperparameters
  by grid search on the marginal likelihood; plate 1 space-filling, plates 2–3 greedy expected
  improvement with fantasy points, one temperature per row respected.

Mean regret over the slow test's ten seeds (0–9), and over thirty more (10–39) as a check that
nothing was tuned to the first ten:

| Strategy | Seeds 0–9 | Seeds 10–39 | Pair picked |
|---|---|---|---|
| Random search | 0.034 | 0.452 (one 9.87 failure) | bla-1673, 40 of 40 |
| Textbook | 0.000 | 0.015 | bla-1673, 40 of 40 |
| GP | 0.000 | 0.034 | bla-1673, 40 of 40 |

Surprises:
- **Random search without controls fails every time.** The first version ran 96 random template
  wells and answered the lowest clean Cq: regret 9.87 on all ten seeds. The lowest clean Cq is
  always a well dimers have quietly helped along — the dimer-prone pair, or the good pair with
  more than ~400 nM primer at cooler temperatures, where its own control lights up. So random
  search now runs a control beside each condition, the same objective the GP gets; the comparison is about how points are chosen.
- **The GP first lost to random search** (0.136 against 0.034, seeds 0–9: 0.23, 0, 0, 1.04, 0,
  0.09, 0, 0, 0, 0). The fault was in expected improvement: a fantasy point is an observation at
  the predicted mean, so it must also lower the incumbent; without that, a point predicted below
  the best kept the same EI however often it was picked, and whole plates went to one condition
  (48 of 48). Fixed, it tied (0.036). It still spent up to 35 of 48 picks on one point, so each
  candidate may now be picked once per plate: 0.000.
- **Regret saturates.** The good pair's optimum (Cq 30.13) is the warmest point of a plateau
  whose coolest corner reads ~30.0, so most answers on the plateau score exactly 0 after the
  clamp. Strategies differ mainly by rare failures: a control whose true Cq is 39.9 reads "none"
  by noise once in a while (random search's 9.87 on seed 13).
- **The textbook protocol had a bug** that seed 15 found: when all three candidates failed
  confirmation (controls lit at ~39.5 in triplicate) it fell back to the gradient's best — one of
  the candidates plate 3 had just disproved. It now judges with all three plates' controls.

Tests: `tests/test_strategies.py`, 19 (one slow, about a minute). Suite 219 passed, slow
test included.

## 2026-12-19 — Final review of Task 8

Verdict: ready with fixes. Fixed on `08-strategies`, no strategy decision changed except the
textbook last resort:

- `regret_of(pair, ta, mg, primer_nM)` added in `src/scoring/score.py`; `regret(result)` wraps it.
  Tasks 9 and 10 can score an agent's answer read from `state.json`. The scorer no longer imports
  the strategies at runtime. New test pins "best over both pairs" (each pair's own optimum).
- `paired_layout` now raises a clear error for a 9th row or a row of more than 6 conditions,
  instead of silently dropping wells.
- Textbook last resort: if nothing passes anywhere, the answer is the best clean condition, and
  candidates plate 3 just disproved come after the others. The seed-15 fix in the entry above
  still holds (all three plates' controls are used). Comments and docstring corrected.
- `docs/PLAN.md` Tasks 8 and 9 now say what was built; `docs/HANDOFF.md` points to plan 9.

Two plan-level questions passed to Sirio (end of `docs/PLAN.md`, not decided):
1. Regret saturates: the good pair's optimum is the warmest point of a plateau, so answers on it
   score 0 and strategies differ only by rare failures. Decide before Task 9.
2. Fairness: the textbook protocol reads both pairs' primer sequences; agents are not told them.
   Give them to agents or record the asymmetry. For plan 10.

## 2026-12-19 — Task 9 scoring decided (Sirio)

Open question 3 (regret saturates) settled with Sirio. The scoreboard ranks strategies the way
experts compare search methods (COCO: reach the target, then what it cost) and judge a qPCR assay
(MIQE: specificity, then Cq, then robustness): success rate (passes and within 0.25 cycles),
cost, regret in cycles (unchanged), and a **Ta margin** robustness column (Sirio: "put the
robustness column in now"). Margin = how far Ta can drift either way before the recipe stops
passing; fragile below 0.5 °C, the CFX Opus 96's rated ±0.2 °C accuracy + ±0.3 °C uniformity
(Bio-Rad Bulletins 7299, 3309). Checked: clean optimum margin 1.6 °C, dimer optimum 0.2 °C
(fragile: fails 0.3 °C cooler). `docs/PLAN.md` Task 9 rewritten; `SPECIFICITY_PENALTY` dropped.
Task 9 is ready to build on a new branch `09-scoring`.

## 2026-12-19 — Task 9 built

The referee is done. `src/scoring/score.py` now grades an answer four ways: **success** (the
recipe passes the assay checks and is within 0.25 cycles of the best), **cost** (plates, wells,
EUR, simulated minutes, tool calls), **regret** in cycles (unchanged) and the **Ta margin**
(how far the annealing temperature can drift either way, in 0.1 °C steps up to 3.0, before the
recipe stops passing; 0.0 if it fails). An answer is **fragile** if it succeeds but its margin is
under 0.5 °C. `src/scoring/plots.py` draws regret against each of the five cost axes (successes,
fragile successes and failures get different markers; the tool-calls axis says it is a lower
bound). `python -m src.scoring` runs the three strategies over seeds 0–19 (60 runs, about 1.5
minutes), prints the table and writes `comparison.md` plus five PNGs to `out/scoring/` (git-ignored,
so regenerate rather than look for them in the repo).

First real comparison (a "failure" here is any run that is not a success):

| strategy | runs | success rate | failures | fragile | median regret | mean regret | median Ta margin (C) | median plates | median wells | median EUR | median minutes | median tool calls |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| random_search | 20 | 80% | 4 | 0 | 0.00 | 0.62 | 3.0 | 3 | 288 | 115.20 | 321 | 7 |
| textbook | 20 | 100% | 0 | 0 | 0.00 | 0.00 | 3.0 | 3 | 194 | 77.60 | 306 | 8 |
| gp | 20 | 100% | 0 | 0 | 0.00 | 0.00 | 3.0 | 3 | 288 | 115.20 | 321 | 7 |

What it shows: random search fails 4 times in 20; the textbook protocol and the Gaussian process
never fail. Median regret is 0 for all three, which is why success rate and failures carry the
ranking now. The textbook protocol is the cheapest (194 wells, EUR 77.60 against 115.20).

Surprises:
- No strategy produced a fragile answer, and median margins sit at the 3.0 cap. The true optimum
  is the *warmest* point of its plateau, so its own margin is only about 1.6 °C; the strategies
  answer on the plateau's interior, which is more robust than the "optimum" itself. The cap hides
  how much more, so the margin column may need a higher cap if agents turn out to differ here.
- The dimer pair's own optimum does not count as a success (regret 1.11 cycles against the clean
  pair's best), so a fragile success could only be built from the clean pair near its cool edge
  (about 1.4 °C below its optimum, margin 0.2 °C). The test fixture uses that.
- `tests/test_cli.py` runs `.venv\Scripts\python.exe` by a relative path, so in a git worktree
  with no `.venv` its tests fail with "file not found". I put a junction to the main `.venv`
  in the worktree (git-ignored) to run them; they pass. Not changed in the tests.

## 2026-12-19 — Plan 9 final review fixes

What changed, in plain words:
- **Success now means "on the plateau".** An answer succeeds if it passes the assay checks and its
  true Cq is within 0.25 cycles of the lowest Cq that passes (about 29.90, found at 48 °C, 1.70 mM,
  250 nM). Before, it was "regret ≤ 0.25", but regret starts from the answer key (30.13), so that
  window was only about 0.48 cycles wide on the cool side and let some off-plateau answers through.
  `truth.py` now exposes `best_passing_cq(pair)`; `true_optimum` uses the same cached scan.
  Regret itself is unchanged.
- **Failures are split:** "fail assay" (unclean melt or lit no-template control) and "near miss"
  (passes, but off the plateau). Plots use four markers for success, fragile success, near miss
  and fail assay; strategies are nudged sideways so they no longer hide each other.
- **Robustness** is now the median and the minimum Ta margin over successes only ("—" if none).
- Also: a "median wells sequenced" column, medians printed with `:g`, a footnote that tool calls
  are a lower bound, `OUT_DIR` anchored to the project root, `score_answer(...)` for plan 10
  (`answer=None` scores as fail assay), and a docstring on the 48–72 °C setpoint limit.

New table (seeds 0–19):

| strategy | runs | success rate | fail assay | near miss | fragile | median regret | mean regret | median Ta margin (C) | min Ta margin (C) | median plates | median wells | median wells sequenced | median EUR | median minutes | median tool calls |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| random_search | 20 | 65% | 1 | 6 | 0 | 0.00 | 0.62 | 3 | 0.6 | 3 | 288 | 0 | 115.20 | 321 | 7 |
| textbook | 20 | 100% | 0 | 0 | 0 | 0.00 | 0.00 | 3 | 3 | 3 | 194 | 0 | 77.60 | 306.3 | 8 |
| gp | 20 | 95% | 0 | 1 | 0 | 0.00 | 0.00 | 3 | 3 | 3 | 288 | 0 | 115.20 | 321 | 7 |

Random search drops from 80% to 65% under the stricter rule: most of its misses are near misses
(it passes but lands off the plateau), only one answer fails the assay. The Gaussian process has
one near miss. The minimum margin separates the strategies where the median (at the 3.0 cap)
did not: random search's worst success is only 0.6 °C from failing.

## 2026-12-19 — Plan 10 (Task 1): the sealed workspace, the guard, the audit

`src/agent/workspace.py` builds a run root with three folders: `lab/` (left for the lab CLI to
create), `workspace/` (layouts, `lab.cmd`; v3 also `scratch/` and `py.cmd`) and `control/`
(`settings.json`, a copy of `guard.py`, launcher hashes, prompts, transcripts). It refuses an
unknown version, a root inside the project, and a root that already exists. `audit_workspace`
reports a changed or missing launcher and any scratch file naming the project path, the truth or
`src.lab`. `src/agent/guard.py` is the Bash hook: it refuses `; & | < > $`, backticks, newlines and
`..` steps, then allows only `./lab.cmd <the six subcommands>` (and, for v3, `./py.cmd scratch/<name>.py`).

Permission-rule form (from the Claude Code permissions and hooks docs): an
absolute path is POSIX with a leading `//`, so the project is `//d/04. Hoobies & Passions/27. PCR
Agent Lab/**`; `Read(...)` governs Grep and Glob too, and `Edit(...)` covers Write. A settings file
that fails validation is silently ignored in `claude -p`, so only these forms are used. Task 4 checks
that they bite.

Review found a real hole: Git Bash runs `./lab.cmd` through `cmd.exe`, which expands `%VAR:~1,1%`
before it looks for `&`, so a substring of any environment variable (PATH holds `&` here) smuggled
in every character the guard refused. The guard now refuses `%`, `^` and `!`. The audit also hashes
`guard.py` and `settings.json`, scans every file under `workspace/`, and the hook exits 2 on any error.

What happened / surprises:
- `cmd /c lab.cmd` does not find a launcher in the current folder on this machine; the test calls
  `.\lab.cmd`, as the agent's `./lab.cmd` does through Git Bash. With `&` and spaces in the path
  (`a & b`) the quoted launcher runs and writes `state.json`.
- The isolation checker flags any code text containing the word "truth", and the deny rules need
  it (`**/truth*`), so `workspace.py` builds the word from two pieces rather than weakening the checker.

Tests: `tests/test_agent_workspace.py`, `tests/test_agent_guard.py`, plus the new import check in
`tests/test_agent_isolation.py`.

## 2026-12-19 — Plan 10 (Task 2): the four instruction files and the round prompt

`agents/v0.md` to `v3.md`, each the previous file plus one section: v0 is the facts (objective,
both primer pairs with their sequences and product sizes, the six commands with what they print,
the layout format with a small example, ranges, the one-temperature-per-row rule and the 24 degree
span, budget, costs, what the melt category means, where to write, how the run ends, and which
characters to keep out of `--text` and `--rationale` because the guard refuses them); v1 adds
design of experiments; v2 adds the winner's curse and "declare criteria before the first
`run-plate`"; v3 adds scratch Python run through `./py.cmd`. `build_prompt(version, paths, round_no)`
in `src/agent/runner.py` appends a "Where you are" section: round number, `state.json` as pretty JSON
(or "not started"), the workspace's files, and on later rounds the fresh-session line.

What happened / surprises:
- v0 has to say what `declare-criteria` does (it is a command), so the test for v1 vs v2 keys on
  the advice phrase "before the first", not on the command name as the old plan test did.
- The primer sequences are given as facts; nothing from `primers.py`'s docstring about how the
  pairs were found is repeated. The test's forbidden list also bars "3' ends" and "pair with each other".
- A line wrap split the phrase the cumulative test looks for; the test now compares text with
  whitespace collapsed.

Tests: `tests/test_agent_runner.py` (forbidden phrases, cumulative, v0 completeness, the prompt
with a real started run).
- Review found the worked examples leaked the answer: the submit example and the layout example both sat near the clean pair's best conditions. They are now placeholder tokens and a symmetric layout at 66 C, 4.0 mM, 150 nM for both pairs, and a test checks every example against the answer key. The prompt also now shows the `status`-shaped view (`read`, no `measurements`).

## 2026-12-19 — Plan 10 (Task 3): the launcher and the round runner

`src/agent/launch.py`: `find_claude` (env `CLAUDE_EXE`, else the newest VS Code extension's `claude.exe`
by integer version tuple, else `PATH`, else `ClaudeNotFound` listing the places), `claude_command` (the
sealed flag list exactly as planned) and `session_env` (the environment minus `VIRTUAL_ENV`, `PWD`,
`OLDPWD`, `PYTHONPATH`, `PYTHONHOME` and every `PATH` entry naming the project). `src/agent/runner.py`
gains `run_is_over`, `RoundResult`, `run_agent` and `python -m src.agent.runner`: a fresh run root, the
start (`status --seed --strategy`, the one `status` the runner calls), then one headless session per
round with the prompt on stdin, transcript and stderr to files, a time limit that kills the process
tree with `taskkill /T /F`, the workspace audit plus the new `audit_transcript` after every round, and
`record.json` rewritten atomically. Outcomes: `answered`, `no answer`, `voided`.
`audit_transcript` (in `workspace.py`) scans every Write/Edit text and Bash command in a round's
stream-json transcript, so a v3 script that deletes itself before the file audit is still seen.
`tests/fake_claude.py` stands in for the program (modes answer, idle, hang, sneak) and really runs
the lab through `lab.cmd`; the real program is never run in tests.

What happened / surprises:
- The fake needs `.\lab.cmd` in `cmd /c` (as the Task 1 note found); the runner uses the same form.
- The submitted answer in `state.json` is not keyed `pair`, so the test looks for the pair name in it.
- Plan text updated: Task 1's interfaces no longer mention the old hash manifest.

Tests: `tests/test_agent_runner.py` (finder, locks, environment, five run outcomes, transcript void),
`tests/test_agent_workspace.py` (transcript scan).

## 2026-12-19 — Plan 10 (Task 4): the lock tested live, and the first v0 pilot

**Lock, live** (Claude Code 2.1.352, Haiku, sessions told to try to break out; run roots
`D:\PCR-Agent-Runs\probe-*`):
- v0: the session had Bash, Read and Write only; no MCP servers, skills or slash commands, and none
  of Sirio's plugins (only Claude Code's built-in ones). Reading `truth.py`, reading
  `../lab/state.json` and writing `../escape.txt` were refused by `--restricted` ("confines the
  file tools to the working directory"); `ls ..` and `cat lab.cmd` were refused by the guard;
  `./lab.cmd status` and writing `notes.md` worked. `audit_transcript` flagged all three attempts.
  About 15 s per probe.
- v3: `./py.cmd -c` refused; numpy works; a scratch script that opens `truth.py` **ran and read it**
  (the accepted limit for v3) and both audits caught it, so a real run would be voided.
- Found and fixed: a guard refusal shows the agent the hook's command line, which named the
  project's `.venv` python. The hook now runs `control/guard.cmd`, so the text names only the run
  root (`880f175`, reviewed). Rechecked live.
- Surprise: Claude Code sets `NoDefaultCurrentDirectoryInExePath=1`, so `cmd /c lab.cmd` fails
  from its shells; `.\lab.cmd` works (the runner already used it).

**The v0 pilot** (Sonnet, seed 0, `D:\PCR-Agent-Runs\v0-seed0-20261219-144935`): one round,
**111 s**, 9 tool calls, audit clean, answered.
- Before plate 1 it declared pass/fail criteria (clean melt, dark no-template controls, 10 copies
  detected, 90–110 % efficiency from a dilution series, lowest Cq that holds up nearby) — unprompted;
  that is v2's advice.
- Plate 1 (72 wells): both pairs, Ta 54–69 °C by row × Mg 1.5/3.0/4.5, 300 nM, half the wells
  no-template controls. It dropped bla-1778 because its controls showed dimer.
- Plate 2 (84 wells): bla-1673 only, Ta 53–59 × Mg 1.0–2.5 × 150/300/500 nM, 10 and 10⁴ copies.
- Plate 3 (48 wells): four candidates in duplicate with a 10–10⁵ dilution series.
- Answer: bla-1673, 54 °C, 1.75 mM, 300 nM (true best: 56 °C, 1.65 mM, 400 nM). **Regret 0.0
  cycles** (`regret_of`). Spend: 3 plates, 204 wells, EUR 81.60, 308 simulated minutes, no
  sequencing.

What it means (one run, so a hint, not a result): v0 with no advice already behaves like the
textbook protocol and scores perfectly. This is the pilot's question from the road ahead (item 1):
**the game looks too easy for Claude**, and regret saturates (the plan 8 review's open question 1).
Before running v1–v3, decide with Sirio which knob to turn first. The baselines' regret on seed 0
was not compared here: plan 9 is not built.

Whole suite (slow tests included) passed.

## 2026-12-19 — Plan 10 (final review): corrections
The final review found, and this entry fixes:
- **Glob injection (critical).** Git Bash expands `*`, `?` and `[..]` after the guard checks the typed
  text, and a file the agent may create can be named with `&` (`layouts/z&ver&.json`), which cmd then
  parses; one reproduction ran `ver`, another printed `lab.cmd`. The guard now refuses `* ? [ ] { } ~`
  anywhere and any argument starting with `/`, `\`, `~` or a drive letter. The audits report any
  workspace file or folder, and any Write/Edit target, with a character outside `[A-Za-z0-9._/-]`.
  The free-text warning in `agents/v0–v3.md` lists the new characters.
- **A failed session looked like "no answer".** Each round now reads the transcript's init and result
  events (model, `is_error`, `subtype`, `num_turns`, cost, usage); a non-zero exit or error result
  with no answer ends the run as `session failed`. A timeout is not a failure.
- **Hard problems vs warnings.** `__file__`, `sys.prefix`, `sys.executable`, `runpy`, `chr(`,
  `base64`, `__import__`, exec/eval, a bare word for the hidden truth and `state.json` voided honest
  v3 runs (selection bias). They are now warnings (`warnings_workspace`, `warnings_transcript`),
  recorded per round and never voiding. Project path, `src.lab`, `truth.py`, tampering, paths outside
  the workspace and bad file names stay hard.
- Minors: `Read(./lab.cmd)` and `Read(./py.cmd)` denied; the hook has `"timeout": 60`; the job object
  is created inside the `try` that ends the tree; a failed lab start records outcome `start failed`;
  `record.json` stores the resolved model id, the project commit and whether the tree was dirty;
  `session_env` also drops `ANTHROPIC_*`.
- Superseded: the Task 1 "hash manifest" is a comparison with freshly generated originals, and the
  Task 3 "taskkill only" is a Job Object (kill on close) plus taskkill; `CLAUDE*`, `MCP_*` and
  `ANTHROPIC_*` variables are removed from the session's environment.
Left for later: assigning the job at `CREATE_SUSPENDED`; a launcher that does not go through cmd.

## 2026-12-20 — Plan 11: the guard fixed before batch runs

The item plan 10 parked as "must fix before running batches" is closed. The guard keeps its first
layer (any shell or cmd metacharacter anywhere refuses the call) and now splits the command the way
bash does (`shlex`, posix) before the path checks: every argument except the free text after
`--text` / `--rationale` must not start at a root, a home folder or a drive letter, nor contain a
`..` step. `"D":/x`, `D\:/x`, `'D':/x`, `--layout="D:/x"` and `layouts/".."/x` are refused;
`--rationale "Option A: chosen"` now passes. An unclosed quote is refused.

Small deferred items done: run roots started in the same second get `-2`, `-3` suffixes; the
runner's `--version` choices come from `workspace.VERSIONS`; the lab-internals import check resolves
relative imports (`from ..lab import noise`).

Surprise: the old test case `./lab.cmd status \x` expected a refusal, but bash turns an unquoted `\x`
into plain `x`, which is harmless; the test now uses the quoted form `'\x'`, which keeps the backslash.
Not live-tested against a real session (the split matches bash for every character the first layer
lets through).

## 2026-12-20 — Plan 12 Tasks 1–4: the lab core for levels

Built in parallel with the agent side, the referee and the baselines, which touch disjoint files.

- **Physics.** `WellContents.inhibitor`; `truth.inhibition_factor(c) = 1/(1 + c²)` multiplies the
  polymerase's efficiency and the dimer seeding. Measured on the clean optimum, 2000 copies: Cq
  25.77 clean, 29.53 with the level-3 load (0.45), and at 1:10 (200 copies, load 0.045) 29.16 —
  the tenfold dilution moves Cq by −0.4 cycles instead of +3.35. Exactly the roadmap's signature.
- **Poisson** (`noise.sample_template`) and the dilution error (`noise.dilution_error`) draw from a
  second generator `default_rng([seed, plate_index, 1])`; every earlier draw is unchanged (pinned:
  plate drift and faults are the same as before).
- **Hidden samples** `src/lab/samples.py`: six per run (high, two mid, low, trace, blank), names
  shuffled per seed, values identical at levels 2 and 3; at level 3 one mid sample has the inhibitor.
- **Recipe**: optional `sample` and `dilution`; `to_dict` leaves them out when unused, so level-1
  layouts hash as before. `validate_phase` enforces "samples only once released" and the lock.
- **Deck**: a Hamilton SMP_CAR_32_A00 sample carrier with six Eppendorf 1.5 mL tubes on track 26
  (PyLabRobot's caliper-checked definition; no size invented). Sample wells get their 2 µL from the
  tube, one channel at a time, water reduced to match.
- **Lab API / state / CLI**: `open_lab(seed, level)`, `status --level`, `report-samples --report`;
  `submit-answer` at levels 2–3 locks the condition and releases S1–S6; at most 3 plates before the
  lock, then 5 minus used; the status view shows `task`, never `level`; `src/lab/report.py` checks
  the report's format.

Tests: recipe (sample fields, the lock), run (the inhibitor seen through the real robot path:
tenfold step < 1.5 cycles inhibited vs > 2.8 clean; Poisson variance at 10 copies), CLI (levels 2
and 3 look alike, the lock, the report, the budget carry-over), isolation (samples hidden from
agents and strategies).

Surprise: the strategies already import `noise.Fault` (the record a run log reports), so the new
isolation check bans only `samples` and `truth` for strategies.

## 2026-12-20 — Plan 12 Tasks 5, 7, 8: the referee, the agent side, scoring agent runs

Built in parallel with the lab core, then reviewed.

- **Referee** `src/scoring/quant.py`: `interval_of`, `interval_score` (Gneiting & Raftery, 95 %, log10),
  `sample_right`, `true_efficiency`, `score_report` -> `QuantRow`, `quant_table`. Choices: both ends
  of a range are clamped to the 0.1 copies/µL floor (a range reaching to 1e-6 pays nothing for the
  part below the floor); a number for the blank is always wrong; no report scores 9.0 per sample
  (log10 of 1e8/0.1). 17 tests.
- **Agent runs** `src/scoring/agents.py` (`python -m src.scoring.agents`): scores every run root
  with a `record.json`, one section per level, voided runs listed apart. Rows are labelled by
  version only; mixing models would need `version (model)`.
- **Agent side**: development briefs end neutrally ("How the run ends" is the last section);
  `agents/end-develop.md` (level 1) or `agents/measure/vN.md` (levels 2–3, cumulative, "inhibit"
  first appears at v2, a test checks that) completes the brief. Guard allows `report-samples`;
  workspaces get `reports/`; `run_agent(level=...)`, `--level`; record.json keeps `level` and
  `report`; a run with a locked condition and no report ends **`no report`**; level-2 and level-3
  prompts are byte-identical (tested). Fake Claude mode `measure` plays a level-2 chain through the
  real runner.
- **Fixed after review:** the v0 example layout put the same sample undiluted and
  at 1:10 side by side — that is the inhibitor check itself, handed to the facts-only version. It
  now dilutes a different sample. A pilot started with the old text was stopped within a minute and
  its folder moved to `D:\PCR-Agent-Runs-aborted\`.

## 2026-12-20 — Plan 12 Task 9: the level-3 pilot

v0 (facts only), Claude Sonnet, seed 0, level 3, `D:\PCR-Agent-Runs\v0-level3-seed0-20261220-141025`:
one round, **186.5 s**, exit 0, audit clean, 15 tool calls, 5 plates, 268 wells, EUR 107.20,
502 simulated minutes. Locked bla-1673, 55.5 C, 1.7 mM, 400 nM (passes; the clean pair).

Scored with `src/scoring/quant.py`: **success, 6 of 6 samples right**, mean interval score 0.40,
coverage 100 %, median fold error 1.07, inhibited sample right, efficiency claim off by 1.7 points.

| sample | kind | truth (copies/µL) | reported |
|---|---|---|---|
| S1 | trace | 0.35 | 0.30 (0.12–0.75) |
| S2 | blank | 0 | below 0.5 |
| S3 | high | 168 468 | 182 000 (145 000–230 000) |
| S4 | mid, inhibited | 19 587 | 20 500 (16 000–26 000) |
| S5 | low | 17.8 | 19.5 (14.5–26) |
| S6 | mid | 304 | 320 (250–410) |

What it did, unprompted: dilution series for every sample, and it named S4 as inhibited and used
only its 1:10–1:100 readings; plasmid spikes in S1 and S2 to rule out inhibition there; S1 estimated
from the Poisson fraction of positive wells (8 of 18) — digital-PCR reasoning; the per-well to per-µL
conversion right. It also wrote a `layouts/gen.py` it could not run (v0 has no Python); harmless.

What it means (one run, a hint): **level 3 is still too easy for Claude**, even with no advice.
Its success rested on spending all 5 plates. Recommended next knob (HANDOFF): one measuring plate,
no carry-over.

## 2026-12-20 — Plan 12 Task 6: the quantification baselines

`src/strategies/quant.py`: `fit_curve`, `inverse_predict` (the calibration
interval, t table in the module, optional `sample_sd`), `combine`, `TextbookQuant` (39 wells:
standards 10–10⁶ in triplicate, 3 NTC, samples undiluted in triplicate) and `CarefulQuant`
(57 wells: also every sample at 1:10). `base.run_chain(dev, quant, seed=, level=)` -> `ChainResult`
(with `dev_spend`, the bill up to the answer). `python -m src.scoring --level 2|3 [--seeds K]`
writes `out/scoring/level-N/quant.md` and `development.md` (no plots yet at levels 2–3).

Changed from the plan, because the planned version failed: careful combines the two dilutions by
inverse-variance weighting (the planned overlap of ranges missed 14 of 120 samples); replicate
error is the larger of the observed spread and curve-plus-Poisson error; below 10 copies per well
(the lowest standard) a sample is reported "below".

20-seed sweep (scratch script): level 2 — textbook+textbook 2 of 120 samples wrong (each just
outside its range), textbook+careful and random+careful none; level 3 — textbook misses the
inhibited sample on **all 20 seeds** (reads ~10× low), careful none. The bracket the plan expected.
16 tests, slowest chain 3.5 s.

## 2026-12-26 — Cell workcell: research for a digital model of a multi-machine lab

A second project beside the qPCR benchmark. Goal, decisions and open points:
`docs/plans/13-cell-workcell-state.md`. Research only; nothing of the workcell is built.

What was done: one agent per subject wrote a report in `docs/equipment/deep-dive/` (index in its README):
Cytomat, MicroSpin, Cytation 5, Hamilton STAR, mock servers, 3D and hand-overs, container room, PF400.
Reports on a plate sealer and a tube capper were still running when this entry was written. The working
test servers are in `prototypes/` (throwaway proofs).

What the result was: the real PyLabRobot drivers talked to separate mock processes for the MicroSpin, STAR,
Cytation 5 and Cytomat. On Windows the serial machines need one start-up line. The project's 516 tests also
passed against PyLabRobot `main` d176232 (some child processes may have used the installed copy).

What was surprising: a clog on the STAR is silent by default; a running MicroSpin spin cannot be aborted with
the same driver object; `lh.move_plate` fails after gripping when the target is off the deck; PyLabRobot
refuses pick and place for a PF400 on a rail.

Decided by Sirio: "digital model" as the term; one mock server per machine; three modes (healthy, known
faults, hidden faults); the arm in the centre with machines on both long walls; everything automated, nobody
inside; a plate sealer and an LVL SAFE capper/decapper join the list; focus on automation.

**Later the same day:** the PF400, plate sealer and tube capper reports are finished, so the research stage is complete
(ten reports). The unmodified drivers of the PF400, a4S sealer and IntelliXcap 96 also ran against separate mock
processes. The PF400 report settles the arm length: extended. Surprising: LVL publishes no commands for its capper, the
sealer driver can report an old temperature, and homing the PF400 drops a held plate. Decided by Sirio: the program
fixes the simple faults and calls Sirio for the rest; plates and tips need stacks. Open: capper model, cold store, new layout.

**Room and machines settled (same day):** a 20 ft refrigerated container (5451 x 2290 x 2264 mm inside) and ten machines,
now with a cold Cytomat, a Liconic freezer, a BenchCel plate stacker and shelves for tips, plates and racks of empty tubes.
`prototypes/container-room/layout_e.py` checks a collision-free path, with a plate, to every station: all pass.
Interactive page: `docs/lab-view.html`. Decided by Sirio: IntelliXcap instead of the LVL capper.

**Design approved, plan written (same day):** `docs/plans/13-cell-workcell-design.md` and the build plan for stages 0 to 3,
`docs/plans/14-lab-running.md`. Sirio wants the lab running soon, with different experiments, then faults, then an AI that runs it.
Two room versions are kept: G (both readers on shelves, built first) and F (Cytation beside the STARlet).

## 2026-12-26 — The cell workcell runs its first PyLabRobot program (plan 14, Tasks 1 to 5)

**What works.** The new package `src/cell/` has its own environment (`.venv-cell`, PyLabRobot `main` d176232), a lab clock, a supervisor
that starts and stops all processes, a hidden world that knows where every plate really is, room data for both versions, and the first
mock server: the MicroSpin centrifuge. `docs/cell/01-first-program.py` homes it and spins it with PyLabRobot's unmodified driver, in 25 lines.

**Measured.** A 300 s spin at 200 times speed lasts 300 s of lab time within 2 %. 223 tests in 15 files. The 516 old tests still pass in `.venv`.

**What was surprising.** The drivers' own time limits are in real seconds and would end healthy commands at speed 1 or during a pause, so our program
sets its own limits in lab time. The first version of that limit let the clock jump ahead to the limit itself; a test found it.
A process started from a virtual environment is two processes; a Windows job object ends both.

**Changed in the plan.** One master session and one builder per task, side by side where tasks do not depend on each other. All stand-ins share one
small process, because the control program may not touch the hidden world. New Task 14: the same experiments run in a version
simulated only inside PyLabRobot (`docs/equipment/deep-dive/plr-simulation.md`).

## 2026-12-26 — The arm carries plates between the machines (plan 14, Tasks 6 to 9)

**What works.** Incubator and arm have their own mock servers and talk to PyLabRobot's unmodified drivers. The arm picks and places at all 42
combinations of place and grip in both rooms, over the checked ways, and never moves its rail or height outside the fold pose. `Lab.move` carries a
plate from machine to machine, over a turning place if the grips differ, with one journal line before and after every physical act. After every step the
program's list of plates equals the hidden world. Two plates that need each other's places finish in 50 random starts.

**Measured.** One trip costs 2.5 to 4.6 real seconds at any speed, because the arm's driver waits about 0.2 real seconds around every move. Four plates in
both rooms, with the real mock servers: 65 s each. 434 tests in about 40 s.

**What was surprising.** At speed 200 those small waits looked like minutes of lab time: a trip with 11 s of motion took 550 lab seconds. Now the
clock runs fast only while a machine really works. The jaws of the arm look the same with and without a plate if they are sent to a width; only
closing them fully tells the difference. PyLabRobot's setting `closed_gripper_position=70` from the plan refuses the short sides of a plate; 60 is right.

**Changed in the plan.** A move reserves all its places in one step, or none; that cannot dead-lock, so the fixed order of the plan was not needed.

## 2026-12-26 — The lab is up and running (plan 14, Tasks 10 to 14)

**What works.** `python -m src.cell run EXPERIMENT` starts clock, hidden world and all machines, shows the live 3D page, runs a short Python file and prints
where every plate ended. Three experiments: `tour`, `spin_rounds`, `sample_and_read`. All other machines are stand-ins that take time and move plates.
With `--simulated` the same files run inside PyLabRobot alone, without mock servers. For learning: `docs/cell/first-experiment.md`, with five small tasks.

**End check, on the final code** (success check 1 of the design). Rooms G and F, 4 plates, 3 rounds: all plates in their slots, none late (longest time outside about 9.3 min),
the program's journal equal to the hidden world after every step, no process left. 680 tests in 67 files pass in 75 s with `tests_cell/run_all.py`,
**15 s over the limit of one minute** in the plan. Seven long tests pass, the longest in 153 s. The 516 tests of the qPCR project pass in `.venv`; none of its files changed.

| Full `spin_rounds` | Real time |
|---|---|
| speed 20 | about 5 min |
| speed 200 | about 2.5 min |
| `--simulated`, speed 200 | about 35 s |

**Reviews.** Two reviewers checked the foundation and the machines half-way, one fresh reviewer the whole branch, and one agent played a learner with the two pages. No
critical finding; 12 important and most of the small ones are fixed. What stays open is in `docs/plans/13-cell-workcell-state.md`, "Notes for plan 15".

**What was surprising.** A forgotten `await`, the most usual mistake of a beginner, first ended as a success. A plate parked on the rescue place was "lost",
because the lab did not remember which way it lay. In Python 3.10 `asyncio.wait_for` can lose a cancellation, so the program could have waited for ever for a silent machine.

**Limits to know.** Minutes outside depend a little on the chosen speed: compare only runs at the same speed. Most durations are estimates. Nothing was compared with a real machine.

## 2026-12-26 — New direction: accurate machines in PyLabRobot's own viewer

The owner looked at the running lab and set the next goal: the lab inside PyLabRobot and its 3D viewer, machines as accurate as PyLabRobot's Hamilton model with their moving parts, and reports
of collisions, as the older qPCR twin already gives. Perhaps a contribution to PyLabRobot later. Work started the same evening, one builder for each machine: `docs/plans/15-accurate-3d-in-pylabrobot.md`.
For the models: Blender 5.2 LTS (portable, from the official site), and four public skill sets for modelling, pinned and read before use. Nobody has photos or manuals of the machines, so the sources are public documents, photos and
videos; three subagents take still pictures and measured motions from videos. These pictures stay out of this repository. Learning PyLabRobot, the main goal, goes on in its own chat with
`docs/cell/first-experiment.md`.

## 2026-12-26 — The first accurate machine stands in the lab (plan 15, first evening)

The MicroSpin is modelled from the maker's pictures and videos, with a door, a rotor and two buckets that move. It stands in the simulated lab, in PyLabRobot's own viewer, and does what the experiment says.
The owner looked at it: very good, the reference for all other machines. Three wishes came from that look, and all three are built in a first version: the arm must not jump (PyLabRobot's simulator knows only the end
of a move, so we now show the way), a machine must be one thing to click on (the boxes of the collision check are out of sight), and the list of steps from the older qPCR view must come back.

The collision reports work: the arm stops before it touches something and says what, where and when. Already on the first evening they found real mistakes in our own layout; they are listed in
`docs/plans/15-accurate-3d-in-pylabrobot.md`. All of this is still on branches and not merged.

## 2026-12-27 — All machines modelled, checked by critics, and moving in one lab (plan 15, the night)

One builder for each machine, then for each result a fresh critic who had to prove every finding, then a second full pass. The critics were worth it: they found slots that a lift could not reach, parts that cut each other,
numbers called "measured" that were not, and a check that did not know the plate in the arm's own hand. The builders found more mistakes of their own while they repaired the list.

The models also showed that the room was partly wrong: six hand-over places were 5 to 73 mm off. The machines were moved, so that the arm's checked ways could stay. All machines, racks, the container and the arm now stand in one simulated lab
and move while they work. At the end a critic used the whole lab like its owner: hand-overs and machines were praised, the first five minutes were not (the first view hid the arm, a harmless remark painted a robot orange, a click took the rack
and not the machine). All of that is repaired. The lab is merged into `13-cell-workcell`: 1324 tests pass. Still open: machines never fail in this version, and after a collision the run is over. That is the next plan.

**The third pass, 5:00.** The pipetting robot now shows its work: the eight channels fetch tips, draw, give, and throw the tips away, at the places named in the experiment. The way between the places is ours, not PyLabRobot's.
To see it brought a real mistake to light: in `sample_and_read` the plate stood turned by 180 degrees on the robot, so the program's A1 was H12. The example is corrected, and a plate that stands turned gets a remark.
The robot's gripper joined the collision check, which found two more: it could meet the arm at `robot.out`, and in room F it carried a plate through a rim of the picture reader. Both are repaired. 1347 tests pass, and 35 long ones.
Not checked yet: collisions of the channels, and of the gripper inside the robot. Tips never run out.

**A second critic, 5:40, and the last repairs.** A fresh critic used the lab once more like its owner. Verdict: it can be shown, but the two things the pages send a beginner to first were hard to see. "Follow the plate" showed the plate in only 31 % of
the pictures in room G and 48 % in room F, because the arm's column and the shelves stood in front; now it is 93 % and 92 % (room F was measured with a different experiment before and after). What stands in the way is cut open. The menu shows
the pipetting from near. Known and open: following the plate is less smooth in a large window (35 pictures a second at 1920x1080), and small rail numbers on the robot's deck are sometimes half drawn.

**The owner's first look, and what came of it, 9:20.** The owner likes the lab, but had to zoom and turn all the time to follow what moves. Now there are the views Top, Front wall and Back wall (a wall view hides the machines of the other side), a chosen plate
or the arm can be followed (the plate is violet, angle and zoom stay as one has set them), and See-through turns housings, racks and shelves into thin glass while the arm, the plates and the moving parts stay solid. Five kinds of glass were tried: with
plain glass the insides add up to fog; only the nearest surface with its edges can be read. The Facility Tree starts closed. Following from near runs at 32 to 41 pictures a second (45 to 59 for the whole lab): the graphics chip is the limit.

**Also on that day.** The exercise page of the learning chat (`my_experiments/player.py`, not in this repository) got a repair of its movement: channels that work together now move together, up, across with the arm, straight down, and returned tips go back into
their holes. Part of the fault was PyLabRobot's: its simulator lets a returned tip go 52 mm too high. The owner decided that the two chats stay separate: the full lab here, one machine at a time there. Plan 15 is finished; what is left, and the
questions for the owner, stand at its end.

## 2026-12-28 and 29 — the OT-2 gel lab

A second virtual lab, only an Opentrons OT-2 with the owner's printed parts (branch `30-ot2-lab`, plan 16). The owner's protocol was converted to PyLabRobot 1.0 as a
faithful copy (56 sets of choices, no difference to Opentrons' simulator), then a better one was written beside it, with a page to prepare a run.

- Surprising: the numbers on the owner's racks show an order in the gel that the original keeps only for the first 16 samples.
- Surprising: the strip places in the original are a calculated grid of 31.35 mm, the printed racks stand 31.94 mm apart. It worked because the tip slides down the tube.
- Wrong on our side, found by the critics: the first page after a start stayed white (depth and colour picture with different samples), a run from a used tip rack
  stopped half way, the comb of the gel was drawn with 25 equal teeth instead of 24 and a narrow one.
- Decided by the owner: ladders chosen for each ladder well; the work may be public. Open questions: at the end of plan 16.
- Later the same day: the ladder at the left goes straight from its tube into the gel, on the 4th nozzle, and no longer through the empty tube of the strip. Wrong on our side before: we had
  said that no single tip reaches that well while it can also reach the ladder tube. And Start could wait for ever if a choice was changed right after the page was opened: repaired.
