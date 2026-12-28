# The gel loading protocol in PyLabRobot 1.0

Read `load_gel.py` first: it is the protocol, from top to bottom. `choices.py` is what one can choose, `places.py` where everything is.

## Before a real robot
This has never run on one. Until somebody has tried it: hand on the emergency stop, one strip, and gel trays without gel.
1. **Compare the length of the tips.** PyLabRobot gives the tip racks to the robot under names of its own. What the Opentrons app has measured for the
   known rack (length of the tip, small corrections of the place) is found by that name, so it is not used, and all heights move by that amount.
   The gel is where it matters. Take one tip, go over one well of the empty tray, and look how high it ends.
2. **After an error** the tips stay on and the pipette stays where it is, perhaps in a tube. Then `await robot.home()` (it goes up first) and
   `await robot.left_pipette.discard_tips(allow_nonzero_volume=True)`. Do not go on in the middle: begin again with fresh racks.
3. **Look from the side when the single tip goes into the tube of loading buffer.** By the shapes of the parts an empty nozzle goes into the opening of
   the ladder 1 tube, and the front nozzle comes down against the rim of the ladder 2 tube. The original goes to the same place, so perhaps
   the real tubes stand lower than drawn.
4. Do not call `robot.home()` while a run goes on. It waits for the stroke of the plunger, but the protocol then does not know that the tips
   are no longer in the tube. Stop the program first.

## Start it without a robot (nothing is sent anywhere)
```
.venv-cell\Scripts\python -m src.ot2.protocol
.venv-cell\Scripts\python -m src.ot2.protocol num_PCR_strips=3 Loading_Buffer=no
.venv-cell\Scripts\python -m src.ot2.protocol choices
```
In a program:
```python
robot, recorder = await recorded_ot2(deck)          # recorder.py: answers like a real OT-2, and writes down every step
await main(robot, deck, Choices(num_PCR_strips=3))  # load_gel.py
recorder.steps                                      # ["move", x, y, z, speed, top], ["aspirate", µL, µL/s], ...
```
Before the robot moves, `main` says what will go wrong with these choices, and stops with a plain sentence if something is not ready
(`setup_check.py`: pipette, deck, racks, tips, places, and with volume tracking on also the liquids).

## What must be on the deck
Tip racks in slots 10 and 11, and the things with these names, as far as the choices need them (6 strips need no gel 2 if its ladders are off):

| Name | Wells, from the back to the front |
|---|---|
| `PCR_strip_1` to `PCR_strip_12`, `PCR_strip_LB` | 8 |
| `eppendorf_LB`, `eppendorf_ladder_1`, `eppendorf_ladder_2` | 1 |
| `gel1_left_lane1`, `gel1_left_lane2` (also `right`, also `gel2`) | 8, 9 mm apart |
| `gel1_left_lane3_front`, `gel1_left_lane3_back` (the same) | 4, 9 mm apart |
| `gel1_left_ladder` (the same) | 1 |

The tip goes to the calibrated point of the original, not to the bottom of the drawn well. `Places(deck).offsets()` says how far they are apart.

## From Opentrons to PyLabRobot
In the left column `p20m` is the pipette of Opentrons, in the middle one `robot.left_pipette`. "Ours" is the small layer `pipetting.py`.

| Opentrons | PyLabRobot 1.0 | What to know |
|---|---|---|
| `def run(protocol):` | `async def main(robot, deck, choices):` | `await` before each step of the robot |
| `protocol.load_labware("opentrons_96_filtertiprack_20ul", 10)` | `deck.assign_child_at_slot(opentrons_96_filtertiprack_20ul("tips"), 10)` | the rack is an object of yours; the robot hears of it at the first pick up |
| `protocol.load_instrument("p20_multi_gen2", "left")` | `await robot.setup()`, then `robot.left_pipette` | the robot says itself which pipette it has |
| `protocol.params.sample_volume` | `choices.sample_volume` | a plain Python class instead of the fields in the app |
| `protocol.deck.position_for("7").move(Point(x, y, z))` | `deck.slot_locations[6] + Coordinate(x, y, z)` | counted from 0. For the robot: minus `deck.slot_locations[0]` |
| `p20m.pick_up_tip(rack["A3"])` | `await p20m.pick_up_tips(rack["A3:H3"])` | say all tips that you take, not only the back one |
| `p20m.pick_up_tip(rack["E3"])` (4 front tips) | `await p20m.pick_up_tips(rack["E3:H3"])` | it refuses if a tip that you did not name is in the way |
| `p20m.pick_up_tip(rack["H12"])` (one tip) | `await p20m.pick_up_tips(rack["H12"])` | |
| `p20m.aspirate(5, place)` | `await p20m.aspirate(wells, volume=5)` | goes up afterwards. Ours stays down |
| `p20m.flow_rate.dispense = 1.0`, `p20m.dispense(6, place)` | `await p20m.dispense(wells, volume=6, flow_rate=1.0)` | goes up afterwards. Ours stays down |
| 3 times `aspirate` and `dispense` | `await p20m.mix(wells, volume=3, repetitions=3)` | goes up afterwards |
| `p20m.default_speed = 5`, `p20m.move_to(place, force_direct=True)` | `await p20m.move_to(coordinate, speed=5, force_direct=True)` | goes up to 120 mm afterwards. Ours stays |
| `p20m.drop_tip()` | `await p20m.discard_tips(allow_nonzero_volume=True)` | without the last word it refuses tips that still hold liquid |
| `protocol.comment("...")` | `print("...")` | here `say("...")` |
| nothing | `well.tracker.volume`, `spot.has_tip()` | PyLabRobot keeps books of liquids and tips |

