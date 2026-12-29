# The pipetting channels of the Hamilton STARlet

```python
from src.plr_models.hamilton_star import improve
improve(star)               # before or after star.setup(); also dresses carriers and troughs if hamilton_carriers is there
```

**Variant:** Microlab STARlet with the large arm (two rails), 8 channels of 1000 uL, CO-RE. All numbers with source, label and uncertainty: `spec.json`.
Build: `blender --background --factory-startup --python src/plr_models/hamilton_star/build.py -- --render`.

## How a real channel is made

- The channels hang on **two rails, left and right in turn**: 0, 2, 4, 6 on the right one, 1, 3, 5, 7 on the left one, turned by half a turn. So the tubes
  can stand 8.98 mm apart although each module is almost 18 mm thick. That is why from the front one sees a black cover on the left and a green board on the right.
- **Carriage** (front and back only): bronze plate, two bearings on the rails of the arm, a nut that a flat motor turns on a fixed long screw, the
  belt drive for up and down, the teal cover of the electronics. The motors of two neighbours lie in two places in turn; each reaches through a hole of the next bracket.
- **Module** (up and down in the carriage): steel guide, circuit board, piston motor, squeezer motor with its lever, back cover, black column, and below
  it the **black sleeve**, 8.6 mm thick. Only the sleeve and the stop disc ever go into labware.
- **Stop disc**: steel with an O-ring. A tip slides over it by 8 mm until its collar meets the sleeve.

| Resource | Who makes it | File |
|---|---|---|
| `..._pipette_channel_N` | PyLabRobot; size, place and reference point unchanged | `channel_right.glb`, `channel_left.glb` |
| `..._tip_mounting_shaft` | PyLabRobot; the tip hangs on it as before | `stop_disc.glb` |
| `..._channel_carriage_N` | `improve`; its y is always that of its channel, its height is fixed | `carriage_*.glb` |
| `..._x_arm_spindle_left/right` | `improve`; stands still on the arm | `spindle.glb` |

The page of the exercise lets the channels glide by sending places that PyLabRobot's model does not know. So `improve` adds to
`Viewer3D._enqueue`, in the running program only: who hears of a channel hears of its carriage too.

## Physics of the movement

| Rule | Number | Source, how sure |
|---|---|---|
| X belongs to the arm, for all channels together | 95.0 to 800.2 mm | code: the answers of a real STARlet, recorded in PyLabRobot |
| Y: each channel alone, never past another | 6.0 to 606.5 mm; 8.98 mm from axis to axis, PyLabRobot keeps 9.0 | code, the same |
| Z: each channel alone | stop disc 99.98 (surface of the deck) to 334.7 mm: 234.7 mm of way | code, the same |
| Order | up; then X and Y at the same time; then down | PyLabRobot sends it so (`move_to_xy_positions`), and the logs of Venus say the same |
| Seat of a tip | 8 mm over the stop disc, collar against the sleeve | code (`fitting_depth`), agrees with Hamilton's section drawing |

## Speeds: which robot, which program

`motion.py` holds all numbers in one table (`NUMBERS`: value, source, how sure) and works out how long a way takes and where everything is on it.

**PyLabRobot writes its own speeds for Y and Z into the drives at every `setup()`.** So a real STARlet that runs one of our scripts moves with the speeds of the
column "PyLabRobot sends", and not with those of Hamilton's program Venus in the logs.

| | Logs of a real STAR under Venus | PyLabRobot sends | The page had | `motion.py` uses |
|---|---|---|---|---|
| X speed | 600 mm/s, loose (450 or more) | nothing; only a level, 3 of 5 | 400 | 600 |
| X start and stop | 1297 mm/s2, **jerk 3210 mm/s3**, good | level 3, softer than the drive's own 4; its rate is not known | 0.2 s | as the logs, so perhaps a little too quick |
| Y | 300 mm/s, 900 mm/s2, good | 275 mm/s, level 4 = 926 mm/s2 | 300, 0.2 s | 275, 926 |
| Z | 150 mm/s (150 to 200), 800 mm/s2 | 125 mm/s, 800 mm/s2 | 120, 0.2 s | 125, 800; a speed in the command counts more |
| 8 channels in Y | 0.76 s longer than one; 4: 0.30, 7: 0.69 | | together | 0.110 s from start to start |
| Tip on | 4.42 s beside the ways, the last mm with 11.5 mm/s | | 0 | `tip_on()`, `press=` |
| Tip off | 5.01 s beside the ways | | 0 | `tip_off()` |
| Aspirate | 1.88 s before it goes down, more with transport air | | 0 | `aspirate().before` |
| Dispense | not worked out there | | 0 | 0.07 s, so rather too short |
| Flow, settling, mixing | the numbers of the command; 0.56 s more for each mixing cycle | in the command | in it | the same |
| Out of the liquid | the numbers of the command | 10 mm with 2 mm/s: 5 s | in it | the same |

