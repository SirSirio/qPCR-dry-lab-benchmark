"""Shows one protocol, or only runs it: the program that `python -m src.ot2 run` starts.

The exit code: 0 all done, 1 the robot refused something, 2 a mistake in the choices or in the protocol, 3 the pipette stopped before a collision,
75 the player wants it once more, 130 stopped by Ctrl-C.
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
import time
import traceback
from urllib.parse import urlsplit

from src.cell.net import read_secret
from src.cell.screen.run_panel import run_panel
from src.cell.screen.server import open_in_browser
from src.plr_collisions.front import SteadyViewer
from src.plr_collisions.viewer import CollisionView

from . import show
from .bench import Bench
from .clearance import CollisionAhead, clock_text
from .clock import Clock
from .desk import Desk, LabOfSteps, OwnSteps
from .lab import Lab, Rehearsal, rehearse
from .protocols import PROTOCOLS

DONE, REFUSED, MISTAKE, COLLISION, AGAIN, STOPPED = 0, 1, 2, 3, 75, 130
ONCE_MORE = "OT2_LAB_ONCE_MORE"             # environment variable: the page of the run before is still open
NOTE = "Simulated: no real robot is connected."


def print_plan(done: Rehearsal) -> None:
    print(f"\n{len(done.steps)} steps, {clock_text(done.seconds)} minutes on the robot:")
    for number, (step, commands) in enumerate(zip(done.steps, done.commands), 1):
        print(f"{number:3}  {step.text}  ({len(commands)} small commands)")
    for said in done.findings:
        print(("COLLISION: " if said["kind"] == "collision" else "Remark: ") + said["text"])


def print_end(lab: Lab) -> None:
    """What is in the wells of the gels now, truly."""
    for remark in dict.fromkeys(lab.remarks):
        print(f"Remark: {remark}.")
    print("\nWhat is where at the end:")
    rows: dict[str, list] = {}
    for name, vessel in lab.world.vessels.items():
        if vessel.volume > 0.005:
            rows.setdefault(lab.protocol.thing(name), []).append(vessel)
    for thing, vessels in rows.items():
        volumes = [vessel.volume for vessel in vessels]
        what = sorted({lab.protocol.liquids[liquid].name for vessel in vessels for liquid in vessel.liquids})
        spread = f"{min(volumes):.2f}" if max(volumes) - min(volumes) < 0.01 else f"{min(volumes):.2f} to {max(volumes):.2f}"
        print(f"  {thing}: {len(vessels)} x {spread} uL ({', '.join(what)})")


async def quick(protocol, choices) -> int:
    """Without a picture."""
    done = await rehearse(protocol, choices)
    print_plan(done)
    print("\nMoved from the drawing to the calibrated place, mm (x, y, z):")
    for one in protocol.moved:
        if max(map(abs, (one.x, one.y, one.z))) >= 0.1:
            print(f"  {protocol.thing(one.name)}: {one.x:+.1f}, {one.y:+.1f}, {one.z:+.1f}")
    if done.broken and not done.broken.startswith("Collision"):
        print(f"\nThe protocol stopped: {done.broken}")
    print_end(done.lab)
    return COLLISION if any(said["kind"] == "collision" for said in done.findings) else REFUSED if done.broken else DONE


class Show:
    """The lab in the viewer, with the run panel."""

    def __init__(self, protocol, choices, speed, folder: pathlib.Path):
        self.protocol, self.choices, self.folder = protocol, choices, folder
        self.clock = Clock(speed)
        self.again, self.stop = asyncio.Event(), asyncio.Event()
        self.over = False
        self.port = 0

    async def run(self) -> int:
        done = await rehearse(self.protocol, self.choices)
        print_plan(done)
        lab = self.lab = Lab(self.protocol, self.choices, self.clock, like=done.lab)
        ending = f"The protocol was tried out before the run. It will stop, because: {done.broken}" if done.broken else ""
        lab.steps = OwnSteps(LabOfSteps(self.clock), done.steps, done.commands, ending=ending)
        self.desk = Desk(self.clock, lab.steps)
        viewer = await self.open_viewer(lab)
        try:
            print("Press Play there.", flush=True)
            await self.desk.started.wait()
            code, message = await self.perform(lab)
            self.over = True
            self.desk.over("finished" if code == DONE else "failed", message)
            print("The page stays open. Ctrl-C ends the program.", flush=True)
            waits = [asyncio.create_task(event.wait()) for event in (self.again, self.stop)]
            await asyncio.wait(waits, return_when=asyncio.FIRST_COMPLETED)
            for wait in waits:
                wait.cancel()
            return AGAIN if self.again.is_set() and not self.stop.is_set() else code
        finally:
            await viewer.stop()

    async def perform(self, lab: Lab) -> tuple[int, str]:
        code, message = DONE, ""
        try:
            await lab.run()
        except CollisionAhead as hit:
            code, message = COLLISION, f"{hit}\nThe pipette has stopped before the contact. It stays there for the rest of this run."
        except Exception as error:
            traceback.print_exc()
            code, message = REFUSED, f"The protocol stopped: {error}"
        lab.steps.finish()
        if message:
            lab.steps.message = ""                          # "step 7 never came" would hide the reason
        for comment in lab.comments:
            print(comment)
        if message:
            print(message)
        print_end(lab)
        return code, message

    async def open_viewer(self, lab: Lab) -> CollisionView:
        tree = lab.world.room(Bench())
        viewer = CollisionView(SteadyViewer(tree, fs_port=_free_port(), ws_port=_free_port(), open_browser=False))
        if lab.watch:
            viewer.found, viewer.say, viewer.step_of = lab.watch.findings, lab.watch.text, lab.watch.step_of
        viewer.mover = "pipette"
        viewer.add(run_panel(self.desk, lab.steps, self.run_again, about=lambda state: show.about(lab), words=show.WORDS))
        viewer.add(show.GLIDE)
        viewer.add(show.liquids(lab))
        viewer.add(show.look(lab))
        with contextlib.redirect_stdout(io.StringIO()):     # it prints its address; we do that
            await viewer.start()
        self.desk.viewer_url, self.port = viewer.url, urlsplit(viewer.url).port
        if ONCE_MORE in os.environ:                         # the page that pressed "Run again" goes there by itself
            print(f"PyLabRobot's 3D viewer is at {viewer.url}", flush=True)
        else:
            open_in_browser(viewer.url, "PyLabRobot's 3D viewer is at")
        return viewer

    def run_again(self, speed) -> str:
        """From the panel, after the end, in another thread. Why not, or nothing."""
        if not self.over:
            return "the run is not over yet"
        (self.folder / "again.json").write_text(json.dumps({"speed": speed, "port": self.port}), encoding="utf-8")
        loop = self.desk._loop
        loop.call_soon_threadsafe(loop.call_later, 0.3, self.again.set)       # the page shall still get this answer
        return ""


def _free_port() -> int:
    with socket.socket() as one:
        one.bind(("127.0.0.1", 0))
        return one.getsockname()[1]


async def main(told: dict) -> int:
    protocol = PROTOCOLS[told["protocol"]]()
    choices = protocol.Choices(**told["choices"])
    if not told["viewer"]:
        return await quick(protocol, choices)
    lab = Show(protocol, choices, told["speed"], pathlib.Path(told["folder"]))
    loop = asyncio.get_running_loop()
    signal.signal(signal.SIGBREAK, lambda *_: loop.call_soon_threadsafe(lab.stop.set))      # the starter turns Ctrl-C into this signal
    run, stopped = asyncio.create_task(lab.run()), asyncio.create_task(lab.stop.wait())
    await asyncio.wait({run, stopped}, return_when=asyncio.FIRST_COMPLETED)
    if run.done() or lab.over:
        return await run
    print("\nStopped by Ctrl-C.", flush=True)
    os._exit(STOPPED)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(asyncio.run(main(read_secret())))
