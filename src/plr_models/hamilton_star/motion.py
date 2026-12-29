"""How the arm and the channels of a STARlet move: how long a way takes, and where they are after some seconds.

    from src.plr_models.hamilton_star.motion import tip_on, trip
    way = trip(starts, ends)            # places (x, y, z) in mm, one for each part: the arm, the channels from the back to the front
    way = trip(starts, ends, stay=tip_on(), stairs=TIPS, press=8)            # into tips: with the waiting on the way, one channel after the other
    way.seconds                         # in the time of the robot
    way.at(0.4)                         # where all of them are then

It knows no viewer and no clock. Who shows it eight times as fast asks for `at(8 * t)`; nothing else changes.

Two programs, two speeds: PyLabRobot writes its own speeds for Y and Z into the drives at every `setup()`. So `PYLABROBOT` is how a real
STARlet moves that is driven by a PyLabRobot script. `VENUS` is how the robot of the logs moved, driven by Hamilton's own program.
The waiting times come from two videos of real robots that PyLabRobot drives. NOTES.md says what is sure and what is not.
"""

import math
from dataclasses import dataclass
from typing import Dict, List, NamedTuple, Optional, Sequence, Tuple

Place = Tuple[float, float, float]


# ---------------------------------------------------------------- the numbers, all in one table
class Number(NamedTuple):
    value: float
    unit: str
    source: str
    sure: str


LOGS = "logs of one STAR, fitted in MOTION_PROFILES.md of PyLabRobot's pull request 1470 (MIT), section "
FILM = "video rKV4foPhvEk, a STAR driven by PyLabRobot, 4 tips: "
FILM2 = "video NN6ltrRj3bU, another STAR driven by PyLabRobot, 3 tips: "
CODE = "PyLabRobot 1.0.0b1, hamilton/star/driver/features/pipettes.py, "
NUMBERS: Dict[str, Number] = {
    "x speed": Number(600.0, "mm/s", LOGS + "8.1", "loose: between 450 and more, few ways are long enough"),
    "x acceleration": Number(1297.0, "mm/s2", LOGS + "8.1", "loose: 1100 or more"),
    "x jerk": Number(3210.0, "mm/s3", LOGS + "8.1", "good; ways up to 100 mm are right to 0.05 s"),
    "y speed, PyLabRobot": Number(275.0, "mm/s", CODE + "default_y_speed", "sure: written into the drive at setup"),
    "y acceleration, PyLabRobot": Number(926.0, "mm/s2", CODE + "default_y_acceleration_level 4", "sure: written into the drive at setup"),
    "z speed, PyLabRobot": Number(125.0, "mm/s", CODE + "default_z_speed", "sure: written into the drive at setup"),
    "z acceleration, PyLabRobot": Number(800.0, "mm/s2", CODE + "default_z_acceleration", "sure: written into the drive at setup"),
    "y speed, Venus": Number(300.0, "mm/s", LOGS + "8.2", "good up to 10 mm, one single way of 100 mm"),
    "y acceleration, Venus": Number(900.0, "mm/s2", LOGS + "8.2", "good"),
    "z speed, Venus": Number(150.0, "mm/s", LOGS + "8.4", "loose: 150 to 200"),
    "z acceleration, Venus": Number(800.0, "mm/s2", LOGS + "8.2 and 8.4", "good"),
    "delay from channel to channel": Number(0.110, "s", LOGS + "8.4: 0.30, 0.69 and 0.76 s more for 4, 7 and 8 channels", "the sum is good; that they start "
                                            "one by one is likely, not proven; in which order is our choice"),
    "handling of a command": Number(0.065, "s", LOGS + "8.6: a way of 1 mm without its motion", "measured for one command; for one that only moves"),
    "speed into a tip": Number(11.5, "mm/s", LOGS + "8.6", "good for the 8 and 10 mm that were seen"),
    "tip, from channel to channel": Number(0.05, "s", FILM + "collars like stairs of 6 mm, the rear one first, tip on and tip off; " + FILM2 + "0.3 s", "that they go down one after the "
                                           "other is seen in both; how much, is not agreed"),
    "tip on, below": Number(2.5, "s", FILM + "2.4 to 2.6; " + FILM2 + "2.5 after the last one has arrived", "good (0.1 s), two robots; all channels come up together"),
    "tip off, below": Number(2.8, "s", FILM + "40.35 to 43.1", "fair, seen once"),
    "before a tip": Number(1.2, "s", FILM + "before tip off 0.9 above and 0.3 over the place", "fair, seen once for tip off, taken for tip on; the logs leave 1.9 and 2.2"),
    "before aspirate": Number(1.15, "s", FILM + "0.72 above and 0.43 over the place", "fair, seen once; the logs say 1.88 under Venus"),
    "before dispense": Number(1.5, "s", FILM + "28.2 to 29.72, from one column to the same again", "fair, seen once; more if the script itself thinks"),
    "over the place": Number(0.36, "s", FILM + "0.43 and 0.30; " + FILM2 + "0.35", "good (0.1 s): the part of the waiting between across and down"),
    "aspirate, transport air": Number(6.761, "s for each second that the air needs", LOGS + "8.6", "fair"),
    "mix, volume": Number(0.979, "of volume / speed", LOGS + "8.6", "good"),
    "mix, each cycle": Number(0.557, "s", LOGS + "8.6", "good"),
    "piston": Number(0.002734375 / 0.046876, "mm/uL", CODE + "dispensing_drive", "sure"),
}


