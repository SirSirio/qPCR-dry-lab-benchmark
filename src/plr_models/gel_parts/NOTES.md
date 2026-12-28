# What stands on the deck of the OT-2: notes

Printed parts by the owner, 0.2 mL strips, 1.5 mL tubes, an Embi Tec RunOne MultiCaster (turquoise), Opentrons 20 µL filter tips, fixed trash.
mm; every number with source, label and uncertainty is in `spec.json`. Start with `build_deck(deck)` in `resource.py`.

## Which shape comes from where

| Part | Shape | Look |
|---|---|---|
| Strip racks 01-16, 17-32, 33-48, buffer rack, plate adapter (`rack_holder`), gel adapter | The owner's own files for the printer, drawn again with 4 to 20 times fewer triangles. 20 000 points of each file lie within 0.07 of our surface (99 %), the worst 0.33, at small roundings | Pink and green as in the timelapse |
| Casting stand | Measured in the timelapse (3.5 s) with a camera fitted to the printed parts, ±1. The owner's STEP files show a smaller sister model (90.8 x 140.8) and were used only for thicknesses | The same |
| Tray, gel | Published 116 x 119 and 115 x 119 x 6.5 (Avantor, Dutscher catalogue page 152). **Which side is the longer one is not said** | The gel is drawn as one sees it, blue over the stand, and not clear: the viewer sorts clear things behind each other wrongly |
| Tips, tip rack | Opentrons' own definition; the outside of the rack from the timelapse ±2 | A 200 µL rack is seen; the 20 µL one is assumed to look the same |
| Trash | Opentrons' definition; missing front left corner under the rim from the timelapse | |
| Strips, 1.5 mL tubes | Height 20.7 published; 38.9 and floor 1.3 from PyLabRobot. **The brands are not known**: inside, rims and caps are estimates | Open caps and lids as in the timelapse |

**A rack stands on the blocks of the plate adapter, not on its floor.** The notch is 2.5 high, the block 4.85. So its bottom is 5.85 above the
deck, and a gap of 2.35 stays open below it; the timelapse shows this gap. (The first description of these parts had 3.5.)

## The protocol's points against the shapes

Calibrated point of protocol 013 minus the floor of the same tube or well here, for the back tip. All wells of a strip or lane differ equally.
"Room" = from the end of the tip (0.9 wide) to the wall, at its height; negative = it would be in the wall.
Slots 2 and 8 have the same numbers as 1 and 7. Not one of the 207 points is wholly inside, if everything is taken literally.

| Place | dx | dy | dz | Room | Inside? |
|---|---|---|---|---|---|
| PCR_strip_1, 7 | +0.04 | 0.00 | **-0.95** | 0.21 | no: under the floor |
| PCR_strip_2, 8 | -0.46 | -0.05 | -0.95 | -0.21 | no |
| PCR_strip_3, 9 | -0.55 | 0.00 | -0.35 | -0.30 | no |
| PCR_strip_4, 10 | -0.58 | -0.05 | -0.35 | -0.33 | no |
| PCR_strip_5, 11 | -1.14 | 0.00 | -0.25 | -0.89 | no |
| PCR_strip_6, 12 | **-1.64** | -0.05 | -0.25 | -1.39 | no |
| PCR_strip_LB | **-1.73** | 0.00 | -0.50 | -1.48 | no |
| eppendorf_LB, eppendorf_ladder_2 | **-1.74** | 0.00 | **-1.55** | -1.19 | no |
| eppendorf_ladder_1 | **-1.74** | +0.01 | **-1.65** | -1.19 | no |
| gel: lane1, lane2, lane3_front, lane3_back, left and right | -0.75 | **+1.22** | +3.40 | -0.70 | no |
| gel: ladder, left (right: dz +3.50) | -0.75 | +0.22 | +3.40 | -0.70 | no |

What this says:

- **y fits.** In the racks the difference is 0.05 at most.
- **x drifts**: 0 at the left rack, -1.7 at the right one, about 1.5 % of the way. The blocks do not let the racks move so far. So either the robot's x was
  a little off, or the prints shrank, or the strips leaned. The files cannot tell. In reality the tip bends or slides down the cone of the tube.
- **z is 0.3 to 1.7 lower than our floors.** ±0.5 of it is our guess about how strips and tubes stand; the rest may be the robot's calibration.
- **Gel, x**: the slit is 1.0 wide and the tip 0.9, so 0.05 of room is all there is. Our combs stand at 10.0 and 67.0 (±0.6), the protocol goes to 9.25 and 66.25:
  the distance of 57 is right, and the whole could be shifted by our measuring.
- **Gel, y**: 24 lanes and the ladder cannot all be right with teeth 4.5 apart: the protocol has 3.5 between the last lane and the ladder. If the ladder
  tooth of the real comb stands closer, both could fit. **A photo of the comb from the front, or its size, would settle it.**
- `compare_with_protocol(deck)` calculates the table; a test fails if it changes.

## Liquids

PyLabRobot counts the volume; `contents.py` draws it. When the volume of a tube changes, it gets a new child `Contents` with the right height and
colour. `set_contents(volume, colour)` sets both, `show(layers)` only the picture, also for tips, with air between. The files are written into the
temp folder of the computer. The viewer paints a white block into everything whose `max_volume` is a number, or whose category is `tip_spot`. So
our tubes save it as a text, and our spots have another category.

The blue of the gel wells is from the timelapse. There the bands beside the rows are dark already while the robot still fills the strip with loading buffer; so they belong to the gel.
A single loaded well cannot be made out in it. The gel being clear, a well is drawn bluer the more is in it, not fuller.

## Guesses

- Colour of the three racks in slot 8: the timelapse shows them only in slot 7, pink. The plate adapter in slot 8 is green there, and empty.
- How much is in the tubes at the start (`fill`), and that ladders are blue.
- Caps: they hang left of the left strip of a rack and right of the right one (seen), their size and angle ±8 degrees.
- Shape of the inner floor of the stand, of the tray's walls, of all that is hidden under them.

## Left out on purpose

The tape on the casting stand, the two pieces of strip that wedge the gel adapter in its slot, print layers (not visible at this size), the maker's
marks. In the timelapse slot 11 is empty and its rack stands behind the deck; here it is in slot 11, as in the protocol.

On the racks number 1 is the front tube of the left strip. The first description had it at the back of the right one.
