# Azenta a4S roll plate sealer: notes on the 3D model

**Variant:** the "Automated Roll Heat Sealer" 4ti-0665 in Azenta's white and grey, without the optional dust cover. Older ones (4titude, Brooks)
have the same body with a purple front. **Front = y 0.** The tray comes out there and an arm hands over there. z = 0 is the table; the feet are part of the height.

## Where the sizes come from

No open drawing exists. Cameras were fitted to ten photos at once [1][2][3], with the published height as the scale; left and right side, read in different
photos, agree within 1 mm. Checks that were not used for the fit: the body is 223 wide and the knob of the inspection door stands out 7, together the published 230;
the plate in the maker's photo comes out 42.1 high, plates of its kind are 41.2 in the manual. All numbers with source, label and uncertainty: `spec.json`.

| What | Value (mm) | Label |
|---|---|---|
| Outer size, tray in, without the roll | 230 x 507 x 276 | published [1] p. 66 |
| **Plate seat above the table** | **78.3 (±1.5)** | measured [1][2] |
| **Middle of the plate, tray out** | **94 (±2) in front of the front face, long side to the back** | measured [1][2] |
| Tray, front end when it is out | 169 (±1.5) in front of the front face | measured |
| Way of the tray | 232 (±4) | measured: out in four photos, in in two photos through the door [1] p. 54 |
| Opening | 121 wide, from 37 to 135 high | measured |
| Plate height | 34 to 53 (lower ones on an adapter) | published [1] p. 42 |
| Film roll | 250 across, seen on a reseller's machine; up to 265 allowed | measured [3], published [1] p. 16 |

With this roll the machine is **393 high and reaches 91 behind its back**. The published size does not include it.

## How the parts move

| Part | Motion | Source |
|---|---|---|
| `tray` | slides out, 0 to 232 mm, about 3 s | video [4] 26.2 to 28.8 s |
| `door` | turns about its lower edge, 0 to 79.5 deg. **No motor:** the white bar of the tray pushes it open within about 15 mm of way, springs shut it. `tray` takes it along | video [4], [1] pp. 14, 54 |
| gripper unit with the red arrows | stands on the tray behind the plate, pulls the film forward when the tray goes out | measured in tray-out and tray-in photos; [1] pp. 24, 59 |
| `heater` | hot block with four vacuum cups, comes down on the plate: `press_on(plate height)` | published way of working [1] p. 52; way and time are estimates |
| `film_roll` | about its axle, 56 deg for one plate with the big roll | published film length [1] p. 45, direction from the label on the machine |
| `hatch` | inspection door on the left, a person takes it off; the slide only shows that | [1] p. 14 |
| `status`, `seal_button` | the coloured fields on the touch screen | [1] p. 17 |

One roll lasts for 5000 plates, so it does not visibly shrink in a run. Choose `roll="full"`, `"half"` or `"small"` when the sealer is made.
There is **no cover over the roll** to open; a clear dust cover is an accessory (4ti-0665-8) of which no picture was found.
There is no lamp outside the screen.

## For the arm

- Eight lugs stand 7.2 above the seat around the plate. Free between them: 50 on each long side (middle ±25), 31 on each short side (middle ±15.5).
  The tray itself is 100 wide, so fingers must stay above 78.3 beside the plate, and above 85.5 where a lug is.
- Between the plate and the front face are 30 mm. The front face stands higher than the plate (276) and leans back above 162.
- The open door hangs under the tray, up to 89 in front and below 61. All boxes: `solid` in spec.json.
- A plate comes straight down from above and goes straight up. Tray and arm must not move at the same time; nothing here checks that.

## Guesses

- Everything behind the gripper unit and under the tray: guide, motor, board, inner walls. Photos show such things, not their exact places.
- The hot block: size and height ±5 to 8; its guide posts; the blade (the manual only says that the block comes down to cut the film).
- Depth of the feet, ±20. How the film runs between the rear rod and the gripper unit. The film over the plate is not drawn.
- Where the tray stands when it is shut: read in a photo of a machine that was switched off with the tray in.

## Differences that remain between the photos and the model

- The maker's triangle logo is left out on purpose; the name is Blender's own font.
- The inside is simpler: no cables, no side boards on the gripper unit, simple door hinges.
- In the maker's older product photo the upper vents on the right side are one row lower (7 mm). The model follows the later machines.
- The film roll has a few drawn rings instead of thousands of layers.
- PyLabRobot's pull request 1484 has another model of this machine. Its white side walls run to the very front and its tray way is a guess; we did not copy it.

## Checked

19 positions of tray and door with a plate of 53 mm, 4 of the block, 9 of the rolls: no part cuts another (`build.py -- --check`). PyLabRobot's viewer
draws every part where the resource tree has it. Our edges laid over nine photos lie on the real edges.

## Sources (opened 2026-12-26; pictures and videos belong to their owners and are only linked)

1. User manual 347598 Rev. E: https://web.azenta.com/hubfs/azenta-files/resources/manuals-guides/347598-Microplate-Sealer.pdf
2. Product page: https://www.azenta.com/products/automated-roll-heat-sealer-formerly-a4s
3. Reseller, both sides and front: https://americanlaboratorytrading.com/lab-equipment-products/4titude-a4s-automatic-heat-sealer-20299/ and https://www.dotmed.com/listing/lab-general/4titude/a4s/azenta-4titude-a4s-automatic-roll-heat-sealer-pred-4ti-0665-av/4769616
4. Maker's video, tray in at 24.5 s and out at 26.2 s: https://www.youtube.com/watch?v=VQyPxHJyjZc
5. Maker's video, the same motion closer: https://www.youtube.com/watch?v=jPLKgIDIxRc
6. Brochure (cycle under 15 s, optional roll cover): https://n-genetics.com/files/co/Documents/productcatalog/azenta_30002.pdf
