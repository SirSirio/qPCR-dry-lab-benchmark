"""A lab without processes: machines of a few lines, one hidden truth, and a clock that counts by itself.

Everything takes a random number of turns of the event loop, always the same for the same seed. The machines
are strict: whatever would be a crash in a real lab is an AssertionError here.
"""

import asyncio
import contextlib
import random

from src.cell.control.arm import EmptyGrip
from src.cell.control.lab import Lab
from src.cell.control.places import start_places
from src.cell.rooms.room import Room

ROOMS = {version: Room.load(version) for version in "gf"}
STEPS_WITHOUT_NEWS = 5000       # turns of the event loop; a healthy move needs about 100


class FakeClock:
    """Work moves the time on. Sleepers wake only when nobody takes part any more who is awake, like the real clock."""

    def __init__(self):
        self.t, self.members, self.sleepers = 0.0, set(), []

    def now(self) -> float:
        return self.t

    async def state(self):
        return {"time": self.t, "speed": 20, "paused": False, "rate": 1}

    def takes_part(self, task):
        return task in self.members and not task.done()

    async def join(self):
        self.members.add(asyncio.current_task())
        asyncio.current_task().add_done_callback(lambda task: self._jump())
        await asyncio.sleep(0)

    async def leave(self):
        await asyncio.sleep(0)
        self.members.discard(asyncio.current_task())
        self._jump()
        await asyncio.sleep(0)

    async def sleep_until(self, t):
        await asyncio.sleep(0)
        self.sleepers.append((t, asyncio.current_task(), wake := asyncio.Event()))
        self._jump()
        await wake.wait()

    def _jump(self):
        asleep = {task for _, task, _ in self.sleepers}
        if self.sleepers and all(task in asleep or task.done() for task in self.members):
            first = min(self.sleepers, key=lambda sleeper: sleeper[0])
            self.sleepers.remove(first)
            self.t = max(self.t, first[0])
            first[2].set()

    async def close(self):
        pass


class Truth:
    """Where the plates really are."""

    def __init__(self, clock: FakeClock, seed: int):
        self.clock, self.random = clock, random.Random(seed)
        self.place: dict[str, str] = {}
        self.lies: dict[str, str] = {}  # plate -> "along" or "across" the room, if the arm has put it down there
        self.open_bucket = None
        self.arm_inside = False         # in the door of the centrifuge
        self.fail_at: dict[str, BaseException] = {}     # "arm.pick" -> the error of the next one
        self.calls: list[str] = []

    async def work(self, seconds: float) -> None:
        self.clock.t += seconds
        for _ in range(self.random.randrange(1, 9)):
            await asyncio.sleep(0)

    def carry(self, plate: str, start: str, target: str) -> None:
        assert self.place[plate] == start, f"{plate} is at {self.place[plate]}, not at {start}"
        assert target == "gone" or target not in self.place.values(), f"{target} is full"
        self.place[plate] = target
        self.lies.pop(plate, None)      # a machine puts every plate down as `lies_at` says

    def begin(self, act: str) -> None:
        self.calls.append(act)


class FakeMachine:
    def __init__(self, name: str, truth: Truth):
        self.name, self.truth, self.busy = name, truth, False

    @contextlib.contextmanager
    def at_work(self, act: str):
        assert not self.busy, f"{self.name} does two things at once"
        self.busy = True
        self.truth.begin(f"{self.name}.{act}")
        try:
            yield
        finally:
            self.busy = False

    def fail(self, moment: str) -> None:
        if error := self.truth.fail_at.pop(f"{self.name}.{moment}", None):
            raise error

    async def start(self, plates=None):
        self.slots = {plate: slot for slot, plate in (plates or {}).items()}

    async def stop(self):
        pass

    def state(self):
        return {"state": "ready", "last_messages": ["> hello"], "secret": 42}


class FakeIncubator(FakeMachine):
    def slot_for(self, plate):
        if plate in self.slots:
            return self.slots[plate]
        for slot in range(1, 33):
            if slot not in self.slots.values():
                return slot
        raise ValueError(f"{self.name}: no free slot for {plate}")

    async def fetch(self, plate):
        with self.at_work("fetch"):
            await self.truth.work(12)
            self.fail("fetch")
            self.truth.carry(plate, f"{self.name}.slot{self.slots[plate]}", self.name)

    async def store(self, plate):
        with self.at_work("store"):
            await self.truth.work(12)
            self.fail("store")
            self.slots[plate] = self.slot_for(plate)
            self.truth.carry(plate, self.name, f"{self.name}.slot{self.slots[plate]}")


