"""What the page may ask for. Nothing about the web is in here, and nothing is worked out here: the plan comes from gels/plan.py.

One run at a time. Its robot lives in a process of its own (runs.py), so whatever happens there, the page goes on. The next one is started before
somebody needs it, because that takes some seconds.
"""

import concurrent.futures
import itertools
import json
import pathlib
import threading
import time
from dataclasses import dataclass, field

from src.cell.referee.supervisor import ROOT

from ..gels.plan import Choices, make_plan, read_choices
from ..gels.tips import SINGLE_TIPS, STRIP_TIPS, Tips
from .runs import Gone, RobotProcess

SLOTS = {str(slot): slot for slot in (STRIP_TIPS, SINGLE_TIPS)}
LOOK = 0.25             # real seconds between two questions to the robot
LIVE = ("starting", "ready", "running", "paused")
OVER = ("finished", "stopped", "failed")
START_AGAIN = f'& "{ROOT / "gel.cmd"}"'             # in PowerShell, whatever folder it stands in
TO_THE_PICTURE, TRIAL_FOR_A_STRIP = 6, 0.5          # real seconds from Start, about, on the owner's laptop


class Refused(Exception):
    """What the person can read. `status` as in the web: 400 the question makes no sense, 409 it does not fit now."""

    def __init__(self, status: int, text: str, field: str | None = None):
        super().__init__(text)
        self.status, self.field = status, field


@dataclass
class Run:
    """How the run goes, for the page. `state`: none, starting, ready, running, paused, finished, stopped, failed."""
    state: str = "none"
    text: str = ""
    choices: dict | None = None
    viewer: str | None = None       # the address of the 3D lab, as long as it stands
    step: int = 0
    of: int = 0
    seconds_left: float | None = None       # of the robot's time
    plan: dict | None = None        # what this run does, also when the tips and the choices on the page have changed since
    ended: str | None = None        # 2026-12-29T10:42
    gel: dict | None = None         # what is in the gels for sure, and what is not sure: see loaded.py
    done: int = 0                   # steps that are finished
    unsure: int | None = None       # the number of the step that has begun and is not finished
    simulated: bool = True
    remarks: list = field(default_factory=list)     # what went another way than the plan, one sentence for each
    details: str | None = None      # of an error that has no words of ours: what Python said
    slot: str | None = None         # a new tip rack in this slot would help
    begins_at: float = 0.0          # when the 3D picture will be there, about: `time.monotonic()`
    number: int = field(default_factory=itertools.count(1).__next__)

    def as_data(self) -> dict:
        """`start_again`: what one types in PowerShell when the program has ended. `starts_in`: seconds until the 3D picture is there, about."""
        told = dict(vars(self))
        left = told.pop("begins_at") - time.monotonic()
        return told | {"start_again": START_AGAIN, "starts_in": max(1, round(left)) if told["state"] == "starting" else None}


