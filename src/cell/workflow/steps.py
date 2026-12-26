"""The experiment as a list of steps, for the run panel: what is done, what comes next, and a stop between two steps.

    steps = Steps(lab, rehearse(experiment, "g"))
    await main(StepLab(lab, steps))         # the experiment sees a lab as always
    steps.one_step()                        # from the panel: do one step, then stop

A step is one call of the experiment: `lab.move`, `lab.tecan.measure`, `lab.sleep` ... An experiment is free Python, so nobody can
read its steps from the file. The list comes from a rehearsal (rehearsal.py). What really happens has the last word: a call that the
rehearsal did not have is put into the list, and a step that never came is "not run" at the end.

A stop is always between two steps. The next one waits in `_gate`, and when nothing else moves the lab clock is paused.
Going back is not possible: plates have really moved.
"""

import asyncio
import contextvars
import functools
import inspect
import itertools
from dataclasses import dataclass, field

LOOK = 0.05         # real seconds between two looks whether everything stands still, while a stop is wanted
STEP: contextvars.ContextVar[int | None] = contextvars.ContextVar("step", default=None)     # also in all tasks that a step starts
CALLS = ("move", "sleep", "sleep_until")
MACHINES = ("centrifuge", "camera_reader", "tecan", "sealer", "capper", "freezer", "stacker", "robot")
NOT_FOR_EXPERIMENTS = ("start", "stop", "connect", "bring")


@dataclass
class Step:
    id: int                                 # stays the same, also if another step is put in before it
    call: str                               # as in the experiment: lab.move("P1", "tecan")
    text: str                               # in plain words
    planned: bool                           # the rehearsal had it
    status: str = "waiting"                 # running, done, failed, stopped, not_run
    begin: float | None = None              # lab seconds
    end: float | None = None
    problems: list[str] = field(default_factory=list)
    task: asyncio.Task | None = None


