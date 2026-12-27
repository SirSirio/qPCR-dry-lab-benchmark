# Tecan Infinite M Plex: notes on the 3D model

**Variant:** Infinite 200 PRO family, M Plex, black housing of the present series, with cuvette port; the injector port carries its
dummy. No injector box. **Front = y 0**, the foremost point of the curved front. The arm hands over there.

## Hand-over place (tray out)

| What | Value | Label |
|---|---|---|
| Middle of the plate, sideways | **233.8 mm** from the left side (**±2**; middle of the tray ±1): 21 mm right of the middle of the machine | measured |
| Middle of the plate, depth | **74 mm in front** of the machine (±2) | measured |
| Seat of the plate | **60.5 mm above the TABLE** (±1.5) = 45.6 measured above the underside of the body + 15 for the feet | measured |
| Direction | long side to the front, well A1 at the back on the left | published [1] |
| Highest plate | 23 mm with lid; at most 100 g on the tray | published [1] |

A second person measured seat and depth again in another video [8]: 61.0 ±1.8 and 74.6 ±1.3. **Teach it sideways:** the plate has play between the pins. On the
M Nano [8] it lay 1 to 1.5 mm left of the middle of the tray. A spring clamp stands at the right rear corner; the manual warns that dirt there gives wrong
positions [1, ch. 4.1]. That it is free while the tray is out is an assumption.

**What stands around it** (boxes in `spec.json`, `solid`; those with "tray out" are true only then):
- pins beside and in front of the plate end 4.1 above its seat, the hood behind it 5.5, the two rear pins 7.5. So: come **from above**, and grip higher than that.
- the front wall is 31 mm behind the back edge of the plate and 243.5 high. That is all the room for a finger behind the plate, and nothing of the gripper that
  is lower than 243.5 may reach further back than 74 mm behind the middle of the plate.
- on its way in the plate passes under a frame inside the opening, at 84.5. The highest plate allowed ends at 83.5.

## Where the sizes come from

Published are only the outer sizes and the limits. All else was measured in seven pictures at once: Tecan's own tutorial for this machine [2], Tecan's
product picture [3], an M Plex video [4], an M200 PRO video [5]. One camera was fitted for each; scale = published width. 117 points, typical miss 1.5 to 5 pixels (worst 8).
Checks: the 96 wells sit on their true pitch; two machines and three cameras give the same tray; the depth came out by itself (453 ± 3).
The maker does not say what the published height 253 includes. Feet 15 + housing 228.5 + head on the injector port 9.5 is our deduction.
The back follows the drawing in the manual [1, p. 20], compared with a video of the back [6].

## How the parts move

| Part | Motion | Source |
|---|---|---|
| `tray` | slides 232 mm to the front in about 2.3 s | outer end and speed measured [2][5][7][8]; **the inner end is a guess** |
| `flap` | hinge at the bottom, 0 to 90 deg. **No motor**: it stays shut until the tray touches it, is pushed to about 38 deg, then falls open | [1, p. 56][7][8] |
| `cuvette_door` | **by hand**, hinge at the right, 0 to 95 deg | way: [1, p. 51]; angle: guess |
| `cuvette_holder` | **by a motor**, on the commands "Cuvette in" and "Cuvette out"; a curved arm with teeth | [1, p. 51, 109]; angle, time and size: guess |
| `lamp` | green or off (white). No other colour was seen, the manual names none | [2][4] |

`move_tray(f)` moves tray and flap together; use it and not `tray.open_to` alone. `open_cuvette_door(f)` and `move_cuvette(f)` are two things.
The door must be shut for a measurement of a plate [1, p. 109]; what the holder does behind a shut door is not written anywhere.
**On an older F200 PRO [7] the flap stayed open and a person shut it by hand**; on an M Nano [8] it shut by itself. No video shows it on an M Plex.
There is **no filter slide door**: that is the F variant. In the M variant the same small door covers the cuvette port.
PyLabRobot's driver knows tray out and in, not the flap, the cuvette or the lamp. Inside, the real transport also moves sideways; that is not modelled.

## Guesses

- Everything inside: how far the tray goes in, the back end of the hood, the black rooms behind the openings.
- Inside and thickness of the flap and of the small door; the holder for the cuvette.
- Height of the injector dummy: two pictures give 7.4, the drawing 9.2 for a real injector; 9.5 makes the published 253.
- Place of the rear feet (±15). Air filter of the fan: 14 mm deep (±4). It stands out **behind** the published depth.

## Differences that remain between the pictures and the model

- The red Tecan sign is left out (no logos). The letters are free fonts that come with Blender, stretched to the true width.
- The labels at the back carry grey lines in place of the maker's text. No cables.
- In Tecan's product picture the dummy is flat and the feet are missing (retouched); the tutorial shows both.
- The paint has a fine grain, ours is smooth. The rounded rims have a lighter black of their own, because the viewer gives them no reflection.
- The sign on the tray is a simple warning triangle with rings. The clamp does not move.
- The viewer draws its own thin line around the box of every moving part; that is not part of the model.

## Checked

Tray and flap at 39 places (every 2 mm where the flap moves), small door and holder every 5 deg: no part cuts another (`build.py -- --check`). 39 rays compare
the numbers with the shapes. 16 faults built in on purpose are all noticed by the tests. PyLabRobot's viewer: closed, four places of the tray with and
without a plate, port half and fully open, back.

## Sources (opened 2026-12-26; pictures and videos belong to their owners and are only linked)

1. Instructions for Use 30125944, rev. 1.5: https://www.tecan.com/hubfs/Knowledgebase/Manuals/Infinite%20200%20PRO/30125944_IFU_Infinite200-PRO_V1_5_English_German-Warnings.pdf
2. Tecan's installation tutorial, 6 to 12 s, 22 s, 46 s: https://www.youtube.com/watch?v=lNq8hMlQwIQ
3. https://www.tecan.com/hubfs/campaign/Infinite200PRO/Infinite%20200%20PRO%20Product%20Photo%203000x2000.jpeg
4. M Plex, 11 to 16 s: https://www.youtube.com/watch?v=ddt4biKOgB0
5. M200 PRO, 24 s: https://www.youtube.com/watch?v=IlsrpwfjIzQ
6. Infinite 200, 18 to 30 s: https://www.youtube.com/watch?v=4dkj1qMUWmY
7. F200 PRO, 31 to 41 s: https://www.youtube.com/watch?v=m0bFFQFPIDw
8. M Nano (same black housing), 41 to 52 s: https://www.youtube.com/watch?v=nixbiZXuLuw
