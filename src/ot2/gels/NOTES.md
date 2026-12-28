# Loading gels, the better protocol

Read `load.py` first: it is the run, from top to bottom. `plan.py` works out before what goes where, `table.py` says where everything stands, `tips.py`
remembers the tips. The faithful copy of the original is still in `../protocol`.

## Try it (nothing moves, nothing is sent anywhere)
```
.venv-cell\Scripts\python -m src.ot2.gels --strips 6 --in-tube 10 --to-load 6
.venv-cell\Scripts\python -m src.ot2.gels --strips 12 --ladder none --buffer in_samples
```
It shows the gels with their numbers, what must be on the deck, and each step, and then tries the run against a robot on paper.
In a program:
```python
tips = Tips.load("runs/ot2/tips.json")
plan = make_plan(Choices(strips=6, in_tube=10, to_load=6), tips)
await main(robot, deck, plan, tips, say=print)
```

## The order in the gel
As the numbers on the racks: line 1 of a gel takes 1 to 24, line 2 takes 25 to 48, gel 2 goes on with 49 to 96. Odd numbers stand in the left strip of a
rack, even ones in the right one, 1 at the front. For that strips 3 and 4 are loaded in halves: the front halves end line 1, the back halves begin line 2.
The ladder is at the back end of each line, beside 24 and 48, as in the original.

**The original has another order after sample 16.** Line 1 ends with 17 25 19 27 21 29 23 31, and line 2 begins with 18 33 20 35. Gels with more than
two strips that were loaded with it must be read in that order.

## What is better than in the original
| In the original | Here |
|---|---|
| order not as on the racks after 16 | as on the racks |
| columns of tips always from column 1, whatever is left | each tip is remembered from run to run; too few: the run does not begin and says which rack |
| buffer strip: the run could stop half way, because the next filling did not fit into the tip | portions of at most 18 µL, equal ones, nothing left over in the tip |
| buffer counted for what is loaded | counted for what is in the tube: one sixth of the mixture |
| 1 µL of air pushed into the well after each sample | the air stays in the tip |
| ladders also on a gel without samples | only beside lines with samples; at most 6 µL, more does not fit into the narrow well |
| mistakes noticed half way | everything is checked before the robot moves |
| at the tube of buffer the front nozzle comes down on the rim of the ladder 2 tube (by the shapes) | the tip stays high in that tube, so nothing is touched. It needs more buffer in the tube |

## Numbers that are our choice
- 5 times up and down with 60 % of the mixture (1 to 18 µL), at the bottom of the tube, where the heavy buffer lies. The original: 3 times, 1 mm higher.
- 160 µL stay in the tube of buffer below the tip, about 30 µL in a tube of ladder. The page asks for that much more.
- 2 µL more in each tube of the buffer strip than the samples need, as in the original.
- A well holds about 11 µL (page of the maker of the comb); above that there is a warning.

## The tips
`runs/ot2/tips.json`. A tip counts as used just before it is picked up, so also if the run is stopped in that moment. Whole strips take the next complete
column of slot 10. Half strips take the front half (E to H) of a column and then its back half: with 4 tips the other nozzles hang in front, and
nothing may stand there. Single tips come from slot 11, from the front to the back, beginning at column 12.

## For the page and the lab
`Plan.to_json()` is what the page draws (`for_page.py`). `read_choices({...})` takes the texts of the page; what is wrong comes back as a message at its field. In a step,
`n` is the same number as `order` in a well. A step for a ladder has no `wells` but `line_of_ladder`.
`in_lab.Gels(tips)` is the run for the 3D lab. Set `remember = True` only for the real run and not for the rehearsal: then the tips count as used.

## The proof
- `test_ot2_gels_load.py` follows every tip through all recorded commands and finds what is in each well at the end. It knows the racks only by their
  numbers and the places of their holes, not by this program. 2 to 12 strips, with and without buffer, small and large volumes.
- What PyLabRobot sends ran in Opentrons' own engine: same places (0.001 mm), volumes and speeds, nothing refused (`ot2_protocol/replay_gels.py`).
- In the 3D lab nothing is touched, 2 to 12 strips, with and without buffer, also at the front of line 2, where the empty nozzles hang over the front edge
  of the gel. Only the tips stand on the floor of the strip tubes, up to 0.9 mm lower than it is drawn, as the owner has calibrated it.

## To be seen on the real robot
Nothing of this has run on one. Read "Before a real robot" in `../protocol/NOTES.md` first. Then look at these:
1. Does the whole sample leave the tip, now that the air is not pushed out? If a drop hangs, the air must go out with it, or a touch at the well helps.
2. The strips are taken 31.94 mm apart, as the racks are drawn. The original has 31.35 mm, found by trying: up to 1.7 mm more to the left.
3. The first half strip in line 2: the pipette stands 7 mm from the front end of its travel.
4. Is the buffer mixed well after 5 times?
