# Agilent BenchCel 4R: notes on the 3D model

**Variant:** four stacks, four **top-load racks of 660 mm**, on 146 mm risers: 1260 mm high, as in our room; with its two clear safety shields
(`BenchCel4RModel(shield=False)` leaves them out). It is the machine in the dealer's photos [1], built by Velocity11, later sold by Agilent with
the same shape. Newer pictures show front-load racks: other sheets, same height, same 47 plates. Today's brochure names only those: ask before ordering.
**Front = y 0.** Plates are handed over on the **left or right side**, never at the front. Long side of the plate along x; the robot can not turn it.

## Where the sizes come from

Three cameras were fitted together to three dealer's photos (40 points, 2 pixels typical miss). Only width, depth and riser went in. Out came,
without being asked: height without racks 607.4 (published 608), rack top 1258 to 1262 (1260), stacks 216.6 apart (215.9). 38 numbers are measured
again in the finished shapes (`probes`). All numbers with source, label and uncertainty: `spec.json`.

| What | Value | Label |
|---|---|---|
| Outer size | 864 x 203 x 1260 mm; 608 without racks. The shields add 16 in front and 4 at the sides | published [2]; shields measured [7] |
| Plates per rack; stack distance | 47 of 14 mm; 215.9 mm | published [3]; [4][5] |
| Limits of the robot | x ±360.9 mm, z -1.5 to 104, arms ±115 deg, gripper -1.5 to 11 | code (PyLabRobot, real machine); arms published [4] |
| Pivot of the arms; pivot to joint; fingers under the joint | 293.5 high (±2); 224.1 (±2); 20.3 | measured [1] |
| Lowest plate in the clamps | underside 584.8 (±4) | measured: Z = 95.40 on the maker's screen [6] minus 8 of grip offset; photos: 585.5 |
| **Line of plates and robot** | **61.5 mm behind the front (±1)** | measured in the maker's top view [7], photos agree |

The published heights with other racks follow "608 + rack - 30"; 660 mm racks would then give 1238. The published 1260 agrees with the photos.

## Taking a plate out of a stack, and putting one back

The robot carries the **whole stack**. Read against the stacker head in a lab video [10], heights of the lowest plate, 0 = in the clamps:

