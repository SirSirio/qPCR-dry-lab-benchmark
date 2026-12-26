# Thermo Scientific Cytomat 2 C450-LiN and C425-LiN: notes on the 3D models

**Variant:** bench version, gate B1 (rear, bottom), people's door hinged on the right, two Tower Shakers of pitch 23 with 16 slots each.
**Front = y 0 = the people's door with the display. The robot hands over behind the REAR wall (y = 511).** All heights count from the underside of the machine's own feet, not from
the table or the floor. PyLabRobot's pull request 1484 shows the under-bench version (station at 654 mm). It is not this machine.

| Class | Folder | What is different |
|---|---|---|
| `CytomatC450` | here | two Tower Shakers, 2 x 16 slots |
| `CytomatC425` | `c425/` (own body and door, all else shared) | two plain stackers, 2 x 21 slots; cooling hoses at the two rear ports; label and display (its display is a guess) |
| `Thermostat` | `thermostat/` | the cooling unit beside it, with 2 m hoses [1] |

**Shaker in the C425?** Thermo's papers disagree: the flyer [3] offers shaking for C450 and C470 only, the brochure of 2026 [7] calls the C425 "Storage", but the brochure of 2025 [2] marks
the C425 as able ("Tower shaker control", page 5). PyLabRobot has not implemented it. We model plain stackers, the usual choice for a cold store.

## Main sizes (all numbers with source, label and uncertainty: `spec.json`)

| What | Value | Label |
|---|---|---|
| Cabinet | 572 x 511 x 905 mm, with 10 mm feet | published [1] |
| **Plate station, middle of the plate** | **x 252.5, y 616, seat z 214; long side points away from the machine** | published [1] |
| Free height over the station | 83.5 mm, to the lower edge of the cover | published [1] |
| Outside: door, hinges, display, ribbon, covers, lettering, connectors | about 1 mm | measured in the drawing [1], scale 1:10 |
| Gate opening | 188 wide, sill at z 192 | measured, camera fitted to [4]; 4 mm |
| Lowest seat | C450: z 236 (measured [3], 4 mm); C425: z 200.6 (PyLabRobot, checked with [4]: 21 plates, the lowest 15 above the shelf plate; 4 mm) | |
| Towers | middle at x 119 and 243.5 | measured [3]; 8 mm |

x counts from the left of a person who stands in front of the **people's door**. Seen by the arm, from behind, the station is 252.5 mm from the **right** edge.

## For the program that shows a transport

`way = machine.fetch(tower, level)` or `store(...)`; then `way.show(t)` with growing times, up to `way.seconds`. Or go through the list: `step.part`, `origin`, `value`, `start`, `seconds`.

| fetch (tower 1, level 8 of the C450) | from - to s | store | from - to s |
|---|---|---|---|
| column to the tower | 0.0 - 0.9 | gate opens | 0.0 - 1.0 |
| lift to the slot, 2.4 under the seat | 0.9 - 1.6 | arm to the station | 1.0 - 2.05 |
| shovel out | 1.6 - 2.6 | lift under the plate | 2.05 - 2.35 |
| plate up by 2.5 (0.55 s) | 2.6 - 3.2 | shovel out | 2.35 - 3.35 |
| shovel in | 3.2 - 4.2 | **plate up by 5; the station is empty from 3.5 s on** | 3.35 - 3.9 |
| lift down to 222 | 4.2 - 4.9 | shovel in, lift to 222 | 3.9 - 5.2 |
| column to the gate | 4.9 - 5.8 | arm to the towers | 5.2 - 6.25 |
| gate opens, while the column drives | 5.1 - 6.1 | gate shuts, while the column drives to the tower | 6.25 - 7.25 |
| arm to the station | 6.1 - 7.2 | lift to the slot | 7.15 - 7.9 |
| lift to 219, shovel out | 7.2 - 8.5 | shovel out | 7.9 - 8.9 |
| **plate down; it stands on the station from 8.85 s on** | 8.5 - 9.0 | plate down | 8.9 - 9.45 |
| shovel in, lift to 222 | 9.0 - 10.3 | shovel in | 9.45 - 10.45 |
| arm to the towers, gate shuts | 10.3 - 12.4 | lift to 222, column to the gate | 10.45 - 12.1 |

| Sum in s | shortest | mean | longest | plate on / off the station at |
|---|---|---|---|---|
| C450 fetch / store | 10.7 / 9.5 | 12.1 / 11.4 | 13.9 / 13.6 | 7.1 to 10.4 / 3.5 |
| C425 fetch / store | 10.7 / 9.5 | 12.3 / 11.6 | 14.6 / 14.3 | 7.1 to 11.1 / 3.5 |

Thermo publishes a mean access time of 12 s [2]. A robot may take or bring a plate at any time when the gate is shut.

