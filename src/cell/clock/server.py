"""The lab clock, a process of its own:  python -m src.cell.clock.server --speed 20

How fast lab time runs depends on who takes part:

- somebody works:       `speed` times faster than real time; with the speed "auto" as in `_pace`: slowly while there is
                        something to watch, quickly in between
- everybody sleeps:     it jumps to the next wake-up time
- anything else:        real speed. Somebody is awake and waits for something in real seconds, for
                        example a driver. At `speed` this would cost minutes of lab time.

It starts paused, so that every program can join before time moves.

Who takes part is a "member": one asyncio task of one program. A member is awake, sleeps, or works.
Only sleep can be jumped over. A member that was just woken is awake until it says something else,
so it always gets its turn before the next jump.

The answers hold the time, and `state` also how fast it runs. That tells whether anybody works, but not who: that is a
secret of the lab.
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
REAL_SPEED = 1              # lab seconds per real second while nobody works
AUTO = "auto"
# Our choice. One can follow the arm with the eyes. In fact it is a little slower, 2 to 2.5, because the arm's program needs time between two moves.
FOLLOW, PASS = 3, 100     # with AUTO: while there is something to watch, and at most in a long wait
SOFT = 2                    # and how softly it changes: 2 more for every lab second between now and the next thing to watch, or the last
LOOK = 0.01                 # real seconds: with AUTO the speed is worked out again so often


@dataclasses.dataclass
class Wait:
    """What a member that is not awake waits for."""
    until: float                # lab time
    works: bool                 # work must not be jumped over
    number: object              # the client's own number for this wait, to give up exactly this one
    done: asyncio.Future
    order: int                  # equal times wake in the order of the questions
    scenes: list | None         # when there is something to watch, as pairs of lab times, some with a pace; None: all the time


class ClockServer:
    def __init__(self, speed: float):
        self._speed = checked_speed(speed)
        self._seen = 0.0            # lab time of the last thing to watch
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
        self._catch_up()            # what happened until now happened at the old rate
        match message.get("op"):
            case "now":
                pass
            case "state":
                return {"time": self._lab, "speed": self._speed, "paused": self._paused, "rate": self._rate()}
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
                begin = self._lab if since is None else checked_time(since, "since")
                scenes = message.get("scenes")
                if scenes is not None:
                    scenes = [[*(begin + checked_time(t, "scenes") for t in scene[:2]), *(checked_time(pace, "scenes") for pace in scene[2:])] for scene in scenes]
                return {"time": await self._wait(member, begin + seconds, True, message["wait"], scenes)}
            case "give_up":
                wait = self._members.get(member)
                if wait and wait.number == message["wait"]:
                    self._wake(member)
            case "set_speed":
                self._speed = checked_speed(message["speed"])
            case "pause":
                self._paused = True
            case "resume":
                self._paused = False
            case unknown:
                raise ValueError(f"unknown question: {unknown}")
        self._settle()
        return {"time": self._lab}

    def _rate(self) -> float:
        """Lab seconds per real second, right now."""
        if self._paused:
            return 0
        works = [wait for wait in self._members.values() if wait and wait.works]
        if not works:
            return REAL_SPEED
        return self._pace(works) if self._speed == AUTO else self._speed

    def _pace(self, works: list[Wait]) -> float:
        """The speed "auto". Something to watch can also begin at the end of any work, so it is slow there, too."""
        far, most = self._lab - self._seen, PASS
        for wait in works:
            now = [[FOLLOW]] if wait.scenes is None else [pace or [FOLLOW] for begin, end, *pace in wait.scenes if begin <= self._lab < end]
            most = min([most, *(pace for [pace] in now)])
            if most <= FOLLOW:
                self._seen = self._lab
                return FOLLOW
            far = min(far, wait.until - self._lab, *(begin - self._lab for begin, _, *pace in wait.scenes if begin > self._lab and not pace))
        return min(FOLLOW + SOFT * max(far, 0), most)

    def _first_wait(self) -> tuple | None:
        """(member, wait) of the one who is to be woken next."""
        waits = ((member, wait) for member, wait in self._members.items() if wait)
        return min(waits, key=lambda pair: (pair[1].until, pair[1].order), default=None)

    def _catch_up(self) -> None:
        """Bring lab time to the present, and wake who is due.

        Goes from wake-up to wake-up, because each may change the rate. So work ends exactly on time, and
        lab time turns slow there, even if Windows wakes this process late. With AUTO it goes in short steps.
        """
        real = time.perf_counter()
        step = max(LOOK, (real - self._real) / 1000) if self._speed == AUTO else math.inf      # few steps also after a long pause
        while True:
            rate = self._rate()
            until = min(real, self._real + step)
            lab = self._lab + max(0, until - self._real) * rate
            first = self._first_wait()
            if not first or first[1].until > lab:
                self._lab, self._real = lab, max(until, self._real)
                if until >= real:
                    return
                continue
            member, wait = first
            if wait.until > self._lab:
                self._real += (wait.until - self._lab) / rate
                self._lab = wait.until
            self._wake(member)

    async def _wait(self, member: tuple, until: float, works: bool, number, scenes: list | None = None) -> float:
        self._wake(member)          # a task waits for one thing at a time: an earlier wait was given up
        wait = Wait(until, works, number, asyncio.get_running_loop().create_future(), next(self._order), scenes)
        if works:
            self._seen = self._lab
        self._members[member] = wait
        self._settle()
        return await wait.done

    def _settle(self) -> None:
        """After every change: jump if everybody sleeps, wake who is due, set the alarm for the next one."""
        self._catch_up()
        first = self._first_wait()
        if first and not self._paused and all(wait and not wait.works for wait in self._members.values()):
            self._lab = first[1].until
            self._catch_up()
            first = self._first_wait()
        if first and not self._paused:
            seconds = (first[1].until - self._lab) / self._rate()
            self._alarm.set(seconds if self._speed != AUTO else min(seconds, 0.1))      # it may soon be faster than now

    def _wake(self, member: tuple) -> None:
        """The member is awake now, and hears the time: the planned end of its work, or the time now."""
        wait = self._members.get(member)
        if wait:
            self._members[member] = None
            if not wait.done.done():
                wait.done.set_result(wait.until if wait.works else self._lab)

    def _forget(self, member: tuple) -> None:
        self._wake(member)
        self._members.pop(member, None)

    async def _forget_connection(self, session: dict) -> None:
        """A program that is gone must not hold the clock for ever."""
        await session["closed"].wait()
        self._catch_up()
        for member in [member for member in self._members if member[0] == session["number"]]:
            self._forget(member)
        self._settle()


def checked_speed(speed) -> float | str:
    if speed == AUTO:
        return AUTO
    if not isinstance(speed, (int, float)) or not SLOWEST <= speed <= FASTEST:      # refuses "nan", too
        raise ValueError(f"speed must be a number from {SLOWEST} to {FASTEST}, or {AUTO}, not {speed}")
    return speed


def checked_time(value, name: str) -> float:
    if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be a number of lab seconds, 0 or more, not {value}")
    return value


async def main(speed: float) -> None:
    await serve_json(ClockServer(speed).handle, "clock")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="The lab clock.")
    parser.add_argument("--speed", type=float, default=20, help=f"{SLOWEST} to {FASTEST} times real time, while a machine works")
    arguments = parser.parse_args()
    read_secret()       # nothing secret here, but every process of ours is started in the same way
    asyncio.run(main(arguments.speed))
