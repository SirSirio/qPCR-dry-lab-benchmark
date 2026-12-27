# Liconic StoreX STX44-DF: notes on the 3D model

**Two sources of different age are put together: the OUTSIDE is the design of the 2026 flyer, the HANDLER and the way of the gate were measured in the
maker's film of the 2010 design [3]** ("(c) 2010" stands in its credits). They fit: the seller's film of a current machine [7] shows the same stackers, stacker plate
and belt wheel. Only the gate itself is different today (behind a flat cover with a window), and no film shows it moving.

**Variant:** the stand-alone deep freezer (SA, -20 to 0 °C, order number 9118 12 38), 2 stackers with 22 levels, standard transfer station.
**Front = y 0**, the people's door. **The robot works at the back (+y).**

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
| Lift strokes | 12 mm at the station (±1.5) / 4.8 mm at a slot (±2) | measured [3] / **estimate** |
| Shovel | 135 mm way (±10), driven by a crank of 80 mm | measured [3] |

## How the parts move

| Part | Motion | Time | Source |
|---|---|---|---|
| `gate` | steel sheet, down behind the flat cover; **135 mm is an estimate** for the current one (2010: 137, window: 120) | 0.55 s | film [3] |
| `lift` | value = height of the shovel, 575 to 1064 | 160 to 180 mm/s | film [3] |
| `turntable` | 0 = left stacker, 55 = right stacker, 207.5 = gate; always past the right side | 1.4 s | manual [2], films [3][4] |
| `crank` + `shovel` | the pin of the crank pushes the shovel: move `crank`, the shovel goes along | 1.1 s | film [3] |
| `door` | hinge on the right, 0 to 175 deg; the manual allows about 100 beside another machine | by hand | manual [2] |
| `glass_door` | behind the door, hinge on the right, 0 to 90 deg | by hand | manual [2], film [3] |

**A whole transport:** `store(slot)` and `fetch(slot)` give all steps in the order of [3] (part, value, seconds, and when the plate changes its carrier).
The times are those of the film and add up to 11 to 13 s. **The manual (3.6, page 27) gives "maximum ~12 seconds" only for the ultra high speed handler, "almost double" as
fast as the standard one.** So the film probably shows that option (or is cut), and a standard STX44 may need about twice as long: multiply `step.seconds` if you want that.

**Numbers of the slots:** 1 to 22 = left stacker from below, 23 to 44 = right. PyLabRobot's Liconic driver counts cassette 1, 2 (`DM0`) and position 1 to 22 (`DM5`):
`slot(cassette, position)`. Its rack for these stackers is `liconic_rack_17mm_22`. Left = 1: the manual (2.5) names the left stacker first, but never says it outright.

Rules (kept by `store` and `fetch`, checked by nothing else):
- The handler turns past 55 only at the transfer height and with the gate open: plate and tower swing through the window.
- The glass door needs the outer door nearly fully open (free from 165 on; at 150 it hits the door at 90, at 110 from 75 on, at 90 from 60 on).

## The hand-over place

All heights count from the FLOOR, with 20 mm feet. The boxes of everything around the place are in spec.json under `solid`; the edges have probes.

- The plate stands at x 202 to 288, y 477 to 605, from z 1000. Its inner short side is 3 mm from the cover: **grip the long sides only.**
- Side guides reach to z 1004, end pads to 1003 (±1). The fingers of the PF400 are longer than the gap between the guides, so they must stay **above** them:
  **hold the plate at least 22 mm above its underside** (calculated with the finger boxes: at 20 mm one of two finger types touches).
- In and out from above, or from the back above z 1005. Plates up to 17 mm fit the levels; `slots` and `on_shovel` refuse higher ones.

**Free space the maker asks for** [9], stand-alone, cooled: front more than 300 mm, back more than 300 mm, about 500 mm for the door, 10 mm at the sides. The manual (6)
wants 30 mm under cooled machines; the flyer draws 20 ±10.

## What is special about the freezer (DF)

- Hot gas defrost, every 3 days as delivered [10]. The outer door is heated against condensation (manual 7.2), so the glass door is drawn clear, without frost.
- No picture of a DF was found, only of other climates in the same housing. Evaporator and fan are in no picture and are left out.

## Guesses

- Inside: thickness of the walls, lift column with rack and motors (place known from [6], sizes by proportion), radius of the belt wheel, lower plates.
- Display: only the first row is lit with -20. Which rows a DF uses was not found. No status lamps exist besides the switch and the display.
- Print: plain text in Blender's own font, no logo. The gate has the maker's sign and "www.liconic.com"; we show only the text.
- Which end of a plate is A1.
- Time of the two doors.

## Differences between pictures and the model

- Behind the cover the maker has a motor on a cross beam and a pale shield plate [11]; we draw only the gate and its black guides.
- Colour: RAL 9016 (manual 3.7). Name plate: at the top right as in the maker's picture. The machine in [7] has it at the bottom left. Both exist.
- [8] is the shaker version. Its column between the stackers does not belong here; only door and frame were taken from it.
- The manual (12.4) gives 486 x 514 x 1223 mm; the flyer is newer and its drawing agrees with the pictures, so we follow the flyer.
- Inside, behind and on top the colours are darker than the real paint and steel: PyLabRobot's viewer has no shadows and would show them pure white.
- The warning signs carry an exclamation mark, the real ones three different signs. The cable is simpler. Barcode reader and CO2 parts are options and left out.
- In [5] a slide station is mounted; the standard station here follows [1] and [3].
- Small steel rods beside the stacker walls and the cover of the lift column are missing.

## Checked

- `build.py -- --check` (50 s): 430 positions of doors, gate, lift, turn, crank and shovel, with a plate of the largest height of 17 mm. **Every pair of parts is tested**,
  except the plate with the shovel that carries it (its noses stand inside the rim of the plate). No part cuts another.
- 33 probes compare the numbers with the finished shapes. PyLabRobot's viewer draws a whole `store` where the resource tree has it (it rounds to 0.1 mm).

## Sources (opened 2026-12-26; pictures and films belong to their owners and are only linked)

1. Flyer 12.2026 with drawings: https://www.liconic.com/files_flyer/STX44_Flyer_2026.pdf
2. Operating manual StoreX V7.13: https://www.liconic.com/download/files/STX_V0713.pdf
3. Maker's film, stand-alone STX44: https://www.youtube.com/watch?v=gsLATewx3rg
4. Maker's film, bench-top STX44: https://www.youtube.com/watch?v=xKwi8zrOSwo
5. Maker's film, two current machines from behind: https://www.youtube.com/watch?v=MP46dXW9ClM
6. Maker's sheets: https://www.liconic.com/files_knowledge/files/13.removal_stx40_lift_column.pdf and `32.packing_stx40.pdf`
7. Seller's film of a current stand-alone STX44: https://www.youtube.com/watch?v=Sx0uqm8ePd4
8. Picture with open doors: https://www.liconic.com/files_flyer/STX44_56_Shaker_2024.pdf
9. Clearances: https://www.liconic.com/files_knowledge/files/38.stx_clearances_and_integration_hints.pdf (page 5)
10. Defrosting: https://www.liconic.com/files_knowledge/files/116.df_defrost_cycles.pdf
11. Gate unit of an STX44: https://www.liconic.com/files_knowledge/files/88.gate_heater_stx44.pdf