**Slot numbers** (as PyLabRobot's driver and the machine count, tested against the driver): from below, tower 1 first.

| | rack in PyLabRobot | number -> tower, level | tower 2 begins at |
|---|---|---|---|
| C450 | `cytomat_c2_tower_shaker_23mm_16` | `(n-1)//16 + 1`, `(n-1)%16 + 1` | 17 |
| C425 | `cytomat_c10_rack_23mm_21` (not `cytomat_rack_23mm_21`: the driver refuses its sites as too high) | `(n-1)//21 + 1`, `(n-1)%21 + 1` | 22 |

`machine.tower_and_level(n)`, `slot_number(tower, level)` and `machine.levels` do this. **A program that names slots 1 to 32 (2 x 16) for both stores** should use `machine.levels` in place of the
16: the cold store then has the slots 1 to 42. It may stay at 32 names for the picture, with its own 16 levels: `cold.slot17` = `slot(2, 1)`, levels 17 to 21 stay empty. But a real C425 would
understand number 17 as tower **1**, level 17. So driver, racks and names must change together, with the model `C2C_425_LIN`.

## Solid shape around the station: `solid` in spec.json, compared with the GLB by `probes`

The corner pieces stand 3 mm above the seat (z 217). Fingers are free on all four sides when their underside is at **z 217 or higher**. Above z 297.4 the gate cover stands out to y 571.5
(sides) and 537 (middle); the plate begins at y 552. A plate comes from above or level from behind and goes down the last 3 mm; it leaves the same way.

## How the parts move

| Part | Motion | Source |
|---|---|---|
| `door`, `glass_door` | 0 to 105 and 0 to 100 deg, to the right; the hose follows the door | pin: drawing [1]; angles: [3][4], +-10 |
| `gate` | up by 133 mm behind the cover, 1 s | [4] |
| `handler` | column on a spindle, between tower 1 and the station, 0.9 s | way: [3]; time: [4] |
| `lift` | value = height of the top of the shovel | [4] |
| `arm` | 0 = station, 180 = towers and rest, 1 s | [4] |
| `shovel` | 158 mm out, 1 s | time: [4]; way: guess |
| `towers[1]`, `towers[2]` | the cage goes round on the 3 mm circle without turning | [2][3] |

**No carousel, no turntable.** For the turn to the station the gate must be open and the lift at **220 or higher** (sill). Between 90 and 180 deg the arm is free in front of the shut gate too.
`fetch` and `store` keep to this; single moves are not guarded. The second half of `store` is not in the video: it is `fetch` backwards.

## Guesses

- **Depth inside the chamber:** plates in the towers at y 204 (+-20), pivot of the arm at y 410, way of the shovel, rear wall. One set of numbers in which nothing touches.
- How far the shovel lifts (2.5 in a tower, 5 at the station) and goes under (2.4). Between two 18 mm plates are only 5 mm.
- Shape of lift and arm underside; chain and rope stand still. Upper end of the gate opening. Way of the cooling hoses. Colour of the word on the gate cover, sign in the warning triangle.

## Differences that remain

- Lettering is Inter, a free font that comes with Blender and looks much like the maker's; the maker's name is plain text. The mirror-like chamber is plain grey. The print on the legend plate shows only its layout.
- The machine in the video [4] shows no warning triangle on the gate cover where the drawing has it. We follow the drawing.
- Not drawn: barcode reader (an option, seen in [4]), counterweights, teeth at the gate strips, small tubes. No status lamp in any source. The display cannot change.
- **Faces to the back and up have a darker white than the front:** the light of the viewer stands still and would blow them out. On a machine turned by 180 deg the front looks a little darker.

## Checked

`python -m src.plr_models.cytomat.motion_check c450 BLENDER` (and `c425`), about 70 s each: fetch and store for **every** slot in steps of 0.1 s with 18 mm plates in all other slots, and both
doors in steps of 5 deg: 11,601 positions, nothing cuts. The hose sits in its two elbows on purpose and is left out.

## Sources (opened 2026-12-26; pictures and videos belong to their owners and are only linked)

1. Drawing 50160113-A (2019): https://qa1-assets.thermofisher.cn/TFS-Assets/CMD/Specification-Sheets/ps-90629-cytomat-2-underbench-ps90629-en.pdf (its file name says "underbench", it shows gate B1)
2. Brochure FL81014 (2025): https://assets.thermofisher.com/TFS-Assets/CMD/brochures/br-90468-cytomat-2-c-lin-br90468-en.pdf
3. Flyer FL90654 (2021), photo of the open cabinet with our tower on the left: https://qa1-assets.thermofisher.cn/TFS-Assets/CMD/Flyers/FL-LA-ToS-Cytomat-FLLAToS-EN.pdf
4. Thermo's video of the C-LiN series: https://players.brightcove.net/665001591001/zuNB0843J_default/index.html?videoId=6050540983001
5. Seller's photos of the inside of an older C-LIN: https://questpair.com/marketplace/facilities-and-equipment/laboratory-equipment/biotech-and-life-sciences/incubators/thermo-cytomat-2-c-lin-automated-incubator-lab-28711
6. Software manual 50069763 (order of the slots): https://knowledge1.thermofisher.com/@api/deki/files/5074/50069763_-_Cytomat_2_Software_Documentation.pdf?revision=1
7. Brochure BR81011 (May 2026): https://documents.thermofisher.com/TFS-Assets/CMD/brochures/br-905099-cytomat-incubators-br905099-en.pdf
