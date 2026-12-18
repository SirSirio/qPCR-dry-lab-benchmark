"""Slow-motion playback of the plate route, for watching in the 3D viewer.

A demo only, now a thin wrapper: the paced motion itself lives in `src/twin/motion.py` (5 mm
segments, trapezoid speed profile, simulated clock, plate carried in the model). Here it runs with
a gate that is simply playing, and each action is printed as it starts. The tests use
`move_plate_to`, which stays fast. The speeds are illustrative, not measured on a real STARlet.

Run: .venv\\Scripts\\python.exe -m src.lab.slowmo
"""

import asyncio
import time

from src.lab.workcell import Workcell, build_workcell
from src.twin.gate import Gate
from src.twin.motion import carry_plate
from src.twin.timeline import SimClock
from src.twin.workflow import RunContext

_t0 = time.monotonic()


def say(text: str, sim: float | None = None) -> None:
    robot = f" | robot {sim:6.1f} s" if sim is not None else ""
    print(f"[{time.monotonic() - _t0:6.1f} s{robot}] {text}", flush=True)


def playing_context(wc: Workcell, speed: float = 1.0) -> RunContext:
    """A run context whose gate is already playing at `speed` (one of the allowed speeds)."""
    gate = Gate()
    gate.set_speed(speed)
    gate.play()
    clock = SimClock()

    def narrate(event: dict) -> None:
        if event["type"] == "action":
            say(event["text"], clock.now)
    return RunContext(workcell=wc, gate=gate, clock=clock, timeline=None, on_event=narrate)


async def carry_plate_slowly(wc: Workcell, destination, speed: float = 1.0) -> None:
    await carry_plate(playing_context(wc, speed), destination)


async def play(wc: Workcell, speed: float = 1.0) -> None:
    ctx = playing_context(wc, speed)
    for stop in (wc.sealer_dock, wc.cycler, wc.home):
        await carry_plate(ctx, stop)
        await asyncio.sleep(3 / speed)
    say("park the arm", ctx.clock.now)
    await wc.star.iswap.park()


if __name__ == "__main__":
    import logging
    import sys

    from src.lab.viewer import start_viewer, stop_viewer

    async def _main() -> None:
        logging.disable(logging.WARNING)
        wc = await build_workcell()
        viewer = await start_viewer(wc, open_browser=True)
        try:
            say("viewer is up; starting in 10 s - tilt the view with the mouse meanwhile")
            await asyncio.sleep(10)
            await play(wc)
            say("done. Close this window to stop the viewer.")
            await asyncio.Event().wait()
        finally:
            await stop_viewer(viewer)

    sys.stdout.reconfigure(line_buffering=True)
    try:
        asyncio.run(_main())
    except KeyboardInterrupt:
        pass
