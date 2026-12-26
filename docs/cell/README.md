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

```powershell
.venv-cell\Scripts\python -m src.cell list
.venv-cell\Scripts\python -m src.cell run tour
.venv-cell\Scripts\python -m src.cell run spin_rounds --no-page --speed 200
.venv-cell\Scripts\python -m src.cell run my_experiments\my_spin.py       # your own file
```

`list` shows the experiments. `run` opens the 3D page in your browser and waits until you press **Start** there.

| Option | Meaning |
|---|---|
| `--no-page` | no 3D page; the run starts at once |
| `--speed 200` | lab time runs up to 200 times faster than real time. From 1 to 200, normally 20 |
| `--room f` | the other version of the room. Normally `g` |
| `--simulated` | without mock servers, see below |

**How long it takes.** `spin_rounds` lasts 16 hours in the lab. For you it is about 5 minutes at speed 20, and about 2.5 minutes at 200. It
is not ten times faster, because the driver of the arm waits a little at every move, in real time. Hours without work are jumped over.

**The simulated version.** `--simulated` starts no mock servers: PyLabRobot's own simulators play the machines.
It is faster (`spin_rounds` at speed 200: about 35 seconds), so it is good for trying out a new experiment.
But the machines never fail in it, and it cannot show their messages. The arm stops if it would hit something: see
[collision reports](../plr-collisions.md). With `--viewer` it also opens PyLabRobot's own 3D picture.

```powershell
.venv-cell\Scripts\python -m src.cell run spin_rounds --simulated --no-page --speed 200
```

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
| `$env:LOCALAPPDATA\cell-lab\DATE-TIME-NAME` | the private logs: one file for each machine (in the folder `private`), and `world.jsonl`: where the plates really were |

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
