"""The same experiment once before the run, in no time: this gives the list of steps for the run panel.

    planned = rehearse(experiment, "g")         # [('lab.move("P1", "tecan")', "Move P1 to the Tecan reader"), ...]

The rules are those of the run: the real `Lab` with its reservations, and the same limits of the centrifuge and the robot. The machines
take their usual time, but the clock jumps over it: the loop below never waits, it only counts. No arm is computed, no picture is drawn.

The experiment's file is loaded a second time, so what it remembers and prints stays here. But a file that writes something to the
disk, or asks the internet, does that twice.
"""

import asyncio
import contextlib
import selectors
import threading
import time
import types

from pylabrobot.legacy.centrifuge import MicroSpin

from ..control.lab import Lab
from ..control.places import STORES, start_places
from ..control.simulated import SimulatedCentrifuge, TimedCentrifuge
from ..control.standins import stand_ins
from ..rooms.room import Room
from .experiment import Experiment
from .steps import Steps, StepLab

LIMIT = 3               # real seconds. Our longest experiment needs a third of a second
ARM, STORE = 20, 12     # lab seconds of half a trip, and of one plate in or out of an incubator: about, only for the order


class RehearsalFailed(Exception):
    """There is no list of steps. The text says why. The run itself can still go well, or it will explain the mistake better."""


def rehearse(experiment: Experiment, room: str, limit: float = LIMIT) -> list[tuple[str, str]]:
    """The calls of the experiment, and what they mean, in the order in which they begin. RehearsalFailed after `limit` real seconds.

    It runs in a thread of its own. If the file itself never comes back from something, the thread is left behind.
    """
    found: list = []

    def run() -> None:
        try:
            found.append(_run(experiment, room, time.perf_counter() + limit))
        except BaseException as error:
            found.append(error)
    thread = threading.Thread(target=run, daemon=True, name="rehearsal")
    thread.start()
    thread.join(limit + 0.5)
    if not found or isinstance(found[0], _TooLong):
        raise RehearsalFailed(f"it takes longer than {limit:g} seconds")
    if isinstance(found[0], BaseException):
        raise RehearsalFailed(str(found[0]) or type(found[0]).__name__)
    return found[0]


def _run(experiment: Experiment, room: str, deadline: float) -> list[tuple[str, str]]:
    main = experiment.load()
    main.__globals__["print"] = lambda *_, **__: None
    selector = _Jumping(deadline)
    loop = selector.loop = _Loop(selector)
    try:
        return loop.run_until_complete(_all_steps(main, experiment.plates, Room.load(room)))
    finally:
        _throw_away(asyncio.all_tasks(loop), loop, selector)
        loop.close()


def _throw_away(tasks: set[asyncio.Task], loop, selector) -> None:
    """After a rehearsal that did not come to its end: stop what still runs, and keep Python quiet about it."""
    if not tasks:
        return
    for task in tasks:
        task._log_destroy_pending = False
        task.cancel()
    selector.deadline = time.perf_counter() + 0.2
    with contextlib.suppress(_TooLong):
        loop.run_until_complete(asyncio.gather(*tasks, return_exceptions=True))


async def _all_steps(main, plates: dict[str, str], room: Room) -> list[tuple[str, str]]:
    clock = CountingClock()
    lab = Lab(room, clock, clock.watch, {}, None)
    places = start_places(room, plates)
    backend = MicroSpin("centrifuge", host="", backend=TimedCentrifuge(clock))
    others = stand_ins("nowhere:0", lab)
    for machine in others.values():
        machine.connect = _always(StandInsOnPaper(clock))
    lab.machines.update({"arm": ArmOnPaper(room, clock), **{name: IncubatorOnPaper(name, clock) for name in STORES},
                         "centrifuge": SimulatedCentrifuge(types.SimpleNamespace(centrifuge=backend, at_door=None), clock), **others})
    await lab.start(places)
    steps = Steps(lab)
    await main(StepLab(lab, steps))
    return [(step["call"], step["text"]) for step in steps.as_data()]


# ---- time that nobody waits for

class _TooLong(BaseException):
    """BaseException: an experiment that catches every error must not catch this one."""


class _Jumping(selectors.DefaultSelector):
    """Where an event loop would sleep until its next timer, this one puts the clock forward."""

    def __init__(self, deadline: float):
        super().__init__()
        self.loop, self.deadline = None, deadline

    def select(self, timeout=None):
        if time.perf_counter() > self.deadline:
            raise _TooLong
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

    async def work(self, seconds: float, since: float | None = None) -> float:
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