def _n(name: str) -> float:
    return NUMBERS[name].value


TIPS = _n("tip, from channel to channel")


class Drives(NamedTuple):
    """Speed, acceleration and jerk of each axis. No jerk: it speeds up at once."""
    x: Tuple[float, float, Optional[float]]
    y: Tuple[float, float, Optional[float]]
    z: Tuple[float, float, Optional[float]]


_ARM = (_n("x speed"), _n("x acceleration"), _n("x jerk"))
PYLABROBOT = Drives(_ARM, *((_n(f"{axis} speed, PyLabRobot"), _n(f"{axis} acceleration, PyLabRobot"), None) for axis in "yz"))
VENUS = Drives(_ARM, *((_n(f"{axis} speed, Venus"), _n(f"{axis} acceleration, Venus"), None) for axis in "yz"))


# ---------------------------------------------------------------- one drive
class Ride:
    """One drive goes `way` mm (minus: the other way) from rest to rest. It brakes as it speeds up. A short way ends before the full speed."""

    def __init__(self, way: float, speed: float, acceleration: float, jerk: Optional[float] = None):
        self.way, d, v, a = way, abs(way), speed, acceleration
        if min(speed, acceleration) <= 0 or jerk is not None and jerk <= 0:
            raise ValueError(f"speed, acceleration and jerk must be more than 0, not {speed}, {acceleration}, {jerk}")
        if jerk is None:
            v = min(v, math.sqrt(d * a))
            soft, ramp = 0.0, v / a
        else:
            edge = a * a / jerk                                 # up to this speed the full acceleration is never reached
            if d < v * self._ramp(v, a, jerk):                  # too short for the full speed
                v = (math.sqrt(edge * edge + 4 * a * d) - edge) / 2
                if v < edge:
                    v = (d * d * jerk / 4) ** (1 / 3)
            a = min(a, math.sqrt(v * jerk))
            soft, ramp = a / jerk, self._ramp(v, a, jerk) if v else 0.0
        self.top_speed, self._push, self._jerk, self._soft, self._ramp_time = v, a, jerk, soft, ramp
        self.seconds = d / v + ramp if v else 0.0               # speeding up and braking together cost one ramp more than full speed

    @staticmethod
    def _ramp(speed: float, acceleration: float, jerk: float) -> float:
        """Seconds from rest to `speed`."""
        if speed * jerk < acceleration * acceleration:
            return 2 * math.sqrt(speed / jerk)
        return speed / acceleration + acceleration / jerk

    def at(self, t: float) -> float:
        """How far it has gone after `t` seconds, in mm. Minus if the way is."""
        if t <= 0 or not self.way:
            return 0.0
        if t >= self.seconds:
            return self.way
        left = self.seconds - t
        gone = self._gone(t) if t <= left else abs(self.way) - self._gone(left)
        return math.copysign(gone, self.way)

    def _gone(self, t: float) -> float:
        """The first half of the way."""
        v, a, ramp = self.top_speed, self._push, self._ramp_time
        if t >= ramp:
            return v * ramp / 2 + v * (t - ramp)
        if self._jerk is None:
            return a * t * t / 2
        if t <= self._soft:
            return self._jerk * t ** 3 / 6
        if t <= ramp - self._soft:
            since = t - self._soft
            return a * self._soft ** 2 / 6 + a * self._soft / 2 * since + a * since * since / 2
        rest = ramp - t
        return v * ramp / 2 - v * rest + self._jerk * rest ** 3 / 6


