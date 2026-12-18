# PCR Agent Lab

A simulated molecular-biology lab in which an AI agent designs, runs and interprets
PCR optimisation experiments — and can be scored honestly against baselines.

Learning project by Sirio. Started 2026-12-18.

## The one-paragraph version

A simulated workcell (liquid handler + sealer + qPCR cycler, with the liquid handler's
own internal gripper moving plates) is driven by PyLabRobot. On top of it sits a hidden
"physics" module that decides what a PCR reaction would really do, given the real
contents of each well, plus noise and occasional faults. An LLM agent is given a budget
and a handful of tools, and must find the best annealing temperature and Mg²⁺
concentration for a given primer pair. Several versions of the agent, differing only in
what domain knowledge they are given, are compared against random search, a textbook
protocol and a Gaussian-process optimiser on the same hidden truth and the same random
seed.

## Why it exists

1. To learn how multi-instrument lab automation actually works (drivers, orchestration,
   scheduling) rather than reading about it.
2. To build a closed-loop "AI runs experiments" system end to end, small but complete.
3. To find out whether giving an agent explicit experimental-design knowledge changes
   its behaviour in a measurable way.

## Where to look

| File | What's in it |
|---|---|
| `docs/OVERVIEW.md` | The design: what gets built and how the pieces fit |
| `docs/DECISIONS.md` | Every design decision, dated, with the reasoning and what was rejected |
| `docs/GLOSSARY.md` | Lab terms and PyLabRobot terms, defined once |
| `docs/PLAN.md` | Numbered implementation tasks |
| `docs/LOG.md` | Append-only record of what was actually done, and what surprised us |
| `src/` | Code |
| `tests/` | Tests |

If you are picking this project up cold, read `OVERVIEW.md`, then `DECISIONS.md`,
then the tail of `LOG.md`.

## Status

Phase 1 workcell built; a working digital twin (run panel inside PyLabRobot's 3D viewer) on
branch `02-digital-twin`. Start it with `.venv\Scripts\python.exe -m src.twin`. Where things
stand and what is next: `docs/HANDOFF.md`.

## Related

Sibling project `26. PyLab OT2 DALSA` ("Racks, Not Coordinates") — the same author's
first PyLabRobot project, simulating an Opentrons OT-2 loading gels from custom
3D-printed racks. Shared virtual environment knowledge, different subject.
