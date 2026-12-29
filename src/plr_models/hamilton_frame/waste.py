"""Tips that are thrown away: they fall, slide down the steel of the hopper and lie in the bag, on and beside the others.

PyLabRobot lets a tip go over the waste and forgets it: from then on it hangs on nothing, and the viewer does not draw it. Here it stays a part of the
robot, with all that is still in it. One call, before a run:

    from src.plr_models.hamilton_frame.waste import catch_tips
    catch_tips(show)            # `show(fall)` is called for each tip. It plays `fall.at(seconds)` from 0 to `fall.seconds`, beside what the arm does
    catch_tips()                # without a film: the tip lies in the bag at once

Only a tip that is let go over the hopper is caught, and only on a STARlet. A tip that goes back into a rack never comes here. A new robot has an empty bag.

The way of a tip follows from the shape of the waste block (spec.json) and from gravity: free to the steel, then down along it with friction, then free
through the air into the bag. How it comes to rest is not calculated by forces. It is tried out: of some places near where it lands, it takes the lowest at
which it touches neither the wall nor another tip. So tips never lie in each other, and a heap grows as a real one does.
"""

import json
import math
import random
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np
from pylabrobot.hamilton.star import STARDevice
from pylabrobot.resources import Coordinate, Resource, Rotation

SPEC = json.loads((Path(__file__).resolve().parent / "spec.json").read_text(encoding="utf-8"))
V = {feature["what"]: feature["value"] for feature in SPEC["features"]}

GRAVITY = 9810.0                            # mm/s2
FRICTION = 0.3                              # polypropylene on steel, from tables: 0.2 to 0.4
SETTLE = 0.16                               # s: from the first touch in the bag until it lies still, an estimate
CELL = 3.0                                  # mm: so fine the heap is known
TRIES = 48                                  # places that a tip tries near where it lands
STEEP = 0.6                                 # steeper than 31 degrees no tip lies: it slides on
ACROSS = np.linspace(-1, 1, 7)              # from one side of a tip to the other
SKIN = 0.4                                  # mm of air between two tips, for the heap is only known in cells

Point = Tuple[float, float, float]


# ---------------------------------------------------------------- the shapes, in the frame of the robot
def _hopper() -> Tuple[Point, Point]:
    """Upper and lower end of the sloping steel, as (x, z), and where it lies in y."""
    (x0, z0), (x1, z1) = V["chute"]
    return (x0, z0), (x1, z1)


def over_the_waste(x: float, y: float) -> bool:
    """Whether what is let go here falls into the hopper."""
    y0, y1 = V["hopper sheet"]
    return V["block sides"][0] + V["block lip"][0] < x < V["bag ring"][1] and y0 < y < y1


def room_in_the_bag(z: float) -> Tuple[float, float, float, float]:
    """x0, x1, y0, y1 between which a tip may lie at this height. The bag gets narrower to its floor, and its corners are round."""
    x0, x1, y0, y1, _, top = V["bag ring"]
    x0, x1, y0, y1 = x0 + 5, x1 + 1.5, y0 - 1.5, y1 + 1.5
    shape = V["bag shape"]                  # (height over its floor, part of its width), from the floor up
    over = max(0.0, z - V["bag"])
    part = shape[-1][1]
    for (a, p), (b, q) in zip(shape, shape[1:]):
        if a <= over <= b:
            part = p + (q - p) * (over - a) / (b - a)
            break
    part *= 0.93
    return ((x0 + x1) / 2 - (x1 - x0) / 2 * part, (x0 + x1) / 2 + (x1 - x0) / 2 * part, (y0 + y1) / 2 - (y1 - y0) / 2 * part, (y0 + y1) / 2 + (y1 - y0) / 2 * part)


