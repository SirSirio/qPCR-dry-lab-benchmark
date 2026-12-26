# Container room: racks, tables, the arm's rail, and the container

**What it is.** A 20 ft refrigerated container (inside 5451 x 2290 x 2264 mm) with frames of Bosch Rexroth MGE aluminium profiles and
the Brooks PreciseFlex linear rail, 2.0 m, older kind with white end caps (the one that fits a PF400).
All places and sizes of the furniture come from `src/cell/rooms/g.json` and `f.json`. Numbers and links: `spec.json`.

## How to use it
`resource.py` starts with an example. One resource for each rack or table; its shelves are inside the same model. After a change of a room file:

    blender --background --factory-startup --python-exit-code 1 --python src/plr_models/container_room/build.py -- g f

A stand has the same file in every room (`glb/NAME-NUMBER.glb`; the number changes when a post or a shelf changes). If a file is missing,
the program says so.

| Resource | Boxes of the room file that it replaces |
|---|---|
| `racks_ab` | `rackA_*`, `rackB_*`, `turning_nest_left` |
| `racks_cd` | `rackC_*`, `rackD_*`, `turning_nest_right` |
| `rack_e` (only g) | `rackE_*` |
| `centrifuge_stand` | `microspin_frame` |
| `cytomat_stand` | `cytomat_skid`, `cytomat_shelf`, `cyto_post0` to `3` |
| `freezer_stand` | `freezer_base` |
| `robot_table` | `starlet_table`, `starlet_leg*`, `under_shelf`; in g `under_shelf_low`, `nest_in`, `nest_out`; in f `starlet_nest` |
| `reader_table` (only f) | `reader_table`, `reader_leg*` |
| `stacker_table` | `benchcel_table`, `benchcel_nest` |
| `cooler`, `waste_bin`, `power_cabinet`, `rail` | `chiller`, `waste_bin`, `power_cabinet`, `rail` |

Not drawn here: machines with their trays, and `buffer_*`, `tips_*`, `plates_*`, `... tubes_*`. Those are labware; the shelf has guides for them.

## Looking through the walls
The picture library of the viewer (three.js) leaves out the back of a face when the GLB does not call its material double sided. So the open container is made of
sheets that look only into the room: a wall between the camera and the room is not drawn, from any side. Nothing has to be hidden, and there
is nothing to select. `view="closed"` shows a real container from outside, with two door leaves that turn.
`preview/room_*.png` and `door_end.png` were taken in the viewer (`Stage(ContainerRoom("g"))` of `common/check.py`), the others in Blender.

## Main sizes
| What | mm | Label | Source |
|---|---|---|---|
| Outside of the container | 6058 x 2438 x 2591 | published | Triton data sheet |
| Floor bars: pitch, gap, height | 63.5, 35, 63.5 | published | ATO report B709; Textainer data sheet |
| Hinges, bars, handles of the doors | see `spec.json` | measured, 15 | rear view in the Triton data sheet |
| Beads in the walls: pitch, width | 175, 35 | measured, 20 and 8 | one photo |
| End panel: margin, gap for air, seam | 200, 175, 1129 | measured, 25 to 40 | the same photo, of a longer container |
| Post 45x45L: slot, inside, lip, depth | 10, 20.1, 6, 14.5 | published | Rexroth MGE 13.2, p. 2-24 |
| Shelf: strut 30x30 and board | 30 + 10 | published, estimate | Rexroth p. 2-16; the board is what is left of 40 mm |
| Rail: length, width, height | 2381, 206, 104.6 | published | Brooks 663245 Rev A, p. 24 |
| Carriage: size, top | 234 x 234, 126.2 | published | the same |
| Power cabinet | 400 x 400 x 2000 | published | Schneider Spacial SF NSYSF20440 |
| Water cooler | 200 x 430 x 581 | published | Thermo drawing; its shape from an older one of 200 x 460 x 559 |

## What moves
- **Carriage**: slides 2000 mm, up to 750 mm/s (published), so 3 s for the whole way, without ramps. 0 is the middle. An arm set on it middle on middle
  has its shoulder exactly where `src/cell/rooms/room.py` counts it.
- **Door leaves** (closed view only): turn 0 to 255 degrees. Hinge place and angle are estimates.
- **No cable chain.** The maker writes that all cables run inside the rail; tape seals close its slots. So none is drawn.

## Pieces that the room file does not have
They were needed because a thing cannot float. All are in `solid_parts()`. Checked against every way in both room files and the folded arm at
all heights: nearest is 31 mm (arm of the stacker nest, inside its box), all others 72 mm or more. The gripper of the pipetting robot was not checked.
- Four legs under `microspin_frame` and four under `benchcel_table` (the latter from x = 3280 on, out of the arm's reach).
- Two struts under the free left end of `rackA_shelf300` and of `rackA_shelf600`: in the room file these shelves end in the air at x = 400.
- Holders of `nest_in`, `nest_out`, `starlet_nest`, `benchcel_nest`; a bar between two posts behind `turning_nest_right`; a 40 mm frame under the cooler.
- Corner guides, 5 mm high, around every plate place. They stand 4.6 mm beyond a 128 x 86 nest. The open fingers pass 4 mm above them.
- The sockets of the rail stand 6 mm out of its end (x = 144 to 150).

## Guesses and gaps
- Estimates: depth of the door end and of the unit, thickness of a door leaf, height of the aluminium guard on the walls, depth of the beads.
- The socket panel of the older rail was not found: ours has the places of the newer blue one.
- Makers of centrifuge stand, freezer stand, bin and nests: our own design in Rexroth profiles. A 40 mm table under a 135 kg robot is thin;
  a real one would get a 45 x 90 beam. The room file says 40.
- Angle brackets and screws of the frames are not drawn (hidden connectors assumed), nor hoses, cables, lights and air ducts.
- Not like the photo: our lining is lighter than stainless steel, because the viewer has nothing to mirror; labels have no words.
- The viewer draws its own floor grid at height 0, so faint lines lie on the floor bars.
