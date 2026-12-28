"""The process with the robot in it: one gel run in the 3D lab, for the page that prepares it.

It starts before somebody needs it and warms up: Python reads its files, and the shapes of the last deck are worked out. "go" tries the run out in no
time, and only if nothing is wrong it opens the 3D lab. There the run begins by itself, when a browser shows the picture.

Every question gets the same answer, see `as_data`. The questions have a token, as other programs of this computer could ask, too.
"""

import asyncio
import dataclasses
import sys
import traceback

from src.cell.net import read_secret, serve_json

READY_TEXT = "The 3D lab is open. The robot begins as soon as it is seen."


class Robot:
    def __init__(self, told: dict):
        self._token, self._tips_file, self._home = told["token"], told["tips"], told["home"]
        self._state, self._text = "none", ""
        self._show = self._done = None              # the 3D lab, and what the trial run has found
        self._run: asyncio.Task | None = None
        self._warm = asyncio.create_task(asyncio.to_thread(_warm_up))

    async def handle(self, message: dict, session: dict) -> dict:
        if message.pop("token", None) != self._token:
            raise PermissionError("wrong token")
        if message["op"] == "go" and self._run is None:
            self._state, self._text = "starting", "The robot gets ready."
            self._run = asyncio.create_task(self._go(message["choices"]))
        elif message["op"] == "stop":
            await self.stop()
        return self.as_data()

    def as_data(self) -> dict:
        """`step`: the number of the step in the plan. `seconds_left`: of the robot's time."""
        told = {"state": self._state, "text": self._text, "viewer": None, "step": 0, "seconds_left": self._done and self._done.seconds}
        if self._show is None or self._state != "open":
            return told
        desk, clock, steps = self._show.desk, self._show.clock, self._show.lab.steps.all
        begun = [k for k, step in enumerate(steps) if step.begin is not None]
        step = begun[-1] if begun else 0            # step 0 of the lab is "Switch on", which is no step of the plan
        state = "ready" if desk.run == "waiting" else "paused" if desk.run == "running" and clock.paused else desk.run
        text = {"ready": READY_TEXT, "finished": desk.message or "Done. The gels are loaded.", "failed": desk.message}.get(state) or steps[step].text
        return told | {"state": state, "text": text, "viewer": desk.viewer_url, "step": step, "seconds_left": max(0.0, self._done.seconds - clock.time)}

    async def stop(self) -> None:
        """At once. The page in the browser keeps its last picture."""
        if self._state not in ("starting", "open") or self._show and self._show.over:
            return
        now = self.as_data()
        self._run.cancel()
        await asyncio.gather(self._run, return_exceptions=True)
        self._show = None
        steps = len(self._done.steps) - 1 if self._done else 0
        where = f"in step {now['step']} of {steps}" if now["step"] else "before its first step"
        self._state, self._text = "none", f"The run was stopped {where}. Its samples and tips are as the robot left them: used tips count as used."

    async def _go(self, choices: dict) -> None:
        try:
            await self._warm
            await self._try_and_show(choices)
        except Exception as error:
            traceback.print_exc()
            self._show, self._state, self._text = None, "failed", f"The run could not begin: {error}"

    async def _try_and_show(self, told: dict) -> None:
        from ..clock import AUTO
        from ..gels.in_lab import Gels
        from ..gels.tips import Tips
        from ..lab import rehearse
        protocol = Gels(Tips.load(self._tips_file))
        choices = protocol.Choices(**told)
        self._text = "The robot tries the run out in no time, to see whether it would touch something."
        # in a thread, so that this process goes on answering
        done = self._done = await asyncio.to_thread(lambda: asyncio.run(rehearse(protocol, choices, like=_warm_up.lab)))
        if found := [said["text"] for said in done.collisions] or [done.broken][:bool(done.broken)] or [f"{text}." for text in done.wrong]:
            self._state = "failed"
            self._text = f"The robot has not begun. It tried the run out, and something goes wrong: {found[0]}"
            return
        self._text = "The table is set in the 3D lab."
        await asyncio.sleep(0)
        protocol.remember = True                    # from here on, a tip that is picked up is written into the file
        show = _gel_run(protocol, choices, AUTO)
        lab = show.set_table(done)
        show.desk.home, show.desk.begins, show.desk.leave = self._home, True, self.stop
        viewer = await show.open_viewer(lab)
        try:
            self._show, self._state = show, "open"
            await show.desk.started.wait()
            await show.perform(lab)
            await asyncio.Event().wait()            # the picture stays, until our starter ends this process
        finally:
            await viewer.stop()


def _gel_run(protocol, choices, speed):
    from ..run import Show

    class GelRun(Show):
        def run_again(self, speed) -> str:
            return "each run needs new tips and new samples: press New gel run"
    return GelRun(protocol, choices, speed, None, details=False)


def _warm_up() -> None:
    """All that takes long and does not depend on the choices."""
    from .. import run                              # noqa: F401  and with it the viewer
    from ..gels.in_lab import Gels
    from ..lab import rehearse
    protocol = Gels()
    done = asyncio.run(rehearse(protocol, dataclasses.replace(protocol.Choices(), strips=12)))
    _warm_up.lab = done.lab                         # with the shapes of all things that can stand on the deck


_warm_up.lab = None


async def main(told: dict) -> None:
    await serve_json(Robot(told).handle, "robot")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    asyncio.run(main(read_secret()))