Functions that have another name than in the original:

| Original | Here |
|---|---|
| `add_parameters` | the class `Choices` |
| the end of `load_single_strip`, `load_split_strip` and the two with `_with_lb` | `load_gel` |
| the middle of the two with `_with_lb` | `mix_with_lb_and_load` |
| the air gap in the three `pick_...` functions | `take_air_gap` |
| `column_tip_counter`, `single_tip_index`, `multi_sources` | the class `Tips` |
| `gel_single_map`, `gel_split_map` | `lanes_of_strip` in `places.py` |
| `get_lb_strip_wells` | `lb_strip.well(number)` |
| `load_for_gel` | `load_ladders_if_requested` |

## What PyLabRobot has no call for
To stay in the well after a stroke (slow lift out of the gel, mixing), to stop at a place, to draw air over the deck, and volumes under 1 µL.
`pipetting.py` makes these of PyLabRobot's inner commands. Nothing of `pylabrobot.legacy` is used.

How deep a nozzle goes into a tip has two numbers: 3.29 mm in Opentrons' file of the rack, which PyLabRobot's own rack has, and 8.25 mm in the file of the
pipette, with which the robot counts. The protocol gives the racks 3.29, for PyLabRobot's rough check of a pick-up: with 8.25 it refuses the front tips
of column 12, although the way is free there by 9 mm. The robot goes to the same places with both (`test_it_runs_on_the_printed_parts`).

Its check of the nozzles without a tip stays on, except at the Eppendorf tubes. There an empty nozzle comes down to about 39 mm while the rim of the
next tube is at about 47 mm, by the shapes of the parts (see "Before a real robot").

## The proof
1. The original ran in Opentrons' own simulator (package `opentrons` 8.8.2; from version 9 on it refuses an OT-2) with the sets of choices in
   `tests_cell/ot2_protocol/cases.py`; what it did is kept in `original/`. `test_ot2_protocol.py` compares ours: order, place (0.001 mm), volume,
   plunger speed, speed and height of the way, and the comments. No difference. Where the original stops with an error, ours stops at the same step.
2. The commands that PyLabRobot sends for ours ran in Opentrons' engine, which says where the robot goes. No difference either. (`replay_ours.py`)

What stays different: PyLabRobot lifts the empty pipette about 7 mm after each tip it threw away, and asks for its position. A run that is not ready
does not begin (see `setup_check.py`). And the stored tip length, see the top.
Not proved: anything on a real robot, and the height of the first way after a pick up, which the simulator does not know.

## What we found in the original, the weightiest first
Nothing of it is repaired. (W) = `main` warns before the run.
1. **Question to the owner: how much is in a tube of a strip?** Loading buffer is counted for the volume that is taken (5 µL), but it goes into the
   whole tube. With 10 µL in it the buffer is only half as strong as wanted (0.55x). The files do not answer it: the owner's first tries have 5 µL
   in one place and 10 µL in another.
2. Used tips are not noticed. The columns for whole strips always begin at column 1 of slot 10, and only the single tips have a setting. A second run
   with the same rack goes to empty places. (Here the run does not begin then.)
3. (W) Loading buffer for many strips: the run stops while the buffer strip is filled. 0.01 µL stays in the tip with each well, and near 20 µL per
   well the next filling does not fit. It works up to 17 strips at 5 µL, 11 at 7.5 µL, 8 at 10 µL, 5 at 15 µL.
4. (W) The ladders for gel 2 are normally on, also with 1 to 6 strips. Then ladder goes to slot 2, also if no gel stands there. (Here the run does not
   begin if the place is missing.)
5. (W) Too few single tips are noticed only when the next one is needed, with loading buffer usually after its strip is filled. Normally 5 are needed.
6. (W) Two ladders for one lane are noticed only after the buffer strip is filled, for gel 2 after gel 1 has its ladders. It stops also if "Use
   Ladder 2?" is off.
7. (W) Samples above 19 µL (with loading buffer above 18.99) stop at the first strip: 1 µL of air is in the tip already. The limit says 20.
8. (W) 13 to 18 strips can be chosen, but only 12 have a place. The others are left out without a word (with loading buffer the run may also stop, see 3).
9. **Question: was a bubble ever seen in the gel?** With each sample the 1 µL of air is pushed out at the bottom of the well, too. It could lift
   the sample out. Not proved.
10. **Question: how much does a well of the gel hold?** From the comb we estimate about 16 µL. Then samples above that run over.
11. (W) Below 5 µL of sample less than 1 µL of loading buffer is moved, and below 1.7 µL the mixing is under 1 µL, too. The pipette is made for 1 µL
    and more.
12. The ladder wells are 3.5 mm behind the last sample well, all others 4.5 mm apart. Perhaps on purpose, from the calibration.
13. Never used: `default_dispense_rate`, and columns 1 to 10 of slot 11 (12 strips need 12 columns).

## For the lab
Functions, their arguments and the names of places may be used from outside. PyLabRobot's own look around at each pick up takes 0.2 to 0.3 s of pure
computing, and nothing else in the program runs meanwhile. It happens inside `pick_up_tips`, before the first command of the pick up.
