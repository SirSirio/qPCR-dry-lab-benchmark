# Cell workcell: where we are

State on 2026-12-26. Read this first when picking the work up again. It continues
[13-cell-workcell-brief.md](13-cell-workcell-brief.md); where the two disagree, this file is newer.
The research behind it is in [../equipment/deep-dive/](../equipment/deep-dive/README.md).

**Stage: research. Nothing of the workcell is built yet. Branch: `13-cell-workcell`.**

## Goal

A **digital model** of an automated lab in a shipping container. It is not a digital shadow or a digital
twin, because no real machine is connected.

- Every machine is an independent **mock server** that answers like the real one.
- One PyLabRobot 1.0 beta program controls all of them. The machines never talk to each other.
- The purpose is to practise noticing, diagnosing and recovering from failures.

| Mode | What happens |
|---|---|
| 1. Healthy | Everything works |
| 2. Known faults | Sirio chooses what breaks and when |
| 3. Hidden faults | Random faults, kept secret until the end; Sirio investigates |

## Focus: automation

Sirio, 2026-12-26: **focus on automation; biology is set aside for now.** Work on machines, drivers, mock
servers, messages, faults, recovery, scheduling, hand-overs and the 3D view. A plate is simply an object with
an identity, a place, a size and a deadline. Leave the open questions about culture conditions, membranes
and plate contents alone unless Sirio brings them back.

## Decided by Sirio

| Decision | Date |
|---|---|
| The right name is "digital model" | 2026-12-26 |
| One mock server per machine, with the three modes above | 2026-12-26 |
| Machines: Hamilton STAR family, Cytomat incubator, plate centrifuge, plate reader | 2026-12-26 |
| PF400 is the arm to research (best supported of the three arms in PyLabRobot) | 2026-12-26 |
| Arm in the centre of the container, machines along both long walls | 2026-12-26 |
| Everything is automated and nobody is inside; no manual pipettes in the model | 2026-12-26 |
| The workcell includes a **plate sealer** (model not chosen yet) | 2026-12-26 |
| The workcell includes a **tube capper/decapper**: LVL Technologies SAFE | 2026-12-26 |
| Who fixes a fault: **both**. The program fixes the simple, safe cases and calls Sirio for the rest | 2026-12-26 |
| The workcell needs stacks of plates and tips; plates in an **Agilent BenchCel 4R** | 2026-12-26 |

## Recommended, not yet confirmed by Sirio

| Question | Recommendation | Why |
|---|---|---|
| Incubator model | Cytomat 2 C450-LiN | The Cytomat 5 does not shake |
| Liquid handler size | STARlet | A STAR leaves too little space for an arm in 20 ft |
| Container | 20 ft high cube, room about 5718 x 2192 x 2498 mm (estimate) | A standard one leaves about 2.0 m under the ducts |
| Reading cell density | Dilute a sample into a flat 96-well plate | The 24 deep-well plate does not fit the reader |
| Who carries culture plates | The separate arm | The plate is over the STAR grippers' height limit |
| PyLabRobot version | `main` at commit d176232, in its own environment | The STAR pressure limits, Cytomat LiN and PF400 simulator need it |
| Lab clock | Fast while machines work, jumps when nothing happens | Two weeks ran in 24.5 s in a prototype |
| Hidden mode | About one run in four has no fault, and the player knows this rule | Otherwise the player always expects a fault |
| Machines on shelves | Yes, on one long wall | Saves floor space |
| Arm length | **Extended**, with the v23 gripper | In layout D it reaches the Cytomat from 220 mm of rail; the standard arm only from the last 60 mm. Both can turn at every tested rail position (`pf400.md` §5) |
| Plate sealer | Azenta a4S, on a low stand between STARlet and Cytomat | Only sealer PyLabRobot rates "full"; public command manual; no compressed air |
| Capper | Build the mock as an Azenta IntelliXcap 96 with LVL tubes | LVL publishes no commands and PyLabRobot has no LVL driver. **Replaces the machine Sirio named, so Sirio must agree** |
| Layout | **D**: PF400 on a 2.0 m floor rail in the centre, reader and centrifuge in racks on the front wall, STARlet on the back wall, Cytomat sideways at the rail end | The arm reaches all four hand-over points; no overlaps in the layout script |
| Arm column | 1160 mm of vertical travel | Hand-overs lie 645 to 1088 mm above the floor; the PF400 report gives about 155 to 1315 mm for this column |
| STARlet autoload | Leave it out | With it, 431 mm stays free opposite the reader; the arm needs 604 mm to turn |

## Still open

1. Confirm layout D and its rail. PyLabRobot refuses pick and place on a rail, so we would write that part.
2. Redo layout D with the extended arm, sealer, capper, BenchCel and cold store, without the manual bench (the arm
   cannot reach that space). Correct the arm sizes in `layoutd.py` as listed in `pf400.md` §5.
3. Check the arm's paths between stations. Only the end positions and the turn were checked.
4. Capper: LVL or IntelliXcap (above). Seal type on the plates: **culture plates must breathe**, so a
   gas-tight seal is only for plates that do not go back to the incubator.
5. Membrane or lid on the culture plates (brief, open decision 1). Set aside with the biology.
6. Scope of the first run: how many plates, how many simulated days, and what "it works" means.
7. Tip boxes: the BenchCel driver on main accepts only `Plate` (`benchcel.py:1272`, `code`), so tips need another place.
   Proposal: the four-level storage rack of layout D, served by the arm. Reach not checked.
8. Cold storage: fridge, freezer or both. Candidates on main: HighRes TundraStore (-20 to 4 °C, TCP, "not
   hardware-verified") and Liconic STX (serial, experimental; `_DF` is the deep freezer). The TundraStore 3D file in
   PR 1484 measures 864 x 914 x 1397 mm. Neither the BenchCel nor a cold store is in layout D yet.

## Research status

| Report | Status |
|---|---|
| Cytomat, MicroSpin, Cytation 5, Hamilton STAR, mock servers, 3D and hand-overs | finished |
| Container room | finished, with layouts A, B, C and D |
| PF400 | finished |
| Plate sealer | finished |
| Tube capper/decapper | finished |

## Before the reports are committed

- Done: links to a container specification and a sealer drawing marked confidential are gone. Sealer sizes now rest on
  the open manual and 3D file; its plate seat height is only a working assumption.
- Check the finished reports against each other: machine sizes, hand-over heights and arm reach.
- Real reply texts are partly inferred from PyLabRobot's code. Keep the `label` on each one.

## Next steps

1. Settle the capper model and the cold store with Sirio.
2. Redo layout D with all machines and confirm it.
3. Settle the open points above.
4. Write the design document, then numbered task files, as for the earlier plans.
5. Build one machine first: the MicroSpin mock with faults, because its mock server already exists.
