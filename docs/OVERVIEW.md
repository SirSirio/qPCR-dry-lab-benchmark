# Overview

## The experiment being simulated

Find the annealing temperature, Mg²⁺ concentration and primer amount that give the best
PCR for a given primer pair: high yield **and** the right product. (Primer amount joined
the answer on 2026-12-19, Sirio's decision — cutting the primer is the textbook fix for a
dimer-prone pair, so leaving it fixed hid a real route to the optimum. See `docs/LOG.md`.)

Readout is **qPCR**: a real-time thermocycler measures fluorescence every cycle, so it
reports a Cq value (how early the product became detectable — lower means more starting
product) and, after cycling, a **melt curve** (one clean peak means one product; extra
peaks mean primer dimers or non-specific product). No gel and no sequencer are needed
for the routine readout.

The trap built into the experiment: below a certain annealing temperature, yield goes
**up** while specificity collapses. An agent optimising Cq alone walks off that cliff.

**The bigger picture (decided 2026-12-19):** finding the conditions is step 1 of a chain.
The agent then **validates** its assay with a standard curve (known plasmid dilutions) and
**measures** samples whose true copy number is hidden, so a poor early choice shows up as a
wrong measurement later. Plasmid copies first; gene expression from cDNA may come later.
A pilot with Claude Sonnet comes first, to see whether the game is hard enough before adding
anything. See `docs/PLAN.md`, "The road ahead".

## The stack

```
agent                 an LLM with tools and a budget; emits intent, not motor commands
   │  structured plan (JSON)
   ▼
validator             rejects impossible layouts, with a reason
   │
   ▼
coordinator           sequences steps, waits for each machine
   │                  (replaced by Orca in step 7)
   ▼
PyLabRobot            drivers, deck, resources, state tracking
   │
   ▼
simulated instruments liquid handler · sealer · qPCR cycler
   │
   ▼
truth.py              hidden physics + noise + faults  ← the agent never imports this
```

## Equipment

| Machine | Role |
|---|---|
| Liquid handler | Builds the plate from reagent troughs |
| Internal gripper | Moves the plate between docked instruments (iSWAP/RoMa style) |
| Plate sealer | Seals before cycling, or the plate evaporates |
| qPCR cycler with optics | Cycles **and** reads — both instruments in one |

An internal gripper was chosen over a separate robot arm: it is the standard integrated
workstation, and it keeps the geometry simple.

## What the agent controls

Five tools:

| Tool | Argument |
|---|---|
| `run_plate(layout)` | A full 96-well layout; see the recipe below |
| `read_plate(run_id)` | — returns noisy Cq and melt peak per well |
| `sequence_wells(run_id, wells)` | Slow, expensive, definitive |
| `declare_criteria(text)` | Optional: pre-commit a pass/fail rule before seeing data |
| `submit_answer(condition, rationale)` | Names its best condition and ends the run |

A well recipe has six fields, all chosen by the agent:

- annealing temperature (per **row** — real gradient blocks only vary across rows)
- Mg²⁺ concentration
- which primer pair
- primer concentration
- template copies (zero = a no-template control)
- number of cycles

Deliberately **not** provided: a "add controls" button or a "add replicates" button. A
no-template control is just a well where the agent left the template out. Whether it
spends wells on controls and replicates instead of on more conditions is part of what
is being measured.

Deliberately **excluded** from the recipe: DMSO, betaine, extension time, polymerase
units. Each would need a modelling assumption with nothing real behind it, and the agent
could not tell a real effect from a guess.

## The hidden truth

`truth.py`, never imported by the agent:

- **Primer melting temperature** from nearest-neighbour thermodynamics with a magnesium
  salt correction — `primer3-py`, real published constants, no machine learning.
- **Mg²⁺ raises Tm**, which is where the temperature × magnesium interaction comes from:
  a physical reason, not a fitted cross-term. (Measured on install: a 24-mer went
  60.6 °C at 1 mM Mg²⁺ → 62.1 °C at 2 mM → 63.6 °C at 4 mM.)
- **Primer dimers** from the heterodimer binding energy of the two primers against each
  other. This produces both the specificity cliff and the signal in the no-template
  control.
- **Efficiency vs (annealing temp − Tm)**: a sigmoid. This is the hand-made part —
  roughly four constants, tuned so the optimum lands near published values
  (~1.5–2 mM Mg²⁺, annealing a few degrees below Tm).

Noise and faults layered on top: per-dispense volume error, read noise, occasional
failed tip pickup, edge-well evaporation, plate-to-plate drift.

**How faults surface:** a failed tip pickup appears in the run log, as a real robot
would report it. Under-dispensing and edge evaporation appear nowhere — only as strange
numbers. One is a reading-comprehension test, the other a scientific-judgement test.

## Who designs the experiment

The agent. Including the first plate.

Fair comparison does not require every arm to start from the same data; it requires the
same budget, the same hidden truth and the same random seed. Designing the first plate
well is part of the skill being measured.

(A fixed layout exists as a test fixture for development, so the pipeline can be
debugged without an agent in the loop. That is a debug mode, not part of the experiment.)

## Agent versions

The agent's domain knowledge is the experimental variable. Same seed, same budget:

| Version | What it is given |
|---|---|
| v0 | Tools only, no guidance — the baseline |
| v1 | + DoE knowledge: controls, replicates, randomise against position, interactions |
| v2 | + the winner's curse, and a rule to pre-register acceptance criteria |
| v3 | + freedom: may write and run its own analysis code in a scratch folder |

v0–v2 may run the lab commands only; v3 adds freedom, so each step adds one thing. No version
may read `truth.py` (Sirio's decision, 2026-12-19).

## Baselines

- random search
- the textbook protocol: predict Tm → gradient around it → factorial on the best region
  → triplicate confirmation against pre-set criteria
- Bayesian optimisation with a Gaussian process

Note the division: `truth.py` has no learned model; the **agent** may have one. A GP
fitted to the agent's own measurements is a model of its beliefs, which is what a
scientist updates too.

## Scoring

| Metric | Why |
|---|---|
| plates and wells used | the real constraint |
| reagent cost (€) | cheap per well, adds up |
| simulated lab time | cycling ~90 min, sequencing ~4 h — dominates everything |
| LLM tokens and € | the agent's own cost |
| tool calls | how much it flailed |
| **regret** | how many cycles worse the agent's answer is than the true optimum (Phase 2: in cycles, not distance on the map) — the headline number |
| measurement honesty | later stage: true value inside the agent's stated range; "too low to measure" when it is |

Regret is then plotted against each cost. An agent 5 % better that took three times the
lab time lost.

## Expected result

An honest prior, written before running anything: the Gaussian process probably wins on
pure optimisation; the LLM probably wins when the lab misbehaves — bad controls, edge
effects, a failed tip — because that needs noticing something is wrong rather than
optimising harder. If that is what the results show, it is a real finding.

## Build order

1. Deck and a transfer visible in the 3D viewer
2. `truth.py` — the hidden physics
3. Wiring: layout → robot → truth → measurement
4. The agent and its tools
5. Baselines and scoring
6. **Pilot:** one Claude Sonnet session plays; decide on difficulty from what it does
7. Validation (standard curve) and measuring hidden samples
8. Injected failures, one at a time, only if the pilot says the game is too easy
9. Orca replacing the hand-written coordinator; two plates in flight at once

Roughly ten hours of building, not counting learning time.
