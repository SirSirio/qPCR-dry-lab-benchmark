# Opentrons OT-2: notes on the 3D model

**Variant:** the OT-2 with black side frames and two GEN2 8-channel pipettes: **P20 on the left mount, P300 on the right one**, as on the machine that
was photographed. **Front = y 0.** mm; x = 0 left side, y = 0 front of the closed door, z = 0 the table.

**The deck is PyLabRobot's `OTDeck`**, its corner at (0, 4.8, 63) in the machine. All methods count in the frame of that deck. Every edge of the 11 slots is
within 0.1 mm of PyLabRobot's numbers (22 rays in `measured.json`).

## Main sizes (all of them, with source, label and uncertainty: `spec.json`)

| What | Value | Label |
|---|---|---|
| Outer size | 624.3 x 570 x 660 | width from the maker's open deck file, depth and height published. The box of the electronics stands out 19 more at the back |
| Slots, ridges, numbers, corner posts, sliding deck | as in the maker's open deck file [D] | code |
| **Deck over the table** | **63 (±3)** | measured in two pictures |
| Nozzles over the deck, P20 | 23.5 to 176.02 (±5) | published [M] |
| Nozzles over the deck, P300 | 39.92 to 192.44 (±5) | published [M] |
| Pipettes: height, body, pitch | 338.25 and 321.83; 32 x 87.31; 9 | published [W] |
| Lower edge of the carriage cover | 314 over the table, 251 over the deck (±3) | measured in three pictures |

How it was measured: one camera was fitted to each of two pictures of the maker's manual and to three stills of the real machine, with points of the deck
whose places are known. Typical error 1 to 3 pixels. The stills and the videos gave only small parts; frame, deck and carriage come from the manual, and the
model lies on the stills too.

## How the parts move

| Call | Part | Way | Source |
|---|---|---|---|
| `set_gantry(x, y)` | `beam` (y) and on it `carriage` (x) | right mount x 0 to 418, middle of the nozzles y 0 to 353, counted from slot 1 | [H], [K] |
| `set_mount_z(mount, z)` | `mount_left`, `mount_right` | 152.52, worked out from the drawings in [M] | [M] |
| `set_plunger(mount, 0..1)` | bar with eight pistons in the housing, not seen from outside | 28 | shared data |
| `set_ejector(mount, 0..1)` | plate around the nozzles | 12 (±4) | estimate |
| `set_door(0..1)` | lower half of the front, hinge at its upper edge | 180 deg, then it lies in front of the upper window | [M], real machine |
| `set_lights(on)` | strips under the side rails and behind the front strip, and their shine on deck, beam and cover | | [V1], [V3] |

- **x:** 418 is the home place and the end. PyLabRobot's `extents` say 446.75; the cover would stand in the right shelf there. At x = 0 our cover passes the left shelf with 0.6 mm:
  shelf and cover were read as 39.3 (±4.5) and 128 (±3) and are drawn as 35 and 126, because Opentrons' software goes to 0.
- **y:** 353 is the HOME place. The software would allow 370; no place on this deck needs it. The model stops at 353.
- **z:** manual and software agree. For these two pipettes the software takes 155.75 as the home place of the mount (`pipetteNameSpecs.json`), and not the 218 of the empty
  mount: 155.75 + 19.4 = 175.2 (P20) and 155.75 + 35.5 = 191.3 (P300). The manual has 176.02 and 192.44, each ±5. `set_mount_z` takes everything above as the top.
- **Plunger and ejector are one motor.** P20: top 19.5, bottom -8.5, blow-out -13, drop tip -31.6; only below the blow-out place it pushes the ejector. We show both apart.
- Speeds: x 600, y 400, z 125, plunger 40 mm/s; accelerations 3000, 2000, 1500, 200 mm/s2 ([C]). **Homing:** x and y at 80 mm/s; both mounts and plungers up, then x to the
  right, then y to the back ([H]).
- The flat cable on the left has three pieces that slide on each other (`cable`, `cable_middle`, one on the beam) and a still one on the shelf. No end is seen.

## For the collision check

