# The frame of the STARlet: housing, window, deck, waste block, loader

    from src.plr_models.hamilton_star import improve
    improve(star)               # brings this too. Alone: from src.plr_models.hamilton_frame import dress

| File | On PyLabRobot's resource | What |
|---|---|---|
| `frame.glb` | the STARlet itself | posts, roof, header, window folded up, clear sheets, deck, slide blocks, duct at the back, body, feet |
| `waste_block.glb` | `waste_block` | the block with its hopper, holes for the teaching needles, ring and bag |
| `gripper_holder.glb` | `core_grippers`, only `..._1000ul_5ml_on_waste` | silver holder on a bronze plate. The grippers in it are PyLabRobot's |
| `tray.glb`, `loader.glb` | `autoload_loading_tray`, `autoload_sled` | loading tray; sled with barcode scanner, comes with `setup()` |
| `left_housing.glb` | `left_extension_housing` | in the same colours. PyLabRobot adds it unless one says `extension_housing=False` |

Variant: Microlab STARlet with loader and the newer window: dark frame, two gas springs. A STAR or STARplus keeps PyLabRobot's shapes, and there
`src/plr_look` still folds up the window. 23,500 triangles and 0.18 MB together. No place, no size and nothing that is saved changes.

## Sizes

Nearly all are measured in sections through PyLabRobot's own models (MIT licence, not copied), 0.5 mm: posts, roof, deck at 180.5 mm above the table, 2 x 31 slide
blocks, duct, waste block with its bores and pocket. How it looks is from photos: a STARlet at University College London, two brochures of the maker, and
PyLabRobot's documentation for the waste block and the deck. Every number with its source is in `spec.json`.

## Where we differ from PyLabRobot's model

- **The arm must get past the back.** The arm ends 15.5 mm before the back of the robot. PyLabRobot's back post at the left is 46 mm deep, and at the left end of its way
  the arm goes through it. Ours is 13 mm deep there. The two uprights of the back wall lie behind the arm for the same reason.
- The waste block is bronze, not yellow; the holder is silver. The deck is steel, the slide blocks are pointed at both ends, the front edge is polished.
- The window is modelled open. It is a part of `frame.glb` and does not move.

## For the collision check

`solid` in `spec.json`: the frame, in mm of the STARlet. `solid_of`: the other parts, each in its own frame. `dress` puts them on the resources as
`solid_pieces`. The open window is given as four steps. The channels and the grippers go near these: the lip of the hopper 301.7, the towers 300.5,
the holder about 301.7 and the grippers above it, the duct 263.0 (all above the table; take off 80.5 for the deck's own numbers).

## Guesses and gaps

- Hinge of the window 552 mm (20 mm unsure) and its angle 135 degrees (10): read from one brochure picture. On the older STARlet in London the hinge is
  at about 598. Gas springs: ends 25 mm unsure.
- Place of the back uprights (50 mm), the holes in the tray (30 mm), the form of the bag, the inside of the scanner's stand.
- **No lamps in the housing:** no photo shows any. The blue light in the pictures comes from the lamps on the arm.
- The maker's round sign in the O of its name and the stars over STAR are left out; the name is plain text.
- The track numbers on the deck are drawn by PyLabRobot's viewer, not by us. On the dark belt of the loader they are hard to read.
- Not modelled: the texture of brushed steel, cables behind the duct, connectors and air vents of the back wall.
- Not found: a drawing by Hamilton, a photo from behind, a photo of the waste block from the right side.
