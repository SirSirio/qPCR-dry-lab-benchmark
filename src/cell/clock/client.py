"""The lab clock as a program sees it.

One `Clock` serves all asyncio tasks of a program. The clock counts tasks. It jumps ahead when every
task that takes part sleeps, runs at the chosen speed while a task works, and at real speed otherwise.
So it matters which task calls:

- `join` and `leave`: this task takes part from now on, or no longer. A task that joined and then
  waits for something else (a driver, a lock, another task) keeps the clock from jumping. If no
  machine works in the meantime, one real second of waiting is one lab second.
- `sleep_until` and `work` in a task that did not join: it takes part until it waits for something
  else than the clock.
- `asyncio.wait_for(x, ...)` and `asyncio.gather(x, ...)` run x in a new task, which counts by itself.

A task that ends, or whose sleep is cancelled, is cleaned up.
"""

import asyncio
import dataclasses
import itertools
import json
import socket

from src.cell.net import JsonClient, RemoteError


@dataclasses.dataclass
class Member:
    """What we know of one task that takes part."""
    number: int                 # its name on this connection
    joined: bool = False        # by `join`; otherwise only for a sleep or a work
    asking: bool = False        # it waits for an answer of the clock right now


class Clock:
    def __init__(self, client: JsonClient, who: str):
        """Use `await Clock.connect(port, who)` instead."""
        self.who = who                      # only for people who look for a mistake
        self._client = client
        self._members: dict[asyncio.Task, Member] = {}
        self._numbers = itertools.count(1)

    @classmethod
    async def connect(cls, port: int, who: str) -> "Clock":
        return cls(await JsonClient.connect(port), who)

    async def close(self) -> None:
        """End the connection. The clock forgets all tasks of this program."""
        await self._client.close()

    async def join(self) -> None:
        """This task may sleep; the clock waits for it before it jumps."""
        member = self._take_part()
        member.joined = True
        await self._ask("join", task=member.number)

    async def leave(self) -> None:
        """This task no longer takes part, for example because it waits for its children."""
        await asyncio.sleep(0)              # children that were just started join first
        member = self._members.get(asyncio.current_task())
        if member:
            self._forget(asyncio.current_task())
            await self._ask("leave", task=member.number)

    def takes_part(self, task: asyncio.Task) -> bool:
        """Has this task joined, and not left?"""
        return task in self._members and self._members[task].joined

    async def now(self) -> float:
        """Lab seconds since the start."""
        return (await self._ask("now"))["time"]

    async def state(self) -> dict:
        """{"time", "speed", "paused", "rate"}, for the page.

        "speed" is the chosen one, a number or "auto". "rate" is how many lab seconds pass per real second right now: the
        speed while a machine works, 1 while none does, 0 in a pause.
        """
        return await self._ask("state")

    async def sleep_until(self, t: float) -> float:
        """Sleep until lab time t, and return the lab time then. If t is past, return at once."""
        return await self._wait("sleep", until=t)

    async def work(self, seconds: float, since: float | None = None, scenes: list | None = None) -> float:
        """A machine works for this much lab time. Returns the end time.

        The clock never jumps over it, and runs at the chosen speed meanwhile.

        Steps that follow each other stay exact if each one begins at the end of the one before:

            end = await clock.work(5)
            end = await clock.work(60, since=end)

        A machine that does something else between two steps should `join` first and `leave` at the
        end: then the clock cannot jump in between.

        A mock that answers "started" and works on in the background: let the task that works `join`
        before the answer goes out. Otherwise the program may fall asleep first, and the clock jumps.

        `scenes`: when there is something to watch, as pairs of seconds after the beginning; a third number: a pace for "auto". Without it: all the time. It only counts
        for the speed "auto", which passes the rest quickly.
        """
        return await self._wait("work", seconds=seconds, since=since, scenes=scenes)

    async def set_speed(self, speed: float | str) -> None:
        """1 to 200 times real time, while a machine works; or "auto". A paused clock stays paused."""
        await self._ask("set_speed", speed=speed)

    async def pause(self) -> None:
        await self._ask("pause")

    async def resume(self) -> None:
        await self._ask("resume")

    async def _wait(self, op: str, **fields) -> float:
        member, wait = self._take_part(), next(self._numbers)
        try:
            return (await self._ask(op, task=member.number, wait=wait, **fields))["time"]
        except asyncio.CancelledError:
            self._client.tell("give_up", task=member.number, wait=wait)
            raise

    async def _ask(self, op: str, **fields) -> dict:
        task = asyncio.current_task()
        member = self._members.get(task)
        if member:
            member.asking = True
        try:
            if op == "sleep":
                await asyncio.sleep(0)      # tasks that this one just started or cancelled tell the clock first
            return await self._client.call(op, **fields)
        finally:
            if member:
                member.asking = False
                if not member.joined:       # look again when the task has gone on to its next wait
                    asyncio.get_running_loop().call_soon(self._forget_if_elsewhere, task, member)

    def _take_part(self) -> Member:
        task = asyncio.current_task()
        if task not in self._members:
            self._members[task] = Member(next(self._numbers))
            self._client.tell("join", task=self._members[task].number)
            task.add_done_callback(self._forget)        # a task that ends without `leave`
        return self._members[task]

    def _forget_if_elsewhere(self, task: asyncio.Task, member: Member) -> None:
        if self._members.get(task) is member and not member.joined and not member.asking:
            self._forget(task)

    def _forget(self, task: asyncio.Task) -> None:
        member = self._members.pop(task, None)
        if member:
            task.remove_done_callback(self._forget)
            self._client.tell("leave", task=member.number)


class ClockSync:
    """The clock for one thread without asyncio, for example in a mock that PyLabRobot calls from a thread.

    The whole connection counts as one task. Use one object per thread.
    """

    def __init__(self, connection: socket.socket, who: str):
        """Use `ClockSync.connect(port, who)` instead."""
        self.who = who
        self._socket = connection
        self._answers = connection.makefile("rb")
        self._joined = False

    @classmethod
    def connect(cls, port: int, who: str) -> "ClockSync":
        connection = socket.create_connection(("127.0.0.1", port))
        connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        return cls(connection, who)

    def close(self) -> None:
        """End the connection. May be called from another thread: a call that waits gets ConnectionError."""
        try:
            self._socket.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass                    # the server was gone already
        self._answers.close()       # waits for a reader in another thread; `shutdown` has just ended its wait
        self._socket.close()

    def join(self) -> None:
        """Hold the clock between the steps of a longer work, too."""
        self._ask("join")
        self._joined = True

    def leave(self) -> None:
        self._joined = False
        self._ask("leave")

    def now(self) -> float:
        return self._ask("now")

    def work(self, seconds: float, since: float | None = None) -> float:
        """Like `Clock.work`, but blocks the thread."""
        try:
            return self._ask("work", wait=0, seconds=seconds, since=since)
        finally:
            if not self._joined:
                self._ask("leave")

    def _ask(self, op: str, **fields) -> float:
        try:
            self._socket.sendall(json.dumps({"op": op, "task": 0, **fields}).encode() + b"\n")
            line = self._answers.readline()
        except (OSError, ValueError) as error:      # ValueError: closed by another thread
            raise ConnectionError("the connection to the clock is closed") from error
        if not line.endswith(b"\n"):
            raise ConnectionError("the connection to the clock ended before the answer came")
        answer = json.loads(line)
        if "error" in answer:
            raise RemoteError(answer["error"])
        return answer["time"]
