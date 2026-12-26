"""The stand-ins in the lab without processes (fake_cell.py): the same control side, and a process of a few lines."""

import asyncio

from src.cell.control import standins
from tests_cell.fake_cell import fake_lab


class AwaitedClock:
    """The fake clock with the methods that `within` needs. A sleep that is cancelled is forgotten."""

    def __init__(self, clock):
        self._clock = clock
        self.join, self.leave, self.state, self.close = clock.join, clock.leave, clock.state, clock.close
        self.takes_part = clock.takes_part

    async def now(self):
        return self._clock.now()

    async def sleep_until(self, t):
        me = asyncio.current_task()
        try:
            await self._clock.sleep_until(t)
        finally:
            self._clock.sleepers = [sleeper for sleeper in self._clock.sleepers if sleeper[1] is not me]


class FakeProcess:
    """In the place of JsonClient. Strict: two commands of one machine at once are an AssertionError."""

    def __init__(self, truth):
        self.truth, self.busy = truth, set()

    async def connect(self, port):
        return self

    async def close(self):
        pass

    async def call(self, op, machine, seconds=0, src=None, dst=None, plate=None, place=None):
        assert machine not in self.busy, f"{machine} does two things at once"
        self.busy.add(machine)
        self.truth.begin(f"{machine}.{op}")
        try:
            await self.truth.work(seconds)
            if result := self.truth.fail_at.pop(f"{machine}.{op}", None):
                return {"result": result, "stand_in": True}
            if op == "carry":
                there = next(name for name, where in self.truth.place.items() if where == src)
                self.truth.carry(there, src, dst)
            elif op == "new":
                self.truth.place[plate] = place
            return {"result": "done", "stand_in": True}
        finally:
            self.busy.remove(machine)


async def lab_with_standins(monkeypatch, folder, plates, room="g", seed=0):
    lab = await fake_lab(folder, plates, room, seed)
    lab.clock = AwaitedClock(lab.clock)
    monkeypatch.setattr(standins, "JsonClient", FakeProcess(lab.truth))
    lab.machines.update(standins.stand_ins("127.0.0.1:1", lab))
    for name in standins.TIMES:
        if name != "note":
            await lab.machines[name].start()
    return lab
