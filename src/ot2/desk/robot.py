"""The process with the robot in it: one gel run in the 3D lab, for the page that prepares it.

It starts before somebody needs it, so that Python has read its files. "try" tries a run out ahead, while the person still looks at the page. "go"
tries it out, too, if that was not done, and only if nothing is wrong it opens the 3D lab. There the run begins by itself, when a browser shows the
picture.

Every question gets the same answer, see `as_data`. The questions have a token, as other programs of this computer could ask, too.
"""

import asyncio
import json
import pathlib
import sys
import time
import traceback

from src.cell.net import read_secret, serve_json

from .loaded import in_the_gels

ALONE = 10          # real seconds: if no page has asked for so long, nobody looks
READY_TEXT = "The 3D lab is open. The robot begins as soon as it is seen."


class Robot:
    def __init__(self, told: dict):
        self._token, self._tips_file, self._home = told["token"], told["tips"], told["home"]
        self._state, self._text = "none", ""
        self._more: dict = {}                       # what a run that did not begin says beside its text: details, slot
        self._left: dict | None = None              # how a run that was stopped looked last
        self._show = self._done = None              # the 3D lab, and what the trial run has found
        self._run: asyncio.Task | None = None
        self._ready = asyncio.create_task(asyncio.to_thread(_read_files))
        self._trial: Trial | None = None
        self._ahead: asyncio.Task | None = None
        self._read: asyncio.Task | None = None

    async def handle(self, message: dict, session: dict) -> dict:
        if message.pop("token", None) != self._token:
            raise PermissionError("wrong token")
        if message["op"] == "go" and self._run is None:
            self._state, self._text = "starting", "The robot gets ready."
            self._run = asyncio.create_task(self._go(message["choices"], message.get("theme", "light")))
        elif message["op"] == "try" and self._run is None:
            if self._ahead:
                self._ahead.cancel()
            self._ahead = asyncio.create_task(self._try(message["choices"]))
        elif message["op"] == "stop":
            await self.stop()
        return self.as_data()

    def as_data(self) -> dict:
        """`step`: the number of the step in the plan. `seconds_left`: of the robot's time. `done`: so many steps are finished, and
        `unsure` is the number of the one that is not. `remarks`: what went another way than the plan.
        `gel`: see loaded.py. `details`: the words of Python, if they
        are all that is known. `slot`: where a new tip rack would help."""
        told = {"state": self._state, "text": self._text, "viewer": None, "step": 0, "seconds_left": self._done and self._done.seconds, "gel": None,
                "done": 0, "unsure": None, "remarks": [], "details": None, "slot": None, **self._more}
        if self._left:
            return self._left
        if self._show is None or self._state != "open":
            return told
        desk, clock, steps = self._show.desk, self._show.clock, self._show.lab.steps.all
        begun = [k for k, step in enumerate(steps) if step.begin is not None]
        step = begun[-1] if begun else 0            # step 0 of the lab is "Switch on", which is no step of the plan
        state = "ready" if desk.run == "waiting" else "paused" if desk.run == "running" and clock.paused else desk.run
        text = {"ready": READY_TEXT, "finished": desk.message or "Done. The gels are loaded.", "failed": desk.message}.get(state) or steps[step].text
        left = max(0.0, self._done.seconds - clock.time)
        done = [step.status in ("done", "warning") for step in steps[1:]]
        half = next((k for k, step in enumerate(steps[1:], 1) if step.begin is not None and not done[k - 1]), None)
        told |= {"done": sum(done), "unsure": half, "remarks": [f"{text}." for text in self._show.lab.wrong]}
        return told | {"state": state, "text": text, "viewer": desk.viewer_url, "step": step, "seconds_left": left,
                       "gel": in_the_gels(self._show.lab, self._show.plan)}

    async def stop(self) -> None:
        """At once. The page in the browser keeps its last picture."""
        if self._state not in ("starting", "open") or self._show and self._show.over:
            return
        now = self.as_data()
        self._run.cancel()
        await asyncio.gather(self._run, return_exceptions=True)
        steps = len(self._done.steps) - 1 if self._done else 0
        where = f"in step {now['step']} of {steps}" if now["step"] else "before its first step"
        text = f"The run was stopped {where}. The tips that it had taken count as used."
        self._left = now | {"state": "stopped", "text": text, "viewer": None}
        self._show = None

    async def _try(self, told: dict) -> "Trial":
        """The trial run with these choices and with the tips as they are now. One that was done already counts, and one that is of no use any more
        ends: two at once are not possible, as each takes the protocol over."""
        await asyncio.shield(self._ready)         # a trial run that is cancelled must not end the reading for all others
        trial = Trial(told, self._tips_file)
        if self._trial and self._trial.key == trial.key:
            trial = self._trial
        else:
            before, self._trial = self._trial, trial
            trial.begin(after=before)
        await asyncio.shield(trial.task)
        if not self._read:
            self._read = asyncio.create_task(asyncio.to_thread(_read_pictures, trial.task.result().lab))
        return trial

    async def _go(self, choices: dict, theme: str) -> None:
        if self._ahead:
            self._ahead.cancel()
        try:
            await self._try_and_show(choices, theme)
        except Exception as error:
            traceback.print_exc()
            self._show, self._state, self._text = None, "failed", "The run could not begin. This is a mistake in the program, not in your choices."
            self._more = {"details": f"{type(error).__name__}: {error}"}

    async def _try_and_show(self, told: dict, theme: str) -> None:
        from ..clock import AUTO
        self._text = "The robot tries the run out in no time, to see whether it would touch something."
        trial = await self._try(told)
        protocol, choices, done = trial.protocol, trial.choices, trial.task.result()
        self._done = done
        if text := first_trouble(protocol, choices, done):
            self._state, self._text = "failed", f"The robot has not begun. It tried the run out, and something goes wrong: {text}"
            return
        if done.broken:
            self._text = "Something does not work. The robot looks for the reason."
            await self._explain(trial)
            self._state = "failed"
            return
        self._text = "The table is set in the 3D lab."
        await asyncio.sleep(0)
        protocol.remember = True                    # from here on, a tip that is picked up is written into the file
        show = _gel_run(protocol, choices, AUTO, theme)
        lab = show.set_table(done)
        show.desk.home, show.desk.begins, show.desk.leave = self._home, True, self.stop
        viewer = await show.open_viewer(lab)
        try:
            self._show, self._state = show, "open"
            await self._until_somebody_looks(show)
            await show.perform(lab)
            await asyncio.Event().wait()            # the picture stays, until our starter ends this process
        finally:
            await viewer.stop()

    async def _until_somebody_looks(self, show) -> None:
        """The page in the browser presses Play by itself when it has a picture. If there is no page, the robot does not wait for ever."""
        nobody = time.monotonic()
        while not show.desk.started.is_set():
            if time.monotonic() - max(nobody, show.desk.asked) > ALONE:
                show.desk.begin()
            await asyncio.sleep(0.1)

    async def _explain(self, trial: "Trial") -> None:
        """An error that has no words of ours. The same run with a new rack shows whether the tips are the reason."""
        self._more = {"details": trial.task.result().broken}
        self._text = "The robot cannot do this run. This is a mistake in the program, not in your choices."
        for slot in (10, 11):
            if not trial.protocol.tips.gone(slot):
                continue
            fresh = Trial(trial.told, self._tips_file, new_rack=slot)
            fresh.begin(after=self._trial)
            self._trial = fresh
            if not (await fresh.task).broken:
                self._more["slot"] = str(slot)
                self._text = f"The robot cannot do this run with the tips that are left. Put a new rack into slot {slot}."
                return


