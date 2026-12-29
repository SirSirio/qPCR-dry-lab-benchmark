"""Shows one protocol, or only runs it: the program that `python -m src.ot2 run` starts.

The exit code: 0 all done, 1 the robot refused something, 2 a mistake in the choices or in the protocol, 3 the pipette stopped before a collision,
4 the robot did everything, but something went another way than the program believes, 75 the player wants it once more, 130 stopped by Ctrl-C.
"""

import asyncio
import contextlib
import io
import json
import os
import pathlib
import signal
import socket
import sys
from urllib.parse import urlsplit

from src.cell.net import read_secret
from src.cell.screen.run_panel import run_panel
from src.cell.screen.server import open_in_browser
from src.plr_collisions.front import Addon, SteadyViewer
from src.plr_collisions.viewer import CollisionView

from . import report, show
from .bench import Bench
from .clearance import CollisionAhead, clock_text
from .clock import Clock
from .panel import Desk, LabOfSteps, OwnSteps
from .lab import Lab, Rehearsal, rehearse
from .protocols import PROTOCOLS

DONE, REFUSED, MISTAKE, COLLISION, WRONG, AGAIN, STOPPED = 0, 1, 2, 3, 4, 75, 130
ONCE_MORE = "OT2_LAB_ONCE_MORE"             # environment variable: the page of the run before is still open
# The label under the mouse, for people. PyLabRobot writes the name in the program, the class and the model.
LABEL = "[world.names[hit.index], model.type, model.model, liquid(model, stateOf.get(hit.index))]"
LABEL_FOR_PEOPLE = f"window.ot2Label?.(world.names[hit.index]) ?? {LABEL}"
LABELS = Addon("words", show.STATIC, changes={"/tools.js": (f": {LABEL}", f": {LABEL_FOR_PEOPLE}")})
# What the panel says at a step where something goes wrong; the other words are those of show.py.
WORDS = {"trouble": "Something goes wrong here, a click tells more", "warning": "Done, but something went wrong"}


def say(text: str = "") -> None:
    """At once: somebody waits for it."""
    print(text, flush=True)


def print_plan(done: Rehearsal, details: bool = False) -> None:
    first = done.lab.protocol.first_step
    say(f"\n{len(done.steps) - 1 + first} steps, {clock_text(done.seconds)} minutes on the robot:")
    for number, (step, commands) in enumerate(zip(done.steps, done.commands), first):
        say(f"{number:3}  {step.text}  ({len(commands)} small command{'s' * (len(commands) != 1)})")
    for text in dict.fromkeys(said["text"] for said in done.collisions):
        say(f"COLLISION: {text}")
    for text in done.wrong:
        say(f"WRONG: {text}.")
    light = [said for said in done.findings if said["kind"] != "collision"]
    if light and details:
        say("\nLight touches, with the numbers:")
        for said in light:
            say(f"  {said['text']}")
            for line in said["numbers"]:
                say(f"      {line}")
    elif light:
        steps = len({said["step"] for said in light})
        say(f"{steps} of {len(done.steps)} steps touch something lightly, by our drawings: a click on a step tells more, "
            "or --details here.")


def print_end(lab: Lab) -> None:
    say("\nWhat is where at the end:")
    for row in report.table(lab):
        say(f"  {row['thing']}: {row['count']} x {row['volume']} \u00b5L {row['what']}")


async def quick(protocol, choices, details: bool) -> int:
    """Without a picture."""
    done = await rehearse(protocol, choices)
    print_plan(done, details)
    if done.broken and not done.collisions:
        say(f"\nThe protocol stopped: {done.broken}")
    print_end(done.lab)
    return COLLISION if done.collisions else REFUSED if done.broken else WRONG if done.wrong else DONE


