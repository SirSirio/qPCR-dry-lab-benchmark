"""Runs one experiment in the lab: connect, wait for Start, run, print the table.

`python -m src.cell run ...` starts this as a process of its own. It is told only how to reach the machines
and the clock, like the control program of a real lab:

    python -m src.cell.workflow.run spin_rounds --room g --speed 20 --folder runs/cell/1 [--no-page]
                                                                                        [--simulated [--viewer]]
    and on standard input: {"addresses": {"arm": "127.0.0.1:5701", ...}, "clock_port": 5700}

Lab time counts from the moment the lab is switched on. The machines need the first seconds of it to start,
then the experiment begins. So `lab.sleep_until(8 * HOUR)` means: 8 hours after the lab was switched on. The
journal, the page and the experiment all use this one time.

With --simulated the addresses are empty: PyLabRobot's own simulators play all machines in this program.

The exit code: 0 all done, 1 a machine failed, 2 a mistake in the experiment, 3 the simulated arm stopped before a
collision, 130 stopped by Ctrl-C.
"""

import argparse
import asyncio
import gc
import linecache
import logging
import os
import pathlib
import re
import signal
import sys
import traceback
import warnings

from ..clock.client import Clock
from ..control.arm import CollisionAhead
from ..control.journal import PlateList, read_journal
from ..control.lab import MINUTES_ALLOWED, Lab, NoSuchMachine
from ..control.places import Blocked
from ..net import read_secret
from .experiment import EXPERIMENTS, Experiment, place

DONE, MACHINE_FAILED, MISTAKE, COLLISION, STOPPED = 0, 1, 2, 3, 130
CELL = pathlib.Path(__file__).resolve().parents[1]
PYTHON = (sys.prefix, sys.base_prefix)      # Python itself and all installed packages
START_SPEED = 200       # nobody has to watch the machines while they start


