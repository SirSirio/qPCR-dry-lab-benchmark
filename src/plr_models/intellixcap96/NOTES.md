# Azenta FluidX IntelliXcap 96 with an LVL MX500 rack: notes on the 3D model

**Variant:** 46-8012 for screw caps, as in the user manual 319430 Rev. E (2023): red emergency stop standing on top of the housing, black
deck. The stop is part of the published height of 340 mm. The shop pictures of today show a newer housing with the stop sunk into a hollow and a violet deck;
the older Brooks/FluidX machine in the videos has an orange deck. Inside they look the same. **Front = y 0.** The arm hands over there.

Heights count from the underside of the feet, that is from the table.

## Where the sizes come from

The manual has a drawing with seven published sizes [1, figure 3-1]. Everything else was scaled in it, or measured with cameras fitted to four photos of the
manual and to one steady front shot of a video [2]. Check: with the tray at the end of its way the video gives 121 mm, the published number. All 156 numbers
with source, label and uncertainty: `spec.json`.

| What | Value | Label |
|---|---|---|
| Outer size | 256 x 464 x 340 mm | published [1] |
| **Rack seat** | **31.5 mm high**; tray 138 mm wide, reaches 121 mm in front of the body | published [1] |
| **Middle of the rack, tray out** | **x 128, y -68.5** (±1), long side to the front | measured in the drawing [1] |
| Tray at home | middle at y 114 (±5) | measured [1][2] |
| Door | 226.5 x 119 mm, lower edge at 9.3 closed and 93.6 open | measured [1][2] |
| Head | frame 160 wide, lower edge 90.6 when up | measured [1][2] |
| Rack, tube, cap | 127.76 x 85.48; 28.6 high with caps; caps 8.88 x 5.37 | published, cap measured [4] |

## How the parts move

| Part | Motion | Source |
|---|---|---|
| `door` | 84.3 mm up in 2.0 s. It stays upright and **swings forward on the way**: 18.5 mm in the middle, 5 mm at the end | video [2], twelve pictures |
| `tray` | 182.5 mm to the front in 0.75 s: the load position, `open_to(1)`. `extend()` goes on to 268.5 mm | both ends published (121 and 207 mm), start and time from [2] |
| `head` | down at about 8 mm/s, at most 53 mm; for this rack 45.3 mm (`lower_head()`) | photo [1, page 46], video [2] |
| `drivers` | the plate with the 96 cap drivers goes 5.5 mm further down than the head (motor M3) | video [2], 22 to 34 s |
| caps | `take_caps()`: from the tubes to the head without moving; `give_caps()` back. `leave=["C5"]` plays a cap that stays | [3] |
| `lamp` | green ready, green flashing busy, orange standby, red error; it also shines on the inner walls | published [1, table 5-1]; in [2] one second on, one second off |
| `screen` | home (without and with caps), scanning, decapping, recapping, standby, recovery menu; error | pictures in [1] pages 58 to 93; **error** and the words "Caps on pins" are estimates |
| `show_state()` | sets lamp and screen together, so that they never contradict each other | |

`decap()` and `recap()` give the whole run as steps with times, to be played in small steps: tray in, door down, "Scanning height", head down, drivers down, unscrewing
for 7 s while the head rises 14 mm, drivers up, head up, door up, tray out. That is the order of [2]; 26 s for this rack, the manual says 20 to 40. `recap()` is the same
backwards (estimate, no video shows it). Two turns for a cap are an estimate too. All seconds are seconds of the video; its playing speed is not known.

The extended tray position cannot be ordered through PyLabRobot: `extend_tray()` raises NotImplementedError because firmware V49 ignores the command; small steps (`step_tray_out()`) lead there.
The machine has no place of its own for waste: caps fall into a carrier that somebody puts on the tray [1].

## Around the hand-over place (tray out; boxes in `solid`)

