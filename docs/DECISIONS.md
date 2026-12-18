# Decisions

Append-only. Each entry: what was decided, why, and what was rejected. Subagents must
not edit this file — it records the human's reasoning, not the implementation's.

---

## 2026-12-17 — Subject: a simulated Tecan, then an agent running experiments

**Decided:** start a new project to learn a liquid handler Sirio has never used, simulate
it in 3D, add instruments, and build an AI agent that runs experiments in it.

**Found on inspection of PyLabRobot 1.0.0b1:**
- PyLabRobot supports the Tecan **EVO** only (legacy `EVOBackend`, `EVO100Deck`,
  `EVO150Deck`, Tecan carriers and plates). No Fluent support.
- There is no Tecan simulator backend. The generic `LiquidHandlerChatterboxBackend`
  drives an `EVO150Deck` fine, and `Viewer3D(deck)` starts on it.
- There is no Tecan 3D model; only the Hamilton STAR has one.
- **All 61 Tecan tip definitions have `diameter=None`** and raise `NotImplementedError`
  when a Tecan tip rack is built. Workaround: a Hamilton tip rack on a Tecan carrier.
  Writing a correct Tecan tip definition is a candidate contribution back to PyLabRobot.
- The thermocycler and plate-reader "chatterbox" backends only log; they return no
  results. The result model is therefore ours to write regardless.

**Consequence:** the Tecan angle is the weakest part of the idea. Simulating it teaches
PyLabRobot's idea of a Tecan deck, not a Tecan. Keep the deck simple; spend the hours on
the engine and the agent.

---

## 2026-12-18 — Experiment: a PCR screen with confirmation

**Decided:** merge two candidate experiments — "screen, then confirm" and "PCR
optimisation". Round one screens conditions; later rounds spend a budget confirming
hits; sequencing is available as an expensive definitive check.

**Why:** colour-matching (the classic self-driving-lab demo) is too easy — convex, no
cliff, solved in three rounds, teaches little. PCR optimisation adds a **specificity
cliff**; screen-and-confirm adds the **winner's curse**, where noise makes the best-
looking wells look better than they are. Together they make a single coherent story and
reward scientific judgement rather than curve-fitting alone.

**Rejected:** colour matching alone (too simple); enzyme-kinetics parameter estimation
(interesting but a different kind of objective); "find the injected fault" (kept as a
later extension on the same rig).

---

## 2026-12-18 — Readout: qPCR, not a gel and not a sequencer

**Decided:** the routine readout is qPCR — Cq plus a melt curve.

**Why:** it gives exactly the two numbers the experiment needs (how much product, and
is it the right one) from one machine with no extra handling. Gels are the worst fit for
a workcell. Sequencing is real but heavy: library prep is a multi-step protocol.

**Consequence:** a qPCR machine is a cycler *and* a reader, so the workcell needs three
machines, not four. The Tecan Infinite M Plex seen in Worldset's video is an endpoint
reader and could not do this.

**Kept:** sequencing as an *expensive, slow, definitive* tool. It creates a real
decision — when is a result suspicious enough to pay for certainty? — rather than being
realism for its own sake.

---

## 2026-12-18 — Hidden truth: thermodynamics, not a fitted polynomial, not ML

**Decided:** build the ground truth from nearest-neighbour thermodynamics
(`primer3-py`), with a magnesium salt correction and heterodimer energies, plus about
four hand-tuned constants for the efficiency curve, calibrated so the optimum lands near
published values.

**Why:** the temperature × magnesium interaction and the specificity cliff then *emerge*
from physics instead of being placed there by hand. Swapping the primer sequences gives
a genuinely different optimum, so the answer cannot be memorised.

**Rejected:**
- Taking a response-surface paper's fitted polynomial as the truth (option A). It is
  real, but valid only for that paper's primers and template, and it is smooth — it has
  no specificity cliff, because those studies measured yield, not product identity. Its
  reported optimum is still used as the **calibration target**.
- A learned surrogate in the style of Olympus (option C). Olympus trains neural-network
  emulators on real datasets, but its datasets are chemistry and materials, not PCR.
  Its **method** — scoring optimisers against an emulated surface — is borrowed; its
  data is not.

**Clarification worth keeping:** there is no machine learning in the truth. A Gaussian
process may live inside the *agent*, as a model of its own beliefs. Truth = physics;
belief = possibly ML.

