# Plates and tips: true shapes, the level of the liquid, and where a tip can stand

    from src.plr_models.hamilton_carriers import vessel_liquid                      # draws every level, also ours
    from src.plr_models.vessels import dress, inside_of, can_stand, lowest, solid_of
    dress(star)                                                                      # plates now, and those put on the deck later
    Front(Viewer3D(star, open_browser=False), [vessel_liquid()])

    inside_of(well).height(50)              # uL -> mm above the lowest point; .volume(mm) is the way back
    can_stand(tip, well, height=1.0, x=2)   # True or False, and .why, .beside (mm free)
    lowest(tip, well)                       # how deep it comes, and what stops it
    solid_of(plate)                         # the plate as boxes with open wells, for the collision check

`dress` sets `mesh` for the viewer and `solid_pieces` for `src/plr_collisions`; places, sizes and volumes stay. `inside_of` also answers for Hamilton's 60 mL trough, from `hamilton_carriers`.

| Folder | PyLabRobot | Bottom | Plate | Numbers from |
|---|---|---|---|---|
| `corning_96_flat` | `cor_96_wellplate_360uL_Fb` | flat | Corning 3603 | drawing DWG00121, dimension table 2008 |
| `falcon_96_u` | `cor_falcon_96_wellplate_250uL_Rb` | U: half a ball | Corning Falcon 353077 | data sheet LSR00181 |
| `axygen_96_v` | `cor_axy_96_wellplate_500uL_Ub` | V: cone with a round end | Axygen P-96-450V-C | Opentrons' definition (Apache 2.0) |
| `eppendorf_96_pcr` | `Eppendorf_96_wellplate_250ul_Vb` | conical PCR | twin.tec 0030133374 | the section in Eppendorf's data sheet, read from its lines |
| `nest_1_trough` | `nest_1_troughplate_195000uL_Vb` | 96 small pits | NEST 360103, in our container lab | Opentrons' definition, PyLabRobot |
| no 3D model | `biorad_96_wellplate_200uL_Vb` | conical PCR | Bio-Rad HSP9601, in our first lab | Opentrons' definition |

**The Corning plate is black.** That is what 3603 is: from the side one sees no level, from above one does. `dress(star, clear=True)` shows its clear
sister (3598, 3599): the same wells, only a thicker floor.

## Volume and height

A well is a pile of cones, pieces of a sphere and rectangles with sloping walls (`shapes.py`). For all three the surface is a polynomial of second
degree in the height, so the volume is exact, without steps. What is not in the well is refused. The walls of the 3D models, the liquid in the picture
and the numbers come from the same list (`drawing.py` turns it into the rings that `hamilton_carriers` draws; the level there is right within 0.01 mm). **Heights count from the lowest point of the real inside.**

Not in it: a meniscus, a deck that is not level, plastic that differs
from the drawing, the liquid that a tip pushes aside.

## Where PyLabRobot 1.0.0b1 differs

PyLabRobot knows 73 kinds of plates. 42 have no function for the height at all, 13 of them not even a kind of bottom.

| Plate | What | How much |
|---|---|---|
| Corning 360 | level at 50 to 200 uL (its points were measured) | 0.13 to 0.15 mm too high |
| | at 20 uL; at 350 uL | 0.18 mm too low; 0.38 mm too high |
| | at 360 uL it says 10.95 mm | the well is 10.67 mm deep |
| Falcon 353077 | `max_volume` is 0.25: uL and mL mixed up | the well holds 320 uL |
| | the well is as deep as the whole plate is high, and begins at 1.8 mm: it ends 1.8 mm above the plate | the real one: 10.59 mm deep, floor at 3.71 mm |
| | no thickness of the floor given | `aspirate` and `dispense` refuse this plate (ValueError) |
| | place of the wells | 0.25 mm left, 0.11 mm back |
| Axygen 500 | called U; the maker says V. No function | with a cylinder of its size 20 uL stand at 0.4 mm, really at 2.5 mm |
| | place of the wells | 0.5 mm left, if plate and box have the same middle; 0.8 mm if the same corner |
| Eppendorf 250 | level at 20 to 220 uL (measured points) | 0.5 to 1.1 mm too low; at 260 uL 1.6 mm. Its floor is 0.4 mm higher, that takes 0.4 back |
| | most that it holds: 381 uL | 347 uL by the drawing |
| | **place of the wells** | **2.5 mm left and 2.0 mm back**: no tip goes into the well there |
| Bio-Rad 200 | level up to 200 uL | up to 0.1 mm too low below 60 uL, up to 0.5 mm too high above 140 uL |
| | most that it holds: 337 uL | 231 uL |
| NEST 195 mL | a plain box: level at 2, 10, 100 mL | 0.9, 1.2, 1.5 mm too low |
| | most that it holds: 209 mL | 195 mL |
| | its middle, where one tip goes, is a ridge between four pits | the tip stops 2.0 mm above the floor. 4.5 mm to the side it reaches it |