class FakeCentrifuge(FakeMachine):
    def _shut(self):
        assert not self.truth.arm_inside, "the door shuts on the arm"
        self.truth.open_bucket = None

    async def present(self, bucket):
        with self.at_work("present"):
            self._shut()
            await self.truth.work(4)
            self.fail("present")
            self.truth.open_bucket = f"centrifuge.bucket{bucket}"

    async def spin(self, g, duration):
        with self.at_work("spin"):
            self._shut()
            await self.truth.work(duration)
            self.fail("spin")

    def state(self):
        return {**super().state(), "door": "open" if self.truth.open_bucket else "closed"}


def lies_at(spot, grip=None):
    """How a plate lies there if the arm holds it by these sides. Without `grip`: how people and machines put it down."""
    grip = grip or next(iter(spot.grips))
    comes_along_the_room = spot.grips[grip][0].inward[0] != 0
    return "along" if comes_along_the_room == (grip == "long") else "across"


class FakeArm(FakeMachine):
    held_by = None                      # the sides that the jaws touch

    def grips(self, spot):
        return set(spot.grips)

    async def pick(self, plate, spot, grip, on_grip=None):
        with self.at_work("pick"), self._reach(spot, grip):
            await self.truth.work(5)
            self.fail("pick")
            if self.truth.place[plate] != spot.name:
                raise EmptyGrip(plate, spot.name, f"the jaws closed on nothing: {plate} is not at {spot.name}")
            lies = self.truth.lies.get(plate, lies_at(spot))
            assert lies == lies_at(spot, grip), f"{plate} lies {lies} the room at {spot.name}: the {grip} grip misses it"
            self.held_by = grip
            self.truth.carry(plate, spot.name, "arm")
            await on_grip()
            await self.truth.work(5)
            self.fail("pick, going out")

    async def place(self, plate, spot, grip, on_release=None):
        with self.at_work("place"), self._reach(spot, grip):
            await self.truth.work(5)
            self.fail("place")
            assert grip == self.held_by, f"the jaws hold {plate} by its {self.held_by} sides, not by the {grip} ones"
            self.truth.carry(plate, "arm", "gone" if spot.name == "waste" else spot.name)
            self.truth.lies[plate] = lies_at(spot, grip)
            await on_release()
            await self.truth.work(5)
            self.fail("place, going out")

    @contextlib.contextmanager
    def _reach(self, spot, grip):
        assert grip in spot.grips
        if spot.name.startswith("centrifuge."):
            assert self.truth.open_bucket == spot.name, f"the door is not open at {spot.name}"
            self.truth.arm_inside = True
        yield
        self.truth.arm_inside = False

    async def joints(self):
        return {"rail": 1.0, "z": 2.0, "shoulder": 3.0, "elbow": 4.0, "wrist": 5.0, "jaws": 60.0}


class Watch:
    def __init__(self, clock):
        self.now = clock.now

    def close(self):
        pass


FAKES = {"incubator": FakeIncubator, "cold": FakeIncubator, "arm": FakeArm, "centrifuge": FakeCentrifuge}


async def fake_lab(folder, plates: dict[str, str], room: str = "g", seed: int = 0, without=(), **settings) -> Lab:
    """A started Lab with `lab.truth`. After each line of the journal, the program and the truth must agree."""
    clock = FakeClock()
    truth = Truth(clock, seed)
    machines = {name: kind(name, truth) for name, kind in FAKES.items() if name not in without}
    path = folder / f"journal-{room}-{seed}.jsonl"
    lab = Lab(ROOMS[room], clock, Watch(clock), machines, path, **settings)
    lab.truth, lab.path, lab.lines = truth, path, []
    exact = start_places(ROOMS[room], plates)
    truth.place.update(exact)

    def look(line):
        lab.lines.append(line)
        if line["kind"] in ("in_hand", "placed"):
            assert truth.place[line["plate"]] == lab.where(line["plate"]), line
    lab.changed.append(look)
    await lab.start(exact)
    await clock.leave()         # this task goes back to the test; `soon` runs the experiment in another one
    return lab


async def soon(coroutine):
    """The result, or an error if the event loop turns and turns and nothing comes of it: a run that stands still."""
    task = asyncio.ensure_future(coroutine)
    for _ in range(STEPS_WITHOUT_NEWS):
        if task.done():
            break
        await asyncio.sleep(0)
    if not task.done():
        task.cancel()
        raise AssertionError("the run stands still")
    return await task


def kinds(lab, plate=None) -> list[tuple]:
    """The journal in short: ("planned", "tecan", "arm"), ("in_hand",), ("placed", "tecan")."""
    short = {"planned": ("from", "to"), "placed": ("at",), "appeared": ("at",)}
    return [(line["kind"], *(line[key] for key in short.get(line["kind"], ())))
            for line in lab.lines if plate in (None, line["plate"])]