**Calibration targets from the literature:** Taq optimum around 1.5–2.0 mM Mg²⁺
(NEB guidance, optimised in 0.5 mM steps up to 4 mM); a Box-Behnken PCR study reporting
an optimum near 1.97 mM Mg²⁺ and 57 °C annealing; Promega recommending scanning ±2, 4
and 6 °C around the calculated annealing temperature.

---

## 2026-12-18 — Template and primers: real sequences, two pairs

**Decided:** a real, ordinary template (lambda DNA or pUC19) with **two** primer pairs —
one clean, one deliberately dimer-prone (3′-complementary).

**Why:** random sequence gives valid Tm numbers but nothing to sanity-check against and
no reason for a specificity cliff. The dimer-prone pair is where the experiment gets
interesting: high yield, bad melt curve, a no-template control that lights up. Both
behaviours are computed from the actual sequences, not invented.

---

## 2026-12-18 — The agent designs the whole experiment, including the first plate

**Decided:** the agent designs every plate. We fix only the budget and the physical
constraints.

**Why:** an earlier decision to hand it a fixed first plate was wrong. The goal is an
agent that decides what to run; handing it the first plate makes the most interesting
decision for it. Fairness does not need identical starting data — it needs the same
budget, the same hidden truth and the same seed. Each baseline designs its own first
plate too (the textbook protocol lays out a gradient, the GP a space-filling design).
Designing the first plate well is part of the skill being measured.

**Exception:** a fixed layout stays as a development fixture for debugging the pipeline
without an agent in the loop.

---

## 2026-12-18 — Agent's action space: six knobs, no convenience buttons

**Decided:** the well recipe exposes annealing temperature (per row), Mg²⁺, primer pair,
primer concentration, template copies, cycle count — and nothing else.

**Why:** every exposed knob must actually do something in `truth.py`, or the agent
wastes budget exploring a dimension where nothing happens. The six listed can be modelled
honestly. DMSO, betaine, extension time and polymerase units cannot, without inventing
assumptions.

**No "add controls" or "add replicates" tool:** a no-template control is a well with the
template left out; a replicate is the same recipe twice. Providing a button for either
would tell the agent the answer. Whether it knows to spend wells on them is the
measurement.

---

## 2026-12-18 — Equipment: internal gripper

**Decided:** use the liquid handler's own internal arm (iSWAP/RoMa style), with the
sealer and cycler docked at the deck edge.

**Why:** simpler geometry, and it is the standard integrated workstation. A separate
arm on a rail is what you buy when instruments do not fit around one deck — which is
what Worldset's video appears to show, but it is not needed here.

---

## 2026-12-18 — Orchestration: our own coordinator first, Orca later

**Decided:** write a plain sequential async coordinator; introduce Orca as its own build
step afterwards, in a separate virtual environment.

**Why:** PyLabRobot is the driver and resource layer — the hands. It has no scheduler
(confirmed: no workcell or scheduler module in the installed package; the only
"scheduling" file concerns grouping pipetting steps within one liquid handler). A
scheduler is only needed when two plates are in flight at once, which this experiment
does not need. Writing the coordinator by hand first means feeling the problem Orca
solves before adopting it.

**Caution recorded:** Orca's driver package installs a **fork of PyLabRobot under the
name `pylabrobot`**, which would overwrite an existing install. Separate venv, always.

---

## 2026-12-18 — Agent knowledge is the experimental variable

**Decided:** build four agent versions differing only in the domain knowledge they are
given (v0 tools only → v3 with a model-fitting tool), and compare them on the same seed
and budget.

**Why:** a search of the plugin catalogue (500+ plugins) found nothing on experimental
design, DoE, statistics or lab science — the closest, `boltz`, does protein structure
prediction. So the knowledge has to be written anyway, and once written it is the
natural thing to vary.

---

## 2026-12-18 — Scoring: regret against several costs

**Decided:** track plates, wells, reagent cost, simulated lab time, LLM tokens and cost,
and tool calls; score regret (distance from the true optimum) against each.

**Why:** a single "did it find the optimum" number hides the interesting trade-offs. An
agent 5 % better that took three times the lab time lost.

---

## 2026-12-18 — Working method: discussion here, building by subagents

**Decided:** this chat stays for discussion; implementation is delegated to subagents,
each given a self-contained brief. The `superpowers` plugin (v7.1.0) was enabled for
this purpose, using three of its skills: `writing-plans`,
`subagent-driven-development`, `verification-before-completion`.

**Why:** keeps the discussion context small and the implementation context clean.
Superpowers is domain-agnostic — nothing in it assumes UI work — but the full workflow
is heavy for a ten-hour project, so only three skills are used.