The place of the Eppendorf wells follows from two sheets only (12 and 9 mm from the edges against 9.5 and 7). Nobody has tried it on a robot here.
In the picture the plates stand at the real place, so there one sees a tip beside the well.

## Tips

Outlines in `tips.json`; the full table with sources in the research notes of this job. PyLabRobot's own models of the 10, 50, 300 and 1000 uL tips
have the right outline but an even dark grey, and eight side by side run together. `dress` puts ours on (`tip_models/`, made by `build_tips.py`): the same outline, glossy, with fine ribs under the
collar, so the light draws a line along each. Black polypropylene is not metal; it is painted as if a little metallic, because that gives the bright edge of the photos. The ends of PyLabRobot's models are wrong inside: the hole of the 300 uL tip is 0.8 mm there, really 0.4; those of 10 and 50 uL have no hole.

- **A tip has a flat end.** In a U or V bottom its edge touches the wall before its middle reaches the lowest point: the 300 uL tip stops 0.03 mm above it in the
  U, 0.24 in the V; the 1000 uL tip 0.08 and 0.49; the one with the 3.2 mm hole 0.5 and 1.5, and 3.1 mm in a PCR well.
- **How far beside the middle** may a tip stand, 1 mm above that? 300 uL: 2.2 mm in the flat well, 1.9 in the U, 1.0 in the V, 0.8 in the PCR well.
- **4 and 5 mL tips:** PyLabRobot 1.0.0b1 cannot make them (NotImplementedError: no diameter), and has 116 mm where Hamilton's sheet says 118. If the
  sheet is right, such a tip would end 2 mm deeper than PyLabRobot thinks.

`can_stand` looks at the whole tip and at the 8.6 mm sleeve of the channel above it. Between two bends of tip and wall the gap has no smaller value than at
the bends, so nothing is missed. `beside` is measured level, not at a right angle to a sloping wall. `spare` keeps a distance: take at least 0.3 mm, for
the outlines are known to 0.2 mm (0.3 to 0.4 for slim and wide tips), and a real tip never hangs quite straight.
`robot_height(well, liquid_height)` in `tips.py` turns the robot's height into ours. The neighbours of a tip are not looked at.

## How sure is what

Inside of the wells: Corning and Falcon published (that the U is a full half ball is our reading: 321 uL by the shape, 320 on the sheet). Eppendorf
measured in the maker's own drawing, 0.03 mm. Axygen and NEST from Opentrons, who do not say how they got them; the volumes agree with the makers (538 uL to the
rim for a "500", 195.2 mL for a "195 mL"). Bio-Rad is the least sure: Opentrons has 14.57 mm depth, the maker 14.81.

Outside: the Corning section is drawn to scale and was read from its lines. Falcon is built like it, which is an estimate; so are the walls under the deck of the
Axygen plate, the ribs and the cut corner of the NEST plate. The Axygen plate has PyLabRobot's height (14.82, measured); Opentrons has 14.35.

A data sheet by Thermo for a U plate (Nunc 260252) is marked confidential, so it was not used. Not found: drawings of the Axygen and NEST plates, a drawing of any
Hamilton tip.

## In the page

The liquid is drawn by `vessel_liquid()` of `hamilton_carriers`; there is no second script. In the trough plate each of the 96 pits is a body of its own
(those at the wall up to 0.15 mm beside their place), and what stands above their ridges is one more. `solid_pieces` has square holes as wide as the rim, so near a sloping
wall it sees a tip too late: ask `can_stand` for that.

Build: `blender --background --factory-startup --python src/plr_models/vessels/build.py -- [folder] [--render]`.
