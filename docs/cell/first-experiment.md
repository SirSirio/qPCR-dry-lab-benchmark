# Your first experiment

You read a real experiment line by line, see what happens below it, and then change it yourself. Install and options: [README.md](README.md). Why it is built this way: [the design](../plans/13-cell-workcell-design.md).

## First, watch one

```powershell
.venv-cell\Scripts\python -m src.cell run tour --simulated --viewer
```

PyLabRobot's 3D viewer opens. Press **Play**. At the left is the list of all steps; click a step, and you see its line in the file. The file is
[tour.py](../../src/cell/experiments/tour.py). Below the picture is a menu: **Follow the plate**, or go to a machine.

## Three words

| Word | Meaning |
|---|---|
| **Experiment** | a short Python file. It says **what** happens: "bring plate P1 to the centrifuge" |
| **Driver** | the part of PyLabRobot that knows the language of one machine. It turns "open the door" into the text `open 1` |
| **Mock server** | a program that takes the place of a machine. It reads the same text and answers like the machine, after the same kind of waiting |

```text
experiment  ->  lab.move  ->  driver  ->  text  ->  mock server
 your file      our code     PyLabRobot   "open 1"   instead of the real centrifuge
```

The driver is the original one, not changed. It does not know that no real machine is there.

In the viewer you do not see these texts: with `--simulated`, PyLabRobot's own simulators take the place of the driver and the mock server. The
experiment file is the same for both.

## `spin_rounds.py`, line by line

The file is [src/cell/experiments/spin_rounds.py](../../src/cell/experiments/spin_rounds.py):

```python
"""Four plates go to the centrifuge three times: now, after 8 hours and after 16 hours.

The centrifuge has two buckets, so the plates go in pairs. After each spin they go back to the incubator,
because no plate may stay outside for more than 30 minutes.
"""

from src.cell.control.lab import Lab

HOUR = 3600     # lab time is counted in seconds

PLATES = {"P1": "incubator", "P2": "incubator", "P3": "incubator", "P4": "incubator"}


async def main(lab: Lab) -> None:
    for hour in (0, 8, 16):
        await lab.sleep_until(hour * HOUR)
        await spin_pair(lab, "P1", "P2")
        await spin_pair(lab, "P3", "P4")


async def spin_pair(lab: Lab, a: str, b: str) -> None:
    """Two plates go to the centrifuge and back."""
    await lab.together(lab.move(a, "centrifuge.bucket1"), lab.move(b, "centrifuge.bucket2"))
    await lab.centrifuge.spin(g=300, duration=300)
    await lab.together(lab.move(a, "incubator"), lab.move(b, "incubator"))
```

| Line | What it means |
|---|---|
| `"""Four plates ..."""` | A text for people. Its first line is what `list` shows |
| `from ... import Lab` | Only the name of the type, so that your editor can help you when you type `lab.` |
| `HOUR = 3600` | Lab time is in seconds, counted from switching the lab on. The machines need about 50 s to start, then the first plate moves |
| `PLATES = {...}` | Every plate, and where it stands at the start. Write it out like this, without calculations: it is read before the file runs |
| `async def main(lab)` | Here the experiment begins. `async` means: this function can wait while machines work |
| `for hour in (0, 8, 16):` | Do the block below three times |
| `await lab.sleep_until(...)` | Wait until this lab time. To wait a certain time, for example ten minutes: `await lab.sleep(10 * 60)`. `await` means: go on only when this is done |
| `await spin_pair(...)` | Run the function below with these two plates. The second pair starts when the first is back |
| `lab.together(...)` | Do both moves side by side. The lab decides who goes first, because there is only one arm |
| `lab.move(a, "centrifuge.bucket1")` | Bring the plate to this place. You never write a coordinate |
| `lab.centrifuge.spin(g=300, duration=300)` | 300 g for 300 s at full speed. Speeding up and braking take about 140 s more |

## What happens below one line

`await lab.move("P1", "centrifuge.bucket1")` does this:

1. **Check.** Does the plate exist? Does the place exist? Can the arm reach it?
2. **Reserve** all places on the way, so that no other plate takes them.
3. The centrifuge turns bucket 1 to the door and opens it. The incubator puts the plate on its shelf outside.
4. The arm carries the plate. It puts it down once on a **turning place** and takes it by its other sides, because the incubator and the
   centrifuge need the plate held differently.

