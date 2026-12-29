# The arm and the pipetting channels of the Hamilton STARlet

```python
from src.plr_models.hamilton_star import improve
improve(star)               # before or after star.setup(); also dresses carriers and troughs if hamilton_carriers is there
```

**Variant:** Microlab STARlet with the large arm (two rails), 8 channels of 1000 uL, CO-RE. All numbers with source, label and uncertainty: `spec.json`.
Build: `blender --background --factory-startup --python src/plr_models/hamilton_star/build.py -- --render`, and the same with `build_arm.py`, which measures at its end.
`common.check` is not for this folder: it wants a machine with one body and one box. The two test files here do its work.

## How a real channel is made

- The channels hang on **two rails, left and right in turn**: 0, 2, 4, 6 on the right one, 1, 3, 5, 7 on the left one, turned by half a turn. So the tubes
  can stand 8.98 mm apart although each module is almost 18 mm thick. That is why from the front one sees a black cover on the left and a green board on the right.
- **Carriage** (front and back only): bronze plate, two bearings on the rails of the arm, a nut that a flat motor turns on a fixed long screw, the
  belt drive for up and down, the teal cover of the electronics. The motors of two neighbours lie in two places in turn; each reaches through a hole of the next bracket.
- **Module** (up and down in the carriage): steel guide, circuit board, piston motor, squeezer motor with its lever, back cover, black column, and below
  it the **black sleeve**, 8.6 mm thick. Only the sleeve and the stop disc ever go into labware.
- **Arm**: four hollow bars with half-moon clamps in their open ends, the rails on them, a front plate of light grey aluminium, two sheet troughs into which the flat cables of the
  channels roll, with blue lamps at their lower edge, and two long screws for the nuts of the channels. It moves with X, all in one piece. The plate at its back, bare sheet in three
  strips, goes down behind the deck.
- **Gripper (iSWAP)**: a column on the left rails that goes only to the front and back; the round shaft with the arm comes down out of it.
- **96-head**: it hangs on the two left bars. White housing, dark window, 96 stop discs.
- **Stop disc**: steel with an O-ring. A tip slides over it by 8 mm until its collar meets the sleeve, and pushes the end of the sleeve up. Without a tip the sleeve reaches
  4.5 mm lower, and only 3.5 mm of bright steel are seen. (In the page the tip belongs to the channel only after the waiting below; until then the end of the sleeve covers its collar.)

| Resource | Who makes it | File |
|---|---|---|
| `..._x_arm` | PyLabRobot | `arm.glb` |
| `..._pipette_channel_N` | PyLabRobot; size, place, name and reference point unchanged | `channel_left.glb`, `channel_right.glb`; `_plain` for those behind |
| `..._tip_mounting_shaft` of a channel | PyLabRobot; the tip hangs on it as before | `stop_disc.glb` |
| `..._sleeve_end_N` | `improve`; its height says whether the shaft has a tip | `sleeve_end.glb` |
| `..._iswap_head` | PyLabRobot | `iswap_shaft.glb` |
| `..._iswap_column` | `improve`; its y is that of the gripper, its height is fixed | `iswap_column.glb` |
| `..._head96` and its 96 shafts | PyLabRobot | `head96.glb` for all, the shafts draw nothing |
| `..._channel_carriage_N` | `improve`; its y is always that of its channel, its height is fixed | `carriage_*.glb` |

Only the front channel of each side is drawn with all its small things; those behind have the same form and colours with fewer corners. All together have 56,000
triangles (the first version: 270,000). What costs more is the number of orders for the graphics card: `one_paint.py` puts the colours into the corners of the shapes, so the moving parts
need 74 instead of 337. In the page at 1600 x 1000, in frames per second (two runs each): 39 to 46, first version 24 to 33, PyLabRobot's own plain shapes 42 to 48. One file for all eight is not possible: a left one is a right one turned by half a turn, and PyLabRobot's channel must not be turned.

