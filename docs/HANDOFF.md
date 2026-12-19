# Handoff — where the project stands

Last updated 2026-12-19 (twin session). Read this first when picking the project up in a new session, then the
tail of `docs/LOG.md`. Next step in one line: **plan 2 (the digital twin) is complete and is `main`** (created
2026-12-19 from `02-digital-twin`). The project's main line continues with `docs/PLAN.md` Task 3
onward: `03-truth-model` and `05-recipe` are in progress in their own worktrees
(`.claude/worktrees/`). Real sealer / qPCR shapes are a low-priority twin improvement, not the
next plan: the benchmark does not depend on them.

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
| `3ce975d` | final review fixes: Restart works after any run; step errors reach the panel |
| `788f66c` | cone-shaped tips, carried on the channels |
| `twin: run panel complete` | Task 6 done: collision outline in 3D, limits note, current step; NOTICE |

Whole suite: **69 passed** (about 2½ minutes)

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

## Which plan can start when (master `docs/PLAN.md`)

Checked 2026-12-19. Tasks 1–3 are done and on `main`; Task 5 is done on `05-recipe`, not merged.

| Task | State | Waits for |
|---|---|---|
| 4 Noise and faults | **can start now** — `WellContents` and `well_truth` are on `main` and match the plan | nothing |
| 5 Recipe + layout check | done on `05-recipe`, to merge | — |
| 6 Wiring | blocked | 4, and 5 merged |
| 7 Run folder, costs, CLI | blocked | 6 |
| 8 Three non-LLM strategies | blocked | 7 |
| 9 Scoring and plots | blocked | 8 |
| 10 Agent versions | blocked | 7 |

Tasks 6–10 must read the **three-knob** answer (annealing temp, Mg, primer amount) from the code,
not from the master plan's older two-knob wording — the known stale spots were fixed on
2026-12-19, but check against `src/lab/truth.py` when in doubt.

## What is left (in order)

From `docs/plans/02-digital-twin.md`:

1. **Fast `move_plate_to` frame mix** — `src/lab/workcell.py` still sends absolute grip points
   as deck-frame commands (its arm path is off by the deck's origin; bookkeeping is right).
   Spec criterion 12 keeps it unchanged: ask Sirio before fixing it.
2. **Real instrument shapes — the twin's next piece of work** (Sirio, 2026-12-19: "reconstruct
   the shapes from real things, not improvise them"). The sealer dock (150 × 110 × 180 mm) and
   the qPCR box (150 × 120 × 200 mm) are made-up placeholders; the plate is put *inside* the
   sealer box. PyLabRobot has drivers for real sealers (Azenta a4S, KBiosystems UltraSeal, Thermo
   ALPS) and the Inheco ODTC cycler, but no shapes or sizes: those come from datasheets. The
   project's readout is qPCR (DECISIONS.md), so the machine must also read fluorescence.
   **Proposed, not started (discussed with Sirio, nothing done):** one research subagent, then
   Claude spot-checks its key numbers before anything is built. Its brief should answer, with
   sources and a confidence per number: (a) does it physically fit and can the iSWAP reach it
   (elbow X 62–767 mm) — a qPCR machine may not fit on a STARlet deck at all, and real labs may
   put it off-deck with another arm, or use an on-deck cycler plus a separate reader, which would
   change the twin's layout and maybe the "one machine cycles and reads" assumption; (b) where the
   plate goes (drawer/stage position and height, how it is handed over); (c) real dimensions, and
   whether a CAD/3D file exists to draw it from; (d) PyLabRobot driver support; (e) evidence of
   real Hamilton integrations. **Scope settled (Sirio, 2026-12-19):** beside the robot is fine
   "as long as the Hamilton can move things there": the STARlet's own iSWAP must carry the plate
   in and out, no other arm or conveyor. Three researchers started in parallel the same day:
   the iSWAP's real reach (on and off the deck), the sealer, the qPCR machine (including whether
   its gradient runs across rows, as the protocol needs). When built: on a new branch from `main` (it edits
   `src/lab/workcell.py`), and tell the truth-model work if the qPCR choice bears on the readout
   (dye channels, melt resolution).
   Settled 2026-12-19: the tips going back "not perfectly aligned" is the viewer's perspective
   camera (a tip's top stands 8 mm above its hole's rim); with ORT (no perspective) they line up.
   The model is within 0.07 mm. Not a bug.