# ---------------------------------------------------------------- a tip that lies or flies
@dataclass(frozen=True)
class Pose:
    """The middle of the lower end of a tip, and the direction from there to its collar: `tilt` from upright and `heading` seen from above, in degrees."""
    end: Point
    tilt: float
    heading: float

    @property
    def along(self) -> Point:
        t, h = math.radians(self.tilt), math.radians(self.heading)
        return math.sin(t) * math.cos(h), math.sin(t) * math.sin(h), math.cos(t)

    def between(self, other: "Pose", part: float) -> "Pose":
        turn = (other.heading - self.heading + 180) % 360 - 180
        return Pose(tuple(a + (b - a) * part for a, b in zip(self.end, other.end)), self.tilt + (other.tilt - self.tilt) * part, self.heading + turn * part)


def _outline(tip: Resource) -> List[Tuple[float, float]]:
    """(mm from its lower end, radius). The true one, or a cylinder for a tip that we have not measured."""
    try:
        from src.plr_models.vessels import tip_shape
        return list(tip_shape(tip).outside)
    except (ImportError, ValueError):
        return [(0.0, tip.get_size_x() / 2), (tip.get_size_z(), tip.get_size_x() / 2)]


def _radius(outline, s: float) -> float:
    return max((r + (q - r) * ((s - a) / (b - a) if b > a else 1.0) for (a, r), (b, q) in zip(outline, outline[1:]) if a - 1e-9 <= s <= b + 1e-9), default=0.0)


class Heap:
    """What lies in the bag, as the height of its top over a net of small cells. Everything new lies on top of what is there."""

    def __init__(self, seed: int = 1):
        x0, x1, y0, y1 = V["bag ring"][:4]
        self.corner = np.array([x0 - 10, y0 - 10])
        self.tops = np.full((math.ceil((x1 - x0 + 20) / CELL), math.ceil((y1 - y0 + 20) / CELL)), V["bag"] + V["bag film"])
        self.count = 0
        self.chance = random.Random(seed)   # the same run gives the same heap

    @property
    def top(self) -> float:
        return float(self.tops.max())

    def rest(self, outline, x: float, y: float) -> Pose:
        """Where a tip comes to rest that lands at x, y; and from now on it lies there."""
        long = outline[-1][0]
        s = np.linspace(0, long, 25)
        r = np.array([_radius(outline, one) for one in s])
        found = []
        for k in range(TRIES):
            away = 5 + 110 * k / TRIES      # further away with each try: it rolls down from the heap
            found.append(self._lie(s, r, long, x + self.chance.uniform(-away, away), y + self.chance.uniform(-away, away), self.chance.uniform(0, 360)))
        _, pose = min(found, key=lambda one: one[0])
        self._keep(s, r, pose)
        self.count += 1
        if self.top > V["bag ring"][5] and not self.full:
            self.full = True
            warnings.warn(f"The bag of the waste is full: {self.count} tips lie in it. On a real robot one has to change it.", stacklevel=2)
        return pose

    full = False

    def _cells(self, x, y):
        at = np.floor((np.stack([x, y]) - self.corner[:, None, None]) / CELL).astype(int)
        return np.clip(at[0], 0, self.tops.shape[0] - 1), np.clip(at[1], 0, self.tops.shape[1] - 1)

    def _across(self, x, y, c, s, r):
        """Points under each piece of a tip, from one side to the other, and how much of its thickness is over each of them."""
        x, y, r = x[:, None], y[:, None], r[:, None]
        return self._cells(x - s * r * ACROSS, y + c * r * ACROSS), r * np.sqrt(1 - ACROSS ** 2)

    def _lie(self, along, r, long, x, y, heading) -> Tuple[float, Pose]:
        """How high its middle lies there, and how. A tip rests on two points, one on each side of its middle."""
        h = math.radians(heading)
        c, s = math.cos(h), math.sin(h)
        x0, x1, y0, y1 = room_in_the_bag(V["bag"] + 6)
        reach, wide = long / 2, float(r[-1])                # all of it stays inside the walls
        x = _inside(x, x0, x1, abs(c) * reach + abs(s) * wide)
        y = _inside(y, y0, y1, abs(s) * reach + abs(c) * wide)
        a = along - reach
        cells, half = self._across(x + c * a, y + s * a, c, s, r)
        ground = (self.tops[cells] + half).max(axis=1) + SKIN
        left, right = a <= 0, a >= 0
        # the straight line that lies on all these points and is as low as it can be in the middle goes through two of them
        p, q = np.meshgrid(ground[left], ground[right], indexing="ij")
        u, w = np.meshgrid(a[left], a[right], indexing="ij")
        span = np.where(w > u, w - u, 1)
        middles = np.where(w > u, (w * p - u * q) / span, p)
        k = np.unravel_index(int(middles.argmax()), middles.shape)
        slope = float(np.clip((q[k] - p[k]) / span[k], -STEEP, STEEP))
        middle = float((ground - slope * a).max())
        flat = 1 / math.sqrt(1 + slope * slope)
        return middle, Pose((x - c * reach * flat, y - s * reach * flat, middle - slope * reach * flat), 90 - math.degrees(math.atan(slope)), heading)

    def _keep(self, along, r, pose: Pose) -> None:
        ax, ay, az = pose.along
        flat = math.hypot(ax, ay)
        fine = np.linspace(0, along[-1], 2 * len(along))
        r = np.interp(fine, along, r)
        x, y, z = (end + part * fine for end, part in zip(pose.end, (ax, ay, az)))
        cells, half = self._across(x, y, ax / flat, ay / flat, r)
        np.maximum.at(self.tops, cells, z[:, None] + half / flat)


