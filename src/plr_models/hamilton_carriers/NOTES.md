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
| 5 mm | 12.2 mm | |
| 6.8 mm | 16.6 mm | here the v ends |
| 30 mm | 17.2 mm | the trough gets wider to the top, 0.013 mm per mm on each side |
| 60 mm | 18.0 mm | |
| 63.9 mm: the rim | 17.6 mm | the rim is thicker than the wall; what goes in from above must pass here |

In y it is free from 1.2 to 88.8 mm at the end of the v, 0.7 to 89.3 at the rim; the front is a half circle. The wall in the middle: y = 44.4 to 46.2,
from 43.5 to 60.5 mm above the bottom of the trough. Four ribs, y = 41.8 to 48.8, go down to the v and leave 8.6 mm free. The liquid is one below the wall.

**Against PyLabRobot's own functions.** Its 22 points were measured in the real trough by its authors. Our shape gives the same heights within
0.5 mm up to 70 mL and 0.65 mm at 80 mL, 0.26 mm on average (root of the mean square): 10 mL stand at 10.65 mm here and at 10.40 there. Its functions
join the points by straight lines and refuse more than 80 mL. Its own small 3D model (walls 1.2 mm, v 8.3 mm high) does not fit these points:
1.0 mm too high at 10 mL, 3.5 mm at 80 mL.

**Walls and slope.** A photo from the side shows that the trough is 1.1 mm shorter 24 mm below its rim, so the walls lean. With this slope, a wall of
0.75 mm and a rim of 19.6 x 90.6 mm the shape fits the points best. So the drawn rim is 0.3 mm wider on every side than the 19.0 x 90.0 of
PyLabRobot, with which the robot counts. The rim is 1.0 mm thick (photo).

**Milky plastic.** Through real polypropylene one hardly sees what stands behind the wall, but one sees where liquid touches it. So the wall
is nearly opaque, and the page lays a pale band on it from the v up to the level. In the carrier it shows from about 53 mL on; below that the level
is seen from above, as in the real one. The edge of the surface is drawn a little lighter, so that the level can be read also at 5 mL.

## Another vessel: one way to draw all levels

`vessel_liquid()` draws the liquid of every resource that has `mesh["liquid"]`; it knows no names. All vessels of one kind in one plate are one thing to
draw: when it moves it gets another matrix, and only wells whose volume has changed are written again. With 96 wells that all change, our script
takes 1 ms for a frame (60 ms before), with a plate that moves 0.4 ms (50 before), on a busy laptop. For a well or another trough:

    from src.plr_models.hamilton_carriers import add_shape, inside_of, round_inside
    profile = [(0, 0), (0.4, 1.5), (3.0, 2.7), (10.9, 3.4)]                      # (height, radius) from the lowest point to the rim, all in mm
    add_shape("my_well", round_inside(profile, middle=(3.4, 3.4), floor=0.5))    # the key is the `model` of the resource

- `middle` is x and y, `floor` is z of the lowest point, both in the frame of the well. Then `inside_of(well)` works, if the well has this `model`.
  If it has none, keep the `Inside` yourself: `inside.height`, `inside.volume` and `inside.for_the_page()` are all one needs.
- **U bottom, half ball of radius r:** `[(r - r * cos(a), r * sin(a)) for a in 0, 5, 10 ... 90 degrees]`, then the wall. 5 degrees are 0.4 % off.
  **V bottom:** two points, the tip and the end of the cone. Between two points the wall is straight, and the volume is exact.
- **Not round:** `Inside(rings, middle, floor)` with outlines [(y, half width), ...] like in `trough_60ml()`. Same number of points in all of them; two
  rings at the same height make a step. `skin` only for milky plastic.