| `downstack(n)`, about 4 s | Stack | Robot |
|---|---|---|
| waits under the stack, fingers open | 0 | 15 under its grip (Z = 80.40 on the maker's screen, 95.40 is the grip) |
| shelves out, clamps open: the stack falls onto the shelves | -6.5 | comes up, takes a low grip |
| lifts the stack off the shelves; shelves back | +4.5 | together |
| hangs it into the clamps, opens, grips 5.5 higher | 0 | grip |
| clamps open, everything goes down by one plate and 6.5 | -6.5 - plate | together |
| shelves out under the second plate, which now has exactly their height | second plate -6.5 | goes down with the lowest plate |

`upstack(n)`, about 3 s: the plate comes from below until it touches, shelves back, the robot pushes everything up to 0, clamps close, fingers open.
This is the maker's method "hold with shelf" [11]. **Clamps and shelves can not be seen in the video**; when they move is concluded from the heights.
`fetch(n, x, seat, holder)` and `store(...)` are the whole way to a holder beside the machine and back: the arms swing 140 mm further in, drive over the
place 20 mm above it (as in [9]) and come straight down; at the end the robot goes back into the machine and leaves the place free. `way.show(seconds)` puts everything where it is at that time.

## How the parts move

| Part | Motion |
|---|---|
| `carriage`, `head`, `arms` | along x; up on two white pillars; both arms together like a wiper, 0 = up, plus = left |
| `finger_front`, `finger_back` | close from front and back; belts keep them and the plate **level at every angle**. -1 open, 6.5 holds a plate, 7.0 a stack |
| `clamp_N_left/right`, `shelf_N_left/right` | springy lower tabs of the rack, bent by air; slides under the stack. Both hardly visible from the front |
| `stack_N` | the plates of a rack as one piece. `rack_N`: `take_rack`, `put_rack`, by hand |
| `lamp_N` | ring at the rack button: green, green flashing = unlocked, blue = loaded, red [8] |

Speeds: from the maker's video [9] (steps of 0.2 s) and [10]; playing speed unknown. The maker says about 8 s from stack to instrument; ours takes 6.7, with going back into the machine.

## The hand-over place

**No fixed place**: a person teaches it. `axes_for_place(x, seat)` tells whether the arms reach it. Heights are above the table under the risers.
The middle of the plate must be at y = 61.5. How far outside the end of the machine it may be: seat 265 to 349: **153 mm**; seat 420: 141; seat 200: 143; 180: 136;
173: 133, the lowest. All ±3. Keep 10 mm in reserve. The robot drives over it sideways, 20 mm above,
and comes straight down.

What stands there always is in `solid` (spec.json): shields from y = -16, rail plate, box, heads, racks, feet, the cable flap on the left.
What is there **while the robot is there** (m = middle of the plate, s = seat, one to two mm of doubt included):
- arms: y 0 to 15 and 108 to 123, from the machine to 16 mm past m, up to s + 45; 20 mm higher when they come and go. For seats over 349 they stand
  steeper and reach higher;
- fingers, open: 32 mm to each side of m, y 8 to 19 and 104 to 115, from s + 4 to s + 21. **A holder must have no wall there.**

## Guesses

- One unit of the gripper = 1 mm of the gap between the pins. Open = 88 mm (±2): in the end-on photo both bars lie against the arms with 1.4 mm of play
  in all, and they are wider than the arm, so they can not open to 93 or more. Held, the pins press against the wall above the skirt; there our gap is 80.5.
- Clamps: 1.8 deg. Shelves: way 5 mm. The drive inside the heads. Thickness of racks (1.5) and shields (3). The dip in the front of the heads.
- Plates of about 10 mm height are gripped at 5 mm by the driver, here at 8 like all others.

## Differences that remain between the pictures and the model

- Print: "Agilent Technologies" as plain text where the photo has the Velocity11 logo; words instead of symbols at the connectors; no dealer's stickers.
- The rack steel is even; the real sheets shine and are stained, with wavy top edges.
- Left out: power cable, air hose, emergency-stop box, small steps at the lower edge of the carriage.
- Where shelves go under the second plate they cut 2 mm into the rim of the lowest one: PyLabRobot's plates are plain boxes, real walls lean inwards.

## Checked

47 positions, 24 of them with a plate in the hand: no part cuts another (`build.py -- --check`), except the pillars that slide up into the head. In PyLabRobot's
viewer: a plate from stack 1 to a place on the left and back, all places right. Colours are judged in the lab's viewer (`src/plr_look`) beside [1].
Beware: videos of the older **BenchCel 4X** show another robot (a claw), and PyLabRobot's driver class is also called `BenchCel4R`.

## Sources (opened 2026-12-26 and 27; pictures and videos belong to their owners and are only linked)

1. Dealer's photos, 4R on risers with 660 mm racks: https://reuzeit.com/product/3375577
2. https://automation.help.agilent.com/AutomationSolutionsKB14/BenchCel%20User%20Guide/Install.05.03.html
3. Brochure: https://www.chem-agilent.com/pdf/01_Agilent_BioTek_BenchCel_brochure-Final.pdf (page 7; page 6 shows a held plate)
4. Same guide as 2, Setup.06.8.html (axes, limits)  5. PerfRun.08.5.html (stacker 3 of 6 at x = -107.95)  6. MaintTrble.09.7.html, RetractShelf.png; Downstack_2.png
7. Same guide, images/Safety-Shield.png and BenchCel_front_shield.png  8. Introduction.04.3.html
9. Maker's video: https://www.youtube.com/watch?v=oJunfYglmWk (0:13 to 0:21, 1:42 to 1:47)
10. A BenchCel 2R at work in a lab: https://www.youtube.com/watch?v=M5jW6RBgJzs (0:38 to 0:44 out, 0:54 to 0:58 in)
11. https://automation.help.agilent.com/AutomationSolutionsKB14/VWorks%20Setup%20Guide/02_DefineLabware.05.13.html
