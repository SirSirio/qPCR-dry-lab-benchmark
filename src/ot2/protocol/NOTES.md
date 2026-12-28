# The gel loading protocol in PyLabRobot 1.0

## Start it (no robot, nothing is sent anywhere)
```
.venv-cell\Scripts\python -m src.ot2.protocol
.venv-cell\Scripts\python -m src.ot2.protocol num_PCR_strips=3 Loading_Buffer=false
```
In a program:
```python
robot, recorder = await recorded_ot2(deck)          # recorder.py: answers like a real OT-2, and writes down every step
await main(robot, deck, Choices(num_PCR_strips=6))  # load_gel.py; main(..., say=function) gets each comment
recorder.steps                                      # ["move", x, y, z, speed, top], ["aspirate", µL, µL/s], ...
```
`main` does not call `robot.setup()`. It does home the robot first, as the original does.

## What must be on the deck
Tip racks directly in slots 10 and 11 (any names). Then things with these names, found with `deck.get_resource(name)`; each is a well itself or
holds its wells, and they are taken from the back to the front:

| Name | Wells |
|---|---|
| `PCR_strip_1` to `PCR_strip_12`, `PCR_strip_LB` | 8 |
| `eppendorf_LB`, `eppendorf_ladder_1`, `eppendorf_ladder_2` | 1 |
| `gel1_left_lane1`, `gel1_left_lane2` (also `right`, also `gel2`) | 8, 9 mm apart |
| `gel1_left_lane3_front`, `gel1_left_lane3_back` (the same) | 4, 9 mm apart |
| `gel1_left_ladder` (the same) | 1 |

The tip goes to the calibrated point of the original (`places.py`), not to the bottom of the drawn well. `Places(deck).offsets()` says how far
the two are apart.

## What it calls on the robot
`robot.home()`, `robot.left_pipette.pick_up_tips(...)`, `.discard_tips(...)`, and in `pipetting.py` the inner `_run.move_to`,
`_run.aspirate_in_place`, `_run.dispense_in_place`. As commands of the robot's server: `loadLabware`, `pickUpTip`, `savePosition`,
`moveToCoordinates`, `aspirateInPlace`, `dispenseInPlace`, `moveToAddressableAreaForDropTip`, `dropTipInPlace`.
For a film: `recorded_ot2(deck, on_step=...)` awaits your function before the robot answers "done". PyLabRobot changes its books (tips, volumes)
only after that answer. Its own check of what stands around a tip takes 0.1 to 0.4 s of computing for each pick up, and nothing else runs then.