def _inside(value: float, low: float, high: float, half: float) -> float:
    return min(max(value, low + half), high - half) if high - low > 2 * half else (low + high) / 2


# ---------------------------------------------------------------- the way down
class Fall:
    """The way of one tip from the channel into the bag. `at(seconds)` puts it where it is then. `seconds`: until it lies still."""

    def __init__(self, tip: Resource, start: Point, heap: Heap, back: Callable[[Pose], None]):
        self.tip, self._put = tip, back
        (x0, z0), (x1, z1) = _hopper()
        slope = math.atan2(z0 - z1, x1 - x0)                                   # of the steel, against level
        x, y, z = start
        upright = Pose(start, 0.0, 180.0)                                      # its collar leans back to the wall, so the end goes first
        leaning = 90 - math.degrees(slope) - 4                                # its thick collar lies on the steel, too
        self._legs: List[Tuple[float, Callable[[float], Pose]]] = []           # (seconds, pose after so many of them)
        steel = z0 - (min(max(x, x0), x1) - x0) * math.tan(slope)
        speed = 0.0
        if x < x1 and z > steel:                                               # first free, to the steel
            drop = z - steel
            first = math.sqrt(2 * drop / GRAVITY)
            let_go = z
            self._legs.append((first, lambda t: Pose((x, y, let_go - GRAVITY * t * t / 2), 0.0, 180.0)))
            speed = GRAVITY * first * math.sin(slope)                          # what is left of it along the steel
            z = steel
        if x < x1:
            push = GRAVITY * (math.sin(slope) - FRICTION * math.cos(slope))
            way = (x1 - max(x, x0)) / math.cos(slope)
            take = (-speed + math.sqrt(speed * speed + 2 * push * way)) / push
            at_steel, v0 = (x, y, z), speed

            def slide(t: float) -> Pose:
                s = v0 * t + push * t * t / 2
                return Pose((at_steel[0] + s * math.cos(slope), y, at_steel[2] - s * math.sin(slope)), leaning * min(1.0, s / way), 180.0)
            self._legs.append((take, slide))
            speed += push * take
            leaves = slide(take)
        else:
            leaves, slope = upright, math.pi / 2
        vx, vz = speed * math.cos(slope), speed * math.sin(slope)
        down = leaves.end[2] - (V["bag"] + 10)
        flies = (-vz + math.sqrt(vz * vz + 2 * GRAVITY * down)) / GRAVITY
        x_most = room_in_the_bag(V["bag"] + 10)[1] - 6
        lands = min(leaves.end[0] + vx * flies, x_most)
        self.rest = heap.rest(_outline(tip), lands + tip.get_size_z() * 0.3, y)
        # it turns while it flies, and reaches the heap a little over its last place
        over = Pose((lands, y, max(self.rest.end[2] + 6, V["bag"] + 10)), leaves.tilt + (self.rest.tilt - leaves.tilt) * 0.55, leaves.heading + ((self.rest.heading - leaves.heading + 180) % 360 - 180) * 0.35)

        def fly(t: float) -> Pose:
            part = t / flies
            turned = leaves.between(over, part)
            gone = (vz * t + GRAVITY * t * t / 2) / (vz * flies + GRAVITY * flies * flies / 2)
            return Pose((turned.end[0], turned.end[1], leaves.end[2] + (over.end[2] - leaves.end[2]) * gone), turned.tilt, turned.heading)
        self._legs.append((flies, fly))
        self._legs.append((SETTLE, lambda t: over.between(self.rest, 1 - (1 - t / SETTLE) ** 2)))
        self.seconds = sum(seconds for seconds, _ in self._legs)

    def pose(self, seconds: float) -> Pose:
        for length, where in self._legs:
            if seconds < length:
                return where(max(0.0, seconds))
            seconds -= length
        return self.rest

    def at(self, seconds: float) -> None:
        self._put(self.pose(seconds))