3. **Small items from the final review** (none breaks the demo; listed in `docs/LOG.md`): collision
   exemptions wider than the spec (whole carry, not only pick/place); no `run_state` events in the
   run record; `run_to` accepts a step past the end; run server port 8766 has no fallback (a second
   launch crashes); a run that fails mid-carry records no `plate_in_gripper`; `slowmo.py` (lab)
   imports `src.twin`; reset leaves the sealer/cycler call logs; no test drives Pause through a real
   gripper action. The panel's JavaScript has no automated tests (checked in a browser).
4. **Phase 1 leftovers** — `docs/plans/01-repo-and-workcell.md` Task 2 Step 9 ("see it in 3D") is
   unticked until Sirio confirms by eye that the plate rides with the gripper.
5. **Later** — contribute the run panel to PyLabRobot upstream (forum users asked for playback
   controls). The project's main line (`docs/PLAN.md` Task 3 onward) is not twin work: it runs on
   its own branches and worktrees (`03-truth-model`, `05-recipe`), and another session also
   commits plan changes to `main` in this folder — check `git status`/`git log` before committing.

## Decisions (see the spec §9 for alternatives)

- **Overlay, not a fork or a wrapper page** (Sirio's choice, "option B"): extend PyLabRobot's own
  viewer page at serve time so users see the interface they know and updates keep flowing.
  `tests/twin/test_overlay.py::test_the_installed_viewer_page_still_has_every_landmark_we_attach_to`
  is the tripwire for a PyLabRobot update.
- **Run control lives in Python** (`Gate`), never in the browser.
- **The plate is carried in the Python model**, so the picture never disagrees with the model.
- **v3 is freedom, not a fitting tool** (Sirio, 2026-12-19). v0–v2 may run the lab commands only;
  v3 may also write and run its own Python in a `scratch/` folder. No version may read
  `truth.py`: each round runs in a sealed workspace outside the project. Plan 10 rewritten
  accordingly (`src/agent/fit.py` → `src/agent/workspace.py`); see `docs/LOG.md` 2026-12-19.
- **No new packages**; nothing from the reviewed repos (PR #1468, PR #1470, steadyhand,
  hamilton_star_visualizer) was run. Their ideas are summarised in the spec; credit them in a
  `NOTICE` file if code is ever copied.

## Gotchas

- **Two viewers on one machine collide.** On Windows a second server can bind a port already in
  use, so a page can talk to the wrong viewer ("server not reachable"). Close old demos first, or
  start test viewers on explicit other ports (`fs_port=11338, ws_port=12122`).
- The simulated iSWAP never registers a grip (no force sensor); "held" is decided by our model.
- **Something looks misaligned in 3D? Check perspective first.** The viewer's perspective camera
  shifts things at different heights against each other (a tip's top is 8 mm above its hole's
  rim); the **ORT** button (left rail) shows true positions. Then measure in Python before
  changing code.
- **To inspect one moment of a run**, run a throwaway second `Viewer3D` on other ports
  (`fs_port=11338, ws_port=12122`), pause the gate from `on_event` at the moment wanted, and open
  it in Playwright. Load `about:blank` before a new token URL: a change of `#token=` alone does not
  reload the page, which then retries the old token (403s in the console).
- `python -m src.twin` writes the tip mesh to `out/models/` (git-ignored) and a run record per
  run/Restart to `runs/` (git-ignored).
- **The drawn channels** move only because the twin drives them (`motion.channels_to`);
  the chatterbox liquid handler itself still moves none of them.
- Run everything with `.venv\Scripts\python.exe` from the project root; never edit
  `docs/DECISIONS.md`.
- Process slips to avoid repeating: the run server and the interim workflow were written before
  their tests. Write the failing test first.

## Open questions for Sirio (skipped during the session)

- When pressing Play, does the plate visibly ride with the gripper? (closes Phase 1 Step 9;
  Sirio said "it works now" on 2026-12-19 but did not answer this one point.)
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

## Direction (2026-12-19, Sirio)

The agent will run a chain: develop the assay → validate it (standard curve) → measure samples of
known (hidden) copy number. Plasmid copies first, not cDNA. Build the simplest playable version,
pilot with Sonnet, then decide on difficulty. Details: `docs/LOG.md`, entry "Direction decided
with Sirio". Steps 2–3 still need their own plan after Phase 4.
