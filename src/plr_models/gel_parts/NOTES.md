# What stands on the deck of the OT-2: notes

Printed parts by the owner, 0.2 mL strips, 1.5 mL tubes, an Embi Tec RunOne MultiCaster (turquoise), Opentrons 20 µL filter tips, fixed trash.
mm; every number with source, label and uncertainty is in `spec.json`. Start with `build_deck(deck)` in `resource.py`.

## Which shape comes from where

| Part | Shape | Look |
|---|---|---|
| Strip racks 01-16, 17-32, 33-48, buffer rack, plate adapter (`rack_holder`), gel adapter | The owner's own files for the printer, drawn again with far fewer triangles; sizes, holes, notches and blocks within 0.05; the soft rims of the holes are left out | Pink and green as in the timelapse. **Engraved numbers are flat dark faces**, in the outline of the files |
| Casting stand | Measured in the timelapse (3.5 s) with a camera fitted to the printed parts, ±1; details from the maker's photo of EP-1022 | The same |
| Tray EP-1025, gel | Published: tray 117 wide and 119 long, gel 115 x 119, 6.5 thick. The walls stand at the front and the back | The gel is drawn as one sees it, blue over the stand, and not clear: the viewer sorts clear things behind each other wrongly |
| Wells | The maker's comb, below | Dark bands beside them as in the timelapse |
| Tips, tip rack | Opentrons' own definition; the outside of the rack from the timelapse ±2 | A 200 µL rack is seen; the 20 µL one is assumed to look the same |
| Trash | Opentrons' definition; missing front left corner under the rim from the timelapse | |
| Strips, 1.5 mL tubes | Height 20.7 published; 38.9 and floor 1.3 from PyLabRobot. **The brands are not known**: inside, rims and caps are estimates | Caps as one milky ribbon, lids milky, as in the timelapse |
| Two wedges at gel 1 | Cut pieces of a strip, from the timelapse ±2: they hold the gel adapter in its slot | |

**A rack stands on the blocks of the plate adapter, not on its floor.** The notch is 2.5 high, the block 4.85. So its bottom is 5.85 above the
deck, and a gap of 2.35 stays open below it; the timelapse shows this gap. The viewer has no shadow in there: a dark wall behind the gap belongs to
each rack and reaches 2.3 below it.

## The comb

The maker's photo of EP-1026 ("24+1 wells, 11 µL, 1 mm"), perspective fitted to 24 teeth 4.5 apart, rest error 0.09. Two combs in it agree.
24 teeth of 2.9 and one narrow tooth of 1.55 for the ladder, 3.77 behind the last one. 11 µL / (2.9 x 1) = 3.8 deep. The middle of the comb is 50.3 from
the last sample tooth, and the comb hangs in the middle of the stand. A ladder well holds 6 µL.

**In x the place is chosen, not measured.** The first groove is at 10.0 ±0.6 in the timelapse; in the maker's photo it is 8.2 to 9.0 from the edge of a
stand that is a little smaller than the adapter, so 8.2 to 10.1. The 9.25 of the protocol lies inside, and it is taken: a tip of 0.9 went into slits of 1.0.

## The points of the protocol against the shapes

Point of protocol 013 minus the floor of the same tube or well here, for the back tip. All wells of a strip or lane differ equally. Room = from the
end of the tip (0.9 wide) to the wall, at its height. Slots 2 and 8 have the same numbers as 1 and 7.

| Place | dx | dy | dz | Room | Inside? |
|---|---|---|---|---|---|
| PCR_strip_1, 7 | +0.04 | 0.00 | -0.95 | 0.21 | no: under the floor |
| PCR_strip_2, 8 | -0.46 | -0.05 | -0.95 | -0.21 | no |
| PCR_strip_3, 9 | -0.55 | 0.00 | -0.35 | -0.30 | no |
| PCR_strip_4, 10 | -0.58 | -0.05 | -0.35 | -0.33 | no |
| PCR_strip_5, 11 | -1.14 | 0.00 | -0.25 | -0.89 | no |
| PCR_strip_6, 12 | -1.64 | -0.05 | -0.25 | -1.39 | no |
| PCR_strip_LB | -1.73 | 0.00 | -0.50 | -1.48 | no |
| eppendorf_LB, ladder_1, ladder_2 | -1.74 | 0.00 | -1.55, -1.65, -1.55 | -1.19 | no |
| gel, all lanes of samples | 0.00 (chosen) | +0.42 | +1.70 | 0.05 | **yes** |
| gel, ladders (right: dz +1.80) | 0.00 (chosen) | +0.15 | +1.70 | 0.05 | **yes** |

