# The OT-2 lab: your gel protocol, seen at work

A virtual lab with one machine, the Opentrons OT-2, and your printed parts on its deck. The protocol is your own one, written in PyLabRobot
(`src/ot2/protocol`, with notes in `NOTES.md` there). No real robot is connected, and none can be reached from here.

This lab lives on its own branch, `30-ot2-lab`, in a folder of its own inside the repository, `.claude\worktrees\30-ot2-lab`. It is not merged into the main lab yet.

## Start

Open Windows PowerShell in the main folder of the repository (`27. PCR Agent Lab`). In the Explorer: click the folder with the right mouse button, then
**Open in Terminal**. Type this one line:

```powershell
.claude\worktrees\30-ot2-lab\gel.cmd
```

A page opens in your browser: **Prepare a gel run**.

1. Choose: how many strips, how much, with loading buffer or not, which ladders. The page shows which sample goes into which well.
2. Put on the deck what the list says. The page knows which tips were used in the runs before. After you have put in a new rack, press **New rack**.
3. Press **Start**. The robot first tries the run out in no time. If it would touch something, or draw air, the page says so and nothing starts. Otherwise the
   3D lab opens in the same tab after about six seconds, and the robot begins by itself.
4. **New gel run** in the 3D lab leads back to the page. In the middle of a run it asks first; then that run is over, and the tips that it took stay used.

In the 3D lab of such a run each strip has the colour of the page: as a ring around its tubes (a mark of ours) and in the wells. The small **gel map** in
the corner fills as the robot works; a click on its name folds it. **More** shows the tools of PyLabRobot's viewer.

After a stop the page says what is in the gel for sure and what is not. When the program was ended and starts again, it has the same address: a page that is
still open goes on.

You can close the browser: the run goes on, and the address in the terminal leads back to it. **Ctrl-C** in the terminal ends the program and the run.
This is the better protocol (`src/ot2/gels`): the samples lie in the gel in the order of the numbers on your racks.

**Your original**, copied faithfully, with **Play** and without the page. Choices of the protocol stand behind it:

```powershell
.claude\worktrees\30-ot2-lab\gel.cmd original
.claude\worktrees\30-ot2-lab\gel.cmd original --strips 12
.claude\worktrees\30-ot2-lab\gel.cmd original --strips 3 --no-loading-buffer
.claude\worktrees\30-ot2-lab\gel.cmd original --help                    # all choices
```

It first tries the protocol out, too. After six to eight seconds PyLabRobot's 3D viewer opens in your browser. Press **Play**. What the protocol prints
comes in the terminal while the robot works.

Without a picture, only text: steps, collisions, and what is where at the end. For this go into the folder of the lab first:

```powershell
cd .claude\worktrees\30-ot2-lab
..\..\..\.venv-cell\Scripts\python -m src.ot2 run gel
..\..\..\.venv-cell\Scripts\python -m src.ot2 run gel --details    # the same, with the numbers of all light touches
..\..\..\.venv-cell\Scripts\python -m src.ot2 run gels --strips 6   # the better protocol
cd ..\..\..
```

"No module named src.ot2" means: you are in another folder.

The choices are those of your original, with the same limits. Three have shorter names: `--strips`, `--loading-buffer`, `--volume`.

For scripts, the program ends with 0 (all well), 1 (the protocol stopped), 2 (a choice that does not exist), 3 (a collision) or 4 (the robot did everything,
but something went wrong, for example a tip drew air).

## The viewer

| Where | What |
|---|---|
| top bar | **Play / Pause** (Space, also in the middle of a move), **Step** (right arrow), the speed, the step that runs with its small command, the lab time |
| list at the left | every step. Click one: its times, its **small commands** (folded), and **Run to here**. Before you press Play it already shows where something will go wrong |
| below the list | what is in the tips now |
| above the list, at the end | **What is where now**: each lane, strip and tube, with how much is in it |
| buttons below | **Front** (the first view), **Like your film**, **From above**, **Whole machine**, **See-through** (only when you press it) |
| menu beside them | **Follow the pipette**: from near, inside the frame. When only one tip hangs on it, the camera goes round to the side, or the pipette would hide it. Or go to the gels, the samples, the tips, the trash |
| anything in the picture | click it: what it is, and what is in it now |

- **Auto** speed: moves 1.5 times as fast as in reality, the plunger 5 times. A number is always so many times real time.
- The camera only stands where a person could look from. Nothing is cut open. If something is in the way, turn the picture.
- One sees a sample through the gel, as in the real one. That it is so dark is our choice, so that each lane is seen. So are the colours in the tubes.
- At the end of the run the camera goes to the loaded gels. After a collision it goes near the place.
- After the end, **Run again** starts the same once more, with the files as they are then.

## What is real, and what is not

