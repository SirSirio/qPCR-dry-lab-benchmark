"""The experiment as a list of steps, for the run panel: what is done, what comes next, and a stop between two steps.

    steps = Steps(lab, rehearsal.steps)
    await main(StepLab(lab, steps))         # the experiment sees a lab as always
    steps.one_step()                        # from the panel: do one step, then stop

A step is one call of the experiment: `lab.move`, `lab.tecan.measure`, `lab.sleep` ... An experiment is free Python, so nobody can
read its steps from the file. The list comes from a rehearsal (rehearsal.py). What really happens has the last word, see `_find`: a step
with other numbers takes the real ones, a call that the rehearsal did not have is put in, and a step that never came is "not run".

A stop is always between two steps. The next one waits in `_gate`, and when nothing else moves the lab clock is paused.
Going back is not possible: plates have really moved.
"""

import asyncio
import contextvars
import functools
import inspect
import itertools
import linecache
import sys
from dataclasses import dataclass, field

LOOK = 0.05         # real seconds between two looks whether everything stands still, while a stop is wanted
STEP: contextvars.ContextVar[int | None] = contextvars.ContextVar("step", default=None)     # also in all tasks that a step starts
CALLS = ("move", "sleep", "sleep_until")
MACHINES = ("centrifuge", "camera_reader", "tecan", "sealer", "capper", "freezer", "stacker", "robot")
NOT_FOR_EXPERIMENTS = ("start", "stop", "connect", "bring")


@dataclass
class Planned:
    """A step as the rehearsal saw it."""
    call: str                               # with the values that it had: lab.move("P1", "tecan")
    text: str                               # in plain words
    name: str                               # "move", "tecan.measure"
    words: tuple[str, ...] = ()             # its values that are words: plates and places
    file: str = ""                          # the line of the experiment
    line: int = 0
    source: str = ""
    trouble: str = ""                       # the rehearsal stopped in this step, and why


@dataclass
class Step(Planned):
    id: int = 0                             # stays the same, also if another step is put in before it
    planned: bool = False                   # the rehearsal had it
    status: str = "waiting"                 # running, done, failed, stopped, not_run
    begin: float | None = None              # lab seconds
    end: float | None = None
    problems: list[str] = field(default_factory=list)
    task: asyncio.Task | None = None


