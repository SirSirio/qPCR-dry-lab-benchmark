# Cell workcell: where we are

State on 2026-12-26. Read this first when picking the work up again. It continues
[13-cell-workcell-brief.md](13-cell-workcell-brief.md); where the two disagree, this file is newer.
The research behind it is in [../equipment/deep-dive/](../equipment/deep-dive/README.md).

**Stage: plan 14 is built, the healthy lab runs. In progress: [plan 15](15-accurate-3d-in-pylabrobot.md), accurate machines and collision reports in PyLabRobot's 3D viewer. The faults come after it; where notes below say "plan 15", they mean the plan for the faults. Branch: `13-cell-workcell`.**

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
| The workcell includes a **tube capper/decapper** (model: see below) | 2026-12-26 |
| Who fixes a fault: **both**. The program fixes the simple, safe cases and calls Sirio for the rest | 2026-12-26 |
| The workcell needs stacks of plates and tips; plates in an **Agilent BenchCel 4R** | 2026-12-26 |
| Capper: the **Azenta IntelliXcap 96**, body and messages, with LVL tubes and racks. Replaces the LVL machine and the short-lived idea of an LVL body with IntelliXcap messages | 2026-12-26 |
| A place for racks of **empty tubes** that the arm can take | 2026-12-26 |
| Sealer on a shelf, not on the ground; one long rack per wall with one depth; several turning places at different heights; use the space under the pipetting robot | 2026-12-26 |
| Two readers: Tecan Infinite M Plex and Cytation 5. **Two room versions are kept and compared. Main one, built first: G**, both readers on shelves, served by the arm, and two plate spots (in and out) at the STARlet. Second one: F, Cytation loaded by the STARlet's gripper | 2026-12-26 |
| Sirio has little time: the focus is the design, not the coding | 2026-12-26 |
| Room: a 20 ft standard-height **refrigerated container**, 5451 x 2290 x 2264 mm inside, as in the reference photo | 2026-12-26 |
| Machines: STARlet, PF400 on a rail, Cytomat warm, Cytomat cold (C425-LiN), freezer Liconic STX44-DF, Cytation 5, MicroSpin, a4S sealer, IntelliXcap 96, BenchCel 4R | 2026-12-26 |

## Recommended, not yet confirmed by Sirio

| Question | Recommendation | Why |
|---|---|---|
| Incubator model | Cytomat 2 C450-LiN | The Cytomat 5 does not shake |
| Liquid handler size | STARlet | A STAR leaves too little space for an arm in 20 ft |
| Reading cell density | Dilute a sample into a flat 96-well plate | The 24 deep-well plate does not fit the reader |
| Who carries culture plates | The separate arm | The plate is over the STAR grippers' height limit |
| PyLabRobot version | `main` at commit d176232, in its own environment | The STAR pressure limits, Cytomat LiN and PF400 simulator need it |
| Lab clock | Fast while machines work, jumps when nothing happens | Two weeks ran in 24.5 s in a prototype |
| Hidden mode | About one run in four has no fault, and the player knows this rule | Otherwise the player always expects a fault |
| Machines on shelves | Yes, on one long wall | Saves floor space |
| Arm length | **Extended**, with the v23 gripper | In layout D it reaches the Cytomat from 220 mm of rail; the standard arm only from the last 60 mm. Both can turn at every tested rail position (`pf400.md` §5) |
| Plate sealer | Azenta a4S, on a shelf in the front left corner | Only sealer PyLabRobot rates "full"; public command manual; no compressed air |
| Layout | **G** (`prototypes/container-room/layout_g.py`, `layout_g.json`) is the main version, F the second. Rules and comparison: [layout-rules.md](../equipment/deep-dive/layout-rules.md) | No overlaps; collision-free path, with plate, to every arm spot in both (measured in the model). G: readers in the middle of the back wall, 1.6 m from the centrifuge, supplies on a low shelf under the STARlet |
| Arm column | 1160 mm of vertical travel | Plate seats lie 264 to 1214 mm above the floor; the PF400 report gives about 155 to 1315 mm for this column |
| STARlet autoload | Leave it out | With it, 431 mm stays free opposite the reader; the arm needs 604 mm to turn |

## Still open

1. Write our own pick and place on the rail: PyLabRobot refuses both there.
2. Layouts F and G, still assumed: BenchCel nest place and plate direction, sealer seat height, reader tray height, all shelf and
   stand heights. Tightest: buffer 1 and tips 1 with 10 mm air, STARlet spots 20 mm, MicroSpin 31 mm. Doors for people (Cytomats, freezer) face the wall:
   pull the machine out to open them.
