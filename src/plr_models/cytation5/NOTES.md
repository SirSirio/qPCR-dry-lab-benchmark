# Agilent BioTek Cytation 5: notes on the 3D model

**Variant:** the present white Agilent look (blue bar, "BioTek / Cytation 5"), with imaging module, **without** injectors and
**without** gas controller. Older machines have the same housing in black and silver, or in white with a large "BioTek".
**Front = y 0.** The carrier comes out there, and there the arm puts the plate.

## Where the sizes come from

Published are only the outer size and the largest plate height. Everything else was measured: a camera was fitted to each picture,
the scale is the published size. The outline of the model then lies on the outline in all five pictures. Every number with
source, label and uncertainty: `spec.json`.

| What | Value | Label |
|---|---|---|
| Outer size | 416 x 514 x 445 mm | published [1] |
| Largest plate, with lid | 25.4 mm high | published [2] |
| **Plate seat** | **189 mm above the table (±6)** | measured [1][4][5][6] |
| **Middle of the plate, carrier out** | **236 mm from the left (±2), 67.5 mm in front of the housing (±6)** | measured [1][4][5], checked with [3] |
| Plate direction | long side front to back, A1 at the right back corner | published [2] |
| Opening | 121 wide, from 176 to 220 mm high; its upper right corner is closed | measured [5] |
| Gap between upper and lower shell | 250 mm high (±5) | measured [1][4] |

The tray is **not** in the middle of the machine: 28 mm to the right. The sister machine Synergy H1 has the same 27.6 mm [3].
The drawer in PyLabRobot's pull request 1484 (middle, 116 mm high) says itself that it is not verified; the pictures show something else.

**The height was the hard one.** Two videos taken from the height of the tray give 188 to 191 mm for the upper side of the carrier, two
of the maker's photos, taken from above, 200 to 206. The rail arms must pass under the closed corner of the opening (at most 193).
The model has 192, the seat 3 mm lower. A drawing of the maker, or a ruler, would settle it.

## How the parts move

| Part | Motion | Source |
|---|---|---|
| `carrier` | slides 180 mm to the front; out in about 2.5 s, back in about 1.3 s | time: video [5] |
| `flap` | the light-blocking door. Hinge at its **lower** edge, two rollers inside. The carrier pushes it down, it closes behind the carrier | video [5] |
| `top_door` | by hand, hinge at the back, upright when open. Behind it: seat of the reader's own filter cube | video [6], manual [2] |
| `side_door` | by hand, on the **left** side, folds down onto the table. Behind it: objectives and imaging cubes | manual [2] |
| `cube_slide` | by hand, comes out over the open side door with four imaging cubes | manual [2], photo [4] |
| `eject_lamp` | small lamp in the eject button: green, blue or red | photos [1][7], video [5]; red = calibration needed [2] |

`carrier.slide_to(mm)` moves the flap too: its angle comes from "flap angle by carrier way" in spec.json, the smallest angle at which rollers,
flap and carrier do not touch. The cube slide needs the open side door, and the open top door needs about 230 mm above the machine; nothing here checks that.

In the maker's own photos the carrier is only partly out (front edge 84 mm before the housing, not 135). Do not measure the reach there.

## Guesses

- How far the carrier goes in (180 mm of way): the rollers of the closed flap need that room. The stage inside is not visible.
- Size of the imaging cubes, place of the slide and of the objective turret, the rail under the slide.
- Angles of the two hand doors when open (±15 and ±8 deg) and their thickness; the white inner side of the side door (only black ones were seen).
- What is behind the top door, simplified: type plate, cube seat, black block. The lens colours of the cubes.
- The underside: no picture. Two low pads at the back of the roof are in the photos; what they are for is not known.
- What covers the place of the gas connections when there is no gas controller: here a plain cover.

## Differences that remain between the pictures and the model

- The maker's sign (the star) in the blue bar is left out on purpose; the letters are Blender's own font.
- The black slot for the rollers beside the opening is wider open than in the video; the inner corners of the door frame are sharper.
- The front feet are 14 mm high; in the back photo they look about 5 mm higher.
- Seen from the front, the model is about 4 mm wider than the photo at the upper corners. The corner and side photos show no such difference.
- The lower end of the black back plate and its two lower bumpers are about 15 mm too high (seen in the overlay on the back photo). To be corrected.
- Small stickers on the back and the text on the type plates are missing or simplified.

## Checked

Carrier and flap every 2 mm, both doors in steps, the slide every 14 mm: no part cuts another (`build.py -- --check`).
PyLabRobot's viewer draws all parts where the resource tree has them.

## Sources (opened 2026-12-26; pictures and videos belong to their owners and are only linked)

1. Data sheet 5994-3580EN: https://pbcf.chem.columbia.edu/sites/default/files/content/Instruments/Instrument_Documents/Agilent_BioTek_Cytation_5_Specifications.pdf
   and brochure: https://pbcf.chem.columbia.edu/sites/default/files/content/Instruments/Instrument_Documents/Agilent_BioTek_Cytation_5_Brochure.pdf
2. Instructions for Use 2015: https://biomedcorefacilities.brown.edu/sites/g/files/dprerj1291/files/biotekcytation5usermanual.pdf
3. Synergy H1, drawings for robots: https://cqls.oregonstate.edu/sites/cqls.oregonstate.edu/files/synergy_h1_user_manual_sd-xb000426.pdf
4. Seller's photos from all sides (older colour): https://questpair.com/general-laboratory-equipment-other/biotek/cytation-5-phase-objectives-filter-cubes/
   and corner photo of the white one: https://www.biospx.com/product/cytation-5/
5. A white one at work: https://www.youtube.com/watch?v=AXgyOXZqhKE (59 s out, 126 s from above, 140 s in) and https://www.youtube.com/watch?v=CrVEqpb_0WI
6. Older colour, top door and carrier: https://www.youtube.com/watch?v=az_6RRKOYxc (32 s)
7. A laboratory's page: https://imm.medicina.ulisboa.pt/facility/bioimaging/doku.php?id=agilent_cytation_5
