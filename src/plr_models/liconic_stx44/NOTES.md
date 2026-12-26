# Liconic StoreX STX44-DF: notes on the 3D model

**Variant:** the stand-alone deep freezer (SA, -20 to 0 °C, order number 9118 12 38) in the design of the 2026 flyer, 2 stackers with 22 levels,
standard transfer station. **Front = y 0**, the people's door. **The robot works at the back (+y).**

**There is no carousel.** The manual says it (2.5 "The StoreX 40 Handler", 2.6 for the larger ones) and the films show it: two standing stackers, one
handler that lifts, turns to three positions and pushes a shovel.

## Main sizes (all numbers with source, label, uncertainty: `spec.json`)

| What | Value | Label |
|---|---|---|
| Outer size | 485 x 541 x 1203 mm, plus 20 mm feet | published [1] |
| Base and upper body | base 390 high and 101 deeper at the back | measured in [1] |
| **Hand-over place** | **1000 high (±10), 245 from the left, 541 from the front, long side front to back** | published [1] |
| Window in the back | 199 x 120 mm, from 967 to 1087 high | measured [5], camera fit within 1 pixel |
| Levels | 22 with 23 mm pitch, plates up to 17 mm | published [2] |
| Lowest slot | 578 high (±8) | measured [3] |
| Stackers | turned by 27.5 deg (±2), plate path 190 mm from the turning axis (±10) | measured [3] |
| Shovel | 135 mm way (±10), driven by a crank of 80 mm | measured [3] |

## How the parts move

| Part | Motion | Time | Source |
|---|---|---|---|
| `gate` | steel sheet, down by 135 mm behind the flat cover | 0.55 s | film [3] |
| `lift` | value = height of the shovel, 575 to 1064 | 160 to 180 mm/s | film [3] |
| `turntable` | 0 = left stacker, 55 = right stacker, 207.5 = gate; always past the right side | 1.4 s | manual [2], films [3][4] |
| `crank` + `shovel` | the pin of the crank pushes the shovel: use `push_shovel(0..1)`, never one alone | 1.1 s | film [3] |
| `door` | hinge on the right, 0 to 175 deg; the manual allows about 100 beside another machine | by hand | manual [2] |
| `glass_door` | behind the door, hinge on the right, 0 to 90 deg | by hand | manual [2], film [3] |

**Order for storing** (as in [3]): gate down; lift to the transfer height; turn to the gate; shovel out under the plate; 12 mm up; shovel in; turn to
the stacker; gate up; lift to the slot (2.4 mm above); shovel out; 4.8 mm down; shovel in. Fetching is the same backwards.

Rules nothing here checks:
- The handler turns past 55 only at the transfer height and with the gate open: plate and tower swing through the window.
- The glass door needs the outer door nearly fully open (at 110 it hits it from 75 on).

## Solid things around the hand-over place (mm, frame of the machine)

| What | x | y | z |
|---|---|---|---|
| plate on the station | 202 to 288 | 477 to 605 | from 1000 |
| flat cover (3 mm behind the plate's inner end) | 95 to 419 | to 474 | 655 to 1143 |
| end pads (outer end) | 208 to 215, 275 to 282 | 605 to 610 | to 1003 |
| side guides | 198 to 208 and 282 to 292 | 502 to 512, 572 to 582 | to 1004 |
| transfer plate, post, arm | 208 to 282 | 476 to 608 | 895 to 1000 |
| top of the base | 0 to 485 | to 541 | 390 |

Fingers fit on the **long sides** only, 512 to 572 between the guides, or anywhere on them above 1005. The inner short side stands against the cover.

## Guesses

- Inside: thickness of the walls, lift column with rack and motors (place known from [6], sizes by proportion), radius of the belt wheel, lower plates.
  The cooler, fan and defrosting parts of a freezer were seen nowhere and are left out.
- Display: only the first row is lit with -20. Which rows a DF uses was not found. No status lamps exist besides the switch and the display.
- Print: plain text in Blender's own font, no logo. The gate has the maker's sign and "www.liconic.com"; we show only the text.
- Which end of a plate is A1; which stacker is number 1 (here: the left one from the front, slots 1 to 22 from below).
- Time of the two doors.

## Differences between pictures and the model

- [3] shows the earlier design of 2010 (dark handle, gate outside the housing). Its handler is used here; the current back [5] has the flat cover.
  How far the current gate goes was measured at the earlier one.
- The warning signs carry an exclamation mark, the real ones three different signs. The cable is simpler. Barcode reader and CO2 parts are options and left out.
- In [5] a slide station is mounted; the standard station here follows [1] and [3].
- Small steel rods beside the stacker walls and the cover of the lift column are missing.

## Checked

`build.py -- --check`: doors, gate, lift, turn (24 steps, both heights, with a plate), shovel in lowest and highest slot and at the gate: no part cuts another,
except glass door against a half open door. PyLabRobot's viewer draws all parts where the resource tree has them (0.0 mm).

## Sources (opened 2026-12-26; pictures and films belong to their owners and are only linked)

1. Flyer 12.2026 with drawings: https://www.liconic.com/files_flyer/STX44_Flyer_2026.pdf
2. Operating manual StoreX V7.13: https://www.liconic.com/download/files/STX_V0713.pdf
3. Maker's film, stand-alone STX44: https://www.youtube.com/watch?v=gsLATewx3rg
4. Maker's film, bench-top STX44: https://www.youtube.com/watch?v=xKwi8zrOSwo
5. Maker's film, two current machines from behind: https://www.youtube.com/watch?v=MP46dXW9ClM
6. Maker's sheets: https://www.liconic.com/files_knowledge/files/13.removal_stx40_lift_column.pdf and `32.packing_stx40.pdf`
7. Seller's film of a current stand-alone STX44: https://www.youtube.com/watch?v=Sx0uqm8ePd4
8. Picture with open doors: https://www.liconic.com/files_flyer/STX44_56_Shaker_2024.pdf