**The grey things that hung in the picture** were PyLabRobot's plain boxes for the 96-head and its shafts. They belong there: PyLabRobot's simulated STARlet is a recorded real one with
8 channels, a 96-head, the iSWAP and the autoload, and the case at the left makes room for the head. The two dark fingers behind the channels are the iSWAP, parked at the back; that is PyLabRobot's
model. PyLabRobot draws nothing that holds it, so it floated. In its package lie two shapes that it never uses, `iswap_column.glb` and `iswap_rotation_collar.glb`: on the left rails
they touch nothing, and the foot stands over the axis of the gripper. Ours has their sizes; only its bracket is less deep (17 instead of 45 mm to the back), because theirs would stand in the back
plate when the gripper is parked.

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
| Tip on | 4.42 s beside the ways, the last mm with 11.5 mm/s | | 0 | **1.2 s before, 2.5 s below**, `press=8` |
| Tip off | 5.01 s beside the ways | | 0 | **1.2 s before, 2.8 s below** |
| Aspirate | 1.88 s before it goes down, more with transport air | | 0 | **1.15 s before** |
| Dispense | not worked out there | | 0 | **1.5 s before** |
| 8 channels in Z, tips | | | together | 0.05 s from one to the next, the rear one first; liquid: together |
| Flow, settling, mixing | the numbers of the command; 0.56 s more for each mixing cycle | in the command | in it | the same |
| Out of the liquid | the numbers of the command | 10 mm with 2 mm/s: 5 s | in it | the same |

**The logs** are those of one lab (266 files, 2.6 million commands, Nov 2023 to Apr 2025). Their document calls the robot "STAR"; whether a STARlet is meant is not said. The files are not
public, only the table with the results, so nobody here has checked them again. Our arithmetic meets the published times of single ways: Y within 4 %, Z exactly,
X within 0.05 s (that is 17 % of the difference between 1 and 10 mm). It cannot be compared with whole commands: their heights are not published.

**The waiting times** (bold) are read in videos of real robots that PyLabRobot drives, picture by picture, +- 0.1 s: `rKV4foPhvEk` (a STAR, 4 tips) and `NN6ltrRj3bU` (another STAR, 3 tips).

| | First video | Second video | Used |
|---|---|---|---|
| Tip on, below, after the last channel has arrived | 2.4 to 2.6 s | 2.5 s | 2.5 s; all come up together |
| Tip off, below | 2.8 s | not seen | 2.8 s |
| Up there, before the arm goes sideways | 0.72 (aspirate), 0.9 s (tip off) | not seen | the rest of `before` |
| Sideways done, before it goes down | 0.43, 0.30 s | 0.35 s | 0.36 s |
| The same place again | 1.5 s | 2.9 and 4.4 s, the script does more in between | 1.5 s |
| Channels one after the other into tips | about 0.05 s each | about 0.3 s each | 0.05 s |

How sure: the time in the tips is the same in two robots. The rest was seen once or twice. **With 8 tips** the stairs get longer: 0.35 s at 0.05 s each, 2.1 s at 0.3 s. The logs of Venus say 4.42 s for a whole
pick-up with 8; ours takes 1.2 + 2.5 + 0.35 = 4.05 s. So 8 tips may take up to half a second more than we show. In liquid commands no stairs were seen, so there are none.

**Not known**
- That the channels start one by one is likely: it fits a held-out set of 4-channel moves much better than one fixed pause. It is not proven, and it was seen in aspirate and dispense and not in the
  command that PyLabRobot uses for Y. In which order is our choice: whoever goes ahead starts first, else a channel would run into its neighbour. `one_by_one=False` lets all start at once.
- Whether the way down inside a tip command or an aspiration also takes the Z speed that PyLabRobot has written. For Y PyLabRobot says so; for Z we assume it.
- A tip pick-up starts down when about 82 % of the way across is over. Left out: seen almost only on ways of 9 mm.

**In the page of the exercise** (not our file): one call for each way, and one stay below.

