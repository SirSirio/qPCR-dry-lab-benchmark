# Handoff — where the project stands

Last updated 2026-12-18. Read this first when picking the project up in a new session, then the
tail of `docs/LOG.md`. Next step in one line: **Task 6's look at the panel in the browser with Sirio** (every task of
`docs/plans/02-digital-twin.md` is built, the final review is done and its fixes are in), then
finish the branch (merge or keep, Sirio decides).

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
| `255e13e` | twin Task 2 — robot clock, run record, paced motion (`motion.py`, `timeline.py`) |
| `9d94aa9` | twin Task 3 — workflow steps (`steps.py`), replaces `demo_workflow.py` |
| `c2c4faf` | twin Task 4 — box collision checks that pause the run (`collisions.py`) |
| `85a9c17` | twin Task 7a — drawn gripper lined up with the fingers (deck vs facility frame) |
| `8bcd665` | twin Task 7b — the drawn channels move for pipetting |
| `twin: final review fixes` | Restart works after any run; step errors reach the panel |

Whole suite: **62 passed** (about 2½ minutes) (`.venv\Scripts\python.exe -m pytest`).

## What exists and works

- **Phase 1 workcell** — `src/lab/workcell.py`: `build_workcell()`, `move_plate_to()` (fast, used by
  tests), `grip_point()`, `aim_gripper_at()`. Six troughs, docks on rail 19 inside the arm's reach,
  fingers aimed with the measured offset (0, −275.5, −13.0) mm.
- **Paced motion** — `src/twin/motion.py`: every arm move in segments of at most 5 mm on a
  trapezoid profile; the gate is asked before each; the plate hangs from the fingers in the
  model. `src/twin/timeline.py`: robot clock + run record `runs/<start>/timeline.jsonl`.
  `src/lab/slowmo.py` is now a thin demo wrapper over it.
- **Collisions** — `src/twin/collisions.py`: boxes for the deck, fingers and carried plate;
  a hit pauses the run and lists "<part> would hit <object>"; Play continues, the warning
  stays. Checked from the arm's first move.
- **Frames** — drives answer in the STAR's deck frame, resources in the facility frame (deck
  frame + the deck's position); `motion.Arm` converts, so the drawn gripper, the model's
  fingers and the carried plate agree. The drawn channels now travel to tips, trough and wells.
  See `docs/RESEARCH-NOTES.md` ("Settled — two frames").
- **Run control** — `src/twin/gate.py` (`Gate`: play / pause / step / stop / speed / run_to) and
  `src/twin/workflow.py` (`Step`, `Workflow`, `RunContext`, `Runner`).
- **Run server** — `src/twin/server.py` (`TwinServer`): websocket protocol documented in its
  docstring; refuses foreign Origins; pauses when the last page leaves; Restart rebuilds.
- **Run panel inside PyLabRobot's viewer** — `src/twin/overlay.py` (`OverlayServer`, `inject`,
  `ANCHORS`) + `src/twin/static/overlay.css|js`. A pass-through server adds our CSS/JS to the
  viewer's own page: run buttons in its navbar, a "Workflow" button in its left tool rail, a
  Problems / Log drawer. PyLabRobot's files are never edited. `?twin-preview` shows sample steps.
- **Workflow steps** — `src/twin/steps.py`: one factory per step kind, `demo_workflow(wc)`
  (the same ten steps), `reset_workcell()` for Restart. Pipetting / seal / PCR take fixed
  robot-clock times (bookkeeping only); the PCR is shown for at most 3 s at 1x.
- **Launcher** — `.venv\Scripts\python.exe -m src.twin` opens the browser on the twin.

## What is left (in order)

From `docs/plans/02-digital-twin.md`:

1. **Fast `move_plate_to` frame mix** — `src/lab/workcell.py` still sends absolute grip points
   as deck-frame commands (its arm path is off by the deck's origin; bookkeeping is right).
   Spec criterion 12 keeps it unchanged: ask Sirio before fixing it.
2. **Task 6 — see the panel in the browser with Sirio** (`python -m src.twin`). Check: nothing
   moves until Play; Pause/Step/Stop; **Restart after a finished run and after a Stop** (the final
   review found both broken; fixed and tested, not yet seen by eye); a collision warning. Three
   spec items the panel does not have yet (found by the final review, to build here):
   - colliding objects outlined in the 3D view (spec §4);
   - the honest-limits help text: "boxes, not shapes; fingers and plate only; arm links and
     channels not checked" (spec §5.4);
   - the current step's label in the top bar (spec §4).
3. **Small items from the final review** (none breaks the demo; listed in `docs/LOG.md`): collision
   exemptions wider than the spec (whole carry, not only pick/place); no `run_state` events in the
   run record; `run_to` accepts a step past the end; run server port 8766 has no fallback (a second
   launch crashes); a run that fails mid-carry records no `plate_in_gripper`; `slowmo.py` (lab)
   imports `src.twin`; reset leaves the sealer/cycler call logs; no test drives Pause through a real
   gripper action; a `NOTICE` file for the borrowed ideas.
4. **Phase 1 leftovers** — `docs/plans/01-repo-and-workcell.md` Task 2 Step 9 ("see it in 3D") is
   unticked until Sirio confirms by eye that the plate rides with the gripper.
5. **Later** — contribute the run panel to PyLabRobot upstream (forum users asked for playback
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
- **The drawn channels** move only because the twin drives them (`motion.channels_to`);
  the chatterbox liquid handler itself still moves none of them.
- Run everything with `.venv\Scripts\python.exe` from the project root; never edit
  `docs/DECISIONS.md`.
- Process slips to avoid repeating: the run server and the interim workflow were written before
  their tests. Write the failing test first.

## Open questions for Sirio (skipped during the session)

- When pressing Play, does the plate visibly ride with the gripper? (closes Phase 1 Step 9)
- Learning questions left unanswered: why a version-check test is worth having; why the twin must
  never show something different from the Python model.

## Phase 2 — the hidden truth model (branch `03-truth-model`, worktree `.claude/worktrees/03-truth-model`)

Built 2026-12-19 in parallel with Plan 2's Task 6, from `docs/plans/03-truth-model.md` and its
spec `docs/specs/03-truth-model.md` (read the spec first: story, primers, equations, decisions).

- **Story:** qPCR assay development counting pUC19 through its ampicillin-resistance gene, from
  two candidate primer pairs (`bla-1673` clean, `bla-1778` dimer-prone; neutral names).
- **Code:** `src/lab/primers.py` (public: template + pairs), `src/lab/contents.py` (public:
  `WellContents`), `src/lab/truth.py` (hidden: `well_truth`, `assay_passes`, `true_optimum`),
  `src/lab/truth_plot.py` (`python -m src.lab.truth_plot` → `out/truth/*.png`).
- **Optima** (the answer names pair, Ta, Mg²⁺ and primer amount): clean 56.0 °C / 1.65 mM /
  400 nM / Cq 30.13; dimer 55.5 °C / 1.70 mM / 50 nM / Cq 31.24 (less primer rescues it).
- **Suite:** 96 passed (62 + 34 new).
- **Left:** Plan 3 Task 5 Step 5, Sirio's look at the three pictures; then merge. Expect a
  conflict in `docs/LOG.md` / `docs/HANDOFF.md` with `02-digital-twin` (keep both).
- **For later phases** (spec §10): Phase 4's recipe takes pair names from `PRIMER_PAIRS`;
  `submit_answer` names the pair and the primer amount; Phase 5 scores regret in cycles, not distance; Phase 3
  reads `WellTruth.cq/.melt` (`dimer_share`, not `dimer_fraction`).