class Workflow:
    def __init__(self, wanted: argparse.Namespace, secret: dict, clock: Clock):
        self.wanted, self.secret, self.clock = wanted, secret, clock
        self.experiment = Experiment.read(wanted.experiment)
        self.journal = pathlib.Path(wanted.folder) / "journal.jsonl"
        self.over = False                   # the experiment has ended, and the table is printed
        self.stop = asyncio.Event()         # the user pressed Ctrl-C
        self.never_done: list[tuple[str, int]] = []     # steps without `await`: file and line
        self.simulation = self.steps = None
        if wanted.simulated:
            from ..control.simulated import Simulation          # here: it loads many parts of PyLabRobot
            self.simulation = Simulation(self.journal.with_name("collisions.jsonl"), self.experiment.obstacles)

    async def run(self) -> int:
        """Everything in one task: the task that connects the lab must also run the experiment, see `Lab.connect`."""
        try:
            main = self.experiment.load()
        except Exception as error:
            print(own_lines(error, self.experiment.path))
            return MISTAKE
        if self.simulation:
            print(self.simulation.CANNOT_SHOW)
        await self.clock.set_speed(START_SPEED)
        await self.clock.resume()
        try:
            lab = await Lab.connect(self.wanted.room, self.secret["addresses"], self.secret["clock_port"],
                                    self.experiment.plates, self.journal,
                                    more_machines=self.simulation and self.simulation.machines)
        except Exception as error:
            print(f"The lab did not start: {_text(error)}")
            return COLLISION if isinstance(error, CollisionAhead) else MACHINE_FAILED
        try:
            await self.clock.pause()
            await self.clock.set_speed(self.wanted.speed)
            if self.wanted.no_page:
                await self.clock.resume()
                return (await self._experiment(main, lab))[0]
            return await self._with_page(main, lab)
        finally:
            await lab.close()

    async def _with_page(self, main, lab: Lab) -> int:
        from ..screen.server import PageServer, open_in_browser     # here: a run without the page does not need it
        page = await PageServer.start(lab, self.simulation.NOTE if self.simulation else "")
        viewer = None
        if self.wanted.viewer:
            from ..screen.lab_look import LAB_LOOK
            from ..screen.run_panel import LOOK, run_panel
            page.steps = self.steps = self.list_of_steps(lab)
            viewer = await self.simulation.open_viewer(LOOK, run_panel(page, self.steps), LAB_LOOK)
        try:
            if viewer:
                open_in_browser(viewer.url, "PyLabRobot's own viewer is at")        # with a play button of its own
                print(f"The lab is shown at {page.url}\nPress Play in the viewer, or Start on the page.")
            else:
                open_in_browser(page.url)           # prints the address, too
                print("Press Start on the page.")
            await page.wait_for_start()             # after it the clock runs, at the speed chosen on the page
            code, message = await self._experiment(main, lab)
            await page.status("finished" if code == DONE else "failed", message)
            print("The page stays open. Ctrl-C ends the program.")
            await self.stop.wait()
            return code
        finally:
            if viewer:
                await viewer.stop()
            await page.close()

    def list_of_steps(self, lab: Lab) -> "Steps":
        """For the run panel: all steps from a rehearsal; or none yet, and the list grows while the experiment runs."""
        from .rehearsal import RehearsalFailed, rehearse
        from .steps import STEP, Steps
        try:
            with warnings.catch_warnings():         # a forgotten `await` is explained when it happens in the run itself
                warnings.simplefilter("ignore")
                planned = rehearse(self.experiment, self.wanted.room)
                gc.collect()
            steps = Steps(lab, planned)
        except RehearsalFailed as error:
            steps = Steps(lab, note=f"The steps appear as they happen. There is no list before the run: {error}")
        watch = self.simulation.watch
        watch.step, watch.tell = STEP.get, lambda said: said["kind"] != "collision" and steps.problem(said["step"], said["text"])
        return steps

    async def _experiment(self, main, lab: Lab) -> tuple[int, str]:
        """Exit code, and what went wrong."""
        code, message = DONE, ""
        if self.steps:
            from .steps import StepLab
        try:
            await main(StepLab(lab, self.steps) if self.steps else lab)
        except Exception as error:
            code, message = explain(error, self.experiment.path, read_journal(self.journal))
        if self.steps:
            self.steps.finish()
        gc.collect()                        # Python notices a forgotten `await` when it throws the step away
        if self.never_done and code == DONE:
            code, message = MISTAKE, ("The experiment has a mistake: `await` is missing. Without `await`, Python only prepares "
                                      f"a step and never does it.\n{_step(*self.never_done[0])}")
        elif self.never_done and not re.search(re.escape(place(*self.never_done[0])) + r"\b", message):
            # Perhaps the error follows from it. In the same line it is the other way round: the error came before the `await`.
            message += f"\nThis step was never done. Is `await` missing?\n{_step(*self.never_done[0])}"
        elif code == DONE and (step := await unfinished_step()):
            code, message = MISTAKE, ("The experiment has a mistake: it ended before this step was finished. Wait for the step "
                                      f"with `await`, or do several at once with `await lab.together(...)`.\n{step}")
        if message:
            print(message)
        if self.simulation and (close := self.simulation.watch.close_calls()):
            print(close)
        await self.print_table()
        self.over = True
        return code, message

    def notice_forgotten_await(self) -> None:
        """Python only warns of it, in the middle of the output. Keep such a warning, with the line of the experiment."""
        show = warnings.showwarning

        def keep(message, category, *where):
            origin = re.search(r"was never awaited\n.*\n  File \"(.+)\", line (\d+)", str(message))
            if origin and _is_theirs(origin[1]):
                self.never_done.append((origin[1], int(origin[2])))
            else:
                show(message, category, *where)
        warnings.showwarning = keep
        warnings.filterwarnings("always", "coroutine .* was never awaited")
        sys.set_coroutine_origin_tracking_depth(1)      # Python then remembers the line where each step was prepared

    async def print_table(self, before: str = "") -> None:
        """`before` is printed together with it, so that a program that is killed has said both or nothing."""
        lines = read_journal(self.journal) if self.journal.exists() else []
        try:
            now = await self.clock.now()
        except ConnectionError:             # the clock is gone
            now = lines[-1]["t"] if lines else 0
        if before:
            print(before)
        if not lines:
            return                          # stopped before the lab was there
        print("\nWhere the plates are, as far as the program knows:")
        print(table(lines, now))


def explain(error: Exception, path: pathlib.Path, lines: list[dict]) -> tuple[int, str]:
    """Exit code and text for an error that ended the experiment. `path` is its file, `lines` the journal."""
    calls = traceback.extract_tb(error.__traceback__)
    last = max((k for k, call in enumerate(calls) if _same_file(call.filename, path)), default=0)
    if not any(pathlib.Path(call.filename).is_relative_to(CELL) for call in calls[last + 1:]):
        return MISTAKE, own_lines(error, path)      # Python stopped in the experiment itself, not in our lab
    where = _step(path, calls[last].lineno)
    plates = PlateList(lines)
    uncertain = [plate for plate in plates.names() if not plates.is_certain(plate)]
    if isinstance(error, (ValueError, TypeError, NoSuchMachine)) and not isinstance(error, Blocked) and not uncertain:
        return MISTAKE, f"The experiment has a mistake: {_text(error)}\n{where}"
    first = next((line["error"] for line in lines if line["kind"] == "error"), _text(error))
    hit = isinstance(error, CollisionAhead)
    text = [f"{first}\nThe arm has stopped before the contact. It stays there for the rest of this run." if hit else f"A machine failed: {first}"]
    if _text(error) != first:
        text.append(f"Because of that: {_text(error)}")
    text += [f"Not certain: {plate} is at {' or '.join(plates.places(plate))}. Somebody has to look." for plate in uncertain]
    text += [f"{plate} hangs in the jaws of the arm. Somebody has to take it out." for plate in plates.names() if plates.where(plate) == "arm"]
    if hit and error.what_to_do:
        text.append(error.what_to_do)
    return COLLISION if hit else MACHINE_FAILED, "\n".join([*text, where])


