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
collision, 75 the player wants it once more (the starter does that), 130 stopped by Ctrl-C.
"""

import argparse
import asyncio
import gc
import json
import linecache
import logging
import os
import pathlib
import re
import signal
import sys
import traceback
import warnings
from urllib.parse import urlsplit

from ..clock.client import Clock
from ..control.arm import CollisionAhead
from ..control.journal import PlateList, read_journal
from ..control.lab import MINUTES_ALLOWED, Lab, NoSuchMachine
from ..control.places import Blocked
from ..net import read_secret
from .experiment import EXPERIMENTS, Experiment, ExperimentError, place

DONE, MACHINE_FAILED, MISTAKE, COLLISION, AGAIN, STOPPED = 0, 1, 2, 3, 75, 130
CELL = pathlib.Path(__file__).resolve().parents[1]
PYTHON = (sys.prefix, sys.base_prefix)      # Python itself and all installed packages
AGAIN_WITH = "again.json"
ONCE_MORE = "CELL_LAB_ONCE_MORE"        # environment variable: this run was started from the page of the one before
START_SPEED = 200       # nobody has to watch the machines while they start


class Workflow:
    def __init__(self, wanted: argparse.Namespace, secret: dict, clock: Clock):
        self.wanted, self.secret, self.clock = wanted, secret, clock
        self.experiment = Experiment.read(wanted.experiment)
        self.journal = pathlib.Path(wanted.folder) / "journal.jsonl"
        self.over = False                   # the experiment has ended, and the table is printed
        self.stop = asyncio.Event()         # the user pressed Ctrl-C
        self.never_done: list[tuple[str, int]] = []     # steps without `await`: file and line
        self.simulation = self.steps = self.rehearsal = None
        self.loop = asyncio.get_running_loop()
        self.viewer_port = 0
        self.again = asyncio.Event()        # the player pressed "Run again"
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
        if self.wanted.viewer:
            from .rehearsal import Rehearsal
            self.rehearsal = Rehearsal(self.experiment, self.wanted.room)       # it loads PyLabRobot while the lab starts
        await self.clock.set_speed(START_SPEED)
        await self.clock.resume()
        try:
            lab = await Lab.connect(self.wanted.room, self.secret["addresses"], self.secret["clock_port"],
                                    self.experiment.plates, self.journal,
                                    more_machines=self.simulation and self.simulation.machines)
        except Exception as error:
            print(f"The lab did not start: {_text(error)}")
            if self.rehearsal:
                self.rehearsal.close()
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
            from ..screen.lab_look import lab_look
            from ..screen.run_panel import LOOK, run_panel
            page.steps = self.steps = await self.list_of_steps(lab)
            viewer = await self.simulation.open_viewer(LOOK, run_panel(page, self.steps, self.run_again), lab_look(self.simulation.room.room.version))
        try:
            if viewer:
                page.viewer_url, self.viewer_port = viewer.url, urlsplit(viewer.url).port
                if ONCE_MORE in os.environ:         # the page that pressed "Run again" is still open, and goes there by itself
                    print(f"PyLabRobot's own viewer is at {viewer.url}")
                else:
                    open_in_browser(viewer.url, "PyLabRobot's own viewer is at")        # with a play button of its own
                print(f"The lab is shown at {page.url}\nPress Play in the viewer, or Start on the page.")
            else:
                open_in_browser(page.url)           # prints the address, too
                print("Press Start on the page.")
            await page.wait_for_start()             # after it the clock runs, at the speed chosen on the page
            code, message = await self._experiment(main, lab)
            await page.status("finished" if code == DONE else "failed", message)
            print("The page stays open. Ctrl-C ends the program.")
            ways_out = [asyncio.create_task(event.wait()) for event in (self.stop, self.again)]
            await asyncio.wait(ways_out, return_when=asyncio.FIRST_COMPLETED)
            for task in ways_out:
                task.cancel()
            return AGAIN if self.again.is_set() and not self.stop.is_set() else code
        finally:
            if viewer:
                await viewer.stop()
            await page.close()

    async def list_of_steps(self, lab: Lab) -> "Steps":
        """For the run panel: all steps from a rehearsal; or none yet, and the list grows while the experiment runs."""
        from .steps import STEP, Steps
        done = self.rehearsal
        await asyncio.to_thread(done.run, lab.now())
        note = f"Your file was not tried out before the run: {done.why_none}. So the steps appear here as they happen." if done.why_none else ""
        ending = ""
        if done.broken:         # the names of all places are only in the terminal, at the end of the run
            where = f" ({self.experiment.path.name}, line {done.broken.line}: {done.broken.source})" if done.broken.line else ""
            ending = f"Your file was tried out before the run, and it stopped here: {done.broken.text.partition(' Known places:')[0]}{where}"
        steps = Steps(lab, done.steps, note, ending)
        watch = self.simulation.watch
        watch.step, watch.tell = STEP.get, lambda said: said["kind"] != "collision" and steps.problem(said["step"], said["text"])
        lab.on_remark = lambda text: steps.problem(STEP.get(), text)
        return steps

    def run_again(self, speed: float | str) -> str:
        """From the panel, after the end: the same command once more, with the file as it is now, and the speed that is chosen now. Why not, or nothing."""
        if not self.over:
            return "the run is not over yet"
        try:
            Experiment.read(self.wanted.experiment)
        except ExperimentError as error:
            return str(error)
        self.journal.with_name(AGAIN_WITH).write_text(json.dumps({"speed": speed, "port": self.viewer_port}), encoding="utf-8")       # for the program that starts us
        # From another thread, and a moment later: the page shall still get this answer.
        self.loop.call_soon_threadsafe(self.loop.call_later, 0.3, self.again.set)
        return ""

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
        for remark in lab.remarks:
            print(f"Remark: {remark}.")
        await self.print_table()
        self.over = True
        return code, message

    def notice_forgotten_await(self) -> None:
        """Python only warns of it, in the middle of the output. Keep such a warning, with the line of the experiment."""
        show = warnings.showwarning

        def keep(message, category, *where):
            theirs = [(file, int(line)) for file, line in re.findall(r'\n  File "(.+)", line (\d+)', str(message)) if _is_theirs(file)]
            if "was never awaited" in str(message) and theirs:
                self.never_done.append(theirs[-1])
            else:
                show(message, category, *where)
        warnings.showwarning = keep
        warnings.filterwarnings("always", "coroutine .* was never awaited")
        sys.set_coroutine_origin_tracking_depth(2)      # Python then remembers the line where each step was prepared, also behind StepLab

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
    return next((_step(*call[:2]) for origin in origins for call in origin or () if _is_theirs(call[0])), "")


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
    parser.add_argument("--speed", type=lambda text: text if text == "auto" else float(text), required=True)
    parser.add_argument("--folder", required=True)
    parser.add_argument("--no-page", action="store_true")
    parser.add_argument("--simulated", action="store_true")
    parser.add_argument("--viewer", action="store_true")
    sys.exit(asyncio.run(main(parser.parse_args(), read_secret())))
