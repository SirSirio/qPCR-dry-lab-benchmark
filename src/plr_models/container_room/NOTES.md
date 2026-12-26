# Container room: racks, tables, the arm's rail, and the container

**What it is.** A 20 ft refrigerated container (inside 5451 x 2290 x 2264 mm) with frames of Bosch Rexroth MGE aluminium profiles and
the Brooks PreciseFlex linear rail, 2.0 m, older kind with white end caps (the one that fits a PF400).
All places and sizes of the furniture come from `src/cell/rooms/g.json` and `f.json`. Numbers and links: `spec.json`.

## How to use it
`resource.py` starts with an example. One resource for each rack or table; its shelves are inside the same model. After a change of a room file:

    blender --background --factory-startup --python-exit-code 1 --python src/plr_models/container_room/build.py -- g f

A shelf may have any height, a post any place: beams, brackets and struts are worked out again from the room file. A stand has the same
file in every room (`glb/NAME-NUMBER.glb`; the number changes when a piece of it changes). If a file is missing, the program says so.

| Resource | Boxes of the room file that it replaces |
|---|---|
| `racks_ab` | `rackA_*`, `rackB_*`, `turning_nest_left` |
| `racks_cd` | `rackC_*`, `rackD_*`, `turning_nest_right` |
| `rack_e` (only g) | `rackE_*` |
| `centrifuge_stand` | `microspin_frame` |
| `cytomat_stand` | `cytomat_skid`, `cytomat_shelf`, `cyto_post0` to `3` |
| `freezer_stand` | `freezer_base`, if the room has one |
| `robot_table` | `starlet_table`, `starlet_leg*`, `under_shelf`; in g `under_shelf_low`, `nest_in`, `nest_out`; in f `starlet_nest` |
| `reader_table` (only f) | `reader_table`, `reader_leg*` |
| `stacker_table` | `benchcel_table`, `benchcel_nest` |
| `cooler`, `waste_bin`, `power_cabinet`, `rail` | `chiller`, `waste_bin`, `power_cabinet`, `rail` |

Not drawn here: machines with their trays, and `buffer_*`, `tips_*`, `plates_*`, `... tubes_*`. Those are labware; the shelf has guides for them.

## Looking through the walls
The picture library of the viewer (three.js) leaves out the back of a face when the GLB does not call its material double sided. So the open
container is made of sheets that look only into the room. A wall between the camera and the room is not drawn, and there is nothing to select.
Therefore beads and guard of the walls are flat strips in this view: a slanted side would be seen from outside when one looks along the wall.
`view="closed"` shows a real container from outside, with two door leaves that turn.

## Main sizes
| What | mm | Label | Source |
|---|---|---|---|
| Outside of the container | 6058 x 2438 x 2591 | published | Triton data sheet |
| Floor bars: pitch, gap, height | 63.5, 35, 63.5 | published | ATO report B709; Textainer data sheet |
| Hinges, bars, handles of the doors | see `spec.json` | measured, 15 | rear view in the Triton data sheet |
| Beads in the walls: pitch, width | 175, 35 | measured, 20 and 8 | one photo |
| End panel: margin, gap for air, seam | 200, 175, 1129 | measured, 25 to 40 | the same photo, of a longer container |
| Post 45x45L, strut 30x30: opening of the slot | 10, 8 | published | Rexroth MGE 13.2, p. 2-24 and 2-16 |
| Rail: length, width, height | 2381, 206, 104.6 | published | Brooks 663245 Rev A, p. 24 |
| Carriage: size, top | 234 x 234, 126.2 | published | the same |
| Power cabinet | 400 x 400 x 2000 | published | Schneider Spacial SF NSYSF20440 |
| Water cooler | 200 x 430 x 581 | published | Thermo drawing; its shape from an older one of 200 x 460 x 559 |

## The rail
- **The arm looks towards the end with the sockets** (manual p. 24 and 26, "90 degrees"). So the sockets are at the door, at x = 2553.
- The ends of the rail are not alike: the carriage stops 84.5 mm from the sockets and 62.5 mm from the other end. So the rail stands **22 mm
  nearer to the door than the box `rail`** (x 172 to 2553). Then the shoulder is where the arm's ways were checked: 1452 at rail 0. If the
  box in the room file is moved one day, take the shift out of `pieces.rail`; a test will fail until then.
- Free space on the floor: 172 mm at the closed end, about 720 mm behind the sockets (to the feet of the stacker table).
- Carriage: 2000 mm, up to 750 mm/s (published), so 3 s for the whole way, without ramps. The arm's foot plate is 1 mm deeper than the carriage.
- **No cable chain**: all cables run inside the rail (p. 17). The maker wants a rigid base that takes 200 N sideways (p. 23). Here that means
  cross bars clamped between the floor bars; they would lie below the floor line and are not drawn.

## Pieces that the room file does not have
A thing cannot float. Two tests look at it: everything touches something down to the floor, and every shelf is held at its four corners.
All of these pieces are in `solid_parts()`. The arm passes them with 16 mm of air or more on every checked way, in both rooms.

| Piece | Why |
|---|---|
| Beams beside `cytomat_shelf` and the shelves under the robot | the posts stand 5 mm beside the one, and 86 mm behind the others |
| Struts under the free left ends of two shelves of rack A | they end between two posts |
| Beams 45 x 90 under the robot's table, at both sides and at the back | 135 kg on a table of 40 mm; the front stays free for the arm |
| Angles under rack shelves that carry a machine; struts between the tops of the posts | strength |
| Legs and braces of the centrifuge's frame; legs, beams and 600 mm feet of the stacker's table | the room file has none; the table is only 203 deep |
| Holders of the nests; a 40 mm frame under the cooler | the same |

Corner guides, 3 mm high, stand around every plate place, 0.6 mm from the plate. The v23 fingers end 3.5 mm above the seat at a grip of 20 mm.

## Looks
One quiet tone for each group: dark floor, cool grey walls, grey frames with dark slots, warm light boards, so the white machines stand out. No material is more
than 30 % metal: when a computer is slow, the viewer takes its reflections away, and pure metal turns black.

## Guesses and gaps
- Estimates: depth of the door end and of the unit, thickness of a door leaf, height of the aluminium guard on the walls, depth of the beads,
  hinge place, largest door angle (255 degrees: at 260 the handles would touch the wall).
- The socket panel of the older rail was not found: ours has the places of the newer blue one.
- Our own design, not a product: centrifuge stand, freezer stand, bin, nests, cable duct, ceiling lamps.
- Strength was reasoned, not calculated. Screws of the frames, hoses and cables are not drawn.
- The slots of the profiles show only their opening, the floor bars only their heads. The labels have no words.
- The viewer draws its own grid at height 0: faint lines on the floor, and in the closed view the ground cuts through the container's floor.
- The viewer also draws a thin line around the box of every resource. That cannot be switched off from here.

`preview/room_*.png`, `inside.png` and `closed.png` come from PyLabRobot's viewer (`Stage(ContainerRoom("g"))` of `common/check.py`), `rail.png` from Blender.
