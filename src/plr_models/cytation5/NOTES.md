# Agilent BioTek Cytation 5: notes on the 3D model

**Variant:** the present white Agilent look (blue bar, "BioTek / Cytation 5"), with imaging module, **without** injectors and
**without** gas controller. Older machines have the same housing in black and silver, or in white with a large "BioTek".
**Front = y 0.** The carrier comes out there, and there the arm takes and brings the plate.

## Where the sizes come from

Published are only the outer size and the largest plate. Everything else was measured: a camera was fitted to each picture. Every number
with source, label and uncertainty: `spec.json`; 25 of them are compared with the finished shapes (`probes`).

| What | Value | Label |
|---|---|---|
| Outer size | 416 x 514 x 445 mm | published [1] |
| Largest plate, with lid | 25.4 mm high; `plate_place` refuses higher ones | published [2] |
| **Plate seat** | **189 mm above the table (±6)** | measured [1][4][5] |
| **Middle of the plate, carrier out** | **236 mm from the left (±2), 59 mm in front of y = 0 (±5)** | measured [5], agrees with [3] |
| Plate direction | long side front to back, A1 at the right back corner | published [2] |
| Opening | 121 wide, from 180 to 219.5 high; its upper right corner is closed from 204 | measured [5] |

The tray is 28 mm to the right of the middle of the machine; the sister machine Synergy H1 has 27.6 [3]. The drawer in PyLabRobot's pull
request 1484 (middle, 116 mm high) says itself that it is not verified; the pictures show something else.

**The reach** counts from the sunk front panel (8 mm behind y = 0), not from the two side rims. From above, two frames with a camera fitted to the wells
of the plate: 65.5 to 68.5 before the panel; H1 drawing: 67; near-side frame: 70. The first draft had 75.5: a gap read without perspective.

**The heights are stretched.** In all pictures the machine is only about 435 mm high; the published 445 fits none of them. The model is stretched to
445. So heights in the middle may really be up to 9 mm lower: the seam at 241 to 245 instead of 250, the seat at 183 to 190 instead of 189. **Teach the height.**

## How an arm takes a plate (carrier out)

| Around the plate | Where |
|---|---|
| Bars beside the plate | up to z 192, 3 above the seat. Free gaps of 7.8 mm (left) and 5.8 mm (right) between the corner blocks |
| **Raised rails** | x 179.3 to 186 and 286 to 292.7, from y = -23 to the back, **up to z 202.8, 14 above the seat** |
| Wall behind the plate | from y = 6.5, up to 201.4, one screw to 204 |
| Housing | front panel at y = 8 in the height of the seam (250). The back edge of the plate stands at y = 5 |
| Flap and rollers | all under the carrier |

1. **Only the long sides can be held.** Behind the back short side there is no room.
2. **Not in the middle.** Straight PF400 fingers (107.8 x 11.5 x 22.6) in the middle of the plate end 18 mm inside the raised rails. To pass above the rails
   their underside must be over 204; that is higher than a flat plate (14.4), so they would hold nothing.
3. **Grip 20 mm further to the front**, underside of the fingers at 194 or higher (grip line at 206 or more, 17 above the bottom of the plate). Then the fingers end at y = -25,
   hold 98 of 128 mm, and are free, also when open by 3 mm. The longer fingers with cameras (120.3 x 33.1): 27 mm to the front.
4. **From the front or from above.** Out: lift 5 mm, go 15 mm to the front, then up. In: the same way back. Straight up is only free as far as the housing's bulge (3 mm, less than the uncertainty).

This is a calculation with boxes (`solid` in spec.json, a test keeps it), not a check of the whole arm.

## How the parts move

| Part | Motion | Source |
|---|---|---|
| `carrier` | slides 172 mm to the front; out in about 2.5 s, back in about 1.3 s | time: video [5] |
| `flap` | the light-blocking door. Hinge at its **lower** edge; two rollers inside run under the left rail, so the carrier opens it by 56 deg | two angles in [5] |
| `top_door` | by hand, hinge at the back, upright when open. Behind it: seat of the reader's own filter cube | video [6], manual [2] |
| `side_door` | by hand, on the **left** side, folds down onto the table. Behind it: objectives and imaging cubes | manual [2] |
| `cube_slide` | by hand, comes out over the open side door with four imaging cubes | manual [2], photo [4] |
| `eject_lamp` | small lamp in the eject button: green, blue or red | photos [1][7], video [5]; red = calibration needed [2] |

`carrier.slide_to(mm)` moves the flap too: "flap angle by carrier way" in spec.json is the smallest angle at which rollers, flap and carrier do not touch.
The cube slide needs the open side door, the open top door about 230 mm above the machine; nothing here checks that.
In the maker's own photos the carrier is only partly out (its front 73 mm before y = 0, not 127.5). Do not measure the reach there.

## Guesses

- How far the carrier goes in: the rollers of the closed flap need that room. The stage inside is not visible.
- Size of the imaging cubes, place of their slide and of the objective turret. Angles of the open hand doors (±15 and ±8 deg) and their thickness.
- The white inner side of the side door (the only real one seen is all black). The colours of the cube windows.
- What is behind the top door, simplified: type plate, cube seat, black block. The cover where the gas connections would be.
- The underside: no picture. Two low pads at the back of the roof are in the photos; what they are for is not known.

## Differences that remain between the pictures and the model

- The maker's sign (the star) in the blue bar is left out on purpose. The letters are the free font "Inter", made bold and narrow; still a little lighter than the real print.
- Steps and hollows are painted a little darker than the shell, because the viewer has no shadows.
- The rim around the opening is a plain frame; the real one runs back like a funnel. The corner blocks of the carrier have slanted faces in reality.
- Stickers on the back and the text on the type plates are missing or simplified.

## Checked

Carrier and flap every 2 mm, both doors in steps, the slide every 14 mm: no part cuts another (`build.py -- --check`).
Overlays on eight pictures. In the two from above, the camera comes only from the wells of the plate and not from numbers of this model. PyLabRobot's viewer draws
all parts where the resource tree has them.

## Sources (opened 2026-12-26; pictures and videos belong to their owners and are only linked)

1. Data sheet 5994-3580EN: https://pbcf.chem.columbia.edu/sites/default/files/content/Instruments/Instrument_Documents/Agilent_BioTek_Cytation_5_Specifications.pdf
   and brochure: https://pbcf.chem.columbia.edu/sites/default/files/content/Instruments/Instrument_Documents/Agilent_BioTek_Cytation_5_Brochure.pdf
2. Instructions for Use 2015: https://biomedcorefacilities.brown.edu/sites/g/files/dprerj1291/files/biotekcytation5usermanual.pdf
3. Synergy H1, drawings for robots: https://cqls.oregonstate.edu/sites/cqls.oregonstate.edu/files/synergy_h1_user_manual_sd-xb000426.pdf
4. Seller's photos from all sides (older colour): https://questpair.com/general-laboratory-equipment-other/biotek/cytation-5-phase-objectives-filter-cubes/
   and corner photo of the white one: https://www.biospx.com/product/cytation-5/
5. A white one at work: https://www.youtube.com/watch?v=AXgyOXZqhKE (59 s out, 120 to 130 s from above, 140 s in) and https://www.youtube.com/watch?v=CrVEqpb_0WI
6. Older colour, top door and carrier: https://www.youtube.com/watch?v=az_6RRKOYxc (32 s)
7. A laboratory's page: https://imm.medicina.ulisboa.pt/facility/bioimaging/doku.php?id=agilent_cytation_5