def first_trouble(protocol, choices, done) -> str:
    """Why the run must not begin, in words that a person understands, or nothing. What the plan has warned of is no reason: the person has read it
    and pressed Start."""
    from ..protocol.setup_check import NotReady
    if done.collisions:
        return done.collisions[0]["text"]
    if isinstance(done.error, NotReady):
        return done.broken
    known = getattr(protocol, "is_known", lambda choices, text: False)
    return next((f"{text}." for text in done.wrong if not done.broken and not protocol.is_known(choices, text)), "")


def _gel_run(protocol, choices, speed, theme: str):
    from ..run import Show
    from . import in_3d

    class GelRun(Show):
        words = in_3d.WORDS

        def __init__(self, *arguments, **more):
            super().__init__(*arguments, **more)
            self.plan = protocol.plan(choices)      # before the run takes tips

        def more(self, lab) -> list:
            return [in_3d.dress(lab, self.plan, theme)]

        def run_again(self, speed) -> str:
            return "each run needs new tips and new samples: press New gel run"
    return GelRun(protocol, choices, speed, None, details=False)


class Trial:
    """One run in no time, in a thread, so that this process goes on answering."""

    def __init__(self, told: dict, tips_file: str, new_rack: int | None = None):
        from ..gels.in_lab import Gels
        from ..gels.tips import Tips
        tips = Tips.load(tips_file)
        if new_rack:                                # only here: the file stays as it is
            tips = tips.copy()
            tips.new_rack(new_rack)
        self.told = told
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


def _read_pictures(lab) -> None:
    """Every file that the 3D page will ask for, once. The first time after the computer was switched on, a disk and a virus scanner take seconds for
    that; so it happens while the person still looks at the page."""
    from pylabrobot import visualizer3D
    ours = pathlib.Path(__file__).parents[2]
    folders = [pathlib.Path(visualizer3D.__file__).parent / "static", ours / "plr_look", ours / "plr_collisions", ours / "cell" / "screen" / "viewer"]
    files = {file for folder in folders for file in folder.rglob("*") if file.suffix in (".js", ".css", ".html", ".png")}
    things = [lab.world.model, *lab.world.model.get_all_children()]
    files |= {pathlib.Path(thing.mesh["path"]) for thing in things if getattr(thing, "mesh", None)}
    for file in files:
        file.read_bytes()


async def main(told: dict) -> None:
    await serve_json(Robot(told).handle, "robot")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    asyncio.run(main(read_secret()))