**House rules for subagents:** append to `LOG.md`, tick boxes in `PLAN.md`, never edit
`DECISIONS.md`.

---

## 2026-12-18 — Robot: Hamilton STAR, not Tecan

**Decided:** build on the Hamilton STAR.

**Why:** in PyLabRobot the STAR has a 3D model, a working **iSWAP** internal gripper
(the shipped `visualizer3D` demo already animates it), and sound tip definitions. The
Tecan EVO has none of those: no 3D model, no gripper support, and all 61 tip definitions
broken. Since the design calls for an internal gripper moving plates in 3D, the STAR is
the only one that works without building the arm ourselves.

**Cost of the change:** none conceptually — decks, carriers, grippers and liquid classes
are the same ideas whichever vendor. Sirio's original wish to learn a Tecan is partly
served anyway: the vendor differences are documented in `GLOSSARY.md`, and the broken
Tecan tip definition stays on the list as a separate small contribution to PyLabRobot.

---

## 2026-12-18 — The agent runs with no API key

**Decided:** the LLM agent is a **Claude Code subagent**, not a program calling the
Anthropic API.

**Why:** Sirio does not want to spend beyond his existing subscription. A subagent runs
inside Claude Code, so the agent costs nothing extra.

**Shape:** the simulator exposes its tools as command-line entry points. A run directory
on disk holds the experiment state — budget left, every plate run so far, every
measurement. The agent subagent is given the run directory and its instructions, reads
the state, calls the CLI tools, and writes its decisions back. The loop is driven by a
runner script that dispatches the subagent once per round.

**Consequences, accepted:**
- Runs are not reproducible the way a seeded program is. The *lab* is seeded and
  reproducible; the agent's choices are not.
- Running four agent versions over many seeds automatically is not practical. A handful
  of runs each, by hand, is what this gets.
- The non-LLM baselines (random search, textbook protocol, Gaussian process) are plain
  Python and do run automatically over many seeds.

**Rejected:** a local model via Ollama (more setup, weaker reasoning, no benefit here).

---

## 2026-12-18 — Terminology: "strategy", not "arm"

**Decided:** one contestant in the comparison is a **strategy** (agent v0–v3, random,
textbook, GP). The earlier clinical-trial word "arm" collided with robot arms and
confused matters.

**Budget:** each strategy gets **3 plates** of 96 wells, then must submit an answer.

**Simulated costs**, first pass, adjustable:

| Step | Simulated time | Note |
|---|---|---|
| Pipetting a full plate | 15 min | scales with wells used |
| Sealing | 2 min | |
| qPCR run incl. melt | 90 min | dominates |
| Sequencing a well | 240 min | per batch, not per well |

Reagent cost per well: €0.40 as a round first number (master mix, primers, plastic).
Sequencing: €15 per well.

---

## 2026-12-18 — Six phase plans, written just in time, not one big plan

**Decided:** split the implementation into six phases. Each gets its own small plan in
`docs/plans/0N-name.md`, written immediately **before** that phase is built, not all up
front.

| # | Phase | How you know it works |
|---|---|---|
| 1 | Repo + workcell | the iSWAP moves a plate in the 3D viewer |
| 2 | `truth.py`, deterministic physics | yield vs temperature and Mg²⁺ plotted; optimum where the literature says |
| 3 | Noise + faults | same condition twice gives different numbers; edge wells drift; same seed reproduces exactly |
| 4 | Experiment API, run state, CLI | a human can run a plate from the command line and read results |
| 5 | Strategies + scoring | random vs textbook vs GP; regret table and plot |
| 6 | The agent, v0–v3 | a subagent plays the game and submits an answer |

**Why:** a single ten-task plan needed so much up-front research that the subagent
writing it spent an hour reading ~6,500 lines of PyLabRobot source and never reached the
writing. A phase plan written after the previous phase is done uses API facts that are
already verified instead of guessing at them, and every brief stays small enough to
finish.

**Why 2 is split from 3:** they need opposite tests. `truth.py` must be exactly
deterministic — same input, same output, always. The noise layer must be stochastic but
seeded. Testing them together muddles both, and if noise ever leaks into the truth
function every later comparison is meaningless without being obviously wrong.

**Why every phase ends in something visible:** it is how Sirio catches the wrong thing
being built, early.

**The repo skeleton** is folded into phase 1 rather than being its own phase: twenty
minutes of work with nothing to show on its own.

**The big `PLAN.md`,** still being written when this was decided, is kept as the
**roadmap** — task titles, global constraints and the list of `VERIFY:` markers — not as
a thing to execute in one go.
