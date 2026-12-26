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
| Layout | **D**: PF400 on a 2.0 m floor rail in the centre, reader and centrifuge in racks on the front wall, STARlet on the back wall, Cytomat sideways at the rail end | The arm reaches all four hand-over points; no overlaps in the layout script |
| Arm column | 1160 mm of vertical travel | Hand-overs lie 645 to 1088 mm above the floor; the PF400 report gives about 155 to 1315 mm for this column |
| STARlet autoload | Leave it out | With it, 431 mm stays free opposite the reader; the arm needs 604 mm to turn |

## Still open

1. Confirm layout D and its rail. PyLabRobot refuses pick and place on a rail, so we would write that part.
2. Standard or extended arm: **the two reports disagree.** `container-room.md` takes the standard arm, because the
   extended one can turn only at one end of the rail. `pf400.md` takes the extended one. Settle it with one
   reach-and-collision script over layout D.
3. Check the arm in detail: its paths between stations, and whether it touches the MicroSpin housing. Arm and
   gripper sizes in layout D must be compared with the PF400 report.
4. Plate sealer: which model, where it stands, and which seal. **Culture plates must breathe**, so a
   gas-tight seal is only for plates that do not go back to the incubator.
5. Membrane or lid on the culture plates (brief, open decision 1). Set aside with the biology.
6. Scope of the first run: how many plates, how many simulated days, and what "it works" means.

## Research status

| Report | Status |
|---|---|
| Cytomat, MicroSpin, Cytation 5, Hamilton STAR, mock servers, 3D and hand-overs | finished |
| Container room | finished, with layouts A, B, C and D |
| PF400 | report written; its agent was still making last changes at 13:40 |
| Plate sealer | in progress |
| Tube capper/decapper (LVL Technologies SAFE) | in progress |

## Before the reports are committed

- Done: the link to a container specification marked confidential, and figures resting on it alone, are gone.
- Check the finished reports against each other: machine sizes, hand-over heights and arm reach.
- Real reply texts are partly inferred from PyLabRobot's code. Keep the `label` on each one.

## Next steps

1. Check layout D against the PF400 report, then confirm the layout.
2. Finish the plate sealer report, and use the freed manual-bench space of layout D if the arm can reach it.
3. Settle the open points above.
4. Write the design document, then numbered task files, as for the earlier plans.
5. Build one machine first: the MicroSpin mock with faults, because its mock server already exists.
