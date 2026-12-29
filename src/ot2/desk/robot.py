"""The process with the robot in it: one gel run in the 3D lab, for the page that prepares it.

It starts before somebody needs it, so that Python has read its files. "try" tries a run out ahead, while the person still looks at the page. "go"
tries it out, too, if that was not done, and only if nothing is wrong it opens the 3D lab. There the run begins by itself, when a browser shows the
picture.

Every question gets the same answer, see `as_data`. The questions have a token, as other programs of this computer could ask, too.
"""

import asyncio
import json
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
        self._ready = asyncio.create_task(asyncio.to_thread(_read_files))
        self._trial: Trial | None = None
        self._ahead: asyncio.Task | None = None

    async def handle(self, message: dict, session: dict) -> dict:
        if message.pop("token", None) != self._token:
            raise PermissionError("wrong token")
        if message["op"] == "go" and self._run is None:
            self._state, self._text = "starting", "The robot gets ready."
            self._run = asyncio.create_task(self._go(message["choices"]))
        elif message["op"] == "try" and self._run is None:
            if self._ahead:
                self._ahead.cancel()
            self._ahead = asyncio.create_task(self._try(message["choices"]))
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
        left = max(0.0, self._done.seconds - clock.time)
        return told | {"state": state, "text": text, "viewer": desk.viewer_url, "step": step, "seconds_left": left}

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

    async def _try(self, told: dict) -> "Trial":
        """The trial run with these choices and with the tips as they are now. One that was done already counts, and one that is of no use any more
        ends: two at once are not possible, as each takes the protocol over."""
        await self._ready
        trial = Trial(told, self._tips_file)
        if self._trial and self._trial.key == trial.key:
            trial = self._trial
        else:
            before, self._trial = self._trial, trial
            trial.begin(after=before)
        await asyncio.shield(trial.task)
        return trial

    async def _go(self, choices: dict) -> None:
        if self._ahead:
            self._ahead.cancel()
        try:
            await self._try_and_show(choices)
        except Exception as error:
            traceback.print_exc()
            self._show, self._state, self._text = None, "failed", f"The run could not begin: {error}"

    async def _try_and_show(self, told: dict) -> None:
        from ..clock import AUTO
        self._text = "The robot tries the run out in no time, to see whether it would touch something."
        trial = await self._try(told)
        protocol, choices, done = trial.protocol, trial.choices, trial.task.result()
        self._done = done
        if found := first_trouble(protocol, choices, done):
            self._state = "failed"
            self._text = f"The robot has not begun. It tried the run out, and something goes wrong: {found}"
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


def first_trouble(protocol, choices, done) -> str:
    """Why the run must not begin, or nothing. What the plan has warned of is no reason: the person has read it and pressed Start."""
    wrong = [f"{text}." for text in done.wrong if not protocol.is_known(choices, text)]
    return next(iter([said["text"] for said in done.collisions] or [done.broken][:bool(done.broken)] or wrong), "")


def _gel_run(protocol, choices, speed):
    from ..run import Show

    class GelRun(Show):
        def run_again(self, speed) -> str:
            return "each run needs new tips and new samples: press New gel run"
    return GelRun(protocol, choices, speed, None, details=False)


class Trial:
    """One run in no time, in a thread, so that this process goes on answering."""

    def __init__(self, told: dict, tips_file: str):
        from ..gels.in_lab import Gels
        from ..gels.tips import Tips
        tips = Tips.load(tips_file)
        self.key = json.dumps([told, tips.gone(10), tips.gone(11)], sort_keys=True)
        self.protocol = Gels(tips)
        self.choices = self.protocol.Choices(**told)
        self._clock = _clock()
        self.task: asyncio.Task | None = None

    def begin(self, after: "Trial | None") -> None:
        self.task = asyncio.create_task(self._work(after))

    async def _work(self, after: "Trial | None"):
        from ..lab import rehearse
        like = None
        if after:
            after._clock.enough = True
            before, = await asyncio.gather(after.task, return_exceptions=True)
            like = getattr(before, "lab", None)         # the shapes that both have need not be worked out again
        return await asyncio.to_thread(lambda: asyncio.run(rehearse(self.protocol, self.choices, like=like, clock=self._clock)))


def _clock():
    from ..clock import NoClock

    class Breakable(NoClock):
        enough = False

        async def work(self, *arguments, **more) -> None:
            if self.enough:
                raise RuntimeError("nobody needs this trial run any more")
            await super().work(*arguments, **more)
    return Breakable()


def _read_files() -> None:
    from .. import run                              # noqa: F401  and with it PyLabRobot, the viewer and the protocol


async def main(told: dict) -> None:
    await serve_json(Robot(told).handle, "robot")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    asyncio.run(main(read_secret()))