class Steps:
    """`planned`: the steps of a rehearsal, or nothing."""

    def __init__(self, lab, planned: list[Planned] = (), note: str = "", ending: str = ""):
        self.note, self.ending = note, ending       # for the panel: above and below the list
        self.message = ""                   # why the lab stopped somewhere else than it was told, or did not stop
        self.lab, self._ids = lab, itertools.count(1)
        self.all = [Step(**vars(step), id=next(self._ids), planned=True) for step in planned]
        self._last = 0                      # so many places of the list are used up: a new step comes after them
        self._open = True                   # may the next step begin?
        self._ticket = False                # one may, as soon as it comes
        self._stop_before: int | None = None
        self._at_gate: list[tuple[Step, asyncio.Event]] = []
        self._looking: asyncio.Task | None = None

    # ---- what the player wants. Whoever calls this also lets the clock go on

    def play(self) -> None:
        """Go on, without a stop. A target of `run_to` is forgotten."""
        self.message = ""
        self._stop_before, self._ticket, self._open = None, False, True
        self._let_go(len(self._at_gate))

    def one_step(self) -> None:
        """Finish what runs now. If nothing runs, do the next step. Then stop."""
        self.message = ""
        self._stop_before, self._ticket, self._open = None, False, False
        if not self._something_moves():
            self._ticket = not self._at_gate
            self._let_go(1)
        self._look_until_still()

    def run_to(self, id: int) -> None:
        """Stop before this step. ValueError if it has begun already, or is the next one."""
        step = next((step for step in self.all if step.id == id), None)
        if step is None or step.status != "waiting":
            raise ValueError("only a later step can be a target: the lab cannot go back")
        if any(step is waiting for waiting, _ in self._at_gate) and not self._something_moves():
            raise ValueError("the lab stands in front of this step already")
        self.message = ""
        self._stop_before, self._ticket, self._open = step.id, False, True
        self._at_gate.sort(key=lambda pair: pair[0] is step)            # the target is the last one, and stays
        self._let_go(sum(waiting is not step for waiting, _ in self._at_gate))

    def finish(self) -> None:
        """The experiment is over."""
        never = self._named(self._stop_before) + " never came, so the lab did not stop there." if self._stop_before else ""
        for step in self.all:
            if step.status == "waiting":
                step.status = "not_run"
        self.play()
        self.message = never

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
                 "file": step.file, "line": step.line, "source": step.source, "trouble": step.trouble, "target": step.id == self._stop_before,
                 "status": "warning" if step.problems and step.status == "done" else step.status, "problems": list(step.problems),
                 "next": any(step is one for one in next_ones), "blocked": step.status == "running" and self._waits_for_others(step)}
                for step in list(self.all)]

    def problem(self, id: int | None, text: str) -> None:
        for step in self.all:
            if step.id == id and text not in step.problems:
                step.problems.append(text)

    # ---- the run

    async def do(self, name: str, call, arguments: tuple, more: dict, file: str, line: int):
        """One call of the experiment, as a step. `file` and `line`: where it stands."""
        step = self._arrive(name, _by_name(call, arguments, more), file, line)
        try:
            await self._gate(step)
            step.status, step.task, step.begin = "running", asyncio.current_task(), self.lab.now()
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
            step.end = self.lab.now() if step.begin is not None else None

    def describe(self, name: str, arguments: dict, file: str, line: int) -> Planned:
        """What the list says about a call. Another lab has other words: then a subclass has its own."""
        return Planned(f"lab.{name}({_written(arguments)})", in_words(name, arguments), name,
                       tuple(value for value in arguments.values() if isinstance(value, str)), file, line, linecache.getline(file, line).strip())

    def _arrive(self, name: str, arguments: dict, file: str, line: int) -> Step:
        real = self.describe(name, arguments, file, line)
        step = self._find(real)
        if step:
            for key, value in vars(real).items():       # the real values. `trouble` goes, too: now we shall see
                setattr(step, key, value)
        else:
            step = Step(**vars(real), id=next(self._ids))
            self.all.insert(self._last, step)
        self._last = max(self._last, self._place(step.id))
        return step

    def _find(self, real: Planned) -> Step | None:
        """The step of the rehearsal that this call is. The first one in the list counts that has not come yet and fits best:

        the same line of the file and the same plates and places; else only the same plates and places; else only the same line.
        Numbers do not count. They are often worked out, for example from the lab time, and are then a little different in every run.
        """
        come = [waiting for waiting, _ in self._at_gate]
        left = [step for step in self.all if step.status == "waiting" and step.name == real.name and not any(step is one for one in come)]
        for fits in (lambda step: (step.words, step.line) == (real.words, real.line), lambda step: step.words == real.words,
                     lambda step: step.line == real.line and step.line):
            if found := next(filter(fits, left), None):
                return found
        return None

    def _place(self, id: int) -> int:
        """Its number in the list, as people count."""
        return next(k for k, step in enumerate(self.all, 1) if step.id == id)

    def _named(self, id: int) -> str:
        return f"Step {self._place(id)} ({self.all[self._place(id) - 1].text})"

    async def _gate(self, step: Step) -> None:
        if step.id == self._stop_before:
            self._stop_before, self._open = None, False
        elif self._stop_before and step.planned and self._place(step.id) > self._place(self._stop_before):
            self.message = (f"{self._named(self._stop_before)} did not come. Your experiment went on with step {self._place(step.id)}, "
                            "so the lab stopped here.")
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
        return any(step.status == "running" and not self._waits_for_others(step) for step in self.all)

    def _waits_for_others(self, step: Step) -> bool:
        """It has begun, but another plate is in its way. If that one is held, nothing will change."""
        return step.task is not None and self.lab.locks.is_waiting(step.task)

    def _look_until_still(self) -> None:
        if self._looking is None or self._looking.done():
            self._looking = asyncio.get_running_loop().create_task(self._pause_when_still())

    async def _pause_when_still(self) -> None:
        while not self._open:
            if self.held:
                return await self.lab.clock.pause()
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
    def step(*arguments, **more):
        where = sys._getframe(1)                    # the line of the experiment that calls. A forgotten `await` is found by it, too: run.py
        return steps.do(name, call, arguments, more, where.f_code.co_filename, where.f_lineno)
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
    if name == "sleep_until" and told.get("t") == 0:
        return "Begin at once"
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