def own_lines(error: Exception, path: pathlib.Path) -> str:
    """Python's own report of an error, but only with the lines of the experiment."""
    calls = [call for call in traceback.extract_tb(error.__traceback__) if _same_file(call.filename, path)]
    text = "".join(traceback.format_list(calls) + traceback.format_exception_only(type(error), error))
    return f"The experiment has a mistake:\n{text}".rstrip()


def table(lines: list[dict], now: float) -> str:
    """Where every plate is, worked out from the journal. A stop at a turning place is a part of a move, not one more."""
    plates = PlateList(lines)
    rows = [("plate", "place", "longest time outside", "moves")]
    for plate in plates.names():
        moves = sum(line["kind"] == "in_hand" and line["plate"] == plate and not line["from"].startswith("turn.") for line in lines)
        minutes = plates.longest_outside(plate, now)
        late = f", over {MINUTES_ALLOWED}" if minutes > MINUTES_ALLOWED else ""
        rows.append((plate, plates.where(plate), f"{minutes:.1f} min{late}", str(moves)))
    widths = [max(map(len, column)) for column in zip(*rows)]
    return "\n".join("   ".join(text.ljust(width) for text, width in zip(row, widths)).rstrip() for row in rows)


async def unfinished_step() -> str:
    """The line of the experiment that made a task, for example with `asyncio.create_task`, that nobody waited for."""
    await asyncio.sleep(0)                  # a task that was cancelled may end first
    origins = [task.get_coro().cr_origin for task in asyncio.all_tasks() if hasattr(task.get_coro(), "cr_origin")]
    return next((_step(*origin[0][:2]) for origin in origins if origin and _is_theirs(origin[0][0])), "")


def _is_theirs(name: str) -> bool:
    """Is this file the experiment, or one of its helpers? Not a part of the lab or of Python."""
    path = pathlib.Path(name)
    return path.is_relative_to(EXPERIMENTS) or not any(path.is_relative_to(folder) for folder in (CELL, *PYTHON))


def _step(path, line: int) -> str:
    return f"{place(path, line)}: {linecache.getline(str(path), line).strip()}"


def _same_file(name: str, path: pathlib.Path) -> bool:
    return os.path.normcase(name) == os.path.normcase(path)


def _text(error: Exception) -> str:
    return str(error) or type(error).__name__


async def main(wanted: argparse.Namespace, secret: dict) -> int:
    # Remarks of PyLabRobot and Python go into a file: many of them are normal, and they would hide our own lines.
    logging.basicConfig(filename=pathlib.Path(wanted.folder) / "program.log", encoding="utf-8",
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("pylabrobot").propagate = True        # it keeps its remarks to itself otherwise, and prints them
    clock = await Clock.connect(secret["clock_port"], "workflow")
    workflow = Workflow(wanted, secret, clock)
    workflow.notice_forgotten_await()
    loop = asyncio.get_running_loop()
    # The supervisor turns Ctrl-C into this signal, and gives us 3 seconds.
    signal.signal(signal.SIGBREAK, lambda *_: loop.call_soon_threadsafe(workflow.stop.set))
    run, stopped = asyncio.create_task(workflow.run()), asyncio.create_task(workflow.stop.wait())
    await asyncio.wait({run, stopped}, return_when=asyncio.FIRST_COMPLETED)
    if run.done() or workflow.over:
        return await run
    await workflow.print_table("\nStopped by Ctrl-C.")
    sys.stdout.flush()
    os._exit(STOPPED)       # at once: a normal end would first wait until the arm has finished its move


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Runs one experiment. Use `python -m src.cell run` instead.")
    parser.add_argument("experiment")
    parser.add_argument("--room", required=True)
    parser.add_argument("--speed", type=float, required=True)
    parser.add_argument("--folder", required=True)
    parser.add_argument("--no-page", action="store_true")
    parser.add_argument("--simulated", action="store_true")
    parser.add_argument("--viewer", action="store_true")
    sys.exit(asyncio.run(main(parser.parse_args(), read_secret())))
