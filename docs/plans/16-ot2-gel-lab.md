# Plan 16: the OT-2 gel lab

State of 2026-12-29. Everything is on branch `30-ot2-lab`, pushed, not merged into `13-cell-workcell`.
The owner has decided that it may be public. Not in the repository, on purpose: the original protocol, photos, films and printer files.

## What it is
A lab with one machine, an Opentrons OT-2, and the owner's own printed parts, for loading PCR samples into agarose gels. Three things on top of each other:
1. **The page** (`src/ot2/desk/`): one chooses strips, volumes, loading buffer and ladders, sees every sample in its well, ticks off the deck, presses Start.
2. **The protocol** (`src/ot2/gels/`): in PyLabRobot 1.0. `plan.py` works out what goes where, `load.py` is the run. `NOTES.md` there explains it all.
3. **The 3D lab** (`src/ot2/`, models in `src/plr_models/opentrons_ot2` and `gel_parts`): the robot does exactly that, with a check for collisions.

`gel.cmd` opens the page. `gel.cmd original` runs the faithful copy of the owner's first protocol (version 013, `src/ot2/protocol/`). Guide: `docs/ot2/README.md`.

## What the owner has decided
| | |
|---|---|
| Samples | always full strips, 2 to 12. Fewer than 16 samples are loaded by hand |
| Order | by the numbers on the printed racks: odd numbers in one strip, even ones in the other, so that they come out in order in the gel |
| Volumes | the page asks for both: what is in each tube, and what goes into each well. The buffer follows from what is in the tube |
| Choices | samples, buffer mixed in or not, ladder. "That's all the program should be able to do" |
| Ladder | chosen for each ladder well by itself: four for each gel, none, ladder 1 or ladder 2. At the left end (1, 25) it takes the place of the sample |
| Ladder at the left | straight from its tube into the gel, right after its strip, with the tip that stayed in the column. The strip is mixed and loaded with 7 tips in one go; no extra tips, tube 1 is not used |
| Rack spacing | 31.35 mm in the original was found by trying on the robot, and it worked. In the drawings it is 31.94, and the new protocol uses that |
| Page | three proposals; the one with the gel in the middle was built ("Super good!") |
| Views | things are shown whole, from where a person could stand: nothing is cut open |
| The original | stays as it was, faults included |

## What was wrong in the original
The table is in `src/ot2/gels/NOTES.md`, the full list in `src/ot2/protocol/NOTES.md`. The weightiest: from the third strip on the samples do not come out in the order
of the racks (line 1 ends with 17 25 19 27 21 29 23 31), so **older gels with more than two strips must be read in that order**; used tips are not noticed;
much buffer stops the run half way; strips 13 to 18 can be chosen but are never loaded.

## To discuss with the owner
1. **The air.** The original pushes 1 µL of air into the well after each sample, the new one keeps it in the tip. Was a bubble ever seen in the gel? Did a drop ever hang at the tip?
2. **The ladder at the left** (decided and built, see above) hangs on the 4th nozzle, because the back one does not reach that well. To try on the robot: does one tip sit tight there?
   60 µL of ladder must stay in a tube that is used for it, because the tip stays higher there. Is that acceptable?
3. **How much is loaded in practice?** The well holds about 11 µL (maker of the comb), the page warns above that.
4. **Mixing:** 5 times with 60 % at the bottom of the tube; the original 3 times, 1 mm higher. What did it look like with dye?
5. **Which strips and which 1.5 mL tubes** are used? Their insides are estimates.
6. **Does the pipette brush the ladder tubes in reality** at the tube of buffer? By the shapes the original does; the new one stays high there and needs 200 µL left in the tube.
7. **In the owner's timelapse** the pipette works with 6 tips and 2 empty nozzles. The protocol only has 8, 4 or 1. An older run?
8. **What next?** Trying it on a real OT-2 (the things to look at first: top of `NOTES.md`), merging this into the main lab branch, or leaving it as it is.

## Known and small
- Nothing has run on a real robot, and nothing here can connect to one.
- Used tips in the trash look like a bright white bundle. Samples can hardly be seen in their tubes, so each tube has a coloured ring.
- With 12 strips and too few tips the deck list scrolls a little on a small screen.
- A real printer, a tablet and a screen reader were not tried.
- `preview/deck.png` of the gel parts still shows two cut pieces of a strip that are gone.

## How it was checked
Whole suite 1953 tests green on `4c4bf22`, with the ladder straight into the gel, and all 81 slow tests.
The old and the new protocol were compared with Opentrons' own engine (same places, volumes and speeds). Each part had a draft, a fresh critic and at least one more full pass.
