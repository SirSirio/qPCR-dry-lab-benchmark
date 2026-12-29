# Hamilton's carriers and the 60 mL trough

| Folder | PyLabRobot | Real thing |
|---|---|---|
| `trough_carrier_5x60/` | `Trough_CAR_5R60_A00` | 53646-01, closed pockets and two long windows. Labels: RGT_CAR5X60, older ones RGT_CAR5X50_L. Not the 187290 with open slots |
| `tip_carrier_5/` | `hamilton_tip_carrier_L5` | 182085, TIP_CAR_480_A00 |
| `plate_carrier_5_ac/` | `hamilton_plate_carrier_L5_ac` | 182090, PLT_CAR_L5AC_A00 |
| `trough_60ml/` | `hamilton_1_trough_60mL_Vb` | 56694-01, natural polypropylene, without lid |

`shapes.py` holds what all carriers have in common, for the `build.py` of each.

## Use

    dress(star)                                                         # the shapes: now, and for what is put on the deck later
    Front(Viewer3D(star, open_browser=False), [vessel_liquid()])        # the page that draws the liquid

`dress` sets two attributes: `mesh`, which PyLabRobot's viewer reads, and `solid_pieces`, which our collision check reads. Places, sizes, volumes
and what is saved stay as they are. Call it before the viewer starts. **Without `vessel_liquid()` in the page the trough stays hidden:** the viewer
draws every vessel as a full opaque box around its model, in a colour for how much is in it, and no level at all. That was the ugly block.

## The inside of the trough (`inside.py`)

`inside_of(trough).height(uL)` and `.volume(mm)`, there and back, without viewer and without Blender. Heights count from the lowest point inside,
like PyLabRobot's `liquid_height`; that point is 1.58 mm above the bottom of the trough. `.surface(mm)` gives mm2, `.width_free(mm, y)` the
free width. A volume or a height that is not inside raises a ValueError. The drawn walls and the drawn liquid come from the same outlines.

| Height above the lowest point | Free width in x | |
|---|---|---|
| 0 | 0 | a sharp v, 39 degrees; the real one is surely a little round |
| 3 mm | 7.3 mm | |
| 5 mm | 12.1 mm | |
| 7.0 mm | 17.0 mm | here the v ends; the wall gets thinner to the top |
| 30 mm | 17.2 mm | |
| 60 mm | 17.5 mm | |
| 63.9 mm: the rim | 17.0 mm | what goes in from above must pass here |

In y it is free from 1.0 to 89.0 mm; at the front (y below 9.5) it is a half circle. The wall in the middle: y = 44.4 to 46.2, from 43.5 to 58.5 mm
above the bottom of the trough. Four ribs, y = 41.8 to 48.8, go down to the v and leave 8.6 mm free. So the two halves are
40.8 and 40.2 mm long, and the liquid is one below the wall.

**Against PyLabRobot's own functions.** Its 22 points were measured in the real trough by its authors. Our shape gives the same heights within
0.8 mm, 0.32 mm on average (root of the mean square): 10 mL stand at 10.57 mm here and at 10.40 there. Its functions join the points by straight
lines and refuse more than 80 mL. Its own small 3D model (walls 1.2 mm, v 8.3 mm high) does not fit these points: 1.0 mm too high at 10 mL, 3.5 mm at 80 mL.

**How thick is the wall?** Two sources do not agree. With an outer width of 19.0 mm the points alone ask for 0.5 mm at the top. The photo shows a
rim of 1.0 mm. Now it is 1.0 at the v, 0.75 at the top, and 1.0 at the rim: between the two, and inside the doubt of both.

**Milky plastic.** Through real polypropylene one hardly sees what stands behind the wall, but one sees where liquid touches it. So the wall
is nearly opaque, and the page lays a pale band on it from the v up to the level. In the carrier it shows from about 53 mL on; below that the level
is seen from above, as in the real one.

## Another vessel: one way to draw all levels