**The logs** are those of one lab (266 files, 2.6 million commands, Nov 2023 to Apr 2025). Their document calls the robot "STAR"; whether a STARlet is meant is not said. The files are not
public, only the table with the results, so nobody here has checked them again. Our arithmetic meets the published times of single ways: Y within 4 %, Z exactly,
X within 0.05 s (that is 17 % of the difference between 1 and 10 mm). It cannot be compared with whole commands: their heights are not published.

**Not known**
- That the channels start one by one is likely: it fits a held-out set of 4-channel moves much better than one fixed pause. It is not proven, and it was seen in aspirate and dispense and not in the
  command that PyLabRobot uses for Y. In which order is our choice: whoever goes ahead starts first, else a channel would run into its neighbour. `one_by_one=False` lets all start at once.
- Whether the way down inside a tip command or an aspiration also takes the Z speed that PyLabRobot has written. For Y PyLabRobot says so; for Z we assume it.
- When within a command the fixed times pass. We put them before the way down (aspirate) or at the bottom (tips).
- A tip pick-up starts down when about 82 % of the way across is over. Left out: seen almost only on ways of 9 mm.

**In the page of the exercise** (not our file). `_Stretch.play` becomes:

```python
moves = list(self.moves.values())
way = motion.trip([a for _, a, _ in moves], [b for _, _, b in moves], speeds=[{"z": self.z_speed.get(id(part))} for part, _, _ in moves])
async for gone in _Glide.time(way.seconds):
    for (part, _, _), place in zip(moves, way.at(gone)):
        _Glide.show(part, location=Coordinate(*place))
```

`SPEED`, `RAMP`, `_ramp`, `_seconds`, `_way_after` and `_walk` are then not needed. 8x goes by itself: `_Glide.time` counts the robot's seconds. For the waiting times put a `_Stay` with the
seconds of `tip_on()` or `tip_off()` between down and up, and one with `aspirate(...).before` before the way into the liquid. Tried in a copy: the whole script takes 246 s of the
robot instead of 205; the channels stay in order.

## Does the channel fit into the 60 mL trough?

Yes. In the exercise the ends of the tips stand 3.0 mm over the floor, so the sleeve ends **1.0 mm below the rim**. The "9 mm of the channel" that go in are this
1 mm and the 8 mm of the stop disc, which is inside the tip.

| Between | Free |
|---|---|
| sleeve 8.6 and the walls, 17.2 at the rim | 4.3 mm on each side |
| tip end 0.9 and the walls, 7.2 at 3 mm height | 3.1 mm on each side |
| sleeve of channel 0 or 7 and the ends of the trough | 3.3 mm |
| collar of the tips 3 and 4 and the ribs of the wall in the middle | 2.0 and 1.4 mm |
| the fork, the first part wider than the sleeve | 67 mm above the rim |

The inside of the trough is measured in `hamilton_carriers` (uncertain by 0.5 mm).

## "Channel 4 is missing"

No channel is missing. Every drawn frame of the exercise page was looked at (60 s at 1x and at 8x, before and with this model, about 3000 frames each): always 8
channels, in order, never nearer than 9.0 mm, and all eight are treated alike in every frame. But over the trough channels 3 and 4 stand **18.6 mm** apart, because
PyLabRobot keeps clear of the wall in the middle. That is a gap as wide as one more tube, and it is there half of the time. The real robot does the same.

PyLabRobot does leave out its plain boxes of the channels when they are small in the picture, but always all eight. With a model they are always drawn.

## What is a guess, what is missing

- Never seen in a photo: the upper end of module and carriage (heights over about 290 mm), the upper wheel of the belt. They follow from the 234.7 mm of way.
- Heights in the module are measured in video pictures with the hole distance of the steel guide as ruler (20 mm): +- 7 mm. The length of the sleeve is the
  least sure: 68 +- 6 mm. Ruler and thickness of the sleeve do not agree well (15 %), so the ruler may be wrong by that much.
- Without a tip the real sleeve covers part of the stop disc, because it slides by about 3 mm when the O-ring is squeezed. Ours stands still, where it is with a tip.
- Together 8 modules and 8 carriages have about 270,000 triangles in 16 parts; how fast that is on the graphics chip of a laptop was not measured.
- The squeezer lever, the pulleys and the screws do not turn. Cables between arm and channels are not drawn.
- Hamilton's film shows a STAR with a black arm of another shape; its channels look the same as those of the STARlet filmed from below. The arm here is still PyLabRobot's.

## Sources

Photos of an opened channel in PyLabRobot's documentation (hardware, adjust-robot); videos: a STARlet from below (`e1Eeyqae8v4`), Hamilton's film of the STAR
(`WHCCIbkrCGI`); section drawing of the CO-RE coupling in the STAR brochure. PyLabRobot 1.0.0b1 (MIT): places of the rails, ranges, sizes of the tips. Nothing was copied from
any 3D file. No public 3D model of a channel with a clear licence was found; the pull requests with models leave the STAR out.
