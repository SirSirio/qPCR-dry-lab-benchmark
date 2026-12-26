# Azenta a4S roll plate sealer: notes on the 3D model

**Variant:** Automated Roll Heat Sealer 4ti-0665 in Azenta's white and grey, without the optional dust cover. Older ones (4titude, Brooks) have the
same body with a purple front. **Front = y 0.** The tray comes out there and an arm hands over there. **z = 0 is the table**; the feet are part of the height.

## Which plate, which seat

| Plate | Needs | Seat above the table | Model |
|---|---|---|---|
| 34 to 53 mm (deep well) | nothing | **78.3 (±1.5)**, measured | `A4SSealer()`, place `plate` |
| flat, 4 to 20 mm, like `cor_96_wellplate_360uL_Fb` (14.2 mm) | adapter B, side with 384 holes up | **109 (±3)**, estimate from measured parts | `A4SSealer(adapter="B")`, place `plate_on_adapter` |
| PCR plates | adapter B, side with 96 holes up | not modelled | - |
| 18 to 33 mm | adapter A | not modelled | - |

Limits: manual pages 42 and 43. A low plate on the bare tray gives a warning, and `seal()` refuses it. **Middle of the plate, tray out: 94 (±3) in front of the
front face, long side to the back**, the same with and without adapter. Teach both numbers at the real machine.

## Where the sizes come from

No open drawing exists. Cameras were fitted to ten photos at once [1][2][3], with the published height as the scale; left and right side, read in different photos,
agree within 1 mm. Checks that were not used for the fit: body 223 + knob of the inspection door 7 = the published 230; a plate in the maker's photo comes out 42.1
high, its kind is 41.2 (manual page 43); the holes of adapter B come out 9.1 apart, they are 9. All numbers with source, label and uncertainty: `spec.json`.

| What | Value (mm) | Label |
|---|---|---|
| Outer size, tray in, without the roll | 230 x 507 x 276 | published [1] page 66 |
| Front end of the tray when it is out | 169 (±1.5) in front of the front face; the video [4] gives the same | measured |
| Way of the tray | 232 (±4), in two photos through the door it is in: [1] page 54 | measured |
| Opening | 121 wide, from 37 to 135 high | measured |
| Film roll | 250 across; the largest allowed is 265, page 16 | measured [3] |
| Adapter B | 98 x 140, 43.7 high (±2), corners 14.5 above its ledge | measured [4] |

With this roll the machine is **393 high and reaches 91 behind its back**. The published size does not include it.

## How the parts move

| Part | Motion | Source |
|---|---|---|
| `tray` | 0 to 232 mm at 75 mm/s, 3.1 s | nine frames of [4] |
| `door` | 0 to 79.5 deg about its lower edge. **No motor:** the white bar of the tray pushes two ribs inside it, springs shut it. Shut up to tray 51, 39 deg when the bar is level with the front (tray 63), 70 at 90, 79.5 at the end | page 23 (±2) and six frames of [4] (±5) |
| gripper unit with the red arrows | stands on the tray behind the plate | measured with the tray out and in |
| `heater` | hot block with four vacuum cups: `press_on()` | page 52; way and time are estimates |
| `film_roll` | 56 deg for one plate with the full roll, **while the tray goes out** | pages 45 and 59; direction: page 21 |
| `hatch` | inspection door on the left, a person takes it off; the slide only shows that | page 14 |
| `status`, `seal_button`, `set_temperature`, `message` | fields of the touch screen: `show_state()`, `show_temperature()` | pages 17, 23 |

`seal(seconds)` gives the whole sealing as steps (part, value, seconds), about 11 s with 2 s of pressing; published: under 15 s [6]. The film on the plate is a child
of the plate and leaves with it. A roll lasts for 5000 plates and does not visibly shrink in a run: choose `roll=` when the sealer is made.
There is **no cover over the roll** to open; a dust cover is an accessory (4ti-0665-8) of which no picture was found. There is no lamp outside the screen.

## For the arm

- The arm comes from above, straight down and straight up. Tray and arm must not move at the same time; nothing here checks that.
- **Bare tray.** Eight lugs stand 7.2 above the seat. Free between them: 50 on the long sides (middle ±25), 31 on the short sides (middle ±15.5). The lower end of a
  finger must stay at least 9 above the seat, or fit into these gaps. A PF400 finger reaches 11 to 17 below its grip line (`docs/equipment/deep-dive/pf400.md`), so
  **grip at least 26 above the seat** (17 + 7.2 + 2). At 25 with a finger of 16.5 only 1.3 mm are left over the lugs: less than the error of the seat.
- **Adapter B.** Its four corners stand 13 above the seat. Free between them: 84 on the long sides, 60 on the short sides. The ledge is 1.5 below the seat. The corners are
  almost as high as a flat plate, so fingers must go between them: grip in the middle of a side.
- Between plate and front face are 30 mm. The front face is higher than the plate (276) and leans back above 162. The open door hangs under the tray, below 61.
- All boxes: `solid` (bare tray) and `solid_with_adapter` in spec.json, both for the tray outside.

## Guesses

- Everything behind the gripper unit and under the tray: guide, motor, board, inner walls. The hot block ±5 to 8, its posts, its blade. Depth of the feet ±20.
- Adapter B: the height of its platform over the ledge (4), and with it the seat of a flat plate.
- How the film runs between the rear rod and the gripper unit, and where it is before it lies on the plate: not drawn.
- The tray position "in" was read in photos of a machine that was switched off.

## Differences that remain between the photos and the model

- The maker's logo is left out on purpose. The messages on the screen are lines without words. Time (2.0 sec) and number of seals never change.
- The inside is simpler: no cables, no side boards on the gripper unit, simple hinges.
- In the maker's older product photo the upper vents on the right side are 7 mm lower. The model follows the later machines.
- PyLabRobot's pull request 1484 has another model of this machine, with a tray without a moving gripper unit. Nothing was copied from it.

## Checked

22 positions of tray and door with adapter B and a plate of 53 mm, 4 of the block, 9 of the rolls: no part cuts another (`build.py -- --check`). PyLabRobot's viewer
draws every part where the resource tree has it, also during a whole sealing, and the film on the plate. Our edges laid over ten photos and two video frames lie on the real edges.

## Sources (opened 2026-12-26; pictures and videos belong to their owners and are only linked)

1. User manual 347598 Rev. E ("page" above means this one): https://web.azenta.com/hubfs/azenta-files/resources/manuals-guides/347598-Microplate-Sealer.pdf
2. Product page: https://www.azenta.com/products/automated-roll-heat-sealer-formerly-a4s
3. Resellers: https://americanlaboratorytrading.com/lab-equipment-products/4titude-a4s-automatic-heat-sealer-20299/ and https://www.dotmed.com/listing/lab-general/4titude/a4s/azenta-4titude-a4s-automatic-roll-heat-sealer-pred-4ti-0665-av/4769616
4. Maker's video, tray in at 24.5 s, out at 26.2 s, adapter B at 48 to 59 s: https://www.youtube.com/watch?v=VQyPxHJyjZc
5. Maker's video, the tray closer: https://www.youtube.com/watch?v=jPLKgIDIxRc
6. Brochure: https://n-genetics.com/files/co/Documents/productcatalog/azenta_30002.pdf
