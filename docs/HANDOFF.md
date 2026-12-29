# Handoff — where the project stands

## Now (2026-12-28) — two projects; read this block first

- **Active: the cell workcell**, a digital model of a multi-machine lab. **Look at it first:** `.venv-cell\Scripts\python -m src.cell run tour --simulated --viewer`
  (PowerShell, main folder): the whole lab in PyLabRobot's own 3D viewer, with accurate machines that move, collision reports and a list of steps (plan 15). The older version with one mock server
  per machine runs without `--simulated` (plan 14). Read in this order: `docs/cell/README.md` (install, run, what is real and what is a stand-in), `docs/cell/first-experiment.md`
  (for learning), `docs/plans/15-accurate-3d-in-pylabrobot.md` (what was built, what was found), `docs/plans/13-cell-workcell-design.md` (what), `docs/plans/14-lab-running.md` (how, shared rules),
  `docs/plans/13-cell-workcell-state.md` (decisions, open points, notes for the faults), `docs/plr-collisions.md`, `docs/equipment/deep-dive/README.md` (index of facts).
- Sirio's order: lab running first, with different experiments; then faults and the hidden mode; then an AI that runs the lab.
  **Two things go on side by side, each in its own chat:**
  1. **Learning:** the owner works through `docs/cell/first-experiment.md`. The main goal of the whole project is to learn PyLabRobot. That chat changes no code of the lab.
  2. **Building:** plan 15 is built, and the owner likes it. What is left, with the questions for the owner, is at the end of plan 15. Next: faults and recovery, and a first contribution to PyLabRobot.
- **The OT-2 gel lab** (2026-12-29, branch `30-ot2-lab`): built, the owner likes it. State, decisions and what to discuss next: `docs/plans/16-ot2-gel-lab.md`.
- To look at: `docs/lab-view.html` (3D room, two versions) and `docs/layout-lesson.html` (rules for placing machines).
- **Paused: the qPCR benchmark**, exactly as described in the next block. Plan 12 is on
  branch `12-levels`, not merged into `main`.
- The workcell has its own branch, `13-cell-workcell`, made from `12-levels` on 2026-12-26. It therefore
  contains plan 12 as well.

## qPCR benchmark (2026-12-20) — everything below this block is older history

- **Plans 11 and 12 are built** (`docs/plans/11-guard-before-batches.md`, `docs/plans/12-levels.md`).
  Plan 11 closed the guard hole parked in plan 10 (merged). Plan 12 adds **levels**: start a run with
  `--level 2` or `3`. Level 2: develop (≤ 3 plates), `submit-answer` locks the condition and
  releases samples S1–S6, validate with a standard curve and measure (2 more plates + unused ones),
  `report-samples` with 95 % ranges closes the run. Level 3: one sample also carries a PCR inhibitor.
  The agent sees the task, never the level. Scored with the interval score (`src/scoring/quant.py`).
- **Poisson sampling of template molecules now applies at every level** (decision 1 of plan 12):
  level-1 baseline numbers in the README predate it and should be re-run (`python -m src.scoring`).
- **Level 3 pilot:** v0 Sonnet seed 0, `D:\PCR-Agent-Runs\v0-level3-seed0-20261220-141025`:
  6/6 right, caught the inhibitor by dilution, spikes, Poisson positive fraction for the trace
  sample; 186 s, 5 plates, €107.20. **Level 3 is still too easy for Claude.**
