"""One process that plays all machines without a mock server of their own:  python -m src.cell.mocks.standin

It knows no real protocol and has no faults. It only does two things that a program cannot do by itself:
work in lab time, and move plates in the hidden world. Every answer is

    {"result": "done", "stand_in": true}

or, instead of "done", what went wrong. An answer never says what only the hidden world knows, for example
which other plate is in the way:

    "nothing there"         no plate where the program thought it was
    "crash"                 the target is full; the plate stays where it was
    "the command failed"    a mistake of our own, see the private log

The program sends the seconds with each command: they are its settings, see control/standins.json.
"""

import asyncio
import collections
import traceback

from ..net import serve_json
from . import common

DONE = "done"


class StandInMachines:
    """Each machine does one command at a time; different machines work side by side."""

    def __init__(self, clock, world):
        self._clock, self._world = clock, world
        self._busy = collections.defaultdict(asyncio.Lock)      # needed when a program gave up a call and sends the next one
        self._jobs = {"carry": self._carry, "new": self._new, "work": self._work}

    async def handle(self, message: dict, session: dict) -> dict:
        op, machine = message.pop("op", None), message.pop("machine", None)
        async with self._busy[machine]:
            try:
                # From here to the answer this task holds the clock, so it cannot jump between two steps. There is
                # no `leave`: net.py answers each question in a task of its own, and the clock forgets a task that ends.
                await self._clock.join()
                begin = await self._clock.now()
                common.log(begin, "command", machine=machine, op=op, **message)
                result = await self._jobs[op](machine, begin, **message)
                if result != DONE:
                    common.log(await self._clock.now(), "refused", machine=machine, reason=result)
            except Exception:               # its text may tell of the hidden world, so it goes only to the log
                traceback.print_exc()
                result = "the command failed"
        return {"result": result, "stand_in": True}

    async def _carry(self, machine: str, begin: float, src: str, dst: str, seconds: float) -> str:
        """Bring a plate from one place to another. It arrives at the end of the time."""
        end = await self._clock.work(seconds, since=begin)
        result = await self._world.transfer(machine, src, dst, end)
        return DONE if result == "moved" else result

    async def _new(self, machine: str, begin: float, plate: str, place: str) -> str:
        """A fresh plate, inside the machine. For the world it did not exist before."""
        await self._world.put(plate, place, begin)
        return DONE

    async def _work(self, machine: str, begin: float, seconds: float) -> str:
        """Only time passes."""
        await self._clock.work(seconds, since=begin)
        return DONE


async def main() -> None:
    clock, world, _ = await common.connect("standins")
    await serve_json(StandInMachines(clock, world).handle, "standins")


if __name__ == "__main__":
    asyncio.run(main())