Before and after every act the program writes a line into its diary, the **journal**. `t` is the lab time in seconds, `in_hand` means "the arm holds it":

```text
{"n": 3, "t": 48.2, "kind": "planned", "plate": "P1", "from": "incubator.slot1", "to": "incubator"}
{"n": 4, "t": 60.3, "kind": "placed", "plate": "P1", "at": "incubator"}
{"n": 5, "t": 60.3, "kind": "planned", "plate": "P1", "from": "incubator", "to": "arm"}
{"n": 6, "t": 66.4, "kind": "in_hand", "plate": "P1", "from": "incubator"}
{"n": 7, "t": 69.0, "kind": "planned", "plate": "P1", "from": "arm", "to": "turn.middle"}
{"n": 8, "t": 75.2, "kind": "placed", "plate": "P1", "at": "turn.middle"}
...
{"n": 12, "t": 88.6, "kind": "placed", "plate": "P1", "at": "centrifuge.bucket1"}
```

*Source: `journal.jsonl` of a real run with one pair and one round; `t` is rounded.*

Without `--simulated`, the following text went over the wire during this move. `>` is the driver, `<` is the machine:

```text
centrifuge  > open 1                       turn bucket 1 to the door and open it
            < ACK! open 1 4                "I heard you." 4 is the number of the command
            < OK! open 1 4                 "Done."

incubator   > mv:st 0001                   bring the plate from slot 1 to the shelf outside
            < ok 01                        accepted, not done yet
            > ch:bs                        "How are you?" The driver asks this again and again
            < bs 01                        busy
            ...
            < bs 82                        ready, and a plate stands on the shelf

arm         ...
            > GraspPlate 69.5 50.0 10.0    close the jaws, until something is between them
            < 0 -1                         0 = no error, -1 = "I hold a plate"
            ...
            > moveJ 1 1091.48 -48.467 41.325 277.142 85.5 80.0
            < 0                            1 = speed profile; then height, shoulder, elbow, wrist, jaws, rail
            ...
            > ReleasePlate 91.5 50.0       open the jaws: the plate stands on the turning place
            < 0
```

*Source: `program.log` of the same run. The remarks on the right are ours. Times, ports and many lines are left out: the arm alone got about 360
commands for this trip, and two of three were only the questions `state` and `wherej` ("Are you still moving?", "Where are you?").*

**Which answers are real?** Every answer has a label in the source code of the mock (`src/cell/mocks/`):

| Answer above | Label | Meaning |
|---|---|---|
| `ACK! ...`, `OK! ...` | recorded | this form was seen on a real machine, says the author of PyLabRobot |
| `0 -1` after `GraspPlate` | recorded | seen on a real arm |
| `ok 01`, `bs 82` | manual | printed in the maker's manual |
| `0` after `moveJ` and `ReleasePlate` | inferred | our conclusion from PyLabRobot's code |
| texts with `SIM-UNVERIFIED` (none in this run) | invented | our guess. Nobody has published the real text |

**See it yourself.** Put these two lines at the top of your own experiment, below the first text. Then `program.log` holds every line on the wire:

```python
import logging
logging.getLogger("pylabrobot").setLevel(5)
```

It is easier on our older 3D page, which opens if you leave out `--simulated --viewer`: click a machine, and you see its last messages.

## Five small tasks

Work on your own copy. The real file stays as it is. Each task goes on with the file from the task before.

```powershell
mkdir my_experiments
Copy-Item src\cell\experiments\spin_rounds.py my_experiments\my_spin.py
```

Run it after every change. The first command shows it in the viewer, the second is quick and shows only the table:

```powershell
.venv-cell\Scripts\python -m src.cell run my_experiments\my_spin.py --simulated --viewer
.venv-cell\Scripts\python -m src.cell run my_experiments\my_spin.py --no-page --speed 200
```

At the end the program prints a table. To look into the journal of the newest run:

```powershell
$run = (Get-ChildItem runs\cell | Sort-Object CreationTime | Select-Object -Last 1).FullName
Select-String '"spin"|"spun"' "$run\journal.jsonl" | ForEach-Object Line
```