3. The Cytomats and the freezer want the long sides gripped, all other arm spots the short sides (`layout-rules.md`, rule 3).
   In F the arm cannot take a plate from the Cytation: the plate lies 3 mm in front of the reader, no room for the
   fingers (tested). It reaches the Cytation through the STARlet nest, one hand-over more.
   Tecan: PyLabRobot has a v0 driver for the Infinite "M" models over USB (`legacy/plate_reading/tecan/infinite_backend.py`),
   status "mostly", no simulator; M Plex not named there. It can ask if a plate is on the tray. Maker's manual: 425 x 457 x
   253 mm, plate up to 23 mm with lid, load limit 100 g, 100 mm free behind. Tray height and reach: our assumption.
   The two STARlet spots (seats 915 and 1065 mm, 130 mm apart) lie inside the published iSWAP window (97 mm, 78-360 mm above
   its bench). The iSWAP's own path to them is not checked. It shares the arm with the pipettes: no pipetting while it moves.
4. Compressed air for the BenchCel (0.65-0.69 MPa, maker's guide): place of the compressor not decided. Seal type on
   plates: **culture plates must breathe**, so a gas-tight seal is only for plates that do not go back to the incubator.
5. Membrane or lid on the culture plates (brief, open decision 1). Set aside with the biology.
6. Scope of the first run: how many plates, how many simulated days, and what "it works" means.
7. Tip boxes: the BenchCel driver on main accepts only `Plate` (`benchcel.py:1272`, `code`). They stand on the storage
   shelves (400, 700, 1000 mm), which the arm reaches.
8. Freezer Liconic STX44-DF: PyLabRobot main moves plates but reads sub-zero temperatures wrongly; open PR #1513 handles
   them, not tested on hardware. How the machine really sends negative numbers: `not found`. Sizes and hand-over point:
   [flyer](https://www.liconic.com/files_flyer/STX44_Flyer_2026.pdf). -80 °C units are far too big: keep -80 outside the
   robot's reach. The IntelliXcap is not for frozen tubes: thaw first. The cold Cytomat needs a chiller (200 x 430 x 581 mm,
   under the STARlet table).
9. Container sizes come from a dealer's page for a very similar unit:
   <https://www.braun-container.de/container/kuehlcontainer/kuehlcontainer-standard/kuehlcontainer-20-fuss-standard/>.
   Already insulated, so subtract no wall panels.
10. gRPC (our note, not a request from Sirio): PyLabRobot main has `pylabrobot/rpc` (device status, jobs), and open PR #1520 adds a VSpin service
   whose jobs carry a request ID, so a repeat after a lost answer does not start a second spin. Candidate for the layer
   between the workflow and our machine drivers. The mocks below it still speak each machine's own protocol.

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

## Notes for plan 15, from the build and its reviews

- **Decide first:** no mock can be told anything while it runs ("a person freed the shovel", "the bottle was changed"). Either one private connection
  per mock, or a table of conditions in the hidden world that the mocks ask.
- A silent machine is noticed after our limit in lab time. If no other machine works, lab time runs at speed 1, so 300 s are five real minutes: choose smaller limits.
- A mock that never ends a motion must leave the clock, or the clock can never jump again.
- A dropped plate: the arm's mock must also let its jaws close, or the program goes on believing that it holds the plate.
- After TooSlow or a cancelled call: stop the control object and make a new one. `Lab.connect` closes everything when a start fails, so `clear_error()` of the
  incubator cannot be reached through `Lab` yet. A plate's own slot survives a reconnect, not a new program: read it from the journal.
- The clock's `rate` shows that some machine works. Decide whether the page may show it in hidden mode.
- The private folder of a run has a name that can be guessed. Hidden mode needs a random part, and for an AI a separate account.
- A server that is reset while it accepts a client can stop listening (Python 3.10 on Windows). Plan 15 cuts lines on purpose.
- Two stand-stills end with a clear message, not with a solution: in room F one plate in the picture reader and the next in the nest; a freezer plate for the
  Tecan while the Tecan's plate wants the freezer.
- A plate in the freezer counts as "outside". Open: should it?

## Which driver for which machine (owner, 2026-12-26)

**Rule: where one of the pull requests in [claudio-pull-requests.md](../equipment/claudio-pull-requests.md) covers a machine, our lab uses that code.**

- Already so: the MicroSpin (#1047, driver and mock server) and the two Cytomat models (#1739). Both are merged and in our installed version.
- To do when a stand-in becomes a real mock server: the BenchCel (#1143, merged; its first version #1109, closed, has a mock server to start from) and the
  Cytation 5 (#1745 to #1749, merged; #1750 to #1754 were open on 2026-12-25).
- Look at again before the faults: #1734 (opens a lost serial port again; our incubators use a serial line), #1735 and #1736 (STAR gripper and replies). Open on
  2026-12-25. Check their state first. An open one is not in our installed version: take it only at a fixed commit and with our tests.

## Next steps

Order as in the design: faults and hidden mode (stages 4, 5), an AI that runs the lab (6), room comparison (7), then the other machines. The healthy lab (stages 0 to 3)
is built: [14-lab-running.md](14-lab-running.md), [../cell/README.md](../cell/README.md).
