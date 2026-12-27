# The automated lab: a digital model

A lab of eleven machines that exists only as programs. You write an experiment as a short Python file. The computer runs it, and a
3D page shows it. "Digital model" means: no real machine is connected.

- To learn how an experiment works: [first-experiment.md](first-experiment.md)
- Why it is built this way: [the design](../plans/13-cell-workcell-design.md)

All commands are for Windows PowerShell. Start them in the main folder of the repository.

## Install (once)

You need Python 3.10 and Git.

```powershell
py -3.10 -m venv .venv-cell
.venv-cell\Scripts\python -m pip install -r requirements-cell.txt
```

## Run

Start with this one:

```powershell
.venv-cell\Scripts\python -m src.cell run tour --simulated --viewer
```

The lab opens in your browser, in PyLabRobot's own 3D viewer. When the picture is ready, press **Play**. One plate visits all machines; that takes
about 3 minutes. Ctrl-C in the terminal ends the program.

Other commands:

```powershell
.venv-cell\Scripts\python -m src.cell list                                              # all experiments
.venv-cell\Scripts\python -m src.cell run my_experiments\my_spin.py --simulated --viewer   # your own file
.venv-cell\Scripts\python -m src.cell run spin_rounds --simulated --no-page --speed 200    # quick, without a picture
```

| Option | Meaning |
|---|---|
| `--simulated` | PyLabRobot's own simulators play the machines. Without it: mock servers, see below |
| `--viewer` | PyLabRobot's 3D viewer. Only together with `--simulated` |
| `--no-page` | no picture at all; the run starts at once |
| `--speed 20` | how fast lab time runs, see below. From 1 to 200 times real time, normally 20; with `--viewer` normally `auto` |
| `--room f` | the other version of the room. Normally `g` |

## Two versions

| | `--simulated` | without it |
|---|---|---|
| Who plays the machines | PyLabRobot's simulators, all in one program | a **mock server** for each machine: it speaks the machine's own language |
| Good for | watching, and trying out a new experiment | seeing the messages that go over the wire |
| Picture | our 3D models in PyLabRobot's viewer | an older page of ours, with simpler drawings. Press **Start** there |
| Collisions | the arm stops before it hits something: [collision reports](../plr-collisions.md) | are not checked |

After a collision the run is over, and with `--simulated` a machine never fails: faults, and what a person does after them, are the next part of this project.

## Speed

- **Auto** (normal in the viewer): slowly while the arm or a machine moves, about 2 to 3 times real time, so that you can follow it. Long waits, such as a spin or a
  photo, pass quickly. You choose another speed in the top bar at any time.
- **A number:** always so many times real time, if the computer can follow. It cannot always: the arm's program needs a moment for every move. So with 20 the
  arm really runs at about 6, and with 200 at about 7. The top bar then says, for example, "really 6×". A machine that works alone does run at 20 or 200.
- Hours in which nobody works are jumped over, at every speed.
- The speed changes only how long you wait. How long something takes in the lab stays the same.

`spin_rounds` lasts 16 hours in the lab. In the viewer with Auto it takes about 8 minutes. With `--simulated --no-page --speed 200` it takes about a minute; with mock servers about 5 minutes at 20,
and about 2.5 minutes at 200.

## The viewer

| Where | What |
|---|---|
| top bar | **Play / Pause** (Space), **Step** (right arrow), the speed, the step that runs, the lab time |
| buttons below the picture | **Whole lab** shows everything. **Top** looks from above. **Front wall** and **Back wall** look straight at one row of machines |
| menu beside them | what the camera shall follow, or a machine to go to. **Pipetting robot** shows the tips, the plates and the eight channels from near. Besides the eleven machines it has the cooler that belongs to the cold store |
| button with the list, at the left | opens and closes the list **Workflow**: every step of the experiment, and whether it is done |
| a step in the list | click it for its line in your file and its times. **Run to here** at a later step: the lab goes on and stops before it |
| above the list | why the run failed, with the line of your file |
| a machine in the picture | click it: what it is, what it does now, which plates are in it, and what you can write in an experiment |
| button **See-through** | turns housings, racks and shelves into glass; the arm, the plates and what moves in the machines stay solid. Following switches it on, and off again at the end. If you switch it off, it stays off |
| a plate in the picture | click it: where it is, and for how long it was outside. **Follow** lets the camera go along with it |
| button with the tree, at the right | opens and closes PyLabRobot's **Facility Tree**, a list of all things in the room. It is closed at the start, so the picture is wider |
| a step with a yellow sign | it was done, but there is a remark: the arm came very close to something, the centrifuge was out of balance, or a plate stood turned on the pipetting robot. Click the step to read it |

- **What you see:** every machine as a 3D model of ours at its place, and the pipetting robot and the arm as PyLabRobot draws them. The machines move while they
  work, in the time that the program knows: the shovel of an incubator, the tray of a reader, the block of the sealer, the pipetting robot's own
  gripper. Where a machine stands follows from its model: `src/cell/rooms/machines.py`.
- **One row of machines:** the arm rides between two rows. **Front wall** shows one of them, **Back wall** the other. The row that would stand in the way
  is not shown, and a line at the top of the picture says so. The arm and its rail are always there. So is the plate stacker, because it stands at the end
  of the rail. **Whole lab**, or any other view, brings everything back.