# ---------------------------------------------------------------- all together
class Trip:
    """Some parts on their way. Made by `trip`."""

    def __init__(self, starts: List[Place], ends: List[Place], phases: List[Tuple[float, List[Tuple[int, int, float, Ride]]]]):
        self._starts, self._ends = starts, ends                 # a phase: seconds in which all wait, and rides (part, axis, seconds it waits more, ride)
        self._phases = [([(part, axis, rest + wait, ride) for part, axis, wait, ride in rides], rest + max((wait + ride.seconds for _, _, wait, ride in rides), default=0.0))
                        for rest, rides in phases]
        self.seconds = sum(seconds for _, seconds in self._phases)

    def at(self, t: float) -> List[Place]:
        """Where every part is after `t` seconds of the robot."""
        if t >= self.seconds:
            return list(self._ends)
        places = [list(place) for place in self._starts]
        for phase, seconds in self._phases:
            for part, axis, wait, ride in phase:
                places[part][axis] += ride.at(t - wait)
            t -= seconds
        return [tuple(place) for place in places]


def _place(place) -> Place:
    return (place.x, place.y, place.z) if hasattr(place, "x") else tuple(place)


def trip(starts: Sequence, ends: Sequence, speeds: Optional[Sequence[Dict[str, Optional[float]]]] = None, drives: Drives = PYLABROBOT,
         press: float = 0.0, one_by_one: bool = True, stay: Optional["Stay"] = None, stairs: float = 0.0) -> Trip:
    """From `starts` to `ends` as the real robot does it: up, then the arm (x) and the channels (y) at the same time, then down.

    `starts`, `ends`: a place for each part, as (x, y, z) or as PyLabRobot's Coordinate, in mm. The channels in their order from the back.
    `speeds`: for each part what its command says, such as {"z": 2.0} in mm/s. That counts more than the speed of `drives`.
    `press`: the last mm down are pressed into a tip, slowly.
    `one_by_one`: the channels start one after the other to the front or to the back, as the logs make likely. False: all at once.
    `stay`: what the command waits before it goes down is in the trip, part of it above, part of it over the place. What it takes below is not.
    `stairs`: seconds from one channel to the next on the way down, the rear one first: `TIPS` for tips, 0 for liquid.
    """
    starts, ends = [_place(p) for p in starts], [_place(p) for p in ends]
    said = list(speeds) if speeds is not None else [{}] * len(starts)
    if not len(starts) == len(ends) == len(said):
        raise ValueError(f"{len(starts)} starts, {len(ends)} ends and {len(said)} speeds do not belong together")

    def ride(part: int, axis: int, way: float) -> Ride:
        name = "xyz"[axis]
        speed, acceleration, jerk = getattr(drives, name)
        return Ride(way, said[part].get(name) or speed, acceleration, jerk)

    pairs = list(enumerate(zip(starts, ends)))
    across = any(a[axis] != b[axis] for _, (a, b) in pairs for axis in (0, 1))
    up = [(k, 2, 0.0, ride(k, 2, b[2] - a[2])) for k, (a, b) in pairs if b[2] > a[2]]
    lower = [(k, b[2] - a[2]) for k, (a, b) in pairs if b[2] < a[2]]
    down = []
    for n, (k, way) in enumerate(lower):
        free = ride(k, 2, min(way + press, 0.0))
        down.append((k, 2, n * stairs, free))
        if press:
            down.append((k, 2, n * stairs + free.seconds, ride_into_tip(max(way, -press))))
    sideways = [(k, 0, 0.0, ride(k, 0, b[0] - a[0])) for k, (a, b) in pairs if a[0] != b[0]]
    waits = _starting_order([b[1] - a[1] for a, b in zip(starts, ends)]) if one_by_one else {}
    sideways += [(k, 1, waits.get(k, 0.0), ride(k, 1, b[1] - a[1])) for k, (a, b) in pairs if a[1] != b[1]]
    ahead, over = (stay.ahead, stay.over) if stay else (0.0, 0.0)
    if across:
        return Trip(starts, ends, [(0.0, up), (ahead, sideways), (over, down)])
    return Trip(starts, ends, [(0.0, up), (ahead + over, down)] if ahead + over else [(0.0, up + down)])