- **Something parts the liquid,** such as a ridge between pits in the floor: `Inside(..., bodies=[(middle, rings), ...])`. `rings` of the vessel then only say
  how much there is at each height, and each body says where: its own middle line and its own rings, from its own lowest to its highest height. All fill
  to one level. Together they must be as large as the vessel at every height, else there is a ValueError. A straight pit: `[(y0, half), (y1, half)]`.
- `roughness` of the liquid: 0.08 in a trough, 0.3 from `round_inside`, because in many smooth wells some mirror the lamp and look white.
- **The picture:** give the vessel `mesh = {"path": ..., "units": "m", "up": "Z", "whole": True, "liquid": inside.for_the_page()}`. If the plate has the
  walls of its wells in its own model, `path` of each well is `common/nothing.glb`, an empty model. `whole` takes away the viewer's own box.
- For tests, the page answers `plrLiquid.levels()`: for each vessel the volume and the level that are drawn now.

## For the collision check

`solid` in each `spec.json`: boxes in the frame of the carrier (or trough). `dress` puts them on the resource as `solid_pieces`. `build.py` compares them
with the finished shape: no corner of a shape is more than 2.7 mm outside of all boxes (the round corners of the windows), and the boxes are filled as
far as a round thing fills a box. The springs of the plate carrier are not in `solid`: they are soft, and reach 94.3 mm, lower than the clamps. The floor of the v is made of steps, so a tip near the slope counts as touching up to 1 mm too early.

What a tip or a channel can touch: the steel sheet of the tip carrier at z = 114.95 with pins up to 120.95; the clamps of the plate carrier up to 95.5;
the trough's rim, 65.5 above its bottom, that is 129.0 in the carrier. All above the bottom of the carrier.

## Where PyLabRobot differs from the real carriers

- **Trough carrier, 4th place wrong:** y = 302, the real pocket begins at 295 (+- 1). The five pockets have the same distance in the photo, 96 mm.
  **5th place missing** (y = 391). We draw the real carrier and change no place. A trough on the 4th place stands in the wall behind it, and `dress` warns.
- **Tip carrier: all five places are right.** Same distance within 2 mm; the back of the 5th rack is at 476.4 in the photo and 476.6 there. A rack of
  PyLabRobot stands exactly on our sheet, and what hangs below it goes through the hole.
- **Plate carrier: all five places are right** within 3 mm (seen at the clamps). It has three levels, and the author of PyLabRobot's definition felt all
  three with a robot: the raised middle at 85.68 mm, low strips behind the ends of the clamps at 80.95, the ledge around at 79.26. The skirt of a
  plate can stand on the strips, and that is what `pedestal_size_z` = -4.74 means (measured: 4.73). It is right. We draw the middle at 86.15, as PyLabRobot counts,
  0.47 mm above the measured one, and the strips 4.74 below it.

## How sure is what

Every number with its source is in the `spec.json`. Lengths, heights and seats are from PyLabRobot (caliper, or measured in its models). Windows, handle,
clamps, screws and labels are measured in one photo each, with a camera fitted to it: 1 to 3 mm, at the far end up to 5. A second photo of the
trough carrier, from its left side, was not used for this and fits as well, but for the handle. The foot that slides on the rails is taken from the
measures of PyLabRobot's model of the MFX carrier. The catch and the long hole at the back come from a photo of a sister carrier, PLT_CAR_L5_DWP.

**Two makes of the handle.** On the second photo the handle of the trough carrier sits 8 to 10 mm higher. We draw the one of the photo with the number 53646-01.

Guesses: the backs of these very carriers, the insides behind their front walls, the left row of screws (taken as mirror image), the form of
the springs, the back corners of the trough, all roundings, the lines of the brushed steel. A buffer has no colour; the blue is only there so that
one sees it. The surface is flat, without a real meniscus. The labels say what the carrier is, with no serial number, and the dots beside it are no real code.
Nothing is worn or scratched.

Not found: drawings by Hamilton (its web pages do not answer to programs, so they were left alone), photos of these three carriers from behind or from
below, a photo of the trough from above without its lid.
