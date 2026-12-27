"""One movement, looked at in short steps before it begins.

A movement is a list of `Move`s that begin and end together: this link turns by 30 degrees, that carriage goes up by 100 mm.
The parts are followed on their real way, so an arm that swings in an arc is checked along the arc. The steps are first wide
and become 1 mm where a part comes near something. In between nothing can be missed: how far a part gets in one step is known.

What is compared: every part that moves with everything that stands still, and with every other thing that moves at the same moment.
Parts of one machine are not compared with each other. But what its hand carries is compared with the rest of the machine: hand.py.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import AbstractSet, Callable, Dict, Iterable, Iterator, List, Literal, Optional, Sequence, Tuple, Union

import numpy as np
from pylabrobot.resources import Coordinate, ItemizedResource, Lid, Resource

from .boxes import LABWARE, Box, box_of, corners, gaps, meeting_point, solid_boxes, solids, stands
from .hand import hand_and_load

MARGIN = 5.0        # mm: nearer than this is "very close". PyLabRobot keeps its PF400 as far away from its own column
TOUCH = 0.5         # mm: so deep two things may overlap and still only touch. PyLabRobot's sizes are not more exact
EXACT = 0.05        # mm: smaller differences are only rounding
WIDE_TURN, WIDE_SHIFT = 1.0, 10.0       # degrees and mm of one wide step
NARROW = 1.0        # mm of one narrow step
THICK = 1000.0      # mm: the walls of a room, outside

Kind = Literal["collision", "stands in", "touches", "very close"]
Placing = Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]     # for every step: turn about the origin, then shift in x, y, z


@dataclass(frozen=True)
class Move:
    """`resource`, and all that hangs on it, turns by `turn` degrees about `about` and is shifted by `shift`.

    It can only turn about the vertical, like the joints of a SCARA arm. A door on a horizontal hinge or a bucket that swings out
    cannot be described.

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

    `thing`: the resource, or its name. `parts`: names; only these parts of what moves, None means all. `nearest`: so many mm it may come
    near without a word. 0 means that it may touch. Nearer than that is reported as always. `enter`: it may also go into the thing, for a
    machine with an opening that PyLabRobot does not know.
    """
    thing: Union[str, Resource]
    parts: Optional[AbstractSet[str]] = None
    nearest: float = 0.0
    enter: bool = False
    why: str = ""

    @property
    def name(self) -> str:
        return self.thing.name if isinstance(self.thing, Resource) else self.thing

    def fits(self, part: str, thing: str) -> bool:
        return thing == self.name and (self.parts is None or part in self.parts)


@dataclass(frozen=True)
class Finding:
    """What the kinds mean:

        collision       the part would go into the thing; `stop` says how far the movement can go
        stands in       the part is in the thing already, and this movement does not bring it deeper: it may get out
        touches         less than 0.05 mm of air, and not more than 0.5 mm deep
        very close      nearer than the margin
    """
    kind: Kind
    part: str                               # what moves
    thing: str                              # what is in its way; it may move, too
    at: Tuple[float, float, float]          # about where they meet, or are nearest: mm in the tree
    depth: float                            # mm: the deepest in this one movement. The next movements may go deeper, so it does not say
                                            # how far away the thing must be
    gap: float                              # mm: how near it comes; 0 if they meet
    when: float                             # 0 to 1: at which part of the movement they meet, or are nearest
    stop: float                             # 0 to 1: so far it can go and still keep the margin
    boxes: Tuple[Box, Box]                  # the part and the thing at that moment, for a picture
    already: bool = False                   # it was in there before the movement began

    def __str__(self) -> str:
        where = "at x {:.0f}, y {:.0f}, height {:.0f} mm".format(*self.at)
        if self.kind == "collision":
            return f"{self.part} would {'go deeper into' if self.already else 'hit'} {self.thing} {where}"
        if self.kind == "stands in":
            return f"{self.part} stands in {self.thing} already, {where}"
        if self.kind == "touches":
            return f"{self.part} would touch {self.thing} {where}"
        return f"{self.part} comes very close to {self.thing}: {round(self.gap, 1):g} mm, {where}"


@dataclass(frozen=True)
class Track:
    """One part on its way: arrays with one value for every step."""
    name: str
    x: np.ndarray
    y: np.ndarray
    z: np.ndarray
    turn: np.ndarray
    size: Tuple[float, float, float]
    whole: Optional[Track] = None           # if this is only a slice of a thing: the whole thing

    def __getitem__(self, step: int) -> Box:
        return Box(self.name, *(float(values[step]) for values in (self.x, self.y, self.z)), self.size, float(self.turn[step]),
                   self.whole[step] if self.whole else None)

    def gaps(self, other: Union[Box, Track]) -> np.ndarray:
        return gaps(self.x, self.y, self.z, self.turn, self.size, other)

    def leap(self) -> float:
        """The longest way of any of its corners in one step."""
        x, y = corners(self.x, self.y, self.turn, self.size)
        away = np.sqrt(np.diff(x, axis=0) ** 2 + np.diff(y, axis=0) ** 2 + np.diff(self.z)[:, None] ** 2)
        return float(away.max(initial=0.0))


class Checker:
    """`root` is the space with everything in it.

    `machine`: what belongs together, like a whole arm with its column. If it is not given, everything that hangs on one moving thing
    belongs together. `hand`: what hangs on it is carried, and is compared with the machine too. If it is not given, every
    `MechanicalGripper` of PyLabRobot is a hand. `walls`: the sides of `root` are walls. `names`: PyLabRobot's name of a thing -> a readable
    one, or None. `leave_out`: resources that are only drawn, so they are not solid; but the plates and racks in them are.
    `unseen`: a second tree of the same space, with things that are solid and that nobody shall see in the picture.
    """

    def __init__(self, root: Resource, machine: Optional[Resource] = None, *, hand: Optional[Resource] = None, margin: float = MARGIN,
                 walls: bool = False, names: Callable[[str], Optional[str]] = lambda name: None, leave_out: Iterable[Resource] = (),
                 unseen: Optional[Resource] = None):
        self.root, self.machine, self.hand, self.margin, self.names = root, machine, hand, margin, names
        self._roots = [root] + ([unseen] if unseen else [])
        self._pictures = {id(resource) for resource in leave_out}
        self._walls = list(walls_of(root)) if walls else []
        self._seen: Optional[list] = None       # how the still things stood at the last check, and their boxes
        self._still = _Still([])

    def check(self, moves: Sequence[Move], allowed: Iterable[Allowed] = ()) -> List[Finding]:
        """What this movement would hit or nearly hit. Collisions come first, in their order; every pair of things comes once."""
        moves, allowed = [move for move in moves if move.turn or any(move.shift)], list(allowed)
        if not moves:
            return []
        things, way = self._still_things(moves), Way(moves, self.machine, self.hand)
        own = _Still(way.own_still())
        self._check_names(allowed, things, own, way)
        count = max(math.ceil(max(abs(move.turn) / WIDE_TURN, math.dist(move.shift, (0, 0, 0)) / WIDE_SHIFT)) for move in moves)
        wide = np.linspace(0, 1, count + 1)
        tracks = way.tracks(wide)
        leaps = [track.leap() for track in tracks]
        found: Dict[Tuple[str, str], Finding] = {}

        def compare(k: int, other: Union[Box, int]) -> None:
            """Part number `k` with a still thing, or with the moving part number `other`."""
            moving = isinstance(other, int)
            thing = tracks[other] if moving else other
            rules = [rule for rule in allowed if rule.fits(tracks[k].name, thing.name)]
            if any(rule.enter for rule in rules):
                return
            leap = leaps[k] + (leaps[other] if moving else 0)
            close = np.flatnonzero(tracks[k].gaps(thing) < self.margin + leap)
            if not close.size:
                return
            first, last = max(close[0] - 1, 0), min(close[-1] + 1, count)
            steps = np.linspace(wide[first], wide[last], (last - first) * math.ceil(leap / NARROW) + 1)
            [part] = way.tracks(steps, only=k)
            if moving:
                [thing] = way.tracks(steps, only=other)
            finding = self._judge(part, thing, steps, min((rule.nearest for rule in rules), default=None))
            if finding:
                pair = part.name, thing.name            # one of them may consist of several boxes
                found[pair] = _worse(found[pair], finding) if pair in found else finding

        for k, track in enumerate(tracks):
            for thing in things.near(track, self.margin + leaps[k]) + (own.near(track, self.margin + leaps[k]) if way.is_load(k) else []):
                compare(k, thing)
        for k, other in way.pairs():
            compare(k, other)
        return sorted(found.values(), key=lambda finding: (finding.kind != "collision", finding.when))

    def _judge(self, track: Track, thing: Union[Box, Track], steps: np.ndarray, nearest: Optional[float]) -> Optional[Finding]:
        """`nearest`: so near it may come, see `Allowed`; None if there is no exception."""
        gap = track.gaps(thing)
        inside, already = gap < -TOUCH, bool(steps[0] == 0 and gap[0] < -TOUCH)
        if already:             # it may go out, and no deeper; and once it is out, not in again
            out = np.flatnonzero(gap >= 0)
            inside &= (gap < gap[0] - TOUCH) | (np.arange(gap.size) > (out[0] if out.size else gap.size))
        if inside.any():
            kind: Kind = "collision"
            step = int(np.flatnonzero(inside)[0])
        elif already:
            kind, step = "stands in", 0
        else:
            step = int(gap.argmin())
            if gap[step] >= self.margin or (nearest is not None and gap[step] >= nearest - EXACT):
                return None
            kind = "touches" if gap[step] <= EXACT else "very close"
        clear = np.flatnonzero(gap[:step + 1] >= self.margin)
        stop = 1.0 if kind != "collision" else float(steps[clear[-1]]) if clear.size else 0.0
        part, other = track[step], thing[step] if isinstance(thing, Track) else thing
        return Finding(kind, self._name(part.name), self._name(other.name), meeting_point(part, other), depth=max(0.0, float(-gap.min())),
                       gap=max(0.0, float(gap[step])), when=float(steps[step]), stop=stop, boxes=(part.whole or part, other.whole or other),
                       already=already)

    def _name(self, name: str) -> str:
        return self.names(name) or name

    def _check_names(self, allowed: List[Allowed], *known) -> None:
        """An exception for a thing that does not exist is a typing mistake, and it would be a false alarm at the wrong moment."""
        for rule in allowed:
            if not any(rule.name in some.names for some in known) and not any(root.has_resource(rule.name) for root in self._roots):
                raise ValueError(f"an exception is made for a thing that does not exist: there is no {rule.name!r}")

    def _still_things(self, moves: Sequence[Move]) -> _Still:
        """All that stands still. It is worked out again only if something in the tree has changed its place: that is the slow part."""
        moving = {id(move.resource) for move in moves} | ({id(self.machine)} if self.machine else set())
        now = [place for root in self._roots for place in _places(root, moving, self._pictures)]
        if now != self._seen:
            boxes = [box for root in self._roots for box in solid_boxes(root, moving, self._pictures)]
            self._seen, self._still = now, _Still(boxes + self._walls)
        return self._still


def _places(resource: Resource, leave_out: AbstractSet[int], pictures: AbstractSet[int], drawn: bool = False) -> Iterator[tuple]:
    """How everything stands that `solid_boxes` looks at. Two equal lists mean equal boxes."""
    if id(resource) in leave_out:
        return
    here, turn = resource.location, resource.rotation
    if drawn or id(resource) in pictures:       # its own parts may move, that changes nothing. But a plate in it moves with them
        if not isinstance(resource, LABWARE):
            for child in resource.children:
                yield from _places(child, leave_out, pictures, True)
            return
        here, turn = resource.get_absolute_location(), resource.get_absolute_rotation()
    yield (resource.name, here and (here.x, here.y, here.z), turn.x, turn.y, turn.z,
           resource.get_size_x(), resource.get_size_y(), resource.get_size_z())
    if not isinstance(resource, ItemizedResource):
        for child in resource.children:
            yield from _places(child, leave_out, pictures)
        yield ()                            # the end of its children: one that hangs somewhere else now makes a difference
    else:
        yield tuple(len(item.children) for item in resource.children)       # tips and tubes
        yield from ((lid.name, lid.location.z) for lid in resource.children if isinstance(lid, Lid) and lid.location)


class Way:
    """What a movement does to everything that moves.

    PyLabRobot says where a part is now and where its joint is. From there each joint carries everything behind it.
    """

    def __init__(self, moves: Sequence[Move], machine: Optional[Resource] = None, hand: Optional[Resource] = None):
        self._moves = {id(move.resource): move for move in moves}
        known: Dict[int, tuple] = {}
        self._joints = {id(move.resource): _joint(move, known) for move in moves}
        tops = [move.resource for move in moves if self._nearest(move.resource.parent) is None]     # all others come with these
        self._parts = [part for top in tops for part in solids(top, known, loose=self._moves.keys())]
        self._machine = machine
        # to which machine each part belongs, and whether the hand holds it
        self._owner = [id(machine) if machine and _is_in(resource, machine) else next(id(top) for top in tops if _is_in(resource, top))
                       for resource, _ in self._parts]
        self._hand, self._load = set(), set()
        for one in {id(one): one for one in ([machine] if machine else []) + [top for top in tops if not machine or not _is_in(top, machine)]}.values():
            parts, load = hand_and_load(one, hand if hand and _is_in(hand, one) else None)
            self._hand |= parts
            self._load |= load
        self.names = {box.name for _, box in self._parts}

    def is_load(self, k: int) -> bool:
        """Is this part carried by a hand?"""
        return id(self._parts[k][0]) in self._load

    def own_still(self) -> List[Box]:
        """The parts of the machine that stand still, for what its hand carries."""
        if not self._machine or not any(map(self.is_load, range(len(self._parts)))):
            return []
        return [box for _, box in solids(self._machine, {}, leave_out=self._moves.keys() | self._hand | self._load)]

    def pairs(self) -> Iterator[Tuple[int, int]]:
        """The numbers of the moving parts that have to be compared with each other. What is carried comes first."""
        for k in range(len(self._parts)):
            for other in range(k + 1, len(self._parts)):
                if self._owner[k] != self._owner[other]:
                    yield k, other
                elif self.is_load(k) != self.is_load(other):
                    load, part = (k, other) if self.is_load(k) else (other, k)
                    if id(self._parts[part][0]) not in self._hand:
                        yield load, part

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
            carried_by = carry(self._nearest(resource))
            tracks.append(_track(box, carried_by, steps, _track(box.whole, carried_by, steps) if box.whole else None))
        return tracks


def _track(box: Box, carried_by: Placing, steps: np.ndarray, whole: Optional[Track] = None) -> Track:
    start = tuple(np.full_like(steps, value) for value in (box.turn, box.x, box.y, box.z))
    turn, x, y, z = _then(start, carried_by)
    return Track(box.name, x, y, z, turn, box.size, whole)


def _is_in(resource: Optional[Resource], other: Resource) -> bool:
    """Is it `other`, or does it hang on it?"""
    while resource is not None and resource is not other:
        resource = resource.parent
    return resource is not None


def _joint(move: Move, known: Dict[int, tuple]) -> Callable[[np.ndarray], Placing]:
    """This move alone: a function that gives its placing at each step."""
    resource, parent = move.resource, move.resource.parent
    about = move.about or getattr(resource, "proximal_joint", None) or Coordinate.zero()
    corner, rotation = stands(resource, known)
    pivot = corner + about.rotated(rotation)
    shift = Coordinate(*move.shift).rotated(stands(parent, known)[1]) if parent else Coordinate(*move.shift)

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


KINDS: Tuple[Kind, ...] = ("collision", "stands in", "touches", "very close")       # the worst one first


def _worse(a: Finding, b: Finding) -> Finding:
    """Two findings about the same two things: the first contact, with the deepest depth; or the nearest place."""
    if a.kind != b.kind:
        return min(a, b, key=lambda finding: KINDS.index(finding.kind))
    if a.kind == "collision":
        return replace(min(a, b, key=lambda finding: finding.when), depth=max(a.depth, b.depth), stop=min(a.stop, b.stop))
    return min(a, b, key=lambda finding: (finding.gap, -finding.depth))


class _Still:
    """The things that stand still, for a quick first look with upright boxes."""

    def __init__(self, things: List[Box]):
        self._things, self.names = things, {thing.name for thing in things}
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
