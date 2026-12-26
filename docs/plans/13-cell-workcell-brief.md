# Cell-culture workcell — discussion brief

State of an unfinished design discussion, 2026-12-25. Written so it can be picked up in a new
session with a stronger model. Nothing here is built yet.

## What Sirio wants

A digital twin of a lab workcell, to learn how workflows, orchestration and device communication
actually work, and how to write them with PyLabRobot. Not an extension of the qPCR benchmark: a
second, separate thing that reuses its twin.

- **One workcell**, machines shared, several experiments running on it. The sharing is the point:
  it is what creates the scheduling problem worth learning.
- **Laid out inside a shipping container**, because that is what real container-lab projects use
  and it fixes the floor space.
- **Orchestrated by an AI eventually**, but a hand-written scheduler first, so the mechanics are
  visible: locks, reservations, deadlines, recovery.
- **Two experiments**, one at a time: (1) CHO cell maintenance, i.e. passaging cells; (2) cell-free
  protein expression. Starting with (1).

## Why cell culture first

Cells impose real deadlines. A plate that should be split today cannot wait because the imager was
busy — the culture is damaged. Nothing in the qPCR project has that property, where a late plate is
merely late. That single fact is what makes a scheduler necessary rather than decorative.

## Decisions already taken

| # | Decision | Chosen |
|---|---|---|
| 1 | Cell type and mode | CHO, **suspension** (not adherent) |
| 2 | Vessel | **24 deep-well plate, shaken** (3–5 mL per well) |
| 3 | How cell density is measured | **Imaging, on a Cytation 5** (not absorbance) |
| 4 | What the imaging backend returns | **Synthetic images, analysed by our own code** |
| 5 | Hidden growth model | **Logistic, with a death phase** when overgrown |
| 6 | Passage trigger | **Density threshold** from the reading |
| 7 | Incubator | **Cytomat 2 C450 SHAKE** (shaking; suspension needs it) |
| 8 | Centrifuge | **MicroSpin included** from the start, for medium exchange |
| 9 | Plate handling robots | **Both**: the STARlet's own iSWAP gripper and a PF400 arm |

On 9, the agreed order of work is: keep using the Hamilton's gripper, which already works in the
twin, and add the PF400 when the first machine lands outside its reach — so the need for a second
arm is seen rather than asserted.

## Decisions still open

1. **Lid or membrane.** Culture plates must exchange gas (see constraints). Options: a rigid
   reusable lid handled by a HighRes LidValet; a gas-permeable membrane applied by a sealer
   (Azenta a4S) and removed by a peeler (Azenta XPeel); or a clamped sandwich cover, which no robot
   handles. Recommended: **the membrane**, because it is what process-development labs use for
   shaken deep-well CHO, and because consumables become a scheduling constraint you can run out of.
   Sirio first chose the lid, then asked the question again; treat it as unsettled.
2. **Hidden truth.** Keep the growth parameters hidden from the orchestrator, as `truth.py` does in
   the qPCR project, or leave them open? Recommended: hidden, since it costs nothing now and keeps
   the later AI step honest.
3. **Container size.** 20 ft (5.87 × 2.35 m inside) or 40 ft high cube (12.0 × 2.33 m, and taller,
   which suits the 905 mm Cytomat). Recommended: 20 ft, though see the reach constraint — the arm
   may bind so hard that the container never does.
4. **Scheduler shape.** One async task per plate with locks per machine; a central planner that
   computes a timetable; or an event queue. Recommended: **task per plate**, as the clearest to read
   and closest to the twin's existing runner.
5. **Clock.** Simulated fast time or real time. Recommended: simulated — two weeks of culture must
   run in minutes.
6. **Faults to inject.** Candidates: incubator full, imager busy, dropped plate, missed deadline,
   failed tip pickup. Recommended: all five, added one at a time.
7. **Where the code lives.** A new package beside the twin (e.g. `src/cell/`), reusing the twin's 3D
   view, gate and runner; or extending `src/twin` directly; or a separate repository. Recommended:
   **a new package**, so the qPCR project and its 516 tests stay untouched.
8. **Scope of a first run.** Not yet discussed: how many cultures, how many simulated days, and what
   "it works" looks like.

## Constraints that bind the design

- **Culture plates must breathe.** Mammalian medium is bicarbonate-buffered and holds pH only by
  equilibrating with ~5 % CO₂. A gas-tight seal kills the culture over days. **The Hamilton sealer
  and the optically clear seals in the qPCR twin cannot be reused here.** This is a real trap and
  belongs in the design as a rule.
- **The PF400 cannot use its linear rail in simulation.** PyLabRobot raises `NotImplementedError`
  for pick and place while on a rail and does not model the rail at all, so the arm is bolted to one
  spot with a reach of 579 mm, or 734 mm for the extended arm. Rough arithmetic: at 600 mm radius
  there is about 2.4 m of usable arc, and these machines are 400–600 mm wide, so one fixed arm fits
  four or five of them, not the six or seven chosen. Hence both arms, or we model a rail ourselves.
- **No scipy, no scikit-learn** (`docs/PLAN.md`). The cell counting in decision 4 must be written in
  numpy — connected components by flood fill, our own code.
- **Simulators are scarce.** Only the Hamilton STAR, the PF400 and the CLARIOstar have true
  simulators in PyLabRobot. The Cytation 5, Cytomat, sealer and peeler have only print-only
  stand-ins or none, so their backends are ours to write and ours to keep honest.
- **Version.** The project pins `pylabrobot==1.0.0b1`, but the PF400 and CLARIOstar simulators exist
  only in `main`. Main also calls itself 1.0.0b1, so pin a commit, not a version. No import used by
  `src/lab/workcell.py` has broken between the two.

## Equipment to choose from

`docs/equipment/` holds a snapshot of 2026-12-25: a readable list, all 35 of c-reiter's pull
requests, a JSON file for code, and `overview.html`, a browsable page with a photo of each machine.
Each entry records its support level, what can run without hardware, whether a 3D model ships, and
its size where published.

Relevant findings: only four machines show evidence of real hardware (CFX Opus 96, MicroSpin,
BenchCel, Echo 525). 3D models ship for the STAR family, PreciseFlex, CLARIOstar, Byonoy, Prep and
Mantis; models for the Cytation 5, Cytomat 2, BenchCel, MicroSpin, ODTC, a4S and XPeel are waiting
in open PR [#1484](https://github.com/PyLabRobot/pylabrobot/pull/1484). Only the Cytomat 2 LiN
publishes where a robot hands it a plate; every other hand-over point would be our own estimate.

## On orchestrators

Writing our own small scheduler was judged better than adopting Orca, mainly because Orca installs
its own fork of PyLabRobot under the same package name, 491 commits behind main, and because its
abstractions hide exactly the mechanics that are the lesson here. MADSci is the alternative if the
goal ever becomes distributed, multi-computer labs. Note: `docs/GLOSSARY.md` calls Orca
open-source; it has been source-available (SSPL) only since version 2.0, so that line needs fixing.

## How Sirio wants the build handed over

Decide in discussion, then write a design document and numbered task files under `docs/plans/`, in
the style of the existing plans: self-contained, with the facts the implementer must not re-derive,
exact commands, and a verification step per task. The build then runs unattended, by a separate
agent with permissions open. Keep messages in discussion short.

## Next step

Settle the eight open decisions above, then write the design document, then the task files.
