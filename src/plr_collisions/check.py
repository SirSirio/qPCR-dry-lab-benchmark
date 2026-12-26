"""One movement, looked at in short steps before it begins.

A movement is a list of `Move`s that begin and end together: this link turns by 30 degrees, that carriage goes up by 100 mm.
The parts are followed on their real way, so an arm that swings in an arc is checked along the arc. The steps are first wide
and become 1 mm where a part comes near something. In between nothing can be missed: how far a part gets in one step is known.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import AbstractSet, Callable, Dict, Iterable, Iterator, List, Optional, Sequence, Tuple

import numpy as np
from pylabrobot.resources import Coordinate, ItemizedResource, Lid, Resource

from .boxes import Box, box_of, corners, gaps, meeting_point, solid_boxes, solids

MARGIN = 5.0        # mm: nearer than this is "very close". PyLabRobot keeps its PF400 as far away from its own column
TOUCH = 0.5         # mm: so deep two things may overlap and still only touch. PyLabRobot's sizes are not more exact
WIDE_TURN, WIDE_SHIFT = 1.0, 10.0       # degrees and mm of one wide step
NARROW = 1.0        # mm of one narrow step
THICK = 1000.0      # mm: the walls of a room, outside

Placing = Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]     # for every step: turn about the origin, then shift in x, y, z


@dataclass(frozen=True)
class Move:
    """`resource`, and all that hangs on it, turns by `turn` degrees about `about` and is shifted by `shift`.

    `about` is a point of the resource itself, like `pivot_coordinate` in PyLabRobot. If it is not given, it is the joint of
    an arm's link (`proximal_joint`), or else the corner. `shift` counts like `Resource.location`: along the sides of the parent.
    """
    resource: Resource
    turn: float = 0.0
    shift: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    about: Optional[Coordinate] = None


@dataclass(frozen=True)
class Allowed:
    """A contact that is meant. `why` is for people: every exception must be explained.

    Normally only touching is allowed, and going into the thing is still reported. `enter` allows that too, for a machine with
    an opening. `parts`: only these parts of the moving machine; None means all.
    """
    thing: str
    parts: Optional[AbstractSet[str]] = None
    enter: bool = False
    why: str = ""

    def fits(self, part: str, thing: str) -> bool:
        return thing == self.thing and (self.parts is None or part in self.parts)


@dataclass(frozen=True)
class Finding:
    kind: str                               # "collision" or "very close"
    part: str                               # what moves
    thing: str                              # what stands in its way
    at: Tuple[float, float, float]          # where they meet, or are nearest: mm in the tree
    depth: float                            # mm: how deep it would go if the movement went on; 0 if it is only close
    gap: float                              # mm: how close it comes; 0 for a collision
    when: float                             # 0 to 1: at which part of the movement they meet, or are nearest
    stop: float                             # 0 to 1: so far it can go and still keep the margin
    boxes: Tuple[Box, Box]                  # the part and the thing at that moment, for a picture

    def __str__(self) -> str:
        where = "x {:.0f}, y {:.0f}, height {:.0f} mm".format(*self.at)
        if self.kind == "collision":
            return f"{self.part} would hit {self.thing} at {where} (up to {self.depth:.0f} mm deep in this movement)"
        return f"{self.part} comes very close to {self.thing}: {round(self.gap, 1):g} mm, at {where}"


@dataclass(frozen=True)
class Track:
    """One part on its way: arrays with one value for every step."""
    name: str
    x: np.ndarray
    y: np.ndarray
    z: np.ndarray
    turn: np.ndarray
    size: Tuple[float, float, float]

    def __getitem__(self, step: int) -> Box:
        return Box(self.name, *(float(values[step]) for values in (self.x, self.y, self.z)), self.size, float(self.turn[step]))

    def leap(self) -> float:
        """The longest way of any of its corners in one step."""
        x, y = corners(self.x, self.y, self.turn, self.size)
        away = np.sqrt(np.diff(x, axis=0) ** 2 + np.diff(y, axis=0) ** 2 + np.diff(self.z)[:, None] ** 2)
        return float(away.max(initial=0.0))


class Checker:
    """`root` is the space with everything in it.

    `machine`: what belongs together, like a whole arm with its column. Its parts are not checked against each other. If it is
    not given, it is what moves. `walls`: the sides of `root` are walls. `names`: PyLabRobot's name of a thing -> a readable one,
    or None. `Allowed` always uses PyLabRobot's names. `leave_out`: resources that are only a picture, with all that hangs on them.
    `unseen`: a second tree of the same space, with things that are solid and that nobody shall see in the picture.
    """

    def __init__(self, root: Resource, machine: Optional[Resource] = None, *, margin: float = MARGIN, walls: bool = False,
                 names: Callable[[str], Optional[str]] = lambda name: None, leave_out: Iterable[Resource] = (),
                 unseen: Optional[Resource] = None):
        self.root, self.machine, self.margin, self.names = root, machine, margin, names
        self._roots = [root] + ([unseen] if unseen else [])
        self._leave_out = {id(resource) for resource in leave_out}
        self._walls = list(walls_of(root)) if walls else []
        self._seen: Optional[list] = None       # how the still things stood at the last check, and their boxes
        self._still = _Still([])

    def check(self, moves: Sequence[Move], allowed: Iterable[Allowed] = ()) -> List[Finding]:
        """What this movement would hit or nearly hit. The first contact comes first; every pair of things comes once."""
        moves, allowed = [move for move in moves if move.turn or any(move.shift)], list(allowed)
        if not moves:
            return []
        things, way = self._still_things(moves), _Way(moves)
        count = max(math.ceil(max(abs(move.turn) / WIDE_TURN, math.dist(move.shift, (0, 0, 0)) / WIDE_SHIFT)) for move in moves)
        wide = np.linspace(0, 1, count + 1)
        found: Dict[Tuple[str, str], Finding] = {}
        for k, track in enumerate(way.tracks(wide)):
            leap = track.leap()
            reach = self.margin + leap
            for thing in things.near(track, reach):
                rules = [rule for rule in allowed if rule.fits(track.name, thing.name)]
                if any(rule.enter for rule in rules):
                    continue
                close = np.flatnonzero(gaps(track.x, track.y, track.z, track.turn, track.size, thing) < reach)
                if not close.size:
                    continue
                first, last = max(close[0] - 1, 0), min(close[-1] + 1, count)
                steps = np.linspace(wide[first], wide[last], (last - first) * math.ceil(leap / NARROW) + 1)
                [narrow] = way.tracks(steps, only=k)
                finding = self._judge(narrow, thing, steps, bool(rules))
                if finding:
                    pair = track.name, thing.name           # one of them may consist of several boxes
                    found[pair] = _worse(found[pair], finding) if pair in found else finding
        return sorted(found.values(), key=lambda finding: (finding.kind != "collision", finding.when))

    def _judge(self, track: Track, thing: Box, steps: np.ndarray, may_touch: bool) -> Optional[Finding]:
        gap = gaps(track.x, track.y, track.z, track.turn, track.size, thing)
        inside = np.flatnonzero(gap < -TOUCH)
        if not inside.size and (may_touch or gap.min() >= self.margin):
            return None
        step = inside[0] if inside.size else int(gap.argmin())
        clear = np.flatnonzero(gap[:step + 1] >= self.margin)
        part = track[step]
        return Finding(
            "collision" if inside.size else "very close", self._name(part.name), self._name(thing.name), meeting_point(part, thing),
            depth=float(-gap.min()) if inside.size else 0.0, gap=0.0 if inside.size else max(0.0, float(gap.min())),
            when=float(steps[step]), stop=float(steps[clear[-1]]) if clear.size else 0.0, boxes=(part, thing))

    def _name(self, name: str) -> str:
        return self.names(name) or name

    def _still_things(self, moves: Sequence[Move]) -> _Still:
        """All that stands still. It is worked out again only if something in the tree has changed its place: that is the slow part."""
        moving = {id(move.resource) for move in moves} | ({id(self.machine)} if self.machine else set()) | self._leave_out
        now = [place for root in self._roots for place in _places(root, moving)]
        if now != self._seen:
            self._seen, self._still = now, _Still([box for root in self._roots for box in solid_boxes(root, moving)] + self._walls)
        return self._still


def _places(resource: Resource, leave_out: AbstractSet[int]) -> Iterator[tuple]:
    """How everything stands that `solid_boxes` looks at. Two equal lists mean equal boxes."""
    if id(resource) in leave_out:
        return
    here, turn = resource.location, resource.rotation
    yield (resource.name, here and (here.x, here.y, here.z), turn.x, turn.y, turn.z,
           resource.get_size_x(), resource.get_size_y(), resource.get_size_z())
    if not isinstance(resource, ItemizedResource):
        for child in resource.children:
            yield from _places(child, leave_out)
        yield ()                            # the end of its children: one that hangs somewhere else now makes a difference
    else:
        yield from ((lid.name, lid.location.z) for lid in resource.children if isinstance(lid, Lid) and lid.location)


class _Way:
    """What a movement does to everything that moves.

    PyLabRobot says where a part is now and where its joint is. From there each joint carries everything behind it.
    """

    def __init__(self, moves: Sequence[Move]):
        self._moves = {id(move.resource): move for move in moves}
        self._joints = {id(move.resource): _joint(move) for move in moves}
        known: Dict[int, tuple] = {}
        self._parts = [part for move in moves if self._nearest(move.resource.parent) is None     # the others come with these
                       for part in solids(move.resource, known, loose=self._moves.keys())]

    def _nearest(self, resource: Optional[Resource]) -> Optional[Resource]:
        """What moves this resource: itself, or the next one above it that has a move."""
        while resource is not None and id(resource) not in self._moves:
            resource = resource.parent
        return resource

    def tracks(self, steps, only: Optional[int] = None) -> List[Track]:
        """Where every solid part is at each of `steps` (0 = now, 1 = the end); `only`: the number of one part."""
        steps, carried = np.asarray(steps, float), {}

        def carry(resource: Resource) -> Placing:
            if id(resource) not in carried:
                before = self._nearest(resource.parent)
                own = self._joints[id(resource)](steps)
                carried[id(resource)] = own if before is None else _then(own, carry(before))
            return carried[id(resource)]

        tracks = []
        for resource, box in self._parts if only is None else [self._parts[only]]:
            start = tuple(np.full_like(steps, value) for value in (box.turn, box.x, box.y, box.z))
            turn, x, y, z = _then(start, carry(self._nearest(resource)))
            tracks.append(Track(box.name, x, y, z, turn, box.size))
        return tracks


def _joint(move: Move) -> Callable[[np.ndarray], Placing]:
    """This move alone: a function that gives its placing at each step."""
    resource, parent = move.resource, move.resource.parent
    about = move.about or getattr(resource, "proximal_joint", None) or Coordinate.zero()
    pivot = resource.get_absolute_location() + about.rotated(resource.get_absolute_rotation())
    shift = Coordinate(*move.shift).rotated(parent.get_absolute_rotation()) if parent else Coordinate(*move.shift)

    def placing(steps: np.ndarray) -> Placing:
        turn = move.turn * steps
        c, s = np.cos(np.radians(turn)), np.sin(np.radians(turn))
        return (turn, pivot.x - c * pivot.x + s * pivot.y + shift.x * steps, pivot.y - s * pivot.x - c * pivot.y + shift.y * steps,
                shift.z * steps)
    return placing


def _then(first: Placing, second: Placing) -> Placing:
    """`first`, and then `second` on top of it."""
    c, s = np.cos(np.radians(second[0])), np.sin(np.radians(second[0]))
    return (first[0] + second[0], c * first[1] - s * first[2] + second[1], s * first[1] + c * first[2] + second[2], first[3] + second[3])


def _worse(a: Finding, b: Finding) -> Finding:
    """Two findings about the same two things: the first contact, with the deepest depth; or the nearest place."""
    if a.kind != b.kind:
        return a if a.kind == "collision" else b
    if a.kind == "collision":
        return replace(min(a, b, key=lambda finding: finding.when), depth=max(a.depth, b.depth), stop=min(a.stop, b.stop))
    return min(a, b, key=lambda finding: finding.gap)


class _Still:
    """The things that stand still, for a quick first look with upright boxes."""

    def __init__(self, things: List[Box]):
        self._things = things
        self._stands = np.array([(thing.x, thing.y, thing.z, *_around(thing.turn, thing.size)) for thing in things]).reshape(-1, 6)

    def near(self, track: Track, reach: float) -> List[Box]:
        """Which of them come near at any step?"""
        near = np.ones((len(self._things), track.x.size), bool)
        for axis, (way, half) in enumerate(zip((track.x, track.y, track.z), _around(track.turn, track.size))):
            near &= np.abs(way - self._stands[:, axis, None]) < half + self._stands[:, 3 + axis, None] + reach
        return [self._things[k] for k in np.flatnonzero(near.any(axis=1))]


def _around(turn, size) -> Tuple:
    """Half the sides of the upright box around a turned one."""
    c, s = np.abs(np.cos(np.radians(turn))), np.abs(np.sin(np.radians(turn)))
    return (c * size[0] + s * size[1]) / 2, (s * size[0] + c * size[1]) / 2, size[2] / 2


def walls_of(room: Resource) -> Iterable[Box]:
    """The six sides of a room, as thick boxes outside of it."""
    inner = box_of(room)
    for axis, side in enumerate("xyz"):
        for sign in (-1, 1):
            middle, size = [inner.x, inner.y, inner.z], [length + 2 * THICK for length in inner.size]
            middle[axis] += sign * (inner.size[axis] + THICK) / 2
            size[axis] = THICK
            edge = middle[axis] - sign * THICK / 2
            name = ("floor" if sign < 0 else "ceiling") if side == "z" else f"wall at {side} {edge:.0f}"
            yield Box(name, *middle, size=tuple(size))
