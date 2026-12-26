# Tecan Infinite M Plex: notes on the 3D model

**Variant:** Infinite 200 PRO family, M Plex, black housing of the present series, with cuvette port; the injector port carries its
dummy. No injector box. **Front = y 0**, the foremost point of the curved front. The arm hands over there.

## Hand-over place (tray out)

| What | Value | Label |
|---|---|---|
| Middle of the plate, sideways | **233.8 mm** from the left side (±1): 21 mm right of the middle of the machine | measured |
| Middle of the plate, depth | **74 mm in front** of the machine (±2) | measured |
| Seat of the plate | **60.5 mm above the table** (±1.5) = 45.6 above the underside of the body + 15 of feet | measured |
| Direction | long side to the front, well A1 at the back on the left | published [1] |
| Highest plate | 23 mm with lid; at most 100 g on the tray | published [1] |

**What stands around it** (boxes in `spec.json`, `solid`): the front wall is 31 mm behind the back edge of the plate and goes up to 243.5. Behind the
plate the hood of the tray is 66 high, two pins 68. Beside and in front of the plate six pins, 64.6 high; the rim of the tray is 62.5 high. So a gripper
can hold the plate only from 4 to 8 mm above its seat upwards. The plate must come from above: the pins stand on all four sides.

## Where the sizes come from

Published are only the outer sizes and the limits. All else was measured in seven pictures at once: Tecan's own tutorial for this machine [2], Tecan's
product picture [3], an M Plex video [4], an M200 PRO video [5]. One camera was fitted for each; scale = published width. 117 points, typical miss 1.5 to 5 pixels (worst 8).
Three checks: the 96 wells sit on their true pitch; two machines and three cameras give the same tray; depth and height came out by themselves (453 ± 3; 228 + feet + dummy).
The back follows the drawing in the manual [1, p. 20], compared with a video of the back [6].

## How the parts move

| Part | Motion | Source |
|---|---|---|
| `tray` | slides 232 mm to the front in about 2.3 s | outer end and speed measured [2][5][7]; **the inner end is a guess** |
| `flap` | hinge at the bottom, 0 to 90 deg in 0.3 s. No motor: the tray pushes it open, a spring shuts it | [1, p. 56][7][8] |
| `cuvette_door` | by hand, hinge at the right, 0 to 95 deg | way: [1, p. 51]; angle: guess |
| `cuvette_holder` | by hand, swings out on a curved arm | way: [1, p. 51]; angle and size: guess |
| `lamp` | green or off (white). No other colour was seen, the manual names none | [2][4] |

`move_tray(f)` moves tray and flap together; use it and not `tray.open_to` alone. The flap turns while the front of the tray goes from 36 to 10 mm
behind the front of the machine. **On an older F200 PRO [7] the flap stayed open and a person shut it by hand**; on an M Nano [8] it shut by itself.
There is **no filter slide door**: that is the F variant. In the M variant the same small door covers the cuvette port.

## Guesses

- Everything inside: how far the tray goes in, the back end of the hood, the black rooms behind the openings.
- Inside and thickness of the flap and of the small door; the holder for the cuvette.
- Height of the injector dummy: two pictures give 7.4, the drawing 9.2 for a real injector; 9.5 makes the published 253.
- Place of the rear feet (±15). Air filter of the fan: 14 mm deep (±4). It stands out **behind** the published depth.

## Differences that remain between the pictures and the model

- The red Tecan sign is left out (no logos). "TECAN" and "INFINITE M PLEX" stand in Blender's own font, stretched to the true width; the real "TECAN" has serifs.
- In Tecan's product picture the dummy is flat and the feet are missing (retouched); the tutorial shows both.
- The paint has a fine grain, ours is smooth. The sign on the tray is a simple warning triangle with rings.
- The stepped frame inside the opening ends 20 mm above its lower edge; the real one goes further down.
- No cables. The name plate carries no serial number.

## Checked

Tray and flap every 4 mm, small door every 5 deg, holder every 5 deg: no part cuts another (`build.py -- --check`). 18 rays compare the numbers with the shapes.
PyLabRobot's viewer: closed, four places of the tray with a plate, port half and fully open, back.

## Sources (opened 2026-12-26; pictures and videos belong to their owners and are only linked)

1. Instructions for Use 30125944, rev. 1.5: https://www.tecan.com/hubfs/Knowledgebase/Manuals/Infinite%20200%20PRO/30125944_IFU_Infinite200-PRO_V1_5_English_German-Warnings.pdf
2. Tecan's installation tutorial, 6 to 12 s, 22 s, 46 s: https://www.youtube.com/watch?v=lNq8hMlQwIQ
3. https://www.tecan.com/hubfs/campaign/Infinite200PRO/Infinite%20200%20PRO%20Product%20Photo%203000x2000.jpeg
4. M Plex, 11 to 16 s: https://www.youtube.com/watch?v=ddt4biKOgB0
5. M200 PRO, 24 s: https://www.youtube.com/watch?v=IlsrpwfjIzQ
6. Infinite 200, 18 to 30 s: https://www.youtube.com/watch?v=4dkj1qMUWmY
7. F200 PRO, 31 to 41 s: https://www.youtube.com/watch?v=m0bFFQFPIDw
8. M Nano, 41 to 52 s: https://www.youtube.com/watch?v=nixbiZXuLuw