- **Recommended next knob (one at a time, Sirio's rule), as a level 4:** cut the measuring budget to
  **one plate, no carry-over**, so the agent must choose between replicates, dilutions and spikes —
  the pilot's success rested on spending 5 plates. Then, if still easy: a weaker inhibitor that a
  1:10 dilution only half relieves; or a sample contaminated with genomic DNA that the melt curve
  shows. Also worth running before deciding: v0 at level 3 on 3–5 seeds (one run is a hint), and
  the cost columns, where agents and baselines may differ even when both succeed.
- **PAUSED here at Sirio's request (2026-12-20). Resume in this order:**
  1. Branch `12-levels` holds plan 12, committed, **not merged**. Plan 11 is merged into `main`.
  2. Run the whole suite on `12-levels` (`.venv\Scripts\python.exe -m pytest`, ~6–8 min). Each part
     passed its own test files, but the full run was stopped at the pause, so the whole branch has no
     full pass yet. Then merge into `main`.
  3. Run the baseline tables: `python -m src.scoring --level 2`, `--level 3` (a few minutes each),
     and `python -m src.scoring` for level 1 again (Poisson changed it). Put the tables in `docs/LOG.md`.
  4. `python -m src.scoring.agents` scores the agent runs (the v0 level-3 pilot is already scored in LOG).
- Aborted run (stopped within a minute, its brief had a leaking example):
  `D:\PCR-Agent-Runs-aborted\`.


Last updated 2026-12-19 (twin session). Read this first when picking the project up in a new session, then the
tail of `docs/LOG.md`. Next step in one line: **plan 2 (the digital twin) is complete and is `main`** (created
2026-12-19 from `02-digital-twin`). The project's main line continues with `docs/PLAN.md` Task 3
onward: `03-truth-model` and `05-recipe` are in progress in their own worktrees
(`.claude/worktrees/`). **Twin, 2026-12-19: real instruments built on branch
`02b-real-instruments`** (plan `docs/plans/02b-real-instruments.md`), **merged into `main`**
(`1d38e28`, suite 141 passed). Next on the main line: plan 6 (wiring); its interface to the
workcell (`build_workcell`, `move_plate_to`, the field names, 8 row zones) is unchanged.
**Plan 6 (wiring) merged. Plan 7 (run folder, costs, CLI) merged into `main`
(`b671cb4`), reviewed and fixed, suite 200 passed.** Plan 8 (three non-LLM strategies) merged.
**Plan 9 (scoring and plots) merged into `main` (`0171b54`), 2026-12-19, suite 241 passed.**
Success = passes and Cq within 0.25 of the lowest passing Cq (the §5 plateau); columns for fail
assay, near miss, fragile (Ta margin < 0.5 °C, CFX Opus 96 rating), min Ta margin, costs.
`python -m src.scoring` writes `out/scoring/` (table + five PNGs); table in `docs/LOG.md`.
Baselines: textbook 100% / €77.60, GP 95%, random 65%. For plan 10: `score_answer(strategy,
seed, answer | None, spend)` scores an agent's answer (None = no answer = fail assay).
**Plan 10 (agent versions, sealed runs, runner) merged into `main`**, 2026-12-19 (plan `docs/plans/10-agent.md`): `python -m src.agent.runner
--version v0 --seed 0` runs a sealed headless Claude Code session per round from
`D:\PCR-Agent-Runs\<run>` (lab/, workspace/, control/). Lock tested live (LOG). First v0 pilot:
111 s, regret 0.0 — the game looks too easy for Claude; decide the first knob with Sirio before
v1–v3. Primer sequences are given to agents (ruling, in v0.md). v3's own Python can still read any
file (accepted limit; audits void such runs); a v3-hardening idea: run v3 scripts through a
Python audit-hook shim (PEP 578) that refuses opens outside the workspace. One parked item must be
fixed before batch runs (end of `docs/plans/10-agent.md`).

## Working notes

- Record every design decision with the alternatives considered (as in
  `docs/specs/02-digital-twin.md` §9), so it can be revisited.
- Show results visually where possible (screenshots, the 3D viewer).
- The twin should feel like PyLabRobot, not a separate app (see "Decisions" below).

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
| `399b3da` | (branch `02b-real-instruments`) plan 2b: real sealer and qPCR machine |
| `ff97ee3` | plan 2b Task 1 — Hamilton sealer on the deck, CFX Opus beside the robot |
| `34271b6` | plan 2b Task 2 — every carry grips from the left, into the qPCR machine |

Whole suite on `02b-real-instruments`: **115 passed** (about 3½ minutes; truth-model tests included)

## What exists and works

- **Workcell** — `src/lab/workcell.py`: `build_workcell()`, `move_plate_to()` (bookkeeping only,
  no arm), `grip_point()`. Six troughs; tips on rail 20; the plate's home on `plate_carrier`
  site 2. **Real instruments** (branch `02b-real-instruments`): Hamilton Plate Sealer
  580 × 128.5 × 124 mm across the deck's back-left; Bio-Rad CFX Opus 96 (a mock, 8 zones = 8 rows)
  330 × 560 × 360 mm beside the robot on its left, on a shelf 100 mm below the bench; the left side
  open. Where the plate sits inside each is an ESTIMATE. The robot stands at (700, 300, 0) in the
  3D room. Every carry grips from the left: grip = elbow + (−275.5, 0, −13) mm.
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

1. **Real instruments: built and merged 2026-12-19.** Jaws now drawn closed on the plate (Sirio asked). The 96-head stands
   ~190 mm out past the chassis when the arm reaches left (real: Hamilton sells a side housing for
   it); it clears both instruments, pinned by a test. Option if wanted: a STARlet without 96-head.
   Final review (2026-12-19): "ready with fixes"; both Important findings fixed (carries now
   recorded as LEFT grips; grip width covered). **Deferred minors:** the obstacle test stands on
   the deck, not beside the robot (a post beside it was checked by hand and is reported); stale
   comments from the old layout (`test_collisions.py` obstacle "abs" coordinates, the plan's layout
   table frame, `workcell.py` "plate_carrier-0", `overlay.js` preview `plate_carrier-0`); the
   `workcell.py` `__main__` demo now jumps the plate with no arm (point it at `slowmo`); a source
   or destination instrument is exempt as a whole from collision checks, so a wrong nest estimate
   would not be flagged; the room test checks x/y only (z −100 is fine on screen); the reach test
   is arithmetic (the route tests drive the simulator).
   (The old "fast `move_plate_to` frame mix" item is retired: `move_plate_to` has no arm path now.)
2. **Done 2026-12-19 on `02b-real-instruments`, kept for the record: real instrument shapes** (Sirio, 2026-12-19: "reconstruct
   the shapes from real things, not improvise them"). The sealer dock (150 × 110 × 180 mm) and
   the qPCR box (150 × 120 × 200 mm) are made-up placeholders; the plate is put *inside* the
   sealer box. PyLabRobot has drivers for real sealers (Azenta a4S, KBiosystems UltraSeal, Thermo
   ALPS) and the Inheco ODTC cycler, but no shapes or sizes: those come from datasheets. The
   project's readout is qPCR (DECISIONS.md), so the machine must also read fluorescence.
   **Proposed, not started (discussed with Sirio, nothing done):** research first, with its key
   numbers spot-checked before anything is built. Its brief should answer, with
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

## Open questions

- When pressing Play, does the plate visibly ride with the gripper? (closes Phase 1 Step 9;
  Sirio said "it works now" on 2026-12-19 but did not answer this one point.)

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