```python
stay = motion.tip_on()                                              # or tip_off(), aspirate(...), dispense(...)
way = motion.trip(starts, ends, speeds=..., stay=stay, press=8, stairs=motion.TIPS)      # tip off: without press. Liquid: only stay
...play way.seconds...                                              # what the robot waits above and over the place is in it
...then stand still for stay.mix + stay.flow + stay.settle...       # not stay.seconds: `before` has passed already
```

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
- How many lamps there are and how far apart: an estimate. The bracket of the gripper's column is simpler than the real one.
- The squeezer lever, the pulleys and the screws do not turn. The flat cables have their bow, and go with their channel, but the bow does not roll.
- The front plate has its outline from photos where they differ from PyLabRobot's model: that one goes down to 5 mm between the left trough and the cut-out, the photos show it open.
- Not found in any photo, so not drawn: a cable chain, the belt for X, a cover over the arm. The top of the arm is open here.
- The 96-head of a newer STAR is silver, with a silver frame. Ours follows the STARlet in `e1Eeyqae8v4`.
- The housing of the 96-head: how high it is and where its window begins are estimates. It does not go up and down on a guide of its own.
- Hamilton's film shows a newer STAR with a black arm of the same outline. Ours has the light grey of the STARlet in the auction video.

## The collision check

`collisions.py`, in the way of `src/plr_collisions`: its boxes, its kind of finding, its page. `watch(star)` listens to one simulated robot and looks at the whole way of every command.

```python
seen = watch(star)                                              # in any script; then print(finding) for each of seen.findings
watch(star, stop=True)                                          # an error ends the script there
watch(star, really={"plate": (0, 0, 10)})                       # the true plate stands 10 mm higher than the script believes
seen = watch(star, say=lambda _: show_findings(viewer, seen.findings, say=str))         # in the page: panel, "Look at it", red and orange boxes
```

In the player of the exercise the place for it is where a new robot comes into the room (`_Runner._show`). `name=lambda words: f"Step {n}, {words}"` counts the steps as the page does. Tried in a copy.

| Moves | Is compared with |
|---|---|
| each channel: stop disc, sleeve, fork, module, column, tip | everything on the deck, the other channels, the parked gripper, the frame |
| arm, 96-head, gripper with its column, carriages, all carried in X (carriages also in Y) | everything on the deck, the frame |
| two channels in Y | 8.98 mm from axis to axis, instead of boxes for the carriages: the motor of one stands in a hole of the next |

- **The way** is that of `trip`: up, across with the channels one by one, down. It is looked at every 0.8 mm, so a wall of 1 mm cannot slip through.
- **Error**: into something by more than 0.5 mm, or a tip misses its place. **Warning**: it touches, up to 0.5 mm deep. Both with numbers, and in which step.
- **Right, so not told**: a tip in its own well, in liquid, on its own spot, in the waste. "Own" is what the script believes under the channel while it goes up or down. On the way
  across nothing is allowed. In its own well the true shape counts (`can_stand` of `vessels`, `inside_of` of `hamilton_carriers`).
- **Shapes**: `solid` of our `spec.json` for the robot; `solid_pieces` of carriers, trough, plates and frame if they are there. Without those folders PyLabRobot's full boxes have to do,
  and a carrier counts as open under the thing it holds. The test file runs with both.
- It costs about 0.2 s for each command.

**What it knows of the ends of the reach:** at y 564 to 606.5 mm a channel that is low meets the duct behind the deck (its top is 183 mm over the deck's zero), and the module of channel 0 the finger of
the parked gripper. High up everything is free, from X 95 to 800.

**Not looked at:** what the gripper and the 96-head do by themselves (only how the arm carries them); the arm against its own channels (they fit at all heights, tried with the drawn shapes);
the level of the liquid (too high draws air); a robot that is turned in its room (the boxes in the picture would be turned wrongly).

## Sources

Photos of an opened channel in PyLabRobot's documentation (hardware, adjust-robot); videos: a STARlet from below (`e1Eeyqae8v4`), Hamilton's film of the STAR
(`WHCCIbkrCGI`), the arm and its back plate from near (`mkeYJrTReQo`), the arm of a STARlet from the front (`NF3KeT5V-JA`); section drawing of the CO-RE coupling in the STAR brochure. PyLabRobot 1.0.0b1 (MIT): places of the rails, ranges, sizes of the tips. Nothing was copied from
any 3D file; the outlines of the bars and troughs of the arm were measured in PyLabRobot's. No public 3D model of a channel with a clear licence was found; the pull requests with models leave the STAR out.