| | |
|---|---|
| The commands | PyLabRobot's own driver, unchanged. Only its connection leads to a simulated robot (`robot.py`) and not to a network |
| Tips, liquids, places | There are two decks: what the program believes, and what is really there. The picture shows the second one. A nozzle takes the tip that stands under it, and a tip draws from the tube that it is in, but only down to its own end: above the level it draws air. So a wrong place in the program goes wrong here, too, and the page says so: a wrong lane, a tip over the liquid, liquid that is lost, a well that runs over |
| Ways | as Opentrons plans them: up, across in x and y together, down. After taking tips the pipette goes to its very top |
| Speeds | Opentrons' published numbers, each with its source in `src/ot2/speeds.py`. **Estimates:** homing upwards, and the short rests at the switches and between two moves |
| What the robot refuses | drawing more than 20 µL, giving more than is there, no tip, places out of reach, not homed: with Opentrons' names for the errors |
| Collisions | the drawn shapes themselves are compared, along each whole way, before it begins: nozzles with and without tips, pipette and ejector against all that stands on the deck. The pipette stops before a contact, and the page says what, where and at which step |

## What the check says about your protocol

**No collision**, with 6 and with 12 strips, with and without loading buffer. Some things touch **lightly** ("Done, light touch", in green: a click on the
step tells what, and its numbers are folded there). This is so by our drawings; nobody has measured it. If your real robot does it without trouble, then either it touches there and gives way, or a
drawing is not exact. A look at the real robot would tell:

| What | Numbers | Why |
|---|---|---|
| The tips slide down the walls of the strips | up to 1.7 mm beside the middle of the tube, more from rack to rack | the x of the strips in the protocol is a grid of 31.35 mm, and the printed racks stand 31.94 mm apart. The tip slides down the cone to the middle |
| Tips press on the floor of the tubes | up to 0.9 mm below the drawn floor | the thickness of the plastic is an estimate, or the tip really presses on it |
| Front nozzles at the buffer tube | nozzle 8 passes the rim of the ladder 2 tube, nozzle 5 that of ladder 1 | they hang 7 and 8 mm beside the middle of those tubes; the rim is drawn 6.4 mm wide to each side. **Worth a look at the real robot** |
| Housing and ejector on the open lids of the tubes | less than 2 mm | a lid gives way |
| Single tips | nothing | they hang on the back nozzle; for a ladder at the left end of a gel on the 4th one. On the front one the housing would stand in the tip rack of slot 10 (a test shows it) |

Something else is orange or red: "Something goes wrong here" (it draws air, goes to another lane) or a collision, at which the pipette stops.

The parts stand where your drawings have them. They are not moved to the points of the protocol, so in the picture a tip can stand a little beside the
middle of its tube.

**Not real:**
- How full your tubes are at the start: 10 µL of sample in each tube, 1000 µL of buffer and 500 µL of each ladder. These are our choices.
- How deep a tip must be in the liquid: a tip that ends up to 0.3 mm over the level still draws (liquid clings to it). An estimate.
- A gel well holds 11 µL, as it is drawn. More than that runs over, and the page says so. How much yours really holds, you know better.
- The P300 on the right mount is only there because it hangs on your robot. The protocol does not use it.
- Colours: the buffer is blue as in your film. Samples and ladders have colours of our choice, or nobody would see which is which.
- Mixing is perfect at once, and nothing drips, sticks or sinks. A gel well shows how much is in it, not whether it would swim out.
- The door is open the whole time, as in your film. The simulated robot does not mind; a real one can be told to refuse that.
- The collision check looks from above. It does not see how near a tip is to the side wall of a tube, and nothing under a roof. The bridge with the
  pipette against the frame is not checked, only whether the place is in reach.
- A contact of up to 0.5 mm counts as touching: a calibration is not more exact.

## For whoever changes something

- `src/ot2/`: `lab.py` puts all together, `run.py` shows it. `gel.py` and `gels/in_lab.py` tell the lab what it must know about the two protocols.
  `machine.py` is the robot's body, `robot.py` its network answers, `world.py` the true deck, `beliefs.py` what the program thinks. `clearance.py` is the
  check, with the shapes from `heights.py` and the sentences from `remarks.py`. `report.py` is what is where, `show.py` the picture, `panel.py` what the
  buttons in the 3D lab do. The run panel, the look and the reports are those of the other lab (`src/cell/screen`, `src/plr_look`, `src/plr_collisions`).
- `src/ot2/desk/`: the page that prepares a run, and its server. `src/ot2/gels/`: the better protocol, its plan and the memory of the tips.
  What is remembered stands in `runs/ot2`: `tips.json` and `last.json`.
- After a 3D model has changed: `..\..\..\.venv-cell\Scripts\python -m src.ot2.shapes` (needs Node.js), so that the check knows the new shape. A test reminds you.
- Tests: `..\..\..\.venv-cell\Scripts\python -m pytest tests_cell\test_ot2_lab.py` (also `_run`, `_clearance` and `_wrong_places`).
