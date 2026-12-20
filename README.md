# qPCR Dry-Lab Benchmark

A simulated qPCR lab in which AI agents design, run and interpret experiments on a virtual
Hamilton STARlet, against hidden physics they cannot see, and are scored honestly against
classic strategies.

Learning project by Sirio. Started 2026-12-18.

## The one-paragraph version

A simulated workcell (Hamilton STARlet liquid handler, plate sealer and qPCR cycler, with the
robot's own iSWAP gripper moving plates between them) is driven by PyLabRobot. On top of it sits
a hidden "physics" module that decides what each qPCR reaction would really do, given the real
contents of each well (primer melting temperatures and primer dimers from `primer3`), plus noise
and occasional faults. An agent gets a budget of three 96-well plates and a handful of tools, and
must find the best **annealing temperature, Mg²⁺ concentration and primer amount** for an assay
counting the pUC19 plasmid, choosing between a clean and a dimer-prone primer pair. Four versions
of a Claude agent, differing only in the domain knowledge they are given, are compared against
random search, a textbook protocol and Bayesian optimisation, on the same hidden truth, the same
budget and the same random seed.

The trap built in: below a certain annealing temperature, yield goes **up** while the product
turns into primer dimer. An agent that optimises the Cq number alone walks off that cliff; the
melt curve and no-template controls are there to catch it.

## Why it exists

1. To learn how multi-instrument lab automation actually works (drivers, orchestration,
   scheduling) rather than reading about it.
2. To build a closed-loop "AI runs experiments" system end to end, small but complete.
3. To find out whether giving an agent explicit experimental-design knowledge changes its
   behaviour in a measurable way.

## Status

| Task | What it does | State |
|---|---|---|
| 1 Repo skeleton | Folders, tests, environment check | Done |
| 2 Workcell | Simulated STARlet, labware, real sealer, CFX Opus qPCR beside the robot, iSWAP moves | Done |
| Digital twin | 3D view with play / pause / step, paced arm motion, collision warnings | Done |
| 3 Hidden physics | Tm, primer dimers, efficiency, Cq and melt per well; the true optimum | Done |
| 4 Noise and faults | Pipetting error, read noise, failed tip pickups, edge evaporation, plate drift | Done |
| 5 Recipe and layout check | The six-field well recipe; impossible plates rejected with a reason | Done |
| 6 Wiring | Layout → robot pipettes, seals, cycles → noisy measurements | Done |
| 7 Run folder, costs, CLI | The game saved on disk, € and minutes counted, five commands for the agent | Done |
| 8 Three strategies | Random search, textbook protocol, Gaussian-process Bayesian optimisation | Done |
| 9 Scoring and plots | Success rate, regret, Ta margin and five cost axes; table and plots | Done |
| 10 Agent versions v0–v3 | Claude agents with growing guidance, each run in a sealed workspace | Done |
| 11 Guard before batches | The command guard splits commands like bash and checks only paths | Done |
| 12 Levels | Level 2: validate with a standard curve and measure six hidden samples; level 3: one sample carries a PCR inhibitor | Done |

**First results.** Baselines: textbook protocol 100 % success (€77.60), Gaussian process 95 %,
random search 65 %. The first v0 pilot (Claude Sonnet, seed 0, no advice) planned like the
textbook protocol unprompted and scored **regret 0.0** in 111 s: level 1 is too easy for Claude.

**Level 3 pilot (2026-12-20).** v0 Sonnet, seed 0, no advice: **6 of 6 samples right** in 186 s
(mean interval score 0.40, coverage 100 %, median fold error 1.07). Unprompted, it ran each sample
in a dilution series and caught the inhibited one, checked the others with plasmid spikes, and
estimated the trace sample from the fraction of positive wells. It used all 5 plates (€107.20).
Level 3 is still too easy for Claude.

**Next:** harder knobs, one at a time (see `docs/HANDOFF.md`), and the baselines at levels 2–3.

## Running it

Windows, Python 3.10, from the project root:

```
.venv\Scripts\python.exe -m pytest          # the test suite
.venv\Scripts\python.exe -m src.twin        # the 3D digital twin in the browser
.venv\Scripts\python.exe -m src.lab.truth_plot   # pictures of the hidden physics, to out/truth/
.venv\Scripts\python.exe -m src.scoring          # baselines' comparison table and plots, to out/scoring/
.venv\Scripts\python.exe -m src.agent.runner --version v0 --seed 0   # one sealed Claude agent run
.venv\Scripts\python.exe -m src.agent.runner --version v0 --seed 0 --level 3   # the same, at level 3
.venv\Scripts\python.exe -m src.scoring --level 2      # baselines at level 2, to out/scoring/level-2/
.venv\Scripts\python.exe -m src.scoring.agents         # score every agent run, to out/scoring/agents.md
```

Everything runs offline and simulated: no hardware, no network, no API key. The agent runner
starts a headless Claude Code session, so it uses your Claude Code login.

## Where to look

| File | What's in it |
|---|---|
| `docs/OVERVIEW.md` | The design: what gets built and how the pieces fit |
| `docs/DECISIONS.md` | Every design decision, dated, with the reasoning and what was rejected |
| `docs/GLOSSARY.md` | Lab terms and PyLabRobot terms, defined once |
| `docs/PLAN.md` | The numbered implementation tasks and the road ahead |
| `docs/plans/`, `docs/specs/` | Detailed plans and specs for individual phases |
| `docs/HANDOFF.md` | Where the project stands right now |
| `docs/LOG.md` | Append-only record of what was actually done, and what surprised us |
| `src/lab/` | The workcell, the hidden physics (`truth.py`), noise, recipe, wiring |
| `src/twin/` | The digital twin (run panel inside PyLabRobot's 3D viewer) |
| `tests/` | Tests |

If you are picking this project up cold, read `OVERVIEW.md`, then `HANDOFF.md`, then the tail
of `LOG.md`.

## Related

Sibling project "Racks, Not Coordinates": the same author's first PyLabRobot project,
simulating an Opentrons OT-2 loading gels from custom 3D-printed racks.