class Desk:
    """`folder`: where tips.json and last.json are kept. `robot(name)`: makes a RobotProcess, or something like it for a test."""

    def __init__(self, folder: pathlib.Path, robot, say=lambda text: None):
        self.folder, self.say = pathlib.Path(folder), say
        self.tips_file = self.folder / "tips.json"
        self._make, self._names = robot, itertools.count(1)
        self._lock = threading.RLock()                      # for who has which robot, and for the choices
        self._hearing = threading.Lock()                    # for asking a robot and writing down its answer, see `_hear`
        self._run, self._robot = Run(), None
        self._racks_before: dict[int, list[str]] = {}       # slot -> what was used in the rack that was taken out: for an undo
        self._last = self._read_last()
        self._closed = threading.Event()
        self._robots: set = set()                           # all that live
        self._next: concurrent.futures.Future | None = None
        self._next = self._get_one_ready()
        self._tried = None                                  # what the robot that waits has tried out, see `_now`
        threading.Thread(target=self._try_ahead, daemon=True, name="trial runs").start()

    # ---- the plan

    def plan(self, words: dict[str, str] | None = None) -> dict:
        """`words` as in the address of the page. Without any: the last choices."""
        try:
            self._last = read_choices(words) if words else self._last
        except ValueError as error:
            raise Refused(400, str(error)) from error
        return make_plan(self._last, self._tips()).to_json()

    def new_rack(self, slot: str) -> dict:
        """The person has put a new rack into this slot."""
        number = self._slot(slot)
        with self._lock:
            self._no_run("A rack can be changed when the run is over.")
            try:
                tips = Tips.load(self.tips_file)
            except ValueError:                              # the file is broken: about the other rack nobody knows anything
                self.tips_file.unlink()
                tips = Tips.load(self.tips_file)
                other = next(one for one in SLOTS.values() if one != number)
                tips.used(other, *(f"{row}{column}" for row in "ABCDEFGH" for column in range(1, 13)))
            before = tips.gone(number)
            try:
                tips.new_rack(number)
            except PermissionError as error:
                raise Refused(409, "Another program holds the memory of the tips just now. Nothing has changed: try it again.", "tips") from error
            self._racks_before[number] = before
        return self.plan()

    def old_rack(self, slot: str) -> dict:
        """It was a mistake: the rack from before is still there."""
        number = self._slot(slot)
        with self._lock:
            self._no_run("A rack can be changed when the run is over.")
            if number not in self._racks_before:
                raise Refused(409, "There is nothing to take back: no new rack was put in since the last run.")
            self._tips().used(number, *self._racks_before.pop(number))
        return self.plan()

    # ---- the run

    def start(self, words: dict[str, str], theme: str = "light") -> dict:
        """Start means go. What is wrong with the choices is said here; what the trial run finds stands in `run`, a moment later."""
        with self._lock:
            self._no_run("A run goes on already.")
            plan = self.plan(words)
            if not plan["ready"]:
                stops = [message for message in plan["messages"] if message["level"] == "stop"]
                raise Refused(409, " ".join(message["text"] for message in stops), stops[0]["field"])
            self._write_last()
            self._racks_before.clear()
            before, self._robot = self._robot, None
            tried = self._tried == self._now()
            wait = TO_THE_PICTURE + (0 if tried else TRIAL_FOR_A_STRIP * plan["choices"]["strips"])
            run = self._run = Run("starting", "The robot gets ready.", plan["choices"], of=len(plan["steps"]), plan=plan,
                                  begins_at=time.monotonic() + wait)
        threading.Thread(target=self._go, args=(run, before, theme), daemon=True, name="gel run").start()
        return {"ok": True, "run": run.as_data()}

    def stop(self) -> dict:
        """The run ends where it is. The tips that it has used stay used."""
        with self._lock:
            run, robot = self._run, self._robot
        if run.state in LIVE:
            if not robot:
                raise Refused(409, "The robot is just getting ready. Try it again in a moment.")
            self._hear(run, robot, "stop")
        return run.as_data()

    def run(self) -> dict:
        with self._lock:
            run, robot = self._run, self._robot
        if run.state in ("ready", "running", "paused") and robot:       # who comes back from the 3D page must see at once that its run has ended
            self._hear(run, robot, "how")
        return run.as_data()

    def close(self) -> None:
        """Ends every process."""
        self._closed.set()
        with self._lock:
            robots = list(self._robots)
        for robot in robots:
            robot.end()

    # ---- in a thread of its own, one for each run

    def _go(self, run: Run, before, theme: str) -> None:
        robot = None
        try:
            if before:
                self._end(before)                           # the picture of the last run goes now
            robot = self._take_one()
            with self._lock:
                self._robot = robot
            self.say(f"A run begins: {run.choices['strips']} strips.")
            self._hear(run, robot, "go", choices=run.choices, theme=theme)
            while run.state in LIVE and not self._closed.wait(LOOK):
                self._hear(run, robot, "how")
        except Exception as error:
            self._broken(run, f"The 3D lab did not start: {error}")
        with self._lock:
            if self._run is not run or self._closed.is_set():
                return                                      # somebody has pressed Start already, and that run looks after its own robot
            if robot and not run.viewer:                    # nobody can look at it any more
                self._robot = None
                self._end(robot)
            self._next = self._next or self._get_one_ready()
        while run.viewer and self._robot is robot and not self._closed.wait(4 * LOOK):      # the picture stays until the next run
            try:
                robot.ask("how")
            except Gone:
                run.viewer = None

    def _hear(self, run: Run, robot, op: str, **more) -> None:
        """Asks the robot, and writes its answer down before anybody else asks: or an old answer could come after a newer one, and a run that was
        stopped would go on for ever on the page."""
        with self._hearing:
            if run.state not in LIVE:
                return
            try:
                self._take(run, robot.ask(op, **more))
            except Gone:
                self._broken(run, f"The 3D lab has ended by itself. Its last words are in {robot.log}.")

    def _take(self, run: Run, told: dict) -> None:
        """What the robot said last. Nobody reads a half of it: the page gets a copy, and one that is a moment old does no harm."""
        over = told["state"] != run.state and told["state"] in OVER
        if over:
            run.ended = clock_now()                         # first, so that nobody sees an end without its time
        # the state comes last: it says that the rest is there
        for name in ("text", "viewer", "step", "seconds_left", "gel", "done", "unsure", "remarks", "details", "slot", "state"):
            setattr(run, name, told[name])
        if over:
            self.say(run.text)

    def _broken(self, run: Run, text: str) -> None:
        if not self._closed.is_set():
            run.text, run.viewer, run.ended, run.state = f"{text} The tips that it has taken count as used.", None, clock_now(), "failed"
            self.say(run.text)

    # ---- robots that wait

    def _try_ahead(self) -> None:
        """The robot that waits tries out what the page shows, as soon as nobody has changed it for a moment. So it is done when Start is pressed."""
        before = None
        while not self._closed.wait(LOOK):
            future = self._next
            if not future or self._run.state in LIVE or not future.done() or future.exception():
                continue
            robot = future.result()
            try:
                now = self._now()
                if now == before != self._tried and make_plan(self._last, self._tips()).ready:
                    robot.ask("try", choices=vars(self._last))
                    self._tried = now
                before = now
            except (Refused, Gone, RuntimeError):
                pass                                        # Start will meet the same trouble, and say it

    def _now(self) -> tuple:
        """What a trial run depends on."""
        return self._next, self._last, *(tuple(self._tips().gone(slot)) for slot in SLOTS.values())

    def _get_one_ready(self) -> concurrent.futures.Future:
        """Not with a ThreadPoolExecutor: Python would wait for it at the end."""
        found: concurrent.futures.Future = concurrent.futures.Future()

        def make() -> None:
            try:
                robot = self._make(f"robot-{next(self._names)}")
            except BaseException as error:
                found.set_exception(error)
                return
            with self._lock:
                self._robots.add(robot)
            if self._closed.is_set():
                self._end(robot)
            found.set_result(robot)
        threading.Thread(target=make, daemon=True, name="the next robot").start()
        return found

    def _take_one(self):
        """The one that waits, if it is alive and knows the files as they are now. Else a fresh one. Nobody gets the same one a second time."""
        with self._lock:
            waiting, self._next = self._next, None
        try:
            robot = waiting and waiting.result()
            if robot and not robot.is_old:
                robot.ask("how")
                return robot
        except Exception:
            robot = None                                    # then the fresh one says what is wrong, if it is still wrong
        if robot:
            self._end(robot)
        return self._get_one_ready().result()

    def _end(self, robot) -> None:
        robot.end()
        with self._lock:
            self._robots.discard(robot)

    # ---- the small things

    def _tips(self) -> Tips:
        try:
            return Tips.load(self.tips_file)
        except ValueError as error:
            raise Refused(400, f"{error}", "tips") from error

    def _slot(self, slot: str) -> int:
        if str(slot) not in SLOTS:
            raise Refused(400, f"There is no tip rack in slot {slot}.", "tips")
        return SLOTS[str(slot)]

    def _no_run(self, text: str) -> None:
        if self._run.state in LIVE:
            raise Refused(409, text)

    def _read_last(self) -> Choices:
        try:
            told = json.loads((self.folder / "last.json").read_text(encoding="utf-8"))
            return read_choices(as_words(told))
        except (OSError, ValueError, AttributeError, TypeError, KeyError):
            return Choices()

    def _write_last(self) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / "last.json").write_text(json.dumps(vars(self._last)), encoding="utf-8")


def clock_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M")


def as_words(choices: dict) -> dict[str, str]:
    """The choices as the plan's JSON has them ("ladders": {"1-1": "ladder_1", ...}, the same for "ladders_start") -> as in the address of the page. Words stay as they are."""
    words = {name: value for name, value in choices.items() if name not in ("ladders", "ladders_start")}
    for name, single in (("ladders", "ladder"), ("ladders_start", "ladder_start")):
        ladders = choices.get(name)
        if isinstance(ladders, dict):
            words |= {f"{single}_{place.replace('-', '_')}": ladder for place, ladder in ladders.items()}
        elif isinstance(ladders, list):
            words[name] = ",".join(map(str, ladders))
        elif ladders:
            words[name] = ladders
    return words


def one_robot(folder: pathlib.Path, tips: pathlib.Path, home: str):
    """What `Desk` needs to make its robots."""
    return lambda name: RobotProcess(folder, name, tips, home)
