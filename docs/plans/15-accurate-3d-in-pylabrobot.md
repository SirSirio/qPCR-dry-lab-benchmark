# Plan 15: the lab in PyLabRobot's own 3D viewer, with accurate machines and collision reports

Started on 2026-12-26, in progress. (The faults, called "plan 15" in older notes, get the next free number.)

## Goal, in the owner's words

Work inside PyLabRobot as much as possible and use its own 3D viewer. Every machine as accurate as PyLabRobot's Hamilton model: shape, size, looks, moving parts. A
report when physical things collide. There are no real machines, so the simulation is the cheap way to watch how things move, to try experiments, and to rehearse failures
and recoveries. Later perhaps a contribution to PyLabRobot. **Nothing is posted there (pull request, issue, forum) without a clear yes of the owner.**

## What is being built

| Part | Branch | State on 2026-12-26 |
|---|---|---|
| Collision reports, with the ideas of the older qPCR twin (`src/twin/collisions.py`); a module that needs only PyLabRobot | `15-plr-collisions` | started |
| Shared Blender tools, and the MicroSpin | `16-base` | started |
| Cytomat (warm and cold), Cytation 5, Tecan, a4S sealer, IntelliXcap 96, BenchCel 4R, freezer STX44 | `16-cytomat`, `16-cytation`, `16-tecan`, `16-sealer`, `16-capper`, `16-benchcel`, `16-freezer` | started, one builder each |
| Container room, racks, rail of the arm | `16-room` | started |

The Hamilton STARlet and the PF400 arm come from PyLabRobot itself.

## Decided on 2026-12-26

| Decision | By |
|---|---|
| Accuracy like PyLabRobot's Hamilton model, for all machines, with moving parts; collision reports; PyLabRobot's viewer first | owner |
| Sources are what is public online, also videos (the owner has no photos or manuals) | owner |
| A newer Blender, and the skill sets text-to-cad, blender-skills (EL4CTEO), blender-to-web and blender-anything where they help | owner |
| Blender 5.2 LTS, used only by script. Skill sets are pinned copies to read; the program of text-to-cad is not run, because it sends usage data and updates itself. Its library build123d may be used alone | builder |
| Learning PyLabRobot goes on in a separate chat that changes no code of the lab | owner |
| Direction: machines in 3D and collision reports together, as a better simulation environment that can stand in for a physical lab. A contribution to PyLabRobot is wanted | owner |

Open: does PyLabRobot's viewer replace our own page? In which form and size to contribute? Each post there still needs the owner's yes.

## Rules for the models

- Every size and motion has a source and a label: `published`, `code`, `measured` (in a public drawing, photo or video, with its uncertainty) or `estimate`. Each machine has a `spec.json`, a Blender script
  `build.py`, one GLB for the body and one for every moving part, PyLabRobot resources, notes and small preview pictures, in `src/plr_models/MACHINE/`.
- Nothing by others goes into this public repository: no photos, no maker's CAD, no model files of PyLabRobot's pull requests, no logos.
- Each model is compared with at least three real photos. Moving parts are separate PyLabRobot resources, because the viewer moves only those.
- Format: metres, Z up, origin at the left front bottom corner; see `docs/equipment/deep-dive/integration-3d.md` §2.

## Next steps

1. Check each model with the owner: preview pictures and a list of the guesses.
2. Put the models into the simulated lab (`--simulated --viewer`), so that gates, trays and rotors move at the right moment.
3. Collision check with the new shapes, first boxes, later finer shapes.
4. Decide with the owner: does PyLabRobot's viewer replace our own page? Should it also show the version with the mock servers?
5. Then faults and recovery, with the notes in `13-cell-workcell-state.md`.
6. Prepare the contribution to PyLabRobot: first look at what exists there (pull requests 1470 and 1484), then a proposal for the owner.