- Four corners of the tray stand **6.5 mm above the seat** (z = 38), 16 mm along x and 17 mm along y. Free between them: 71 mm at the short sides, 106 mm at the long ones.
- **The fingers of a PF400 (s23: 107.8 mm long) fit into neither gap and always pass over a corner. Keep the underside of the fingers at z = 39.5 or higher, 8 mm above the seat.**
  At the short sides the rack is 127.8 wide up to 11.3 above its base, in the middle up to 17.9; so the pads can touch it from z = 39.5 to 49.4, about 10 mm. A grip line 20 mm above the
  seat can put the underside of the finger at 34.5: too low. The true shape of the finger was not checked.
- At the short sides a low guide stands 2.5 mm above the seat, 1.1 mm beside the rack.
- The open door ends at z = 93.6 and reaches to y = -3.1; the rack ends at y = -25.8, in the extended position at y = -111.8.
- The room (`rooms/f.json`, `g.json`) has the same place for the rack within 1 mm. But its box of the tray goes from 12 to 27 mm; the real tray goes from 20.4 to 31.5, its corners to 38.
- Which way round A1 belongs on the tray is written nowhere. Here A1 is at the back on the left.

## Guesses

- **Inside, behind the head:** motor, spindle, cross plate and back wall are seen only in part; places ±10 to 40 mm. The arms that carry the door are drawn as
  one piece with it; the levers that move them are hidden behind the black print and left out.
- **Back:** hand slot, label, pocket and power inlet from two slanted photos, ±15 mm. The signs at the RS-232 and USB sockets are left out.
- The end of the inner light line, the inner wall behind the light panels, the length of the black sheet behind the tray.
- The lower limit of the head. 53 mm is the lowest place that a picture shows.
- "Cartridge 10" on the screen: the pictures show a 7 for another cartridge; the number for LVL is not known.
- That the cartridge for LVL tubes (48-8013-10) looks like the one in the pictures (48-8013-02), and that its bits reach 3 mm into the caps.

## Differences that remain

- The maker's sign (a triangle) is left out on purpose; the print is Blender's own font. The bars on the rack are an invented pattern, not a code.
- The drivers do not turn; the caps do (`turn_caps`). In the machine the drivers also give way a little when they meet the caps [3].
- The rack has no real wells: dark spots mark them, and the tubes stand in its solid foot.
- The LVL product picture shows the long walls of the rack lower than the corners; the drawing gives 26.1 mm for the corners. The drawing was followed.
- The stickers on the deck are seen in the manual's photos of pages 38 to 46, not in its title picture.

## Good to know

- PyLabRobot's viewer draws every resource with a `max_volume` as a plain block. `LvlTube` therefore hides its volume from the viewer; the liquid is not seen.
- **After `take_caps` or `give_caps` the viewer builds its scene again.** A part that jumps to its last place in the same moment stays wrong on the screen for good. Wait 0.5 s, or move in
  small steps, as `decap()` does.
- On slow frames the viewer lowers its quality: white gets brighter, brass turns dark. The housing is painted darker than the real one so that it does not burn out then.

## Checked

Door, tray (to 207 mm), head and drivers in 13 steps each, 1309 pairs of parts with rack, tubes and caps: none cuts another (`build.py -- --check`). 23 probes compare numbers with the
finished files. In PyLabRobot's viewer parts, rack, tubes and
caps stand where the resource tree has them. Not checked: a real machine, and whether tubes come up with their caps.

## Sources (opened 2026-12-26; pictures, videos and drawings belong to their owners and are only linked)

1. https://web.azenta.com/hubfs/azenta-files/resources/manuals-guides/319430-IXC-User-Manual.pdf
2. https://www.youtube.com/watch?v=txJRI2iIp10 (maker's video, 14 to 40 s)
3. https://www.youtube.com/watch?v=Kk9rUwEzcrw (maker's video, 21 to 57 s: the head from close by)
4. https://lvl-technologies.com/en/safetubes/mx500/ and the drawings `2024-03-12_MX500_*.png` in https://lvl-technologies.com/en/distributor-downloads/
5. Newer housing: https://azenta.com/products/intellixcap-automated-screw-cap-decapper-recapper-96-format
