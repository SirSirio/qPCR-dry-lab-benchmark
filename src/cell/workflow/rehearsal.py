"""The same experiment once before the run, in no time: this gives the list of steps for the run panel.

    rehearsal = Rehearsal(experiment, "g")      # starts a process, which loads PyLabRobot meanwhile
    rehearsal.run(start=41.5)                   # the lab time at which the experiment will begin. Waits for the answer
    rehearsal.steps, rehearsal.broken, rehearsal.why_none

The rules are those of the run: the real `Lab` with its reservations, and the same limits of the centrifuge and the robot. The machines
take their usual time, but the clock jumps over it: the loop below never waits, it only counts. No arm is computed, no picture is drawn.

It must not change the run that follows. So it has a process of its own, with its own modules and an empty folder to work in, and what
it prints is thrown away. If it takes too long it is ended, whatever it does. One thing remains: a file that is written with its full path,
or a question to the internet, happens twice. An experiment can ask `lab.rehearsal`.
"""

import argparse
import asyncio
import contextlib
import dataclasses
import json
import linecache
import os
import pathlib
import selectors
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import types

from pylabrobot.legacy.centrifuge import MicroSpin

from ..control.lab import Lab
from ..control.places import STORES, start_places
from ..control.simulated import SimulatedCentrifuge, TimedCentrifuge
from ..control.standins import stand_ins
from ..net import read_secret
from ..rooms.room import Room
from .experiment import Experiment
from .steps import Planned, Steps, StepLab

ROOT = pathlib.Path(__file__).resolve().parents[3]
LIMIT = 3               # real seconds. Our longest experiment needs less than one
LOADING = 30            # real seconds until PyLabRobot is loaded, on a busy computer
ARM, STORE = 20, 12     # lab seconds of half a trip, and of one plate in or out of an incubator: about, only for the order


@dataclasses.dataclass
class Broken:
    """The mistake at which the rehearsal stopped, and the line of the experiment."""
    text: str
    line: int = 0
    source: str = ""


