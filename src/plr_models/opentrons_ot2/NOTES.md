# Opentrons OT-2: notes on the 3D model

**Variant:** the OT-2 with black side frames and two GEN2 8-channel pipettes: **P20 on the left mount, P300 on the right one**, as on the machine that
was photographed. **Front = y 0.** mm; x = 0 left side, y = 0 front of the closed door, z = 0 the table.

**The deck is PyLabRobot's `OTDeck`**, its corner at (0, 4.8, 63) in the machine. All methods count in the frame of that deck. Every edge of the 11 slots is
within 0.1 mm of PyLabRobot's numbers (22 rays in `measured.json`).

## Main sizes (all of them, with source, label and uncertainty: `spec.json`)

| What | Value | Label |
|---|---|---|
| Outer size | 624.3 x 570 x 660 | width from the maker's open deck file, depth and height published |
| Slots, ridges, numbers, corner posts, sliding deck | as in the maker's open deck file [D] | code |
| **Deck over the table** | **63 (±3)** | measured in two pictures |
| Nozzles over the deck, P20 | 23.5 to 176.02 (±5) | published [M] |
| Nozzles over the deck, P300 | 39.92 to 192.44 (±5) | published [M] |
| Pipettes: height, body, pitch | 338.25 and 321.83; 32 x 87.31; 9 | published [W] |
| Lower edge of the carriage cover | 314 over the table, 251 over the deck (±3) | measured in three pictures |

How it was measured: one camera was fitted to each of two pictures of the maker's manual and to three stills of the real machine, with points of the deck
whose places are known. Typical error 1 to 3 pixels. The stills gave only small parts (plate, mount, stop, box at the back); the frame, deck and carriage come from the
manual, and the model lies on the stills too.

## How the parts move

| Call | Part | Way | Source |
|---|---|---|---|
| `set_gantry(x, y)` | `beam` (y) and on it `carriage` (x) | right mount x 5.5 to 418, middle of the nozzles y 0 to 353, counted from slot 1 | [H] and measured |
| `set_mount_z(mount, z)` | `mount_left`, `mount_right` | 152.52 | [M] |
| `set_plunger(mount, 0..1)` | bar with eight pistons in the housing, not seen from outside | 28 | shared data |
| `set_ejector(mount, 0..1)` | plate around the nozzles | 12 (±4) | estimate |
| `set_door(0..1)` | lower half of the front, hinge at its upper edge | 180 deg, then it lies in front of the upper window | [M], real machine |
| `set_lights(on)` | two light strips under the side rails | | real machine |

- Speeds of the robot: x 600, y 400, z 125, plunger 40 mm/s; accelerations 3000, 2000, 1500, 200 mm/s2 (`spec.json`, [C]).
- Homing: both mounts and plungers up, then x to the right, then y to the back ([H]).
- PyLabRobot's `extents` allow x up to 446.75 for the right mount. The cover would then stand in the right shelf; the home place 418 is the end. All columns of
  all slots stay in reach of both mounts.
- The flat cable on the left is one stiff piece whose bend goes half the way of the beam. With the beam in front, its end shows behind the beam.

## For the collision check

- With the P20 at its lowest place, the P300 stays 16 mm higher plus what its own mount is up. The housing starts 12 (P20) and 10.9 mm (P300) over the ends of the nozzles.
- Free height under the raised P20 nozzles: 176; with 20 uL tips (31 below the nozzle) 145. The maker says 144.9.
- `build.py -- --check`: 2256 pairs of parts in small steps over all motions, nothing cuts anything.
- With 20 uL tips at every column of every slot, housings and mounts stay clear of PyLabRobot's trash box and over the tip rack (test, with boxes).

- PyLabRobot 1.0.0b1 lets a 20 uL filter tip overlap the nozzle by 3.29 mm, Opentrons' data say 8.25. `shaft.mount_tip` follows PyLabRobot, so tips
  hang 5 mm lower than real ones. In the rack `opentrons_96_filtertiprack_20ul` PyLabRobot places the tips 39.2 mm too low, half under the deck.

## Guesses

- The camera (place and shape), the feet at the back, everything above the beam behind the cover (X rail, Z rails, motors), the belts, the pulleys.
- The inside of the pipettes, the ejector's shape and way: nobody shows it open.
- The connectors on the left side: order and look from [R], heights estimated. The five status lamps at the back are left out.
- The height of the sign on the front (554, 39) is from one still.

## Differences that remain

- **The maker's sign (ring with a drop) on the cover is not drawn.** His name in plain letters stands in its place, and the letters on the top strip are only similar.
- The digits on the deck have the right place and size, but another shape. The real ones are grooves, seen only by their edges.
- PyLabRobot puts the trash 2.9 mm further left and in front than the maker's deck file; in the pictures its upper edge stands about 85, not 82, over the deck. The trash
  itself is not part of this model.
- The clear panes have cuts for cables at the sides; their place differs by 20 mm between left and right in the measurement, we take the middle.
- PyLabRobot's viewer draws thin lines around every moving part and numbers at the channels. That is the viewer, not the model.

## Sources (opened 2026-12-28; pictures belong to their owners and are only linked)

- [M] manual: https://insights.opentrons.com/hubfs/Products/OT-2/OT-2R%20User%20Manual.pdf (pages 74 to 83, 286)
- [W] pipettes: https://insights.opentrons.com/hubfs/Products/Pipettes/GEN2%20Pipette%20White%20Paper.pdf (page 14)
- [D] deck: https://github.com/Opentrons/opentrons/blob/edge/shared-data/deck/definitions/3/ot2_standard.json (Apache-2.0)
- [C] speeds: https://github.com/Opentrons/opentrons/blob/edge/api/src/opentrons/config/defaults_ot2.py (Apache-2.0)
- [H] homing: https://github.com/Opentrons/opentrons/blob/v6.3.1/api/src/opentrons/drivers/smoothie_drivers/constants.py (Apache-2.0)
- [R] https://docs.opentrons.com/ot-2/system-description/robot/, [S] https://docs.opentrons.com/ot-2/system-description/specs/
