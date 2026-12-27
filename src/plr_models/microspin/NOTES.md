# HighRes Biosolutions MicroSpin: notes on the 3D model

**Variant:** the current machine (3000 g, 43 kg). The print follows the maker's present front picture [F]; older pictures show a large
"MicroSpin" lower down. **Front = y 0**, the arm hands over there. mm, origin left, front, bottom; the axis stands at x = y = 200.

The machine is a **cylinder**. Its L-shaped door turns about the vertical axis and opens front and top together. The square box with a
hinged lid in PyLabRobot's pull request 1484 is wrong: three pictures, two videos and the patent agree.

## Sizes

One camera was fitted to each of [F] and [O] together, with 16 screws and 19 edge points (error 1.1 pixels). Points seen in both
were located in space. Every number with source, label and uncertainty: `spec.json`.

| What | Value | Label |
|---|---|---|
| Outer size | 406 x 406 x 381 | published [1] |
| Round body | diameter 400; the side vents add 6 | measured |
| **Plate seat** | **129 below the top of the cover (±1.5) = 252; middle of the plate at y = 130 (±4), long side to the front** | measured |
| Highest plate | 65; the plate places refuse more | published [1] |
| Door | 40.5 deg to each side, opens by 147 deg (±3) in about 0.7 s | measured [V2] |
| Bucket pins | 70 from the axis, 298 high | measured |

**Height above the table is not sure.** The maker does not say whether 381 includes the feet. In [F] the feet are longer than in the
model: then the seat stands up to 263 above the table instead of 252. Differences inside the machine stay right. **Teach the height.**

## What stands around the hand-over place

Boxes for the collision check: `solid` in `spec.json`. Heights are in the machine; add the doubt about the feet.

| Edge | Where | Uncertainty |
|---|---|---|
| Lower edge of the opening, outside | z = 256, x 113 to 287, y 0 to 24 | 2 |
| **Black lip behind it: this one counts** | **z = 260**, y 17 to 34 in the middle, further back at the sides | 1.5 |
| The lip near its corners | rises in a curve: 260 at x = ±75.5 from the middle, 262 at ±80, 269 at ±83.5 | 1.5 |
| Side walls | x = 113 and 287 outside; **116.5 and 283.5** inside | 1.5 |
| Heads of the bucket pins | x up to 116 and from 284, y 119 to 141, z 287 to 309 | 2 |
| **End of the open door** | y from **162.5**, z 362 to 373.5, x 113 to 237 | 2 |
| Roof, bearing plate, cover | y from 175; from 350.5, 314.5 and 376 up | 2 |
| Rotor | y from 182, z 288 to 309 | 2 |

**The way of a plate** (measured by pushing boxes through the finished shapes):

1. In, level, with the underside of plate and fingers at **264 or more** (free from 261), the top at 361 or less.
2. At y = 130 straight down to the seat, behind the lip. Open the fingers.
3. Straight up until the fingers are at 264 or more, then out.

- From above: come down with the middle of the plate at y = 119 or less (the end of the open door is in the way), stop at 264, then 11 to the back.
- **Straight fingers along the short sides lie over the lip while the plate is down.** They must end at 264 or higher, 12 above the underside of
  the plate. The PF400's s23 finger reaches 11 below the grip line, the v23 finger 17: grip at least **23** or **29** above the underside. That works for a
  44 mm deep-well plate. It does not work for a plate of 14 mm. In [V1] the maker's fingers hang down behind the lip and leave upwards.
- Only plate and fingers were checked, not the whole gripper.

## How the parts move

| Part | Motion | Source |
|---|---|---|
| `door` | about the vertical axis, to the left as seen from the front, 0 to 147 deg | way: patent [P]; angle and time: [V2] |
| `rotor` | about the same axis, endless. 0 = bucket 1 in front, 180 = bucket 2. Direction of rotation unknown | [1] |
| `bucket_1`, `bucket_2` | each about its own pins, 0 = hanging, 90 = straight out: `swing_at(g)` | estimate, never seen |

Swung out, the seat is 116 from the axis. The maker's formula has R = 119.78 and does not say where R ends.

## Guesses

- **The whole back.** The third blue strip is a guess; connectors are left out, not forgotten. A lead: [V2] at 0.9 s shows a dark plate with a
  round connector behind the right vent. It may belong to the cart.
- Number and place of the feet (one is seen), the floor of the chamber, everything under it, the fifth door screw (four are seen).
- The far ends of the side vents. No status lamp is seen anywhere, so there is none.
- The playing speed of the videos is unknown, so the time of the door is too.

## Differences that remain

- "HighRes" is drawn by ourselves in the same style, "MicroSpin" uses the only serif font that comes with Blender; the real one is thinner.
- Missing: two small red pieces beside the door hub (only in the older [O]). The two dark blocks under the chamber's roof are seen in [F], their depth is a guess.
- The inside is painted darker than its material (`bt.shade`), and the inner faces of the housing are black, because PyLabRobot's viewer knows no shadow.

## Checked

601 pairs of parts: door every 7 deg, buckets every 5 deg at three rotor angles, plates of 14, 44 and 65 mm on their
whole swing. Nothing cuts anything (`build.py -- --check`). 24 rays compare spec.json with the finished files (`measured.json`).

## Sources (opened 2026-12-26; pictures and videos belong to their owners and are only linked)

- [1] https://www.highres.com/lab-instruments/microspin-centrifuge
- [F] front, open: https://www.highres.com/hs-fs/hubfs/HighRes-MicroSpin.jpg
- [O] open, older: https://highresbio.com/hubfs/2024%20Site%20Images/Alt%20Content/AP-MicroSpin%20(Door%20Open)%20-%20alt.webp
- [V1] front loading: https://highresbio.com/hubfs/VD-DIG-230815-01_RevA%20(MicroSpin%20Front%20Load-Unload)%20.mp4
- [V2] top loading: https://highresbio.com/hubfs/VD-DIG-230815-02_RevA%20(MicroSpin%20Top%20Load-Unload).mp4
- [T] seller's picture, closed: https://tekmatic.com/product/highres-bio-microspin/
- [P] patent US9492828B2: https://patents.google.com/patent/US9492828B2/en
