# Plan 15: the lab in PyLabRobot's own 3D viewer, with accurate machines and collision reports

Started on 2026-12-26, in progress. (The faults, called "plan 15" in older notes, get the next free number.)

## Goal, in the owner's words

Work inside PyLabRobot as much as possible and use its own 3D viewer. Every machine as accurate as PyLabRobot's Hamilton model: shape, size, looks, moving parts. A
report when physical things collide. There are no real machines, so the simulation is the cheap way to watch how things move, to try experiments, and to rehearse failures
and recoveries. Later perhaps a contribution to PyLabRobot. **Nothing is posted there (pull request, issue, forum) without a clear yes of the owner.**

## What is being built

State on 2026-12-27, 0:47. "Second pass done" = a fresh critic has checked the draft, the builder has fixed the list and gone through everything once more.

| Part | Branch | State |
|---|---|---|
| Shared Blender tools; MicroSpin; Cytomat warm and cold; freezer STX44; Cytation 5; Tecan; a4S sealer | `16-base`, `16-cytomat`, `16-freezer`, `16-cytation`, `16-tecan`, `16-sealer` | second pass done |
| BenchCel 4R, IntelliXcap 96, container room with racks and rail | `16-benchcel`, `16-capper`, `16-room` | second pass running |
| Collision reports, a module that needs only PyLabRobot (`docs/plr-collisions.md` on that branch) | `18-run-panel` | second pass done |
| Run panel in PyLabRobot's viewer: play, step, speed, list of steps, "run to here" | `18-run-panel` | critic: 4 must, 9 should; second pass running |
| Better look of the 3D view: light, shadows, quiet floor, buttons for good views | `19-look` | first version; now the speed with all machines |
| All machines, the room and the run panel together in one lab | `20-machines` | all machines stand as models and move while they work; next the collision check with the real shapes, then the whole suite, then a critic for the lab as a whole |

**Found on the way**

- Our room has the plate 35 mm too near to the front of the MicroSpin, and 5.5 mm too low (measured in two maker's pictures and a video). In the simulated lab the machine is moved, so the arm's ways stay.
- A flat plate (14 mm) needs the maker's adapter in the a4S sealer; the lab uses it.
- MicroSpin: the arm now goes in above the lower edge of the opening, then down, and leaves upwards, as in the maker's video. A flat plate (14 mm) is lower than the arm's straight fingers (33 mm), so
  beside the plate the fingers still stand in the machine's inner lip. A real arm needs fingers that hang below the hand. The same at the rails beside the plate of the Cytation 5. Open, a question of hardware.
- The models show more wrong hand-over places in the room files: Cytomats 66.5 mm to the side (checked twice), Tecan about 40 mm in height, Cytation about 73 mm in height, BenchCel about 40 mm in depth (all three confirmed by a second, independent measurement).
  The machines are moved, the arm's checked ways stay.
- PyLabRobot does not notice when a plate in the hand of the PF400 hits the arm's own column. Our check now does. The best candidate for a contribution; a bigger, general engine exists there as draft pull request 1470.
- People cannot open the doors of the Cytomats and of the freezer: 60 and 130 mm to the wall, about 490 are needed.
- Two ways of the arm at the middle turning place hit the plate that stands there. They are taken out on the collision branch.
- PyLabRobot's viewer: a page that is opened or reloaded after a plate has moved can stay empty. A possible first, small contribution.

The Hamilton STARlet and the PF400 arm come from PyLabRobot itself.

## Decided on 2026-12-26

| Decision | By |
|---|---|
| Accuracy like PyLabRobot's Hamilton model, for all machines, with moving parts; collision reports; PyLabRobot's viewer first | owner |
| Sources are what is public online, also videos (the owner has no photos or manuals) | owner |
| A newer Blender, and the skill sets text-to-cad, blender-skills (EL4CTEO), blender-to-web and blender-anything where they help | owner |
| Blender 5.2 LTS, used only by script. Skill sets are pinned copies to read; the program of text-to-cad is not run, because it sends usage data and updates itself. Its library build123d may be used alone | builder |
| Learning PyLabRobot goes on in a separate chat that changes no code of the lab | owner |
| A machine is one thing in the picture: no helper boxes, one click takes all of it. Only parts that move are separate | owner |
| Every result of a builder is a first draft: a critic, then a second full pass, a third if there is time | owner |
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
