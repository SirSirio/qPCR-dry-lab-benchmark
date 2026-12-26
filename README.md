# qPCR Dry-Lab Benchmark

Can an AI agent do experimental science, not just talk about it? This project tests that in a
simulated lab. An agent designs qPCR experiments, runs them on a virtual liquid-handling robot,
reads noisy results and has to reach the right answer, while the physics that decides every
outcome stays hidden from it. Its work is then scored against classic strategies given the same
budget and the same hidden truth.

A self-directed project by Sirio, started December 2026.

## Why I built it

I wanted to understand how laboratory automation works in practice: how a liquid handler, a plate
sealer and a qPCR machine are driven and coordinated, and what goes wrong between them. I don't
have access to a robotic lab, so I built the closest thing I could: a simulation that is faithful
where it matters.

- **Real instruments.** A Hamilton STARlet liquid handler, a Hamilton plate sealer and a Bio-Rad
  CFX Opus 96 qPCR machine, with dimensions from manufacturer datasheets, driven through
  [PyLabRobot](https://github.com/PyLabRobot/pylabrobot), the open-source library used to control
  real lab robots. The robot's own gripper moves plates between instruments.
- **Real chemistry.** Primer melting temperatures and primer-dimer formation come from published
  nearest-neighbour thermodynamics ([primer3](https://github.com/libnano/primer3-py)), on the real
  pUC19 plasmid sequence.
- **A lab that misbehaves.** Pipetting error, evaporation in edge wells, plate-to-plate drift and
  failed tip pickups, so that good results need good experimental habits.

The second question is scientific: if you give an AI agent explicit knowledge of experimental
design, does it experiment differently, in a way you can measure?

## The experiment

The task is assay development: set up a qPCR test that counts copies of the pUC19 plasmid. The
agent chooses between two primer pairs (one clean, one prone to primer dimers) and must find the
best annealing temperature, Mg²⁺ concentration and primer amount, with a budget of a few 96-well
plates.

**The trap.** Below a certain annealing temperature the signal appears to improve while the
product quietly turns into primer dimer. An agent that optimises the number alone walks off that
cliff. Melt curves and no-template controls reveal it, but only if the agent chooses to spend
wells on them: there is no "add controls" button.

The task comes in three levels, and the agent is never told which one it is playing:

| Level | What the agent must do |
|---|---|
| 1 | Develop the assay: pick the primer pair and the three settings |
| 2 | Then validate it with a standard curve and measure six samples of unknown concentration, each reported with a 95 % range |
| 3 | The same, but one sample secretly contains a PCR inhibitor |

Mistakes carry forward: a poor choice during development shows up later as wrong measurements.

## How it works

```
  AI agent (sealed workspace)        classic strategies
            │  plate layout                 │
            └───────────────┬───────────────┘
                            ▼
      layout check: impossible plates refused, with a reason
                            ▼
      PyLabRobot: robot pipettes → sealer seals → qPCR machine cycles and reads
                            ▼
      hidden physics + noise and faults      ← the agent never sees this
                            ▼
      noisy Cq values and melt curves go back to the agent
```

- **Fair comparison.** Every contender gets the same plate budget, the same hidden truth and the
  same random seed. Cost is tracked in plates, wells, euros, simulated lab minutes and tool calls.
- **Baselines.** Random search; the textbook protocol (predict the melting temperature, run a
  gradient around it, refine, confirm in triplicate); and Bayesian optimisation with a Gaussian
  process.
- **AI agents.** Claude runs headless, one round at a time, in a sealed workspace outside the
  project, with a command guard and an audit of everything it did. Automated tests check that no
  agent code can import the hidden physics.
- **Agent versions.** The model stays the same; only the advice changes:

  | Version | Given |
  |---|---|
  | v0 | The lab commands only |
  | v1 | + experimental-design knowledge: controls, replicates, randomising plate position |
  | v2 | + the winner's curse, and pre-registered pass/fail criteria |
  | v3 | + freedom to write and run its own analysis code |

- **Scoring.** Level 1: success rate, regret in PCR cycles, and how much safety margin the chosen
  temperature has. Levels 2 and 3: each reported range is judged with the interval score (Gneiting
  & Raftery, 2007), which rewards ranges that are both narrow and right.
- **Digital twin.** A 3D view inside PyLabRobot's own viewer, with play, pause and step, paced arm
  motion and collision warnings, to check a protocol by watching it.

## Results so far

Before running anything I wrote down my expectation: Bayesian optimisation should win on pure
optimisation, and an AI agent should win when the lab misbehaves, because that takes noticing
that something is wrong rather than optimising harder.

**Level 1 baselines** (20 seeds each):

| Strategy | Success rate | Median cost |
|---|---|---|
| Textbook protocol | 100 % | €77.60 |
| Bayesian optimisation | 95 % | €115.20 |
| Random search | 65 % | €115.20 |

These were computed before random sampling of template molecules was added, and are being re-run.

**Level 3 baselines:** the textbook way of measuring misses the inhibited sample on all 20 seeds,
reading it about ten times too low. A more careful recipe, which also tests every sample diluted
1:10, catches it every time.

**Claude (Sonnet, version v0, no advice):**

- Level 1: found the optimum in under two minutes. Without being told, it planned the way the
  textbook protocol does.
- Level 3: all six samples measured correctly, every true value inside its stated range. It ran
  each sample as a dilution series and spotted the inhibited one, ruled out inhibition in other
  samples with spike-in controls, and estimated the faintest sample from the share of positive
  wells, which is how digital PCR works. It used the full budget: 5 plates, €107.20.

**What this means.** One run per level is a signal, not a conclusion, but the task is not yet hard
enough to tell a good agent from a great one. The next step is to make it harder one variable at a
time, starting with a single measuring plate, which forces a real trade-off between replicates,
dilutions and controls.

## Things that surprised me

- **A score can hide everything.** My first metric, regret (how many cycles worse than the true
  optimum), was zero for nearly every strategy, because the optimum sits on a broad plateau. I
  added a success rate, the cost of succeeding and a robustness margin beside it.
- **Testing an AI fairly is an engineering problem.** An example in the agent's instructions
  happened to demonstrate the exact check the agent was being tested on. I stopped that run and
  fixed the text. Closing every way for an agent to read files it shouldn't took several rounds.
- **Simulators keep their own coordinate frames.** PyLabRobot reports the gripper in the robot's
  frame and labware in the room's frame. Until the two were reconciled, the drawn gripper and the
  plate it carried disagreed.
- **Real hardware shapes the design.** Gradient qPCR blocks vary temperature by row only, so an
  experiment's layout has to follow the instrument, not the other way round.

## Status

All twelve build stages are done, from the robot workcell and hidden physics to agent runs and the
three levels, with 516 automated tests, all passing. Next: re-run the baselines at every level, run the
agent on more seeds, add a harder level 4, and pilot agent versions v1 to v3. Further out, an agent
that rewrites its own instructions from its past runs, and measuring gene expression from cDNA.

## Running it

Windows, Python 3.10, from the project root. Everything runs offline and simulated: no hardware,
no network, no API key.

```
.venv\Scripts\python.exe -m pytest                  # the test suite
.venv\Scripts\python.exe -m src.twin                # the 3D digital twin in the browser
.venv\Scripts\python.exe -m src.lab.truth_plot      # pictures of the hidden physics, to out/truth/
.venv\Scripts\python.exe -m src.scoring             # baselines: comparison table and plots, to out/scoring/
.venv\Scripts\python.exe -m src.scoring --level 3   # baselines at level 3
.venv\Scripts\python.exe -m src.agent.runner --version v0 --seed 0 --level 3   # one sealed agent run
.venv\Scripts\python.exe -m src.scoring.agents      # score every agent run, to out/scoring/agents.md
```

The agent runner starts a headless Claude Code session, so it needs a Claude Code login.

## Where to look

| Path | What's in it |
|---|---|
| `docs/OVERVIEW.md` | The design: what is simulated, and how the pieces fit |
| `docs/DECISIONS.md` | Every design decision, dated, with the reasoning and what was rejected |
| `docs/LOG.md` | A dated record of what was built and what surprised me |
| `docs/GLOSSARY.md` | Lab and PyLabRobot terms, each defined once |
| `docs/cell/README.md`, `docs/cell/first-experiment.md` | A second project in this repository, a digital model of an automated lab: how to run it, and a first experiment step by step |
| `docs/PLAN.md`, `docs/plans/` | The build stages and the road ahead |
| `docs/HANDOFF.md` | Current status and next steps |
| `src/lab/` | The workcell, hidden physics (`truth.py`), noise, recipe and the lab commands |
| `src/strategies/`, `src/agent/`, `src/scoring/` | Baselines, the sealed agent runner, scoring |
| `src/twin/` | The digital twin |
| `agents/` | The instructions each agent version receives |

## Credits

Built on [PyLabRobot](https://github.com/PyLabRobot/pylabrobot) (MIT) and
[primer3-py](https://github.com/libnano/primer3-py). The pUC19 sequence is from New England
Biolabs (see `data/README.md`). Ideas borrowed from other open-source work are credited in
`NOTICE`.
