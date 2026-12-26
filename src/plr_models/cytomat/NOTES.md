# Thermo Scientific Cytomat 2 C450-LiN and C425-LiN: notes on the 3D models

**Variant:** bench version, gate B1 (rear, bottom), people's door hinged on the right, two Tower Shakers of pitch 23 with 16 slots each.
**Front = y 0 = the people's door with the display. The robot hands over behind the REAR wall (y = 511).**
PyLabRobot's pull request 1484 shows the under-bench version (station at 654 mm). It is not this machine.

| Class | Folder | What is different |
|---|---|---|
| `CytomatC450` | here | two Tower Shakers, 2 x 16 slots |
| `CytomatC425` | `c425/` (own body and door, all else shared) | two plain stackers, 2 x 21 slots of pitch 23; cooling hoses at the two rear ports; label and display |
| `Thermostat` | `thermostat/` | the cooling unit beside it, with 2 m hoses [1] |

The maker sells no Tower Shaker for the C425 [2][3], and PyLabRobot refuses to shake it. Its display is a guess: temperature only.

## Main sizes (all numbers with source, label and uncertainty: `spec.json`)

| What | Value | Label |
|---|---|---|
| Cabinet | 572 x 511 x 905 mm, with 10 mm feet | published [1] |
| **Plate station, middle of the plate** | **x 252.5, y 616, z 214 mm; long side points away from the machine** | published [1] |
| Free height over the station | 83.5 mm, to the lower edge of the cover | published [1] |
| Outside details: door, hinges, display, ribbon, covers, connectors | about 1 mm | measured in the drawing [1], scale 1:10 |
| Gate opening | 188 wide, sill at z 192 | measured, camera fitted to [4]; 4 mm |
| Tower slots | 16 of 23 mm; lowest seat z 236 | pitch published [2]; height measured [3]; 4 mm |
| Towers from left to right | middle at x 119 and 243.5 | measured [3]; 8 mm |
| Orbit of the shaking | 3 mm | published [2] |

x counts from the left side of somebody who stands in front of the **people's door**. Seen by the arm, from behind, the station is 252.5 mm from the **right** edge.

## Solid shape around the station (mm, frame of the machine)

| What | x | y | z |
|---|---|---|---|
| Corner pieces, highest point (rim 3 above the seat) | 203 to 302 | 545 to 687 | up to 217 |
| Gap between two corners at the long sides / short sides | | 565 to 667 / x 222.6 to 282.4 | |
| Platform and foot below | 214.5 to 290.5 (foot 188 to 318, y to 527) | 511 to 675 | 60 to 207 |
| Gate cover, side boxes (nothing may go higher than 297 here) | 90.5 to 138 and 318 to 367 | 511 to 571.5 | 297.4 to 473.3 |
| Gate cover, middle | 138 to 318 | 511 to 537 | 297.4 to 473.3 |
| Gate frame | 91.5 to 366 | 511 to 540 | 160 to 303 |
| Connectors and mains plug | 480 to 544 | 511 to about 551 | 164 to 603 |

## How the parts move (`machine.fetch(tower, level)` and `store` give the whole order, as seen in [4])

| Part | Motion | Source |
|---|---|---|
| `door` | 0 to 105 deg about its hinge pin, opens to the right; its hose follows | pin: drawing [1]; angle: [4], +-10 |
| `glass_door` | 0 to 100 deg | photo [3] |
| `gate` | up by 133 mm behind the cover, 1 s | [4] |
| `handler` | column on a spindle, slides between tower 1 and the station, 0.9 s | way: [3]; time: [4] |
| `lift` | value = height of the top of the shovel | [4] |
| `arm` | turns by 180 deg in 1 s: 0 = station, 180 = towers, 90 = rest | [4] |
| `shovel` | 158 mm out, 1 s | time: [4]; way: see below |
| `towers[1]`, `towers[2]` | the cage goes round on the 3 mm circle without turning; the drives above and below stand still | [2][3] |

**There is no carousel and no turntable.** The two towers stand still side by side; the column drives to them. The arm turns only in front of the
gate and only while the gate is open: elsewhere it has no room. The model does not refuse other orders, the caller must keep to them.

## Guesses

- **Everything about depth inside the chamber:** plates in the towers at y 204 (+-20), pivot of the arm at y 410, shovel way, rear wall of the chamber. One set of numbers in
  which nothing touches; chosen so that the shovel goes equally far to both sides.
- Rest place of the arm, shape of lift, arm underside, belt, cable chain. The chain and the rope do not move with the lift.
- Upper end of the gate opening (hidden), angle of the two doors, floor of the chamber.
- Places inside the C425 are those of the C450; its stackers follow PyLabRobot's rough numbers (first slot 17.6 above the shelf plate).
- The cooling hoses end at the floor; the way to the thermostat depends on the room.

## Differences that remain between the photos and the model

- Lettering is Blender's font. The maker's name is plain text, not the logo.
- The chamber of the real machine is polished and mirrors everything; ours is plain grey.
- The machine in the video [4] has its type plate higher and no cable cover; we follow the drawing.
- Not drawn: barcode reader (an option), counterweights of the lift, teeth at the gate strips, small tubes and cables.
- There is **no status lamp** on this machine in any source. The display cannot change in the viewer.

## Checked

`build.py -- --check`: doors, gate, a turn with a plate at the station in steps of 15 deg, the shovel at the station and in the lowest and highest slot of both towers: nothing cuts
anything. Only the hose sits inside its two elbows, on purpose. PyLabRobot's viewer draws every part where the resource tree has it.

## Sources (opened 2026-12-26; pictures and videos belong to their owners and are only linked)

1. Drawing 50160113-A (2019): https://qa1-assets.thermofisher.cn/TFS-Assets/CMD/Specification-Sheets/ps-90629-cytomat-2-underbench-ps90629-en.pdf (its file name says "underbench", it shows gate B1)
2. Brochure FL81014 (2025): https://assets.thermofisher.com/TFS-Assets/CMD/brochures/br-90468-cytomat-2-c-lin-br90468-en.pdf
3. Flyer FL90654 (2021), photo of the open cabinet with our tower (16 slots, pitch 23) on the left: https://qa1-assets.thermofisher.cn/TFS-Assets/CMD/Flyers/FL-LA-ToS-Cytomat-FLLAToS-EN.pdf
4. Thermo's video of the C-LiN series: https://players.brightcove.net/665001591001/zuNB0843J_default/index.html?videoId=6050540983001
5. Seller's photos of the inside of an older C-LIN: https://questpair.com/marketplace/facilities-and-equipment/laboratory-equipment/biotech-and-life-sciences/incubators/thermo-cytomat-2-c-lin-automated-incubator-lab-28711
6. Software manual 50069763 (order of the slots): https://knowledge1.thermofisher.com/@api/deki/files/5074/50069763_-_Cytomat_2_Software_Documentation.pdf?revision=1