- With the P20 at its lowest place, the ends of the P300's nozzles are 169 mm higher when its own mount is up. The housings start 12 (P20) and 10.9 mm (P300) over the nozzles.
- Free height under the raised P20 nozzles: 176; with 20 uL tips (31 below the nozzle) 145. The maker says 144.9.
- `build.py -- --check`: 2256 pairs of parts in small steps over all motions, nothing cuts anything.
- With 20 uL tips at every column of every slot, housings and mounts stay clear of PyLabRobot's trash box and over the tip rack (test, with boxes).

- PyLabRobot 1.0.0b1 lets a 20 uL filter tip overlap the nozzle by 3.29 mm, Opentrons' data say 8.25. `shaft.mount_tip` follows PyLabRobot, so tips
  hang 5 mm lower than real ones. In the rack `opentrons_96_filtertiprack_20ul` PyLabRobot places the tips 39.2 mm too low, half under the deck.

## How it looks

- Aluminium is metal (0.85, not 1: on a slow computer PyLabRobot's viewer takes the reflections away, and pure metal turns black) with an own satin grain, made in `build.py`
  from random numbers: 256 x 256 points for 72 mm, one picture for colour, roughness and metal. All pictures in all files: 87 kB.
- Its colour is a warm grey, #a3a19c, and not white: in the photos of the real machine the deck has 126 to 181 of 255, and metal shows the bright ceiling besides.
  The clear panes are nearly without colour, or they lie over the picture like fog.
- The floors of the milled numbers are darker than on the real deck. Else one could not read them from the front.
- The hole in the back pane is not drawn: one hardly sees the pane, and the edge of the hole hung in the air as a bright ring.
- The viewer has no lamps in a machine. "Lights on" therefore also shows thin bright films 0.35 mm before deck, beam and cover; off, they hide in the metal.

## Guesses

- The place of the front light strip: only its light is seen, on the upper edge of beam and cover. The camera. The feet at the back.
- Everything behind the cover (X rail, Z rails, motors), belts, pulleys. The inside of the pipettes, the ejector's shape and way.
- The holder and the flat cable of the RIGHT mount: drawn as the mirror image of the left one, which a close-up shows ([V2] 5:37).
- The hole in the back pane is seen in [V1] and [V3], but not for certain in the own stills. Vents and label at the back are measured in one photo ([M] page 94).
- The connectors on the left side: order and look from [R], heights estimated. The small blue light at the left door stop: own stills and [V1], use unknown.

## Differences that remain

- **The maker's sign on the cover is not drawn.** A closed dark ring with a blue disc of the same size stands there. The letters on the top strip are only similar.
- The digits on the deck are drawn by ourselves: right place and size, milled with sloped walls as on the real deck, similar shape.
- The real single wires between flat cable and plug are finer; the clear holder is simpler.
- PyLabRobot puts the trash 2.9 mm further left and in front than the drawing in the maker's deck file. The trash is not part of this model.
- The clear panes have cuts for cables at the sides; their place differs by 20 mm between left and right in the measurement, we take the middle.
- PyLabRobot's viewer draws thin lines around every moving part and numbers at the channels. That is the viewer, not the model.

## Sources (opened 2026-12-28; pictures belong to their owners and are only linked)

- [M] manual: https://insights.opentrons.com/hubfs/Products/OT-2/OT-2R%20User%20Manual.pdf (pages 74 to 83, 286)
- [W] pipettes: https://insights.opentrons.com/hubfs/Products/Pipettes/GEN2%20Pipette%20White%20Paper.pdf (page 14)
- [D] deck: https://github.com/Opentrons/opentrons/blob/edge/shared-data/deck/definitions/3/ot2_standard.json (Apache-2.0)
- [C] speeds: https://github.com/Opentrons/opentrons/blob/edge/api/src/opentrons/config/defaults_ot2.py (Apache-2.0)
- [H] homing: https://github.com/Opentrons/opentrons/blob/v6.3.1/api/src/opentrons/drivers/smoothie_drivers/constants.py (Apache-2.0)
- [R] https://docs.opentrons.com/ot-2/system-description/robot/, [S] https://docs.opentrons.com/ot-2/system-description/specs/
- [K] limits: https://github.com/Opentrons/opentrons/blob/v6.3.1/api/src/opentrons/hardware_control/backends/controller.py (Apache-2.0)
- [V1] https://www.youtube.com/watch?v=m_ifSopGU9w, [V2] https://www.youtube.com/watch?v=xmCItodWx2o, [V3] https://www.youtube.com/watch?v=NwHRE3tw_dc (seen as still pictures)
