# Plan 15: the lab in PyLabRobot's own 3D viewer, with accurate machines and collision reports

Started on 2026-12-26. **Built and approved by the owner on 2026-12-27**; what is left is at the end. (The faults, called "plan 15" in older notes, get the next free number.)

## Goal, in the owner's words

Work inside PyLabRobot as much as possible and use its own 3D viewer. Every machine as accurate as PyLabRobot's Hamilton model: shape, size, looks, moving parts. A
report when physical things collide. There are no real machines, so the simulation is the cheap way to watch how things move, to try experiments, and to rehearse failures
and recoveries. Later perhaps a contribution to PyLabRobot. **Nothing is posted there (pull request, issue, forum) without a clear yes of the owner.**

## What is being built

State on 2026-12-27, 9:20: **the complete lab is in `13-cell-workcell`.** All 1352 tests pass, the slow ones too, and every way of the arm in both rooms is free of collisions.

| Part | Passed |
|---|---|
| Eight machines and the container room | draft, critic, second full pass; MicroSpin, BenchCel and IntelliXcap also a third |
| Collision reports, run panel | draft, critic, second full pass |
| Look of the 3D view: light, shadows, true colours, a menu that goes to each machine, one click shows what a machine is and how to use it in an experiment | draft, critic, second full pass, second critic, third pass (what stands in the way of the plate, a machine or a collision is cut open) |
| Views the owner asked for after the first look: Top, Front wall, Back wall; follow a chosen plate or the arm; see-through | built, looked at and approved by the owner |
| The lab as a whole: speed "Auto", balance in the centrifuge | draft, critic, second full pass, third pass (the pipetting robot's channels move, its gripper is in the collision check), second critic |
| Corrected numbers in the reports of the machines | done |

**Found on the way**

- Our room has the plate 35 mm too near to the front of the MicroSpin, and 5.5 mm too low (measured in two maker's pictures and a video). In the simulated lab the machine is moved, so the arm's ways stay.
- A flat plate (14 mm) needs the maker's adapter in the a4S sealer; the lab uses it.
- MicroSpin: the arm now goes in above the lower edge of the opening, then down, and leaves upwards, as in the maker's video. With the true shape of its v23 fingers it passes every edge of every machine. What a real arm should know: the pads hold
  only the upper 5.7 mm of a flat plate, and at the centrifuge's lip there is no room to spare.
- The models show more wrong hand-over places in the room files: Cytomats 66.5 mm to the side (checked twice), Tecan about 40 mm in height, Cytation about 73 mm in height, BenchCel about 40 mm in depth (all three confirmed by a second, independent measurement).
  The machines are moved, the arm's checked ways stay.
- The STARlet's gripper only just reaches `robot.in`. For a real build the spot belongs about 80 mm further back.
- PyLabRobot's viewer holds back a new location for 0.05 s, but not a new rotation, so a turning part can stand beside its axis for one picture. We go around it. A second candidate for a contribution.
- PyLabRobot does not notice when a plate in the hand of the PF400 hits the arm's own column. Our check now does. The best candidate for a contribution; a bigger, general engine exists there as draft pull request 1470.
- People cannot open the doors of the Cytomats and of the freezer: 60 and 130 mm to the wall, about 490 are needed.
- Two ways of the arm at the middle turning place hit the plate that stands there. They are taken out on the collision branch.
- PyLabRobot's viewer: a page that is opened or reloaded after a plate has moved can stay empty. A possible first, small contribution.
- PyLabRobot's simulated STAR lets returned tips go 52 mm above the rack (`simulator.py`, `_record_tip_command`: for a drop it adds the length of the tip). Our lab goes down to the right height by itself. Another candidate for a contribution.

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

## Decided on 2026-12-27

| Decision | By |
|---|---|
| Views Top, Front wall, Back wall; follow a chosen plate or the arm, the camera keeps the owner's angle and zoom; see-through for housings, racks and shelves while the arm, the plates and moving parts stay solid; the Facility Tree starts closed | owner |
| See-through as built: thin glass with fine edges, racks almost gone, doors and lids as darker glass | owner, from pictures |
| Two chats side by side. This plan and the full lab in one; in the other the exercise page (`my_experiments/player.py`), one machine at a time. Work goes from one to the other only if the owner says so | owner |

Open: does PyLabRobot's viewer replace our own page? In which form and size to contribute? Each post there still needs the owner's yes.

## Rules for the models

- Every size and motion has a source and a label: `published`, `code`, `measured` (in a public drawing, photo or video, with its uncertainty) or `estimate`. Each machine has a `spec.json`, a Blender script
  `build.py`, one GLB for the body and one for every moving part, PyLabRobot resources, notes and small preview pictures, in `src/plr_models/MACHINE/`.
- Nothing by others goes into this public repository: no photos, no maker's CAD, no model files of PyLabRobot's pull requests, no logos.
- Each model is compared with at least three real photos. Moving parts are separate PyLabRobot resources, because the viewer moves only those.
- Format: metres, Z up, origin at the left front bottom corner; see `docs/equipment/deep-dive/integration-3d.md` §2.

## What is left

**Questions for the owner, none answered yet**

1. May the first small repair be posted to PyLabRobot (the viewer's page that stays empty after a reload)? The text is ready. No answer means no. The owner's e-mail address must be hidden on GitHub first.
2. A licence for this repository (advice: MIT), and may the 3D models be given away? Needed before any model is offered to PyLabRobot.
3. Does PyLabRobot's viewer replace our own older page for good? Should it also show the version with the mock servers?
4. For a real build: more room for the doors of the Cytomats and the freezer, for people at the waste bin (138 to 176 mm now), and `robot.in` about 80 mm further back.

**Known and open in the lab**

- Machines never fail with `--simulated`, and after a collision the run is over. That is the next plan: faults and recovery, with the notes in `13-cell-workcell-state.md`.
- The collision check does not know the eight channels, nor the pipetting robot's gripper inside the robot. Tips never run out.
- The program does not plan which way round a plate lands on the pipetting robot; it only gives a remark if the plate stands turned.
- The cold store has 42 slots in reality, the lab uses 32. The freezer may be twice as slow as our film (12 s).
- Following from near runs at 32 to 41 pictures a second. Small rail numbers on the robot's deck are sometimes half drawn. A forgotten `await` is explained clearly only after Play.
- Backs and insides that no public picture shows are guesses; each model says so in its `NOTES.md`.