| | Task | What to change | How to check |
|---|---|---|---|
| 1 | Spin for 10 minutes | `duration=300` becomes `duration=600`. Keep it for the next tasks | Table: `longest time outside` is about 14.3 min; before it was 9.3. Journal: `"duration": 600`, and about 739 s between `spin` and `spun`. Takes about 3 minutes |
| 2 | Only one pair, only once | Take P3 and P4 out of `PLATES`. In `main`, keep only `await spin_pair(lab, "P1", "P2")`, without the `for` | Table: two plates, `2` moves each. Takes about 40 seconds |
| 3 | The same pair again, two hours after the start | Add two lines at the end of `main`: `await lab.sleep_until(2 * HOUR)` and once more `await spin_pair(...)` | Table: `4` moves. Journal: the second `spin` has a `t` a little above 7200. The lab jumps over the waiting time, so the run takes about 75 seconds |
| 4 | P2 lives in the cold store | In `PLATES`, P2 gets `"cold"`. In the last line of `spin_pair`, write `lab.move(b, "cold")` | Table: P2 is at `cold.slot1`, P1 at `incubator.slot1` |
| 5 | A new file, `my_experiments\to_tecan.py`: P1 goes to the Tecan reader, is measured, and comes back | Write it yourself. You need `PLATES`, `main`, two times `lab.move`, and `lab.tecan.measure("P1")`. The solution is at the end of this page | Table: P1 is at `incubator.slot1`, `2` moves, about 2.2 min outside. Journal: search for `tecan.inside`. In the viewer, the tray goes in with the plate |

In task 4, try what happens if you change only `PLATES`: P2 comes from the cold store, but ends at `incubator.slot2`.
For more examples, read [tour.py](../../src/cell/experiments/tour.py): one plate visits all machines. A second one goes along to the centrifuge, as a counterweight.
And [sample_and_read.py](../../src/cell/experiments/sample_and_read.py) shows how to pipette, with `lab.robot.pipette`: 50 microlitres from every well of one plate into a new one.

## Common mistakes

Each of these was tried with the solution below. The paths are shortened.

**A wrong place name** (`"tecna"`). Nothing moves. The message shows all names you can use:

```text
The experiment has a mistake: P1 cannot go to tecna: there is no place 'tecna'. Did you mean 'tecan'? Known places: incubator, cold, centrifuge.bucket1, ...
  File "...\my_experiments\to_tecan.py", line 9: await lab.move("P1", "tecna")
```

**A plate that is not in `PLATES`:**

```text
The experiment has a mistake: there is no plate 'P2'. Plates: P1
  File "...\my_experiments\to_tecan.py", line 9: await lab.move("P2", "tecan")
```

**A missing `await`.** Python then only prepares the step and never does it. Here it was missing in line 9, so the next line finds no plate:

```text
The experiment has a mistake: plate P1 must be at tecan, but it is at incubator.slot1
  File "...\my_experiments\to_tecan.py", line 10: await lab.tecan.measure("P1")
This step was never done. Is `await` missing?
  File "...\my_experiments\to_tecan.py", line 9: lab.move("P1", "tecan")
```

**`asyncio.gather` instead of `lab.together`.** Other Python courses use `asyncio.gather` for things side by side. Here, use `lab.together`: only then the lab clock can jump over a long wait.

**Wrong spaces at the start of a line.** Python says `unindent does not match any outer indentation level`. Look at the line it names: it must start with the same number of spaces as the line above it.

**What does not stop the run.** You read these two only at the end:

- One plate alone in the centrifuge: `Remark: The centrifuge is out of balance: only P1 is in it.` A real one would shake, or stop. Always put in two plates. The
  program counts only the plates; it does not know their weight. The viewer says it at the step, too.
- A plate that was outside for more than 30 minutes. The table marks it: `64.3 min, over 30`.

## Solution of task 5

Try it yourself first.

<details>
<summary>Show the solution</summary>

```python
"""P1 goes to the Tecan, is measured there, and comes back."""

from src.cell.control.lab import Lab

PLATES = {"P1": "incubator"}


async def main(lab: Lab) -> None:
    await lab.move("P1", "tecan")
    await lab.tecan.measure("P1")
    await lab.move("P1", "incubator")
```

</details>
