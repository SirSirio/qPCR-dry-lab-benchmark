"""The lab clock, a process of its own:  python -m src.cell.clock.server --speed 20

Lab time runs `speed` times faster than real time. When everybody who takes part sleeps, the clock
jumps to the next wake-up time. It starts paused, so that every program can join before time moves.

Who takes part is a "member": one asyncio task of one program. A member is awake, sleeps, or works.
Only sleep can be jumped over. A member that was just woken is awake until it says something else,
so it always gets its turn before the next jump.

The answers hold the time and nothing else. Who sleeps or works is a secret of the lab.
"""

import argparse
import asyncio
import dataclasses
import itertools
import math
import time

from src.cell.clock.alarm import Alarm
from src.cell.net import read_secret, serve_json

SLOWEST, FASTEST = 1, 200


@dataclasses.dataclass
class Wait:
    """What a member that is not awake waits for."""
    until: float                # lab time
    works: bool                 # work must not be jumped over
    number: object              # the client's own number for this wait, to give up exactly this one
    done: asyncio.Future
    order: int                  # equal times wake in the order of the questions


class ClockServer:
    def __init__(self, speed: float):
        self._speed = checked_speed(speed)
        self._paused = True
        self._lab, self._real = 0.0, time.perf_counter()    # at this real time it was this lab time
        self._members: dict[tuple, Wait | None] = {}        # None: awake
        self._connections, self._order = itertools.count(1), itertools.count(1)
        self._alarm = Alarm(self._settle)

    async def handle(self, message: dict, session: dict) -> dict:
        """Answer one question. Until its first real wait it runs in one piece, so questions keep their order."""
        if "number" not in session:
            session["number"] = next(self._connections)
            session["cleaning"] = asyncio.create_task(self._forget_connection(session))
        member = (session["number"], message.get("task"))
        match message.get("op"):
            case "now":
                pass
            case "state":
                return {"time": self.now(), "speed": self._speed, "paused": self._paused}
            case "join":
                self._members.setdefault(member, None)
            case "leave":
                self._forget(member)
            case "sleep":
                until = checked_time(message["until"], "until")
                return {"time": await self._wait(member, until, False, message["wait"])}
            case "work":
                seconds = checked_time(message["seconds"], "seconds")
                since = message.get("since")
                begin = self.now() if since is None else checked_time(since, "since")
                return {"time": await self._wait(member, begin + seconds, True, message["wait"])}
            case "give_up":
                wait = self._members.get(member)
                if wait and wait.number == message["wait"]:
                    self._wake(member)
            case "set_speed":
                self._run(checked_speed(message["speed"]), self._paused)
            case "pause":
                self._run(self._speed, True)
            case "resume":
                self._run(self._speed, False)
            case unknown:
                raise ValueError(f"unknown question: {unknown}")
        self._settle()
        return {"time": self.now()}

    def now(self) -> float:
        if self._paused:
            return self._lab
        return self._lab + (time.perf_counter() - self._real) * self._speed

    def _run(self, speed: float, paused: bool) -> None:
        """Go on from the present lab time, in a new way."""
        self._set_time(self.now())
        self._speed, self._paused = speed, paused

    def _set_time(self, lab: float) -> None:
        self._lab, self._real = lab, time.perf_counter()

    async def _wait(self, member: tuple, until: float, works: bool, number) -> float:
        self._wake(member)          # a task waits for one thing at a time: an earlier wait was given up
        wait = Wait(until, works, number, asyncio.get_running_loop().create_future(), next(self._order))
        self._members[member] = wait
        self._settle()
        return await wait.done

    def _settle(self) -> None:
        """After every change: wake who is due, jump if everybody sleeps, set the alarm for the next one."""
        waits = sorted(((member, wait) for member, wait in self._members.items() if wait),
                       key=lambda pair: (pair[1].until, pair[1].order))
        if not waits:
            return
        next_time = waits[0][1].until
        everybody_sleeps = all(wait and not wait.works for wait in self._members.values())
        if everybody_sleeps and not self._paused and next_time > self.now():
            self._set_time(next_time)
        now = self.now()
        for member, wait in waits:
            if wait.until > now:
                if not self._paused:
                    self._alarm.set((wait.until - now) / self._speed)
                return
            self._wake(member)

    def _wake(self, member: tuple) -> None:
        """The member is awake now, and hears the time: work ended exactly on time, sleep a little late."""
        wait = self._members.get(member)
        if wait:
            self._members[member] = None
            if not wait.done.done():
                wait.done.set_result(wait.until if wait.works else self.now())

    def _forget(self, member: tuple) -> None:
        self._wake(member)
        self._members.pop(member, None)

    async def _forget_connection(self, session: dict) -> None:
        """A program that is gone must not hold the clock for ever."""
        await session["closed"].wait()
        for member in [member for member in self._members if member[0] == session["number"]]:
            self._forget(member)
        self._settle()


def checked_speed(speed) -> float:
    if not isinstance(speed, (int, float)) or not SLOWEST <= speed <= FASTEST:      # refuses "nan", too
        raise ValueError(f"speed must be a number from {SLOWEST} to {FASTEST}, not {speed}")
    return speed


def checked_time(value, name: str) -> float:
    if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be a number of lab seconds, 0 or more, not {value}")
    return value


async def main(speed: float) -> None:
    await serve_json(ClockServer(speed).handle, "clock")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="The lab clock.")
    parser.add_argument("--speed", type=float, default=20, help=f"{SLOWEST} to {FASTEST} times real time")
    arguments = parser.parse_args()
    read_secret()       # nothing secret here, but every process of ours is started in the same way
    asyncio.run(main(arguments.speed))
