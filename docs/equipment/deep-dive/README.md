# Deep dives: the machines of the cell workcell

Research reports, written on 2026-12-26 by one agent each (ten reports), for the **digital model** of a
multi-machine lab (see [../../plans/13-cell-workcell-state.md](../../plans/13-cell-workcell-state.md)).
**Corrected on 2026-12-27:** the 3D models in `src/plr_models` measured the machines again. Better numbers stand in the reports with that date; the full list with
sources is in each model's `NOTES.md` and `spec.json`. Every report follows the same shape, and every number carries a source and
one of these labels: `published`, `reseller`, `code`, `measured`, `estimate`, `not found`.

Each report has a `.md` for people and a `.json` with the same numbers for code to read.

| Report | Subject | State |
|---|---|---|
| [cytomat](cytomat.md) | Thermo Cytomat incubator | done |
| [microspin](microspin.md) | HighRes MicroSpin plate centrifuge | done |
| [plate-reader](plate-reader.md) | Agilent BioTek Cytation 5, with a note on the CLARIOstar | done |
| [hamilton-star](hamilton-star.md) | Hamilton STARlet and its iSWAP gripper | done |
| [mock-servers](mock-servers.md) | The shared mock-server and fault system | done |
| [integration-3d](integration-3d.md) | Several machines in one 3D scene; moving a plate | done |
| [container-room](container-room.md) | The shipping container as the room | done, layouts A to D |
| [pf400](pf400.md) | Brooks PreciseFlex 400 arm and its rail | done |
| [plate-sealer](plate-sealer.md) | Azenta a4S roll heat sealer | done |
| [tube-capper](tube-capper.md) | LVL SAFE CAP and Azenta IntelliXcap 96 capper/decapper | done |
| [later-machines](later-machines.md) | Short notes: BenchCel, Tecan reader, freezer, cold Cytomat | enough for stand-ins |
| [layout-rules](layout-rules.md) | Rules for placing the machines, and layout F against E | done |
| [plr-simulation](plr-simulation.md) | What PyLabRobot's own simulators can do, with a running proof | done |

## The seven findings that change the design

1. **The culture plate does not fit the reader.** A 24 deep-well plate is 44.24 mm high; the Cytation 5
   takes 25.4 mm. The workflow needs a sampling step: the STAR dilutes a small sample into a flat
   clear-bottom 96-well plate, and that plate is read. (`plate-reader.md` §1)
2. **The STAR's own gripper cannot carry the culture plate either.** The iSWAP limit is 43 mm, and it
   reaches only about 95 mm past its left wall. A separate arm is needed for every other hand-over.
   (`hamilton-star.md` §1, §5)
3. **A clog is silent by default.** PyLabRobot sends no pressure limits, so the STAR reports success and
   books liquid that never moved. Only the newest PyLabRobot can set those limits. (`hamilton-star.md` §8)
4. **A running spin cannot be aborted** with the same driver object. A new object works against the mock.
   (`microspin.md` §8)
5. **The Cytomat 5 does not shake**, so suspension cells would sink. Build the Cytomat 2 C450-LiN.
   (`cytomat.md` §2)
6. **The 3D files have no moving parts.** Doors, trays, rotors and lamps must be our own child resources.
   (`integration-3d.md` §3)
7. **`lh.move_plate` cannot leave the deck**, and it fails *after* gripping, so two records disagree.
   Use our own hand-over function with a journal. (`integration-3d.md` §5)

## What already runs

| Machine | Mock server | Proof |
|---|---|---|
| MicroSpin | PyLabRobot ships one; extend by subclassing | ran as a separate process with the real driver, over TCP |
| Hamilton STAR | about 18 lines of glue, then `STARDriver(io=...)` | ran: tips, aspirate, dispense, clog, open cover, lost link |
| Cytomat | serial; one start-up line on Windows | ran over a pty on Linux, and with the Windows seam |
| Cytation 5 | serial plus a stand-in camera object | ran: tray, three read types, shaking, heating, imaging |
| PF400 arm | TCP, no glue | ran: home, move, pick, place, crash, lost link; our own pick on a rail |
| a4S sealer | serial; one start-up line on Windows | ran: setup, close, open, seal, stop |
| IntelliXcap 96 | TCP, no glue | ran: 12 healthy and faulty runs |

Prototypes from this research are kept in [../../../prototypes/](../../../prototypes/). They are throwaway
proofs, not the build.

## Corrections to older documents

- `docs/equipment/README.md`: the published Cytomat hand-over at 654 mm is the **under-bench** version; the
  bench version hands over at 214 mm. Cytomat 5 and 10 publish a hand-over point too.
- `docs/equipment/README.md` now lists the hand-over places of 2026-12-27.
- `docs/equipment/equipment.json`: the Cytomat depth leaves out its 176 mm transfer station; the MicroSpin
  and Cytation have 3D models in PR 1484 after all (both unusable as they are); the Cytation size is now
  confirmed in the data sheet.
- `docs/plans/13-cell-workcell-brief.md`: decisions 2 and 3 cannot both hold without a sampling step;
  decision 7 should name the C450-LiN; it says "digital twin" where the project now says "digital model".
- `docs/RESEARCH-NOTES.md`: the STARlet deck height above the bench is 178.5 mm, not "not found".
