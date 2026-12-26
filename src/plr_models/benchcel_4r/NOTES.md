# Agilent BenchCel 4R: notes on the 3D model

**Variant:** four stacks, four **top-load racks of 660 mm**, on 146 mm risers: 1260 mm high, as in our room. It is the machine in the dealer's
photos [1], built by Velocity11, later sold by Agilent with the same shape. Newer pictures show front-load racks: other sheets, same height and same 47 plates.
**Front = y 0.** Plates are handed over on the **left or right side**, not at the front.

## Where the sizes come from

Three cameras were fitted together to three dealer's photos (40 points, 2 pixels typical miss). Only the width 864 and the depth 203 and the riser went in.
Out came, without being asked: height without racks 607.4 (published 608), rack top 1258 to 1262 (published 1260), stacks 216.6 apart (published 215.9).
All numbers with source, label and uncertainty: `spec.json`.

| What | Value | Label |
|---|---|---|
| Outer size | 864 x 203 x 1260 mm; 608 without racks | published [2] |
| Plates per rack | 47 of 14 mm (658 mm) | published [3] |
| Stack distance | 215.9 mm | published [4][5] |
| Limits of the robot | x ±360.9 mm, z -1.5 to 104, arms ±115 deg, gripper -1.5 to 11 | code (PyLabRobot, real machine); arms also published [4] |
| Pivot of the arms | 293.5 mm high (±2) | measured [1] |
| Pivot to joint at the arm end | 224.1 mm (±2); the fingers hang 20.3 mm below the joint | measured [1] |
| Lowest plate in a rack | underside 587.7 mm (±4) | measured: maker's screen says Z = 95.40 at a stacker [6]; photos give 585.5 |
| **Line of plates and robot** | **61.5 mm behind the front (±1)** | measured in the maker's top view [7], photos agree |

## How the parts move

| Part | Motion |
|---|---|
| `carriage` | along x on the two rails, 0 = middle |
| `head` (on the carriage) | up on a white column |
| `arms` (on the head) | both arms together, one in front of the plate and one behind it, like a wiper: 0 = up, plus = left |
| `finger_front`, `finger_back` | close from front and back. Belts in the arms keep them **level at every angle**: so does the plate |
| `rack_1..4` | `take_rack`, `put_rack`: by hand |
| `clamp_N_left/right` | the springy lower tabs of the rack; air bends them outwards |
| `shelf_N_left/right` | slide under the stack to level it |
| `lamp_N` | ring at the rack button: green, blue, red [8] |

Speeds: half a turn of the arms in about 0.6 s, x about 0.6 m/s, read from the maker's video [9] in steps of 0.2 s; it may be sped up.
The maker says about 8 s for a plate from stack to instrument.

## The hand-over place

There is **no fixed place**: a person teaches it. `axes_for_place(x, seat)` tells whether the arms reach it. In the frame of the machine:

- the middle of the plate must be at **y = 61.5**, long side along x. The robot cannot move in y;
- with level arms (seat 267 to 372 mm high): at most **153 mm** outside the end of the machine; lower, the arms point down and reach less:
  143 mm at a seat of 200, 132 mm at 173, the lowest possible.

Solid things around it (mm, frame of the machine, robot at the place):
- arms: y 0 to 15 and 108 to 123, from the machine to 16 mm past the middle of the plate; up to 42 mm above the seat;
- fingers: 31 mm to each side of the middle, y 9 to 18 and 105 to 114, from 1.3 mm above the seat upwards. **A holder must have no wall there**;
- rail plate: ends at x 0 and 864, z 158 to 177. White box: y 127 to 203, z 170 to 564. Stacker heads: from z 556 up. Foot: z 0 to 13;
- black cable flap on the left side: 11 mm out, y 138 to 201, z 192 to 241.
- The clear safety shield is **not drawn** (no size is published). In the maker's top view it stands about 16 mm in front of the machine and 4 mm out at each side.

## Guesses

- One unit of the gripper = 1 mm of the gap between the pins. We take the photo (gap 88 mm) as fully open.
- Clamps: angle 1.8 deg. Shelves: height 584, way 5 mm. All their times. The drive behind them inside the heads.
- The part of the column that is hidden in the head, the inside of the head, the depth of the dip in the front of the stacker heads.
- Sheet thickness of the racks 1.5 mm.

## Differences that remain between the pictures and the model

- Print: our own lettering, "Agilent Technologies" as plain text where the photo has the Velocity11 logo. Symbols at the connectors are words here. Dealer's stickers are left out.
- Colours of the rack steel are even; the real sheets shine and are stained. The wavy top edges of the racks are straight here.
- Left out: power cable, air hose, emergency-stop box, screws inside the cradle, small steps at the lower edge of the carriage.
- PyLabRobot's viewer rounds angles to 0.1 deg: a held plate can be drawn up to 0.3 mm beside its true place.

## Checked

23 positions of robot, clamps and shelves: no part cuts another (`build.py -- --check`), except the column that slides up into the head. In
PyLabRobot's viewer: every resource where the tree has it, from stack 1 to a place on the left in small steps, with real plates.
Beware: videos of the older **BenchCel 4X** show another robot (a claw).

## Sources (opened 2026-12-26; pictures and videos belong to their owners and are only linked)

1. Dealer's photos, 4R on risers with 660 mm racks: https://reuzeit.com/product/3375577
2. https://automation.help.agilent.com/AutomationSolutionsKB14/BenchCel%20User%20Guide/Install.05.03.html
3. Brochure: https://www.chem-agilent.com/pdf/01_Agilent_BioTek_BenchCel_brochure-Final.pdf (page 7; page 6 shows a held plate)
4. Same guide, Setup.06.8.html (axes, limits)  5. PerfRun.08.5.html (screen: stacker 3 of 6 at x = -107.95)  6. MaintTrble.09.7.html (screen: Z = 95.40)
7. Same guide, images/Safety-Shield.png  8. Introduction.04.3.html (parts, lamp colours)
9. Maker's video: https://www.youtube.com/watch?v=oJunfYglmWk (0:13 to 0:21, 1:42 to 1:47)
