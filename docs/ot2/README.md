# The OT-2 lab: your gel protocol, seen at work

A virtual lab with one machine, the Opentrons OT-2, and your printed parts on its deck. The protocol is your own one, written in PyLabRobot
(`src/ot2/protocol`, with notes in `NOTES.md` there). No real robot is connected, and none can be reached from here.

All commands are for Windows PowerShell. Start them in the main folder of the repository.

## Start

```powershell
.venv-cell\Scripts\python -m src.ot2 run gel --viewer
```

The program first tries the protocol out once, without waiting (some seconds). Then PyLabRobot's 3D viewer opens in your browser. Press **Play**.
Ctrl-C in the terminal ends the program.

```powershell
.venv-cell\Scripts\python -m src.ot2 list                                               # all protocols
.venv-cell\Scripts\python -m src.ot2 run gel --help                                     # all choices of the protocol
.venv-cell\Scripts\python -m src.ot2 run gel --strips 3 --no-loading-buffer --viewer    # other choices
.venv-cell\Scripts\python -m src.ot2 run gel                                            # without a picture: steps, collisions, what is where at the end
```

The choices are those of your original, with the same limits. Three have shorter names: `--strips`, `--loading-buffer`, `--volume`.

## The viewer

| Where | What |
|---|---|
| top bar | **Play / Pause** (Space, also in the middle of a move), **Step** (right arrow), the speed, the step that runs with its small command, the lab time |
| list at the left | every step. Click one: its times, its **small commands** (folded), and **Run to here** |
| buttons below | **Whole machine**, **Front**, **Deck from above** (the bridge over the deck is cut open), **See-through** |
| menu beside them | **Follow the pipette** from near; go to the gels, the samples, the tips, the trash |
| anything in the picture | click it: what it is, and what is in it now |

- **Auto** speed: moves 1.5 times as fast as in reality, the plunger 5 times. A number is always so many times real time.
- While you follow the pipette, turn and zoom as you like: angle and distance stay. The camera goes along sideways only, because the pipette goes up
  and down all the time.
- After the end, **Run again** starts the same once more, with the files as they are then.

## What is real, and what is not

| | |
|---|---|
| The commands | PyLabRobot's own driver, unchanged. Only its connection leads to a simulated robot (`robot.py`) and not to a network |
| Tips, liquids, places | There are two decks: what the program believes, and what is really there. The picture shows the second one. A nozzle takes the tip that stands under it, and a tip draws from the tube that it is in. So a wrong place in the program goes wrong in the picture, too |
| Ways | as Opentrons plans them: up, across in x and y together, down. After taking tips the pipette goes to its very top |
| Speeds | Opentrons' published numbers, each with its source in `src/ot2/speeds.py`. **Estimates:** homing upwards, and the short rests at the switches and between two moves |
| What the robot refuses | drawing more than 20 µL, giving more than is there, no tip, places out of reach, not homed: with Opentrons' names for the errors |
| Collisions | the drawn shapes themselves are compared, along each whole way, before it begins: nozzles with and without tips, pipette and ejector against all that stands on the deck. The pipette stops before a contact, and the page says what, where and at which step |

**Not real:**
- How full your tubes are at the start: 5 µL more than the protocol takes, and at least 300 µL of buffer and 100 µL of each ladder.
- Colours: the buffer is blue as in your film. Samples and ladders have colours of our choice, or nobody would see which is which.
- Mixing is perfect at once, and nothing drips, sticks or sinks. A gel well shows how much is in it, not whether it would swim out.
- The collision check looks from above. It does not see how near a tip is to the side wall of a tube, and nothing under a roof. The bridge with the
  pipette against the frame is not checked, only whether the place is in reach.
- A contact of up to 0.5 mm counts as touching: a calibration is not more exact.

## For whoever changes something

- `src/ot2/`: `lab.py` puts all together. `machine.py` is the robot's body, `robot.py` its network answers, `world.py` the true deck,
  `clearance.py` the check, `show.py` the picture. The run panel, the look and the reports are those of the other lab (`src/cell/screen`, `src/plr_look`,
  `src/plr_collisions`).
- After a 3D model has changed: `.venv-cell\Scripts\python -m src.ot2.shapes` (needs Node.js), so that the check knows the new shape. A test reminds you.
- Tests: `.venv-cell\Scripts\python -m pytest tests_cell\test_ot2_lab.py` (also `_run` and `_clearance`).
