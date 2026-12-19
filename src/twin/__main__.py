"""Start the twin: PyLabRobot's 3D viewer with the run panel, on the Phase 1 workflow.

    .venv\\Scripts\\python.exe -m src.twin

Opens the browser on the viewer. Close this window (or press Ctrl+C) to stop everything.
"""

import asyncio
import logging
import sys
import webbrowser
from pathlib import Path

from pylabrobot.visualizer3D.server import Viewer3D

from src.lab.workcell import build_workcell
from src.twin.gate import Gate
from src.twin.overlay import OverlayServer
from src.twin.server import TwinServer
from src.twin.steps import demo_workflow, reset_workcell
from src.twin.timeline import SimClock, Timeline
from src.twin.tips import dress_tips
from src.twin.workflow import RunContext, Runner


async def main() -> None:
    logging.disable(logging.WARNING)
    wc = await build_workcell()

    async def make_run():
        # One workcell for the whole session, so the 3D view keeps showing it; Restart resets it.
        await reset_workcell(wc)
        # A fresh robot clock and run record (runs/<start time>/timeline.jsonl) for every run.
        clock = SimClock()
        ctx = RunContext(workcell=wc, gate=Gate(), clock=clock, timeline=Timeline.for_run(clock))
        return Runner(demo_workflow(wc), ctx), ctx

    dress_tips(wc, Path("out") / "models")     # cone-shaped tips; before the viewer reads the scene
    viewer = Viewer3D(wc.facility, name="PCR Agent Lab", open_browser=False)
    await viewer.start()
    server = TwinServer(make_run)
    await server.start()
    overlay = OverlayServer(viewer, server.url)
    overlay.start()
    server.allowed_origins.update({f"http://127.0.0.1:{overlay.port}",
                                   f"http://localhost:{overlay.port}"})
    print(f"\nPCR Agent Lab twin: {overlay.url}\nClose this window to stop.\n", flush=True)
    webbrowser.open(overlay.url)
    try:
        await asyncio.Event().wait()
    finally:
        overlay.stop()
        await server.stop()
        await viewer.stop()


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
