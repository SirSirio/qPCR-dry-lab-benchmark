# HighRes Biosolutions MicroSpin: notes on the 3D model

**Variant:** the current machine (3000 g, 43 kg). The print follows the maker's present front picture; older pictures show
"MicroSpin" larger and lower. **Front = y 0.** The arm hands over there.

The machine is a **cylinder**. Its L-shaped door slides around the vertical axis and opens front and top together. The square box
with a hinged lid in PyLabRobot's pull request 1484 is wrong: two maker's pictures, two videos, a seller's picture and the patent agree.

## Where the sizes come from

A camera was fitted to two of the maker's pictures at the same time (33 measured values, most within 1 pixel, the worst 8). The scale is the published
width. Points seen in both pictures were then located in space. All numbers with source, label and uncertainty: `spec.json`.

| What | Value | Label |
|---|---|---|
| Outer size | 406 x 406 x 381 mm | published [1] |
| Round body | diameter 400; the side vents add 6 | measured [2][3] |
| Opening | 173 wide, lower edge at 257, open to the top as far as 44 in front of the axis | measured [2][3] |
| **Plate seat** | **250.5 mm high (±2), middle of the plate 130 mm behind the front (±3), long side to the front** | measured [2][3], checked with a plate in [5] |
| Highest plate | 65 mm | published [1] |
| Bucket pins | 70 mm from the axis, 296.5 high | measured [2][3] |
| Door | 35 deg to each side, opens by 135 deg (±5) in about 0.65 s | measured [5] |

The body is 400 mm deep, the published depth is 406. We do not know what fills the last 6 mm, so they stay empty at the back.
The published height only fits if it includes the feet.

## How the parts move

| Part | Motion | Source |
|---|---|---|
| `door` | about the vertical axis, to the left as seen from the front, 0 to 135 deg | way: patent [6]; direction, angle, time: videos [4][5] |
| `rotor` | about the same axis, endless. 0 = bucket 1 in front, 180 = bucket 2 | published way of working |
| `bucket_1`, `bucket_2` | each about its own pins, 0 = hanging, 90 = straight out. The angle follows the force: `swing_at(g)` | estimate (physics) |

`show_bucket(1)` or `(2)` brings a bucket to the opening. Both use the same hand-over place. An arm must be outside before
the door or the rotor moves; nothing here checks that. The lower edge of the opening is 6 mm **above** the seat: a plate comes in high and goes down.

Swung out, the plate seat is 116 mm from the axis. The maker's formula has R = 119.78 mm and does not say where R ends.

## Guesses

- **The whole back.** No picture shows it. The third blue strip is a guess (three equal panels); connectors are left out, not forgotten.
- Number and place of the feet (one is seen in front; three are drawn), the floor of the chamber, the lower bearing, everything under the floor.
- The door behind the slanted edge, hidden under the cover. The silver disc on it.
- The right end of the side vents, and that there are two groups with the same height.
- No status lamp: none is seen in any picture or video, so there is none here.

## Differences that remain between the pictures and the model

- The print is Blender's own font, stretched to the true width. The maker's lettering is different.
- Two small red pieces beside the door hub [3] are left out; the newer picture and the videos do not show them.
- The holder of the upper bearing is round here; the real one has a flat face.
- The seller's picture shows three screws on the door, the videos show four. The model has four.
- The small blue lips at the front ends of the cover are missing.

## Checked

Every 15 deg of the door, and the buckets every 15 deg of swing at three rotor angles: no part cuts another (`build.py -- --check`). The door
and rotor stand 0.5 to 2 mm clear of the body at their bearings. PyLabRobot's viewer draws all parts where the resource tree has them.

## Sources (opened 2026-12-26; pictures and videos belong to their owners and are only linked)

1. https://www.highres.com/lab-instruments/microspin-centrifuge
2. https://www.highres.com/hs-fs/hubfs/HighRes-MicroSpin.jpg
3. https://highresbio.com/hubfs/2024%20Site%20Images/Alt%20Content/AP-MicroSpin%20(Door%20Open)%20-%20alt.webp
4. Front loading: https://highresbio.com/hubfs/VD-DIG-230815-01_RevA%20(MicroSpin%20Front%20Load-Unload)%20.mp4
5. Top loading: https://highresbio.com/hubfs/VD-DIG-230815-02_RevA%20(MicroSpin%20Top%20Load-Unload).mp4
6. Patent US9492828B2: https://patents.google.com/patent/US9492828B2/en
7. Seller's picture, door closed: https://tekmatic.com/product/highres-bio-microspin/
