"""How the arm PF400 moves: all axes start and stop together, and the slowest one decides how long it takes.

A move speeds up evenly, drives, and brakes evenly. The real controller also rounds the corners of
this curve (its "ramp", recorded 0.1 s); we leave that out, so our moves are about 0.1 s too short.
"""

import math
from dataclasses import dataclass

SLOWEST = 1     # percent, invented: the controller takes a speed of 0, and such a move would never end


@dataclass(frozen=True)
class Motion:
    """One move in lab time. Speed and accelerations count the whole way as 1."""
    begin: tuple[float, ...]
    target: tuple[float, ...]
    start: float
    seconds: float
    speed: float            # the highest speed that is reached
    speeding_up: float
    braking: float

    @property
    def end(self) -> float:
        return self.start + self.seconds

    def at(self, t: float) -> tuple[float, ...]:
        """Where the axes are at lab time t."""
        gone, left = t - self.start, self.end - t
        if left <= 0:
            return self.target
        if gone <= 0:
            return self.begin
        if gone < self.speed / self.speeding_up:
            part = self.speeding_up * gone ** 2 / 2
        elif left < self.speed / self.braking:
            part = 1 - self.braking * left ** 2 / 2
        else:
            part = self.speed * gone - self.speed ** 2 / (2 * self.speeding_up)
        return tuple(a + (b - a) * part for a, b in zip(self.begin, self.target))

    def time_of(self, part: float) -> float:
        """The other way round: the lab time when `part` of the way is done, from 0 to 1."""
        if not self.seconds:
            return self.start
        up, down = self.speed ** 2 / (2 * self.speeding_up), self.speed ** 2 / (2 * self.braking)       # the parts for these two
        if part < up:
            return self.start + math.sqrt(2 * part / self.speeding_up)
        if part > 1 - down:
            return self.end - math.sqrt(2 * max(0, 1 - part) / self.braking)
        return self.start + (part + up) / self.speed


def plan(begin, target, start: float, speeds, accelerations, speed: float = 100, acceleration: float = 100,
         deceleration: float = 100) -> Motion:
    """A move from `begin` to `target`. `speeds` and `accelerations` are those of each axis at 100 %."""
    begin, target = tuple(begin), tuple(target)
    ways = [abs(b - a) for a, b in zip(begin, target)]
    if not any(ways):
        return Motion(begin, target, start, 0, 0, 0, 0)

    def slowest(limits, percent):
        return min(limit / way for limit, way in zip(limits, ways) if way) * max(percent, SLOWEST) / 100

    up, down = slowest(accelerations, acceleration), slowest(accelerations, deceleration)
    top = min(slowest(speeds, speed), math.sqrt(2 * up * down / (up + down)))      # a short move brakes before it is fast
    return Motion(begin, target, start, 1 / top + top / (2 * up) + top / (2 * down), top, up, down)