class Steps:
    """`planned`: (call, words) of every step in a rehearsal, or nothing."""

    def __init__(self, lab, planned=(), note: str = ""):
        self.note = note                    # for the panel: why there is no list before the run
        self._lab, self._ids = lab, itertools.count(1)
        self._steps = [Step(next(self._ids), call, text, True) for call, text in planned]
        self._last = 0                      # so many places of the list are used up: a new step comes after them
        self._open = True                   # may the next step begin?
        self._ticket = False                # one may, as soon as it comes
        self._stop_before: int | None = None
        self._at_gate: list[tuple[Step, asyncio.Event]] = []
        self._looking: asyncio.Task | None = None

    # ---- what the player wants. Whoever calls this also lets the clock go on

    def play(self) -> None:
        self._stop_before, self._ticket, self._open = None, False, True
        self._let_go(len(self._at_gate))

    def one_step(self) -> None:
        """Finish what runs now. If nothing runs, do the next step. Then stop."""
        self._stop_before, self._ticket, self._open = None, False, False
        if not self._something_moves():
            self._ticket = not self._at_gate
            self._let_go(1)
        self._look_until_still()

    def run_to(self, id: int) -> None:
        """Stop before this step. ValueError if it has begun already, or is the next one."""
        step = next((step for step in self._steps if step.id == id), None)
        if step is None or step.status != "waiting":
            raise ValueError("only a later step can be a target: the lab cannot go back")
        if any(step is waiting for waiting, _ in self._at_gate) and not self._something_moves():
            raise ValueError("the lab stands in front of this step already")
        self.play_until(step)

    def play_until(self, step: Step) -> None:
        self._stop_before, self._ticket, self._open = step.id, False, True
        self._at_gate.sort(key=lambda pair: pair[0] is step)            # the target is the last one, and stays
        self._let_go(sum(waiting is not step for waiting, _ in self._at_gate))

    def finish(self) -> None:
        """The experiment is over."""
        for step in self._steps:
            if step.status == "waiting":
                step.status = "not_run"
        self.play()

    # ---- for the panel

    @property
    def held(self) -> bool:
        """Does the lab stand between two steps?"""
        return not self._open and not self._ticket and not self._something_moves()

    @property
    def stopping(self) -> bool:
        """Will it stop after what runs now?"""
        return not self._open and not self.held

    def as_data(self) -> list[dict]:
        next_ones = [step for step, _ in self._at_gate]
        return [{"id": step.id, "call": step.call, "text": step.text, "planned": step.planned, "begin": step.begin, "end": step.end,
                 "status": "warning" if step.problems and step.status == "done" else step.status, "problems": list(step.problems),
                 "next": any(step is one for one in next_ones), "blocked": step.status == "running" and self._waits_for_others(step)}
                for step in list(self._steps)]

    def problem(self, id: int | None, text: str) -> None:
        for step in self._steps:
            if step.id == id and text not in step.problems:
                step.problems.append(text)

    # ---- the run

    async def do(self, name: str, call, arguments: tuple, more: dict):
        """One call of the experiment, as a step."""
        step = self._arrive(name, call, arguments, more)
        try:
            await self._gate(step)
            step.status, step.task, step.begin = "running", asyncio.current_task(), self._lab.now()
            inside = STEP.set(step.id)
            try:
                result = await call(*arguments, **more)
            finally:
                STEP.reset(inside)
            step.status = "done"
            return result
        except asyncio.CancelledError:
            step.status = "waiting" if step.begin is None else "stopped"
            raise
        except BaseException as error:
            step.status = "failed"
            self.problem(step.id, str(error) or type(error).__name__)
            raise
        finally:
            step.end = self._lab.now() if step.begin is not None else None

    def _arrive(self, name: str, call, arguments: tuple, more: dict) -> Step:
        """The first step of the list that is the same call and has not begun; or a new one, behind the last that came."""
        arguments = _by_name(call, arguments, more)
        text = f"lab.{name}({_written(arguments)})"
        for place, step in enumerate(self._steps):
            if step.call == text and step.status == "waiting" and not any(step is waiting for waiting, _ in self._at_gate):
                break
        else:
            place, step = self._last, Step(next(self._ids), text, in_words(name, arguments), False)
            self._steps.insert(place, step)
        self._last = max(self._last, place + 1)
        return step

    async def _gate(self, step: Step) -> None:
        if step.id == self._stop_before:
            self._stop_before, self._open = None, False
        if self._open or self._ticket:
            self._ticket = False
        else:
            go = asyncio.Event()
            self._at_gate.append((step, go))
            self._look_until_still()
            try:
                await go.wait()
            finally:
                self._at_gate = [pair for pair in self._at_gate if pair[1] is not go]

    def _let_go(self, count: int) -> None:
        for step, go in self._at_gate[:count]:
            step.status = "running"             # at once: from now on something moves
            go.set()
        del self._at_gate[:count]

    def _something_moves(self) -> bool:
        return any(step.status == "running" and not self._waits_for_others(step) for step in self._steps)

    def _waits_for_others(self, step: Step) -> bool:
        """It has begun, but another plate is in its way. If that one is held, nothing will change."""
        return step.task is not None and self._lab.locks.is_waiting(step.task)

    def _look_until_still(self) -> None:
        if self._looking is None or self._looking.done():
            self._looking = asyncio.get_running_loop().create_task(self._pause_when_still())

    async def _pause_when_still(self) -> None:
        while not self._open:
            if self.held:
                return await self._lab.clock.pause()
            await asyncio.sleep(LOOK)


class StepLab:
    """The lab for an experiment. Its calls go through `steps`; everything else is the lab itself."""

    def __init__(self, lab, steps: Steps):
        self._lab, self._steps = lab, steps

    def __getattr__(self, name: str):
        found = getattr(self._lab, name)
        if name in CALLS:
            return _as_step(self._steps, name, found)
        return StepMachine(name, found, self._steps) if name in MACHINES else found