# ---------------------------------------------------------------- PyLabRobot
def _put(tip: Resource, corner: Coordinate) -> Callable[[Pose], None]:
    """Puts a tip into the tree so that its lower end is there. `corner`: of what it lies in, in the frame of the robot."""
    half = tip.get_size_x() / 2

    def put(pose: Pose) -> None:
        turned = Rotation(0, pose.tilt, pose.heading)                          # first tilted to the right, then turned about the upright axis
        off = Coordinate(half, half, 0).rotated(turned)
        tip.rotation = turned
        tip.location = Coordinate(*pose.end) - corner - off
    return put


def throw(star: STARDevice, tip: Resource, end: Coordinate) -> Optional[Fall]:
    """`tip` hangs on nothing any more. `end`: the middle of its lower end, in the frame of the robot. From now on it lies in the waste of the robot;
    `Fall` shows the way there. None if this is not over the waste."""
    if star.model != "STARlet" or not over_the_waste(end.x, end.y):
        return None
    trash = star.deck.get_trash_area()
    if not hasattr(trash, "_heap"):
        trash._heap = Heap()
    put = _put(tip, trash.get_location_wrt(star))
    fall = Fall(tip, (end.x, end.y, end.z), trash._heap, put)
    first = Coordinate(end.x, end.y, end.z) - trash.get_location_wrt(star) - Coordinate(tip.get_size_x() / 2, tip.get_size_y() / 2, 0)
    tip.rotation = Rotation(0, 0, 0)
    trash.assign_child_resource(tip, location=first)
    return fall


def in_the_bag(star: STARDevice) -> List[Resource]:
    return [thing for thing in star.deck.get_trash_area().children if thing.category == "tip"]


def catch_tips(show: Optional[Callable[[Fall], None]] = None) -> None:
    """From now on, in this running program, no tip that a STARlet throws away gets lost. A second call only takes another `show`."""
    from pylabrobot.hamilton.star.driver.features.pipettes import Pipettes

    Pipettes._show_the_fall = staticmethod(show or _lies_at_once)
    if hasattr(Pipettes, "_forgets_thrown_tips"):
        return
    Pipettes._forgets_thrown_tips = forget = Pipettes._release_modelled_tip

    def release(self, channel: int):
        tip, star = self.get_mounted_tip(channel), _robot_of(self.shaft(channel))
        end = tip.get_location_wrt(star, "c", "c", "b") if tip is not None and star is not None else None
        released = forget(self, channel)
        if released is not None and end is not None:
            fall = throw(star, released, end)
            if fall is not None:
                self._show_the_fall(fall)
        return released

    Pipettes._release_modelled_tip = release


def _lies_at_once(fall: Fall) -> None:
    fall.at(fall.seconds)


def _robot_of(thing: Optional[Resource]) -> Optional[STARDevice]:
    while thing is not None and not isinstance(thing, STARDevice):
        thing = thing.parent
    return thing