class Rehearsal:
    def __init__(self, experiment: Experiment, room: str):
        self.steps: list[Planned] = []
        self.broken: Broken | None = None
        self.why_none = ""                  # why there is no list at all
        self.seconds = 0.0                  # of computing
        self._folder = tempfile.mkdtemp(prefix="cell-lab-rehearsal-")
        paths = [str(ROOT), *filter(None, [os.environ.get("PYTHONPATH")])]
        self.process = subprocess.Popen(
            [sys.executable, "-m", __name__, str(experiment.path), "--room", room], cwd=self._folder,
            env={**os.environ, "PYTHONPATH": os.pathsep.join(paths), "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"},
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def run(self, start: float, limit: float = LIMIT) -> None:
        """Do it, and wait for the end. It blocks: call it in a thread."""
        try:
            with self._ended_after(LOADING):
                ready = self.process.stdout.readline()
            if not ready:
                self.why_none = "the rehearsal did not start"
                return
            with self._ended_after(limit) as too_long:
                with contextlib.suppress(OSError):          # it has ended already
                    self.process.stdin.write(json.dumps({"start": start}) + "\n")
                    self.process.stdin.close()
                answer = self.process.stdout.read()
            if not answer:
                self.why_none = f"the rehearsal took longer than {limit:g} second{'s' * (limit != 1)}" if too_long.is_set() else "the rehearsal broke off"
                return
            found = json.loads(answer)
            self.steps = [Planned(**{**step, "words": tuple(step["words"])}) for step in found["steps"]]
            self.broken, self.seconds = found["broken"] and Broken(**found["broken"]), found["seconds"]
        finally:
            self.close()

    def close(self) -> None:
        """End it, also in the middle."""
        self.process.kill()
        self.process.wait()
        self.process.stdout.close()
        with contextlib.suppress(OSError):
            self.process.stdin.close()
        shutil.rmtree(self._folder, ignore_errors=True)

    @contextlib.contextmanager
    def _ended_after(self, seconds: float):
        passed = threading.Event()

        def end():
            passed.set()
            self.process.kill()
        timer = threading.Timer(seconds, end)
        timer.start()
        try:
            yield passed
        finally:
            timer.cancel()


# ---- in the process of the rehearsal

def main(path: str, room: str) -> None:
    """What the experiment prints goes nowhere; our answer goes to the place where the output went before."""
    answer = os.fdopen(os.dup(1), "w", encoding="utf-8")
    nowhere = os.open(os.devnull, os.O_WRONLY)
    os.dup2(nowhere, 1)
    print("ready", file=answer, flush=True)
    start = read_secret()["start"]
    begin = time.process_time()
    steps, broken = rehearse(Experiment.read(path), room, start)
    json.dump({"steps": [vars(step) for step in steps], "broken": broken and vars(broken), "seconds": time.process_time() - begin}, answer)
    answer.flush()
    os._exit(0)             # whatever the experiment has left behind


def rehearse(experiment: Experiment, room: str, start: float) -> tuple[list[Planned], Broken | None]:
    selector = _Jumping()
    loop = selector.loop = _Loop(selector)
    loop.ahead = start
    asyncio.set_event_loop(loop)
    steps, broken = [], None
    try:
        steps = loop.run_until_complete(_prepare(experiment.plates, Room.load(room)))
        loop.run_until_complete(_perform(experiment, steps))
    except BaseException as error:
        broken = _explain(error, experiment.path)
    data = steps.as_data() if steps else []
    names = [field.name for field in dataclasses.fields(Planned)]
    done = [Planned(**{name: getattr(step, name) for name in names}) for step in steps.all] if steps else []
    failed = [k for k, step in enumerate(data) if step["status"] == "failed"]
    if broken and failed:
        done[failed[0]].trouble = broken.text
    return done, broken


def _explain(error: BaseException, path: pathlib.Path) -> Broken:
    text = str(error) or type(error).__name__
    if isinstance(error, EOFError):
        text = "input() does not work in an experiment. Write the value into the file"
    lines = [call.lineno for call in traceback.extract_tb(error.__traceback__) if os.path.normcase(call.filename) == os.path.normcase(path)]
    line = lines[-1] if lines else 0
    return Broken(text, line, linecache.getline(str(path), line).strip() if line else "")


async def _prepare(plates: dict[str, str], room: Room) -> Steps:
    clock = CountingClock()
    lab = Lab(room, clock, clock.watch, {}, None)
    lab.rehearsal = True
    places = start_places(room, plates)
    backend = MicroSpin("centrifuge", host="", backend=TimedCentrifuge(clock))
    others = stand_ins("nowhere:0", lab)
    for machine in others.values():
        machine.connect = _always(StandInsOnPaper(clock))
    lab.machines.update({"arm": ArmOnPaper(room, clock), **{name: IncubatorOnPaper(name, clock) for name in STORES},
                         "centrifuge": SimulatedCentrifuge(types.SimpleNamespace(centrifuge=backend, at_door=None), clock), **others})
    before = asyncio.get_running_loop().ahead
    await lab.start(places)
    asyncio.get_running_loop().ahead = before       # in the real lab the machines have started already
    await clock.leave()
    lab._tasks.clear()
    return Steps(lab)


async def _perform(experiment: Experiment, steps: Steps) -> None:
    lab = steps.lab
    await lab.clock.join()                          # as in `Lab.start`: the task that runs the experiment takes part
    lab._tasks.add(asyncio.current_task())
    await experiment.load()(StepLab(lab, steps))


# ---- time that nobody waits for

class _Jumping(selectors.DefaultSelector):
    """Where an event loop would sleep until its next timer, this one puts the clock forward."""

    loop = None

    def select(self, timeout=None):
        ready = super().select(0 if timeout is not None else 0.02)      # None: no timer at all, so only a thread could bring news
        if not ready and timeout:
            self.loop.ahead += timeout
        return ready


class _Loop(asyncio.SelectorEventLoop):
    ahead = 0.0

    def time(self) -> float:
        return self.ahead


class CountingClock:
    """What `Lab` and the machines need of clock/client.py, on the loop above. Work and sleep are the same here."""

    def __init__(self):
        self._members: set = set()
        self.watch = types.SimpleNamespace(now=lambda: asyncio.get_running_loop().time(), close=lambda: None)

    async def now(self) -> float:
        return self.watch.now()

    async def join(self) -> None:
        self._members.add(asyncio.current_task())

    async def leave(self) -> None:
        self._members.discard(asyncio.current_task())

    def takes_part(self, task) -> bool:
        return task in self._members

    async def sleep_until(self, t: float) -> float:
        await asyncio.sleep(max(0, t - self.watch.now()))
        return self.watch.now()

    async def work(self, seconds: float, since: float | None = None, scenes: list | None = None) -> float:
        return await self.sleep_until((self.watch.now() if since is None else since) + seconds)


# ---- machines that only take time. `Lab` itself knows where the plates are

class _OnPaper:
    async def start(self, plates=None) -> None:
        pass

    async def stop(self) -> None:
        pass

    def state(self) -> dict:
        return {"state": "ready"}


class ArmOnPaper(_OnPaper):
    def __init__(self, room: Room, clock):
        self._clock = clock

    def grips(self, spot) -> set[str]:
        return set(spot.grips)

    async def pick(self, plate, spot, grip, done) -> None:
        await self._clock.work(ARM)
        await done()
        await self._clock.work(ARM)

    place = pick


class IncubatorOnPaper(_OnPaper):
    def __init__(self, name: str, clock):
        self._name, self._clock, self._slots = name, clock, {}

    async def start(self, plates: dict[int, str]) -> None:
        self._slots = {plate: slot for slot, plate in plates.items()}

    def slot_for(self, plate: str) -> int:
        """The plate's own slot is kept for it, as in incubator.py."""
        slot = self._slots.get(plate) or next((slot for slot in range(1, 33) if slot not in self._slots.values()), None)
        if slot is None:
            raise ValueError(f"{self._name}: no free slot for {plate}")
        return slot

    async def fetch(self, plate: str) -> None:
        await self._clock.work(STORE)

    async def store(self, plate: str) -> None:
        self._slots[plate] = self.slot_for(plate)
        await self._clock.work(STORE)


class StandInsOnPaper:
    def __init__(self, clock):
        self._clock = clock

    async def call(self, op: str, seconds: float = 0, **_) -> dict:
        await self._clock.work(seconds)
        return {"result": "done"}

    async def close(self) -> None:
        pass


def _always(value):
    async def give():
        return value
    return give


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Tries an experiment out and tells its steps. Only for run.py.")
    parser.add_argument("experiment")
    parser.add_argument("--room", required=True)
    wanted = parser.parse_args()
    main(wanted.experiment, wanted.room)