- **Follow:** the camera goes along, and you need not move the picture yourself.
  - **Follow P1** stays with this one plate, also when others move and when it rests in a machine. The plate is violet as long as you follow it. New
    plates come into the menu when the stacker hands them out.
  - **Follow the arm** goes along the rail with the arm. Its hand is always in the picture.
  - **Follow the plate** goes along with whichever plate moves.
  - **See-through** goes on by itself: so you see the plate and the moving parts also inside a machine.
  - What is still solid and stands in the way is cut open in a round window. The arm that carries the plate is never cut.
  - From far away, the camera first goes near, once. After that your angle and your zoom stay. You can turn and zoom at any time. If you push the picture aside, the camera comes back after 1.5 seconds.
  - First press **Front wall** or **Back wall** and then follow: the camera only slides along that wall.
  - To end it, choose the first entry of the menu, or any other view.
- **Pipetting:** try `sample_and_read`, and choose **Pipetting robot** in the menu below the picture. The eight channels fetch tips, draw, give, and throw the tips away, at the places of the commands in your file.
  With Auto you see the first column slowly, and the other eleven about 12 times as fast as in real life. A well gets a colour when liquid is put in: the more, the stronger.
  Bright white wells are empty. To write such steps yourself, start from [sample_and_read.py](../../src/cell/experiments/sample_and_read.py).
  - **Real here:** the places, the order, the tips that are missing in the rack afterwards, and the 320 seconds for a whole plate.
  - **Our choice:** how a command divides its time between moving and pipetting.
  - **Not there:** what was in a well before the program began. So the wells of P1 and the trough look empty. Tips never run out: a used place in a rack simply
    gives a new one. And nothing checks whether the channels could hit something.
- **A plate can stand turned.** The arm turns some plates by 180 degrees on their way; it depends on the turning place. On the pipetting robot, A1 in your file would then be H12 of
  the plate. The step gets a remark if that happens. A real lab has the same problem, and mock servers do not show it.
- **Trays that stand out** are no mistake: a reader, the sealer or the capper that waits for a plate has its tray outside. It goes in for the work and comes out
  again. The real machines can wait like that too; that a reader shuts its tray in between, against dust and light, is not in our program.
- **Pause** stops everything at once, also in the middle of a move. **Step** and **Run to here** stop only between two steps.
- A step is one call in your file, such as `lab.move(...)`. With `lab.together` several run at the same time: then **Step** begins one of them, and
  also ends when that one has to wait for another.
- **Run again** appears after the end. It starts the same command with your file as it is now, so you can change the file first. The page stays the same, and so does the speed that you have chosen.
- Going back is not possible, and there is no Stop. Ctrl-C in the terminal ends the run.
- **The list is made before the run:** your file is tried out once, without machines and in no time. This has no effect on the run: it happens in a program
  and in a folder of its own. Only what you write to a file with its *full* path, or send to the internet, happens twice. To prevent that:
  `if not lab.rehearsal: ...`. If this takes longer than 3 seconds, the steps appear as they happen.
- Numbers in the list can change when a step begins, for example a time that you work out from `lab.now()`. The list then shows the real one.
- Never use `time.sleep` in an experiment: it stops the whole lab, and the page says "No answer". Use `await lab.sleep(...)`.

The terminal prints the address of the viewer, for a tab that you have closed, or for a second one. Copy it from there, not from the browser: the address in the browser lacks its key.
To keep the browser closed and only get the addresses, for example for tests: `$env:CELL_LAB_NO_BROWSER = "1"` before the command.

## Stop

Press **Ctrl-C** in the terminal. This stops all programs of the run. With the page you also need it at the end, because the page stays open.

`$LASTEXITCODE` then shows the exit code, a number that says how the run ended:

| Code | Meaning |
|---|---|
| 0 | the experiment ran to its end |
| 1 | a machine failed, or the lab did not start |
| 2 | a mistake in the experiment or in the command |
| 3 | only with `--simulated`: the arm has stopped before a collision |
| 130 | stopped with Ctrl-C. A run with the page always ends like this |

## Where the files are

Every run makes two new folders and prints their names.

| Folder | What is in it |
|---|---|
| `runs\cell\DATE-TIME-NAME` (with `-simulated` at the end for that version) | `journal.jsonl`: every step, as the program believes it. `program.log`: remarks of PyLabRobot and Python. `collisions.jsonl`: only if the simulated arm hit something or came very close |
| `$env:LOCALAPPDATA\cell-lab\DATE-TIME-NAME` | the private logs, in the folder `private`. With mock servers: one file for each machine, and `world.jsonl`: where the plates really were. With `--simulated`: only the log of the clock |

## What is real here, and what is not

| Machine | Played by |
|---|---|
| Centrifuge, incubator, cold store, robot arm on its rail | a **mock server**: a program that answers in the machine's own language. The real PyLabRobot driver talks to it |
| Pipetting robot, picture reader, Tecan reader, sealer, capper, freezer, stacker | a **stand-in**: it takes time and moves plates. No machine language, no measured values |

- **Estimates:** most times (doors, homing, speeding up and braking), the arm's acceleration on the rail, and the places of the machines in the room. Every
  time has a label with its source, in `src/cell/times/` and `src/cell/control/standins.json`.
- **A rule of ours, not of biology:** a plate may be outside for 30 minutes. The run does not stop if it takes longer, but the table at the end marks the
  plate with "over 30". In the freezer the time goes on.
- **Compare times outside only at the same speed and in the same version.** The lower the speed, the closer to a real lab.
- **Not built yet:** faults, the hidden mode (you find out what went wrong), and an AI that runs the lab.

## Tests

```powershell
.venv-cell\Scripts\python tests_cell\run_all.py            # all, many side by side: a little over 1 minute
.venv-cell\Scripts\python tests_cell\run_all.py --slow     # the long experiments: about 4 minutes
.venv-cell\Scripts\python -m pytest tests_cell\test_lab.py  # one file
```