class Show:
    """The lab in the viewer, with the run panel."""

    words: dict[str, str] = {}          # other sentences for the panel

    def more(self, lab: Lab) -> list[Addon]:
        """What else shall be on the page."""
        return []

    def __init__(self, protocol, choices, speed, folder: pathlib.Path, details: bool):
        self.protocol, self.choices, self.folder, self.details = protocol, choices, folder, details
        self.clock = Clock(speed)
        self.again, self.stop = asyncio.Event(), asyncio.Event()
        self.over = False
        self.port = 0

    async def run(self) -> int:
        done = await rehearse(self.protocol, self.choices)
        print_plan(done, self.details)
        lab = self.set_table(done)
        viewer = await self.open_viewer(lab)
        if ONCE_MORE in os.environ:                         # the page that pressed "Run again" goes there by itself
            say(f"\nPyLabRobot's 3D viewer is at {viewer.url}")
        else:
            say()
            open_in_browser(viewer.url, "PyLabRobot's 3D viewer is at")
        try:
            say("Press Play there.\n")
            await self.desk.started.wait()
            code = await self.perform(lab)
            say("The page stays open. Ctrl-C ends the program.")
            waits = [asyncio.create_task(event.wait()) for event in (self.again, self.stop)]
            await asyncio.wait(waits, return_when=asyncio.FIRST_COMPLETED)
            for wait in waits:
                wait.cancel()
            return AGAIN if self.again.is_set() and not self.stop.is_set() else code
        finally:
            await viewer.stop()

    def set_table(self, done: Rehearsal) -> Lab:
        """The lab that is shown, with the steps that the rehearsal has found."""
        lab = self.lab = Lab(self.protocol, self.choices, self.clock, like=done.lab)
        ending = f"The protocol was tried out before the run. It will stop, because: {done.broken}" if done.broken else ""
        lab.steps = OwnSteps(LabOfSteps(self.clock), done.steps, done.commands, ending=ending)
        lab.say = say
        self.desk = Desk(self.clock, lab.steps)
        self.desk.first = self.protocol.first_step
        self.desk.in_the_tips = lambda: report.in_the_tips(lab)
        return lab

    async def perform(self, lab: Lab) -> int:
        """The run itself. Its exit code."""
        code, message = DONE, ""
        try:
            await lab.run()
        except CollisionAhead as hit:
            code, message = COLLISION, "The pipette has stopped before a collision. It stays there for the rest of this run."
            say(f"COLLISION: {hit}")
        except Exception as error:
            code, message = REFUSED, f"The protocol stopped: {error}"
        lab.steps.finish()
        if message:
            lab.steps.message = ""                          # "step 7 never came" would hide the reason
            say(message)
        elif lab.wrong:
            code = WRONG
            many = "one thing" if len(lab.wrong) == 1 else f"{len(lab.wrong)} things"
            message = f"The robot did everything, but {many} went wrong:\n" + "\n".join(f"{text}." for text in lab.wrong)
            say(message)
        print_end(lab)
        self.over, lab.steps.ending = True, ""              # what the rehearsal foretold has been seen now
        self.desk.over("finished" if code in (DONE, WRONG) else "failed", message, report.table(lab))
        return code

    async def open_viewer(self, lab: Lab) -> CollisionView:
        files, news = _free_ports(2)
        viewer = CollisionView(SteadyViewer(lab.world.room(Bench()), fs_port=files, ws_port=news, open_browser=False))
        if lab.watch:
            viewer.found, of = lab.watch.findings, lab.watch.of
            viewer.say, viewer.step_of = (lambda one: of(one)["text"]), (lambda one: of(one)["step"])
            viewer.numbers_of = lambda one: of(one)["numbers"]
        viewer.mover = "pipette"
        viewer.add(run_panel(self.desk, lab.steps, self.run_again, about=lambda state: show.about(lab), words=show.WORDS | WORDS | self.words))
        for addon in (show.GLIDE, LABELS, show.liquids(lab), show.look(lab), *self.more(lab)):
            viewer.add(addon)
        with contextlib.redirect_stdout(io.StringIO()):     # it prints its address; we do that
            await viewer.start()
        self.desk.viewer_url, self.port = viewer.url, urlsplit(viewer.url).port
        return viewer

    def run_again(self, speed) -> str:
        """From the panel, after the end, in another thread. Why not, or nothing."""
        if not self.over:
            return "the run is not over yet"
        (self.folder / "again.json").write_text(json.dumps({"speed": speed, "port": self.port}), encoding="utf-8")
        self.desk.loop.call_soon_threadsafe(self.desk.loop.call_later, 0.3, self.again.set)       # the page shall still get this answer
        return ""


def _free_ports(count: int) -> list[int]:
    """All are held at the same time, so no two are the same."""
    held = [socket.socket() for _ in range(count)]
    try:
        for one in held:
            one.bind(("127.0.0.1", 0))
        return [one.getsockname()[1] for one in held]
    finally:
        for one in held:
            one.close()


async def main(told: dict) -> int:
    protocol = PROTOCOLS[told["protocol"]]()
    choices = protocol.Choices(**told["choices"])
    if not told["viewer"]:
        return await quick(protocol, choices, told["details"])
    lab = Show(protocol, choices, told["speed"], pathlib.Path(told["folder"]), told["details"])
    loop = asyncio.get_running_loop()
    signal.signal(signal.SIGBREAK, lambda *_: loop.call_soon_threadsafe(lab.stop.set))      # the starter turns Ctrl-C into this signal
    run, stopped = asyncio.create_task(lab.run()), asyncio.create_task(lab.stop.wait())
    await asyncio.wait({run, stopped}, return_when=asyncio.FIRST_COMPLETED)
    if run.done() or lab.over:
        return await run
    say("\nStopped by Ctrl-C.")
    os._exit(STOPPED)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(asyncio.run(main(read_secret())))