`vessel_liquid()` draws the liquid of every resource that has `mesh["liquid"]`; it knows no names. All vessels of one kind are one thing to draw,
tried with 96 wells. For a well or another trough:

    from src.plr_models.hamilton_carriers import add_shape, inside_of, round_inside
    profile = [(0, 0), (0.4, 1.5), (3.0, 2.7), (10.9, 3.4)]                      # (height, radius) from the lowest point to the rim, all in mm
    add_shape("my_well", round_inside(profile, middle=(3.4, 3.4), floor=0.5))    # the key is the `model` of the resource

- `middle` is x and y, `floor` is z of the lowest point, both in the frame of the well. Then `inside_of(well)` works, if the well has this `model`.
  If it has none, keep the `Inside` yourself: `inside.height`, `inside.volume` and `inside.for_the_page()` are all one needs.
- **U bottom, half ball of radius r:** `[(r - r * cos(a), r * sin(a)) for a in 0, 5, 10 ... 90 degrees]`, then the wall. 5 degrees are 0.4 % off.
  **V bottom:** two points, the tip and the end of the cone. Between two points the wall is straight, and the volume is exact.
- **Not round:** `Inside(rings, middle, floor)` with outlines [(y, half width), ...] like in `trough_60ml()`. Same number of points in all of them; two
  rings at the same height make a step. `skin` only for milky plastic.
- **The picture:** give the vessel `mesh = {"path": ..., "units": "m", "up": "Z", "whole": True, "liquid": inside.for_the_page()}`. If the plate has the
  walls of its wells in its own model, `path` of each well is `common/nothing.glb`, an empty model. `whole` takes away the viewer's own box.
- For tests, the page answers `plrLiquid.levels()`: for each vessel the volume and the level that are drawn now.

## For the collision check

`solid` in each `spec.json`: boxes in the frame of the carrier (or trough). `dress` puts them on the resource as `solid_pieces`. `build.py` compares them
with the finished shape: no corner of a shape is more than 2.7 mm outside of all boxes (the round corners of the windows), and the boxes are filled as
far as a round thing fills a box. The floor of the v is made of steps, so a tip near the slope counts as touching up to 1 mm too early.

What a tip or a channel can touch: the steel sheet of the tip carrier at z = 114.95 with pins up to 120.95; the clamps of the plate carrier up to 95.5;
the trough's rim, 65.5 above its bottom, that is 129.0 in the carrier. All above the bottom of the carrier.

## Where PyLabRobot differs from the real carriers

- **Trough carrier, 4th place wrong:** y = 302, the real pocket begins at 295 (+- 1). The five pockets have the same distance in the photo, 96 mm.
  **5th place missing** (y = 391). We draw the real carrier and change no place. A trough on the 4th place stands in the wall behind it, and `dress` warns.
- **Tip carrier: all five places are right.** Same distance within 2 mm; the back of the 5th rack is at 476.4 in the photo and 476.6 there. A rack of
  PyLabRobot stands exactly on our sheet, and what hangs below it goes through the hole.
- **Plate carrier: all five places are right** within 3 mm (seen at the clamps). One number is doubtful: `pedestal_size_z` says that the ledge around the raised
  middle is 4.74 mm lower, the photo and PyLabRobot's own model say 7.0. This only matters for plates whose wells end more than 4.74 mm above the
  bottom of the skirt: PyLabRobot would put them too high. With a Corning 96 (3.03 mm) nothing changes.

## How sure is what

Every number with its source is in the `spec.json`. Lengths, heights and seats are from PyLabRobot (caliper, or measured in its models). Windows, handle,
clamps, pins, screws and labels are measured in one photo each, with a camera fitted to it: 1 to 3 mm, at the far end up to 5. The foot that slides on
the rails is taken from the measures of PyLabRobot's model of the MFX carrier.

Guesses: the catch below the barcode, the left half of the back ends, the back opening of the two wide carriers, the insides behind their front walls,
the left row of pins and screws (taken as mirror image), the form of the springs, the back corners of the trough, all roundings. A buffer has no colour;
the pale blue is only there so that one sees it. There is no meniscus. The labels say what the carrier is, with no serial number.

Not found: drawings by Hamilton (its web pages do not answer to programs, so they were left alone), photos of these three carriers from behind or from
below, a photo of the trough from above without its lid.
