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

## From Opentrons to PyLabRobot
`p20m` in the right column is `robot.left_pipette`. "Ours" is the small layer `pipetting.py`; it keeps the words of the original.

| Opentrons | PyLabRobot 1.0 | What to know |
|---|---|---|
| `def run(protocol):` | `async def main(robot, deck, choices):` | each step on the robot is awaited: `await p20m...` |
| `protocol.load_labware("opentrons_96_filtertiprack_20ul", 10)` | `deck.assign_child_at_slot(opentrons_96_filtertiprack_20ul("tips"), 10)` | the rack is an object of yours; the robot hears of it at the first pick up |
| `protocol.load_instrument("p20_multi_gen2", "left")` | `await robot.setup()`, then `robot.left_pipette` | the robot says itself which pipette it carries |
| `protocol.params.sample_volume` | `choices.sample_volume` | a plain Python class instead of the fields in the app |
| `protocol.deck.position_for("7").move(Point(x, y, z))` | `deck.slot_locations[6] + Coordinate(x, y, z)` | slots are counted from 0 there. In the frame of the robot: minus `deck.slot_locations[0]` |
| `p20m.pick_up_tip(rack["A3"])` | `await p20m.pick_up_tips(rack["A3:H3"])` | say all tips you take, not only the back one |
| `p20m.pick_up_tip(rack["E3"])` (4 front tips) | `await p20m.pick_up_tips(rack["E3:H3"])` | if a tip that you did not name is in the way, PyLabRobot refuses |
| `p20m.pick_up_tip(rack["H12"])` (one tip) | `await p20m.pick_up_tips(rack["H12"])` | |
| `p20m.aspirate(5, place)` | `await p20m.aspirate(wells, volume=5)` | goes up again afterwards. Ours: `aspirate(5, strip)` stays down |
| `p20m.flow_rate.dispense = 1.0` and `p20m.dispense(6, place)` | `await p20m.dispense(wells, volume=6, flow_rate=1.0)` | the same: goes up. Ours stays down |
| three times `aspirate` and `dispense` | `await p20m.mix(wells, volume=3, repetitions=3)` | the same: goes up |
| `p20m.move_to(place)` | `await p20m.move_to(coordinate)` | goes up to 120 mm again. Ours stays |
| `move_to(place, force_direct=True)` with `default_speed = 5` | `await run.move_to(id, coordinate, speed=5, force_direct=True)` | only inside; ours: `move_to(place, speed=5, force_direct=True)` |
| `p20m.drop_tip()` | `await p20m.discard_tips(allow_nonzero_volume=True)` | without the last word it refuses tips that still hold liquid |
| `protocol.comment("...")` | `print("...")` | here `say("...")` |
| nothing | `well.tracker.volume` | PyLabRobot keeps books: how much is in each well, which tips are gone |

## Built from inner commands, because PyLabRobot has no call for it
- To stay in the well after a stroke: slow dispense and then the slow lift out of the gel, mixing 1 mm over the bottom and then straight down.
- To move to a place and stay there, also slowly and also straight.
- To draw air above the deck (its `aspirate` wants a well).
- Volumes under 1 µL (0.2 µL of loading buffer at a sample volume of 1 µL): its `aspirate` refuses them, the original does them.
- Its check of the nozzles without a tip. It would refuse to go into the tube of loading buffer: 27 mm in front an empty nozzle comes down to
  39 mm, and the tube of ladder 1 stands there, 47 mm high by the shape of the parts. In reality the nozzle dips into the open tube.
`pylabrobot.legacy` is not used.

## The proof
1. The original ran in Opentrons' own simulator (package `opentrons` 8.8.2; from version 9 on it refuses an OT-2) with the 51 sets of choices in
   `tests_cell/ot2_protocol/cases.py`: 5733 steps, kept in `original/`. `test_ot2_protocol.py` compares ours with each: order, place (0.05 mm),
   volume, plunger speed, speed of the way, its height. **No difference.** Where the original stops with an error, ours stops at the same step.
2. The commands that PyLabRobot sends for ours ran in Opentrons' engine, which says where the robot goes. Against the original: no difference
   (0.001 mm) in all 51. So it does not depend on our recorder. (`replay_ours.py`)

Differences that stay:
- After each tip is thrown away PyLabRobot lifts the empty pipette straight up to 120 mm, about 7 mm. The comparison leaves this step out.
- PyLabRobot asks the robot for its position (`savePosition`) after a pick up and a drop. Nothing moves.
- **On a real robot:** PyLabRobot gives the tip racks to the robot under names of its own. What the Opentrons app has stored for the known rack
  (length of the tips, small corrections of the place) is found by that name, so it is not used. The heights at the gel can then differ from
  those of the original: check them with one tip first.
- The comments say `tips_main` where Opentrons writes the slot, and `main` first says what will go wrong (`Choices.warnings()`).
- Not proved: the original without its app, on a real robot; the height of the first way after a pick up (the simulator does not know it).

## What we found in the original (nothing of it is repaired here; `warnings()` tells the ones marked *)
1. *Loading buffer for many strips: the run stops while it fills the second well of the buffer strip. 0.01 µL stays in the tip each time, and the
   next filling of 20 µL does not fit. At 5 µL it works up to 17 strips, at 7.5 µL up to 11, at 10 µL up to 8, at 15 µL up to 5.
2. *Sample volumes above 19 µL (with loading buffer above 18.99) stop at the first strip, because 1 µL of air is in the tip. The limit says 20.
3. *One can choose up to 18 strips, but only 12 have a place. For 13 to 17 the run ends normally without a word, and makes buffer for all of them.
4. *Normally the ladders for gel 2 are on, also with 1 to 6 strips. Then ladder goes to slot 2 even if no gel stands there.
5. *Too few single tips (5 are needed normally) are noticed only when the next one is needed: the buffer strip is filled by then.
6. *Two ladders for one lane are noticed only after the buffer strip is filled, for gel 2 after gel 1 has its ladders. And it stops also if
   "Use Ladder 2?" is off.
7. *Below 5 µL of sample, less than 1 µL of loading buffer is moved. The pipette is made for 1 µL and more.
8. Loading buffer is counted for the volume that is taken (5 µL), but it goes into the whole tube. If more than that is in the tube, for example
   10 µL, the buffer is only half as strong as wanted. **A question for the owner: how much is in the tubes?**
9. Never used: `default_dispense_rate`, and columns 1 to 10 of rack 11 (12 strips need 12 columns, and those are in rack 10).
10. The ladder wells are 3.5 mm behind the last sample well, all others 4.5 mm apart. Perhaps on purpose, from the calibration.
No tip is used twice, and no strip is loaded from a wrong place.