class StepMachine:
    def __init__(self, name: str, machine, steps: Steps):
        self._name, self._machine, self._steps = name, machine, steps

    def __getattr__(self, name: str):
        found = getattr(self._machine, name)
        if name.startswith("_") or name in NOT_FOR_EXPERIMENTS or not inspect.iscoroutinefunction(found):
            return found
        return _as_step(self._steps, f"{self._name}.{name}", found)


def _as_step(steps: Steps, name: str, call):
    @functools.wraps(call)
    async def step(*arguments, **more):             # `async`: Python then notices a forgotten `await` in the line of the experiment
        return await steps.do(name, call, arguments, more)
    return step


# ---- words

PLACES = {"incubator": "the incubator", "cold": "the cold store", "centrifuge.bucket1": "the centrifuge, bucket 1",
          "centrifuge.bucket2": "the centrifuge, bucket 2", "robot.in": "the pipetting robot (in)", "robot.out": "the pipetting robot (out)",
          "camera_reader": "the picture reader", "tecan": "the Tecan reader", "sealer": "the sealer", "capper": "the capper",
          "freezer": "the freezer", "stacker": "the stacker", "waste": "the waste bin", "rescue": "the rescue place",
          "turn.left": "the left turning place", "turn.middle": "the middle turning place", "turn.right": "the right turning place"}
WORDS = {"move": "Move {plate} to {to}", "sleep": "Wait {seconds}", "sleep_until": "Wait until lab time {t}",
         "centrifuge.spin": "Spin at {g:g} g for {duration}", "camera_reader.picture": "Photograph {plate}", "tecan.measure": "Measure {plate}",
         "sealer.seal": "Seal {plate}", "capper.open": "Open the tubes of {rack}", "capper.close": "Close the tubes of {rack}",
         "freezer.store": "Put {plate} into the freezer", "freezer.fetch": "Take {plate} out of the freezer",
         "stacker.next": "Bring a new plate from the stacker", "robot.take_in": "The robot takes in {plate}",
         "robot.put_out": "The robot puts out {plate}", "robot.pipette": "The robot pipettes"}
NO_NAME = {"robot.take_in": "the plate at its door", "robot.put_out": "the plate on its deck"}


def in_words(name: str, arguments: dict) -> str:
    """A call in plain words. A mistake in the call must not end here: the lab itself explains it."""
    told = {"plate": NO_NAME.get(name), **arguments}
    if told["plate"] is None:
        told["plate"] = NO_NAME.get(name)
    if isinstance(told.get("to"), str):
        told["to"] = PLACES.get(told["to"], told["to"])
    told |= {key: _duration(told[key]) for key in ("seconds", "t", "duration") if key in told}
    try:
        return WORDS[name].format(**told)
    except (KeyError, ValueError, TypeError):
        machine, _, method = name.rpartition(".")
        return f"{machine or 'lab'}: {method} {', '.join(map(str, arguments.values()))}".strip()


def _duration(seconds) -> str:
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or not 0 <= seconds < 1e9:
        return str(seconds)
    hours, rest = divmod(round(seconds), 3600)
    parts = [f"{value} {unit}" for value, unit in ((hours, "h"), (rest // 60, "min"), (rest % 60, "s")) if value]
    return " ".join(parts) or "0 s"


def _by_name(call, arguments: tuple, more: dict) -> dict:
    try:
        return dict(inspect.signature(call).bind(*arguments, **more).arguments)
    except TypeError:                               # too many or too few: the call itself says it better
        return {**{str(k): value for k, value in enumerate(arguments, 1)}, **more}


def _written(arguments: dict) -> str:
    """As it stands in an experiment: names and places as they are, numbers with their name, a function with its own name."""
    parts = []
    for name, value in arguments.items():
        if callable(value):
            parts.append(getattr(value, "__name__", name))
        elif isinstance(value, str):
            parts.append(f'"{value}"')
        else:
            parts.append(f"{value!r}" if name in ("seconds", "t") else f"{name}={value!r}")
    return ", ".join(parts)