**The x of the racks: the drift is in the protocol, not in the parts.** Take 31.35 for each rack off the protocol's x, and the number of the drawing is left:

| Point | x in the protocol | rack | rest | drawing | difference |
|---|---|---|---|---|---|
| strip 1, 3, 5 and buffer strip | 6.50, 37.85, 69.20, 100.55 | 0, 1, 2, 3 | 6.50 each | 6.46 | +0.04 |
| strip 2, 6 | 15.00, 77.70 | 0, 2 | 15.00 | 15.46 | -0.46 |
| strip 4 | 46.82 | 1 | 15.47 | 15.46 | +0.01 |
| three tubes | 115.03 | 3 | 20.98 | 20.95 | +0.03 |

- Numbers that are equal to the hundredth are calculated, not found by hand on the robot. The real racks stand **31.94** apart: the blocks in the drawing do, a rack
  is 31.93 wide, and in the timelapse (2.8 s) each seam between two racks stands on the middle of its block. **Where 31.35 comes from only the owner knows.**
- It worked all the same: at its rim a tube is 5.4 wide, so the tip goes in, slides down the cone and bends by up to 1.5.
- Better x for the real robot, only a proposal, to be tried there: 6.46, 15.46, 38.40, 47.40, 70.34, 79.34, 102.28, 116.77.
- z: the points of the tubes (8.20) are lower than the outside bottom of a tube (8.45). So at least 0.25 comes from the robot or from plastic that gives way. The
  rest may be our guess about floors and seats.
- Gel: the end of the tip is 1.7 above the floor and 2.1 below the surface, in the middle of the well.

`compare_with_protocol(deck)` calculates the first table; a test fails if it changes. No rack was moved to make the two agree.

## Tips hang 8.25 deep on the nozzle

That is Opentrons' number for this tip on this pipette (`tipOverlaps` in the pipette's data). The file of the tip rack, which PyLabRobot reads, says 3.29.
**A consequence:** PyLabRobot now sees the bare nozzles where they really are, 5 lower, and keeps them 10 above everything while it picks up tips. It refuses one
pick-up of the protocol: the front half of column 12 in slot 10, for strip 12. There the bare nozzles stand 9.1 above the rim of the open tube of loading buffer.

## Liquids

PyLabRobot counts the volume; `contents.py` draws it. When the volume of a tube changes, it gets a new child `Contents` with the right height and
colour. `set_contents(volume, colour)` sets both and refuses what does not go in; `show(layers)` only draws, also in tips, with air between. Colour and layers
are saved with the state. The files are written into the temp folder of the computer. Dyes shine a little: light goes through a real tube, and the viewer does not know it.

A gel well holds 11 µL (`nominal_volume`), a ladder well 6. More is accepted, up to 25, as on the real robot, where the protocol allows 20: the picture then shows a
wet place around the well, and the log says it. The gel being clear, a well is drawn bluer the more is in it, not fuller.

The viewer paints a white block into everything whose `max_volume` is a number, or whose category is `tip_spot`. So our tubes save it as a text, and our spots have
another category. Our classes read the text back as a number; a plain `Well` of PyLabRobot that loads such a file would get a text.

## Guesses

- Colour of the three racks in slot 8: the timelapse shows racks only in slot 7, pink. The plate adapter in slot 8 is green there, and empty.
- How much is in the tubes at the start (`fill`), and that ladders are blue.
- Size and angle of the caps (±8 degrees), the inner floor of the stand, all that is hidden under it.
- How high strips stand: some of the real ones are 1 to 2 prouder of their rack than others (2.8 s). Ours are all pushed in equally far.

## Left out on purpose

The tape on the casting stand, print layers (not visible at this size), the maker's marks. The outer walls of the strips' tubes, which stand in the holes of a rack.
In the timelapse slot 11 is empty and its rack stands behind the deck; here it is in slot 11, as in the protocol.

On the racks number 1 is the front tube of the left strip.
