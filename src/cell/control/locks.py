"""Who may use which place now.

A move takes all places that it needs in one step, or none of them. While it waits it holds nothing, so two
moves can never stop each other half-way. If a place gets free, the plate with the earliest deadline goes first.

A place can be out of reach in three ways:

    taken       another move or a machine works there: it will be free again soon
    occupied    a plate stands there: it gets free if somebody moves this plate
    blocked     nobody knows if a plate is there, or the arm has stopped after an error. Only a person can help

So waiting makes sense only while somebody is left who can change something. When everybody waits, or when a
place is blocked, every move that needs it ends with a PlaceError that says why.
"""

import asyncio
import contextlib
import dataclasses
import itertools
import math

from .places import Blocked, PlaceError


@dataclasses.dataclass(eq=False)
class Request:
    """Somebody who wants places, and later has them."""
    who: str                        # a plate, or a machine
    goal: str                       # for the error text: "go to tecan"
    options: list[set[str]]         # any one of these sets will do, the best one first
    deadline: float
    may_be_occupied: bool
    number: int
    task: asyncio.Task
    granted: asyncio.Future
    places: set[str] = dataclasses.field(default_factory=set)      # what it has now


class Locks:
    """`plate_at(place)` tells which plate stands there, `blocked(place)` why nobody can use it; or None.

    `running` is the number of tasks of the experiment that can do something, `together` how many calls of
    `Lab.together` go on now. `Lab.together` keeps both right.
    """

    def __init__(self, clock, plate_at, blocked):
        self._clock, self._plate_at, self._blocked = clock, plate_at, blocked
        self._waiting: list[Request] = []
        self._holders: dict[str, Request] = {}
        self._away: set[Request] = set()        # waiting, and out of the clock
        self._back = asyncio.Event()
        self._numbers = itertools.count()
        self.running, self.together = 1, 0

    @contextlib.asynccontextmanager
    async def take(self, who: str, options: list[set[str]], goal: str, deadline: float = math.inf,
                   may_be_occupied: bool = False):
        """async with locks.take("P1", [{"incubator", "tecan"}], "go to tecan") as request:  ...

        `request.places` are the places it got. Those not freed before are freed at the end.
        """
        request = Request(who, goal, options, deadline, may_be_occupied, next(self._numbers),
                          asyncio.current_task(), asyncio.get_running_loop().create_future())
        self._waiting.append(request)
        self.look_again()
        try:
            if not request.granted.done():
                await self._wait(request)
            request.granted.result()        # raises the PlaceError
            yield request
        finally:
            if request in self._waiting:
                self._waiting.remove(request)
            elif not request.places:
                request.granted.exception()     # refused, but this task was stopped before it could hear why
            self.free(request)

    async def _wait(self, request: Request) -> None:
        """Out of the clock meanwhile: it must be able to jump if the plate in our way only moves in 8 hours."""
        self._away.add(request)
        try:
            await self._clock.leave()
            await asyncio.wait({request.granted})
        finally:
            try:
                await self._clock.join()
            finally:
                self._away.remove(request)
                self._back.set()

    async def all_back(self) -> None:
        """Wait until everybody who may go on takes part in the clock again.

        Whoever has freed a place does this before it sleeps or ends. Otherwise the clock could jump
        hours ahead before the next plate has begun its move.
        """
        while any(request.granted.done() for request in self._away):
            self._back.clear()
            await self._back.wait()

    def free(self, request: Request, *places: str) -> None:
        """Give some places back; without names, all."""
        for place in set(places or request.places) & request.places:
            request.places.remove(place)
            del self._holders[place]
        self.look_again()

    def has_places(self, who: str) -> bool:
        return any(request.who == who for request in self._holders.values())

    def owner(self, place: str) -> str | None:
        """Who has this place now."""
        return self._holders[place].who if place in self._holders else None

    def is_waiting(self, task: asyncio.Task) -> bool:
        """Does this task wait for a place that somebody else has?"""
        return any(request.task is task for request in self._waiting)

    def look_again(self) -> None:
        """After every change: let everybody go who can go now, and tell those who wait in vain."""
        for request in sorted(self._waiting, key=lambda request: (request.deadline, request.number)):
            free = [option for option in request.options if not any(self._problem(request, place) for place in option)]
            if free:
                self._waiting.remove(request)
                request.places = set(free[0])
                self._holders.update({place: request for place in free[0]})
                request.granted.set_result(None)
            elif all(any(self._blocked(place) for place in option) for option in request.options):
                blocked = {place: self._problem(request, place) for option in request.options
                           for place in sorted(option) if self._blocked(place)}
                self._refuse(request, Blocked, ", ".join(blocked.values()))
        if self._waiting and self._nobody_can_help():
            why = ("Everybody waits for somebody else, so this would never change." if len(self._waiting) > 1 else
                   "Nobody else is at work who could change this." +
                   ("" if self.together else " (Several plates at once need `lab.together`.)"))
            for request, text in [(request, self._problems(request)) for request in self._waiting]:
                self._refuse(request, PlaceError, f"{text}. {why}")

    def _nobody_can_help(self) -> bool:
        waiting = {request.task for request in self._waiting}
        at_work = any(holder.task not in waiting for holder in self._holders.values())
        return not at_work and len(waiting) >= self.running

    def _refuse(self, request: Request, kind: type[PlaceError], why: str) -> None:
        self._waiting.remove(request)
        request.granted.set_exception(kind(f"{request.who} cannot {request.goal}: {why}"))

    def _problem(self, request: Request, place: str) -> str | None:
        """Why this place cannot be had now, in words."""
        if why := self._blocked(place):
            return f"{place} is blocked, {why}"
        plate = self._plate_at(place)
        if plate not in (None, request.who) and not request.may_be_occupied:
            return f"{plate} is at {place}"
        if holder := self._holders.get(place):
            return f"{place} is taken by {holder.who}"
        return None

    def _problems(self, request: Request) -> str:
        """What is wrong in every option; if that is nothing, what is wrong in any of them."""
        lists = [[self._problem(request, place) for place in sorted(option)] for option in request.options]
        found = [text for text in dict.fromkeys(sum(lists, [])) if text]
        return ", ".join([text for text in found if all(text in one for one in lists)] or found)