def ride_into_tip(way: float) -> Ride:
    return Ride(way, _n("speed into a tip"), _n("z acceleration, PyLabRobot"))


def _starting_order(ways: Sequence[float]) -> Dict[int, float]:
    """Seconds that each moving channel waits. Whoever goes ahead starts first, so nobody runs into a neighbour that still stands."""
    to_the_back = [k for k, way in enumerate(ways) if way > 0]
    to_the_front = [k for k, way in reversed(list(enumerate(ways))) if way < 0]
    return {k: n * _n("delay from channel to channel") for n, k in enumerate(to_the_back + to_the_front)}


# ---------------------------------------------------------------- what a command takes beside its ways
@dataclass(frozen=True)
class Stay:
    """Seconds: `before` it goes down, and then below: `mix`, `flow` (the piston moves), `settle` (it only stands there)."""
    before: float = 0.0
    mix: float = 0.0
    flow: float = 0.0
    settle: float = 0.0

    @property
    def over(self) -> float:
        """The part of `before` between the way across and the way down."""
        return min(self.before, _n("over the place"))

    @property
    def ahead(self) -> float:
        """The part of `before` that passes up there, before the way across."""
        return self.before - self.over

    @property
    def seconds(self) -> float:
        return self.before + self.mix + self.flow + self.settle


def tip_on() -> Stay:
    """Below, the O-ring is squeezed and the tip is checked. It begins when the last channel has arrived, and all come up together."""
    return Stay(before=_n("before a tip"), settle=_n("tip on, below"))


def tip_off() -> Stay:
    return Stay(before=_n("before a tip"), settle=_n("tip off, below"))


def aspirate(volume: float, flow: float, settle: float = 0.0, transport_air: float = 0.0, mix: Tuple[int, float, float] = (0, 0.0, 1.0)) -> Stay:
    """uL and uL/s as the command says them, with the correction of the liquid class. `mix`: cycles, uL, uL/s. For the channel that takes longest."""
    before = _n("before aspirate") + _n("aspirate, transport air") * transport_air / flow
    return Stay(before, _mixing(*mix), volume / flow, settle)


def dispense(volume: float, flow: float, settle: float = 0.0, mix: Tuple[int, float, float] = (0, 0.0, 1.0)) -> Stay:
    """Like `aspirate`."""
    return Stay(_n("before dispense"), _mixing(*mix), volume / flow, settle)


def _mixing(cycles: int, volume: float, flow: float) -> float:
    return cycles * (_n("mix, volume") * 2 * volume / flow + _n("mix, each cycle"))


def piston(volume: float) -> float:
    """mm that the piston moves for a volume in uL. It moves evenly: at 100 uL/s that is 5.8 mm/s."""
    return volume * _n("piston")
