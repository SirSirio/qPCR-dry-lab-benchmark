# Hamilton's trough carrier and the 60 mL trough

| Folder | What | Variant |
|---|---|---|
| `trough_carrier_5x60/` | PyLabRobot's `Trough_CAR_5R60_A00` | Hamilton 53646-01: closed pockets, two long windows. Labels: RGT_CAR5X60, older ones RGT_CAR5X50_L |
| `trough_60ml/` | PyLabRobot's `hamilton_1_trough_60mL_Vb` | Hamilton 56694-01, natural polypropylene, without lid |

There is a second carrier for the same troughs, 187290, with open slots at the side. It is not this one.

## Use

    dress(star)                                                         # the shapes: now, and for what is put on the deck later
    Front(Viewer3D(star, open_browser=False), [vessel_liquid()])        # the page that draws the liquid

`dress` sets only the attribute `mesh`, which PyLabRobot's viewer reads (the empty places get an empty model, else a coloured sheet lies in each pocket). Places, sizes, volumes and what is saved stay as they are. Call it
before the viewer starts. **Without `vessel_liquid()` in the page the trough stays hidden:** the viewer draws every vessel as a full opaque box
around its model, in a colour for how much is in it, and no level at all. That was the ugly block.

## The inside of the trough (`inside.py`)

`inside_of(trough).height(uL)` and `.volume(mm)`, there and back, without viewer and without Blender. Heights count from the lowest point inside,
like PyLabRobot's `liquid_height`; that point is 1.58 mm above the bottom of the trough. `.surface(mm)` gives mm2, `.width_free(mm, y)` the
free width. A volume or a height that is not inside raises a ValueError. The drawn walls and the drawn liquid come from the same outlines.

| Height above the lowest point | Free width in x | |
|---|---|---|
| 0 | 0 | a sharp v, 40 degrees; the real one is surely a little round |
| 3 mm | 7.2 mm | |
| 5 mm | 12.0 mm | |
| 7.0 mm and more | 16.8 mm | here the v ends; the wall gets thinner to the top |
| 30 mm | 17.3 mm | |
| 60 mm | 17.9 mm | |
| 63.9 mm: the rim | 17.2 mm | the narrowest place that a channel must pass from above |

In y it is free from 1.1 to 88.9 mm; at the front (y below 9.5) it is a half circle. The wall in the middle: y = 44.4 to 46.2, from 43.5 to 58.5 mm
above the bottom of the trough. Four ribs, y = 41.8 to 48.8, go down to the v and leave 8.6 mm free. So the two halves are
40.7 and 40.1 mm long, and the liquid is one below the wall.

**Against PyLabRobot's own functions.** Its 22 points were measured in the real trough by its authors. Our shape gives the same heights within
0.6 mm, 0.27 mm on average: 10 mL stand at 10.66 mm here and at 10.40 there. Its functions join the points by straight lines and refuse more
than 80 mL. Its own small 3D model (walls 1.2 mm, v 8.3 mm high) does not fit these points: 1.0 mm too high at 10 mL, 3.5 mm at 80 mL.

What does not fit together: with an outer width of 19.0 mm the points ask for a wall of only 0.5 mm at the top. The picture shows a rim of about
1.0 mm. Either the real trough is a little wider at the top than 19.0, or the points are some 3 % off up there. We follow the points, because the
robot does, and made the rim 0.9 mm thick above the highest point.

## Where PyLabRobot differs from the real carrier

- **The 4th place is wrong:** y = 302, the real pocket begins at 295 (+- 1). The five pockets have the same distance in the photo, 96 mm.
- **The 5th place is missing** (y = 391).
- We draw the real carrier and change no place. A trough on the 4th place stands in the wall behind it, and `dress` warns. The robot would go
  there, 7 mm beside the real trough.

## How sure is what

Every number with its source is in the two `spec.json`. Short: length, width, height, the first three pockets and the seat of the troughs are from
PyLabRobot (caliper). Windows, handle, labels and the step of the foot are measured in one photo with a fitted camera, about 1 to 3 mm. The foot
that slides on the rails is taken from the measures of PyLabRobot's model of another carrier.

Guesses: the catch below the barcode, the back corners of the trough, the bottom of the block, all roundings, and the thickness of the trough's floor.
A buffer has no colour; the pale blue is only there so that one sees it. There is no meniscus. The text on the labels says what the carrier is, with no
serial number.

Not found: a drawing by Hamilton (its web pages do not answer to programs, so they were left alone), a photo of this carrier from behind or
from below, a photo of the trough from above without its lid.
