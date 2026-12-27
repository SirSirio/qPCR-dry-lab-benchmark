"""Solid boxes from a PyLabRobot resource tree, and the gap between two of them.

A box may be turned, but only about the vertical: like the links of a SCARA arm, and like nearly everything in a lab. What is
tilted in another way is replaced by the upright box around it, which is larger, so nothing is missed.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Container, Dict, Iterator, List, Optional, Tuple

import numpy as np
from pylabrobot.resources import (Carrier, Container as Vessel, Coordinate, Deck, ItemizedResource, Lid, Resource, ResourceHolder, TipSpot,
                                  Well)
from pylabrobot.resources.rotation import Rotation

FLAT = 0.2      # mm: a thing that is thinner than this is a mark, not a solid
SLICES = 8      # of a link of an arm
LOW_PLATE = 12  # mm: lower than any plate. Something that is put into a deeper hole than this disappears in it
LABWARE = (ItemizedResource, Lid, Vessel)           # plates, racks, lids, tubes, troughs

Point = Tuple[float, float, float]


@dataclass(frozen=True)
class Box:
    """`x`, `y`, `z` is the middle, `size` along its own sides, in mm. `turn` is in degrees, seen from above."""
    name: str
    x: float
    y: float
    z: float
    size: Tuple[float, float, float]
    turn: float = 0.0
    whole: Optional[Box] = None         # if this is only a slice of a thing: the whole thing, for a picture

    @property
    def bottom(self) -> float:
        return self.z - self.size[2] / 2

    @property
    def top(self) -> float:
        return self.z + self.size[2] / 2

    @property
    def radius(self) -> float:
        """Seen from above, from the middle to a corner."""
        return float(np.hypot(self.size[0], self.size[1])) / 2


def stands(resource: Resource, known: Dict[int, tuple]) -> Tuple[Coordinate, Rotation]:
    """Where the corner of a resource is and how it is turned, in the whole tree.

    The same as PyLabRobot's `get_absolute_location` and `get_absolute_rotation`. These two go up to the root every time. For
    many things at once it is quicker to remember in `known` what was found on the way.
    """
    if id(resource) not in known:
        parent = resource.parent
        if parent is None or parent.location is None:
            known[id(resource)] = resource.get_absolute_location(), resource.get_absolute_rotation()
        else:
            corner, rotation = stands(parent, known)
            known[id(resource)] = corner + resource.location.rotated(rotation), rotation + resource.rotation
    return known[id(resource)]


def box_of(resource: Resource, height: Optional[float] = None, known: Optional[Dict[int, tuple]] = None) -> Box:
    """The box of one resource, where it is now. With `height`, only its lower part."""
    size = (resource.get_size_x(), resource.get_size_y(), resource.get_size_z() if height is None else height)
    return _box(resource, (0.0, 0.0, 0.0), size, known)


def _box(resource: Resource, low: Point, high: Point, known: Optional[Dict[int, tuple]]) -> Box:
    """A box between two corners that are given in the frame of `resource`."""
    corner, rotation = stands(resource, {} if known is None else known)
    size = tuple(float(b - a) for a, b in zip(low, high))
    if _upright(rotation.x) and _upright(rotation.y):
        middle = corner + Coordinate(*((a + b) / 2 for a, b in zip(low, high))).rotated(rotation)
        return Box(resource.name, float(middle.x), float(middle.y), float(middle.z), size, float(rotation.z))
    corners = np.array([(corner + Coordinate(x, y, z).rotated(rotation)).vector()
                        for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])])
    lowest, highest = corners.min(axis=0), corners.max(axis=0)
    return Box(resource.name, *map(float, (lowest + highest) / 2), size=tuple(map(float, highest - lowest)))


def solid_boxes(root: Resource, leave_out: Container[int] = (), pictures: Container[int] = ()) -> List[Box]:
    """Everything solid under `root`; `root` itself is the space around it.

    `leave_out`: ids of resources that are not looked at, with all that hangs on them. `pictures`: ids of resources that are only drawn. They
    are not solid, but the plates and racks in them are.

    - A thing is one solid box: a machine, a shelf, a plate. PyLabRobot knows no opening in it.
    - What lies completely inside a solid box is left out: nothing can touch it without going through the box.
      What sticks out counts by itself, like a plate on the loading tray of an incubator.
    - Something that holds a plate is open from above if the plate stands out of it, see `_open_height`.
    - Tips and tubes stand out of their rack: together they are one more box with the name of the rack.
    - A link of an arm is several boxes with the same name, see `_slices`.
    - Something that is much smaller than its box may say so: `resource.solid_pieces = [(low, high), ...]`, two corners for each piece,
      in the frame of the resource.
    """
    known: Dict[int, tuple] = {}
    return [box for child in root.children for _, box in solids(child, known, leave_out, pictures=pictures, drawn=id(root) in pictures)]


def solids(resource: Resource, known: Dict[int, tuple], leave_out: Container[int] = (), loose: Container[int] = (),
           around: Optional[Box] = None, pictures: Container[int] = (), drawn: bool = False) -> Iterator[Tuple[Resource, Box]]:
    """The solid boxes of `resource` and of what hangs on it. `loose`: ids of things that will move, so they may leave the box
    that is around them now. `known`: an empty dict, see `stands`. `drawn`: it hangs in a picture."""
    if id(resource) in leave_out:
        return
    if id(resource) in loose:
        around = None
    drawn = (drawn or id(resource) in pictures) and not isinstance(resource, LABWARE)
    children = [child for child in resource.children if id(child) not in leave_out]
    contents = None
    if isinstance(resource, ItemizedResource):
        contents = _contents(resource, children, known)
        children = [child for child in children if isinstance(child, Lid)]
    if not drawn:
        box = box_of(resource, _open_height(resource, children, known), known)
        for one in (box, contents):
            if one and min(one.size) > FLAT and not (around and _inside(one, around)):
                pieces = getattr(resource, "solid_pieces", None)
                yield from ((resource, piece) for piece in (
                    [replace(_box(resource, low, high, known), whole=one) for low, high in pieces] if pieces else _slices(resource, one)))
                around = one if one is box else around
    for child in children:
        yield from solids(child, known, leave_out, loose, around, pictures, drawn)


def _open_height(resource: Resource, children: List[Resource], known: Dict[int, tuple]) -> Optional[float]:
    """How high something is solid from its bottom, if it is open from above; None if all of it is solid.

    A deck and a carrier are only solid below the lowest thing that they hold. An empty deck is nothing but space.
    For other holders it depends. PyLabRobot also calls a plate reader or a thermocycler a holder, with the size of the whole machine. If the
    plate is completely inside, the machine stays full. If the plate stands out, as on a shaker, the holder ends at the seat of the plate.
    Without a plate we take one that is LOW_PLATE high.
    """
    if not isinstance(resource, (Deck, Carrier, ResourceHolder)):
        return None
    if children:
        # A place in a carrier has no height of its own, and its plate can sink a little below it. So look at the plate, too.
        held = [box_of(one, known=known) for child in children for one in (child, *child.children)]
        whole = box_of(resource, known=known)
        if isinstance(resource, (Deck, Carrier)) or max(box.top for box in held) > whole.top + FLAT:
            return max(0.0, min(min(box.bottom for box in held), whole.top) - whole.bottom)
        return None
    if isinstance(resource, Deck):
        return 0.0
    if isinstance(resource, ResourceHolder) and resource.get_size_z() - resource.child_location.z < LOW_PLATE:
        return max(0.0, resource.child_location.z)
    return None


def _contents(rack: ItemizedResource, items: List[Resource], known: Dict[int, tuple]) -> Optional[Box]:
    """One box around all tips or tubes in a rack, or around the shafts of a pipette, if something of it stands out of the rack.

    There is air between the tips, and this box fills it. A tip rack in which only one column is left has a small box.
    """
    corners = []
    for item in items:
        if isinstance(item, Lid) or item.location is None:
            continue
        at = np.array(item.location.vector())
        if not isinstance(item, (Well, TipSpot)):
            corners += [at, at + _size(item)]
        for held in item.children:
            if held.location is not None:
                corners += [at + held.location.vector(), at + held.location.vector() + _size(held)]
    if not corners:
        return None
    low, high = np.min(corners, axis=0), np.max(corners, axis=0)
    if np.all(low >= -0.01) and np.all(high <= _size(rack) + 0.01):
        return None
    return _box(rack, tuple(low), tuple(high), known)


def _size(resource: Resource) -> np.ndarray:
    return np.array([resource.get_size_x(), resource.get_size_y(), resource.get_size_z()])


def _slices(resource: Resource, box: Box) -> List[Box]:
    """A link of an arm is cut across into short boxes, because its ends are round about its joints and one end can be narrower.

    The real shape is always completely inside them. All other things stay one box.
    """
    start, end = getattr(resource, "proximal_joint", None), getattr(resource, "distal_joint", None)
    if start is None or end is None:
        return [box]
    length, width = box.size[0], box.size[1]
    r, q, way = start.x, length - end.x, end.x - start.x            # the radius at both ends, and from joint to joint
    if min(r, q, way) <= 0 or max(abs(start.y - width / 2), abs(end.y - width / 2), abs(max(r, q) - width / 2)) > 0.1 or abs(r - q) >= way:
        return [box]                                                # another shape, which we do not know
    lean = (r - q) / way                                            # the straight sides between the two circles are not parallel

    def half(x: float) -> float:
        """Half of the width at `x` mm behind the first joint."""
        if x < r * lean:
            return math.sqrt(max(0.0, r * r - x * x))
        if x > way + q * lean:
            return math.sqrt(max(0.0, q * q - (x - way) ** 2))
        return (r - lean * x) / math.sqrt(1 - lean * lean)
    cuts = np.linspace(-r, way + q, SLICES + 1)
    widest = 0.0 if r >= q else way
    turn, pieces = math.radians(box.turn), []
    for a, b in zip(cuts[:-1], cuts[1:]):
        broad = 2 * max(half(a), half(b), half(min(max(widest, a), b)))
        along = (a + b) / 2 + r - length / 2                        # from the middle of the whole box
        pieces.append(Box(box.name, box.x + along * math.cos(turn), box.y + along * math.sin(turn), box.z,
                          (float(b - a), float(broad), box.size[2]), box.turn, whole=box))
    return pieces


def _inside(box: Box, other: Box, slack: float = 0.01) -> bool:
    x, y = corners(box.x, box.y, box.turn, box.size)
    x, y = into(x, y, other.x, other.y, other.turn)
    return bool(box.bottom >= other.bottom - slack and box.top <= other.top + slack
                and np.all(np.abs(x) <= other.size[0] / 2 + slack) and np.all(np.abs(y) <= other.size[1] / 2 + slack))


def _upright(angle: float) -> bool:
    return abs((angle + 180) % 360 - 180) < 1e-6


# ---- the arithmetic. x, y and turn may be arrays: one value for every step of a movement

def corners(x, y, turn, size) -> Tuple[np.ndarray, np.ndarray]:
    """The four corners seen from above; they are the last axis of both arrays."""
    turn = np.radians(np.asarray(turn, float))[..., None]
    along = np.array([-1, 1, 1, -1]) * size[0] / 2
    across = np.array([-1, -1, 1, 1]) * size[1] / 2
    return (np.asarray(x, float)[..., None] + along * np.cos(turn) - across * np.sin(turn),
            np.asarray(y, float)[..., None] + along * np.sin(turn) + across * np.cos(turn))


def into(px, py, x, y, turn) -> Tuple[np.ndarray, np.ndarray]:
    """Points of the room, as a box sees them that stands at `x`, `y` and is turned by `turn`."""
    turn = np.radians(np.asarray(turn, float))[..., None]
    dx, dy = px - np.asarray(x, float)[..., None], py - np.asarray(y, float)[..., None]
    return dx * np.cos(turn) + dy * np.sin(turn), dy * np.cos(turn) - dx * np.sin(turn)


def gaps(x, y, z, turn, size, other) -> np.ndarray:
    """The gap in mm between a moving box, at every step, and `other`. Below 0 they overlap, and it is minus the depth: the
    shortest way to push them apart. `other` is a Box, or a moving thing with arrays of the same length in x, y, z and turn.

    Two boxes are apart if, seen along one of their sides, there is a space between them (the "separating axis" test).
    """
    x, y, z, turn = (np.atleast_1d(np.asarray(value, float)) for value in (x, y, z, turn))
    mine = corners(x, y, turn, size)
    theirs = corners(other.x, other.y, other.turn, other.size)
    in_theirs = into(*mine, other.x, other.y, other.turn)
    in_mine = into(*theirs, x, y, turn)
    apart, away = [], []
    for seen, half in ((in_theirs, (other.size[0] / 2, other.size[1] / 2)), (in_mine, (size[0] / 2, size[1] / 2))):
        for points, h in zip(seen, half):
            apart.append(np.maximum(points.min(axis=-1) - h, -h - points.max(axis=-1)))
        away.append(np.hypot(*(np.maximum(np.abs(points) - h, 0) for points, h in zip(seen, half))).min(axis=-1))
    side = np.max(apart, axis=0)
    side = np.where(side > 0, np.min(away, axis=0), side)       # between two rectangles, a corner is always a nearest point
    height = np.abs(z - other.z) - (size[2] + other.size[2]) / 2
    return np.where((side > 0) | (height > 0), np.hypot(np.maximum(side, 0), np.maximum(height, 0)), np.maximum(side, height))


def meeting_point(box: Box, other: Box) -> Tuple[float, float, float]:
    """About where two boxes touch, or are nearest to each other: a point of `other`."""
    points = []
    for a, b in ((box, other), (other, box)):
        x, y = corners(a.x, a.y, a.turn, a.size)
        u, v = into(x, y, b.x, b.y, b.turn)
        away = np.hypot(np.maximum(np.abs(u) - b.size[0] / 2, 0), np.maximum(np.abs(v) - b.size[1] / 2, 0))
        near = away <= away.min() + 0.01                        # two corners, if they meet with a whole side
        points.append((away.min(), x[near].mean(), y[near].mean()))
    _, x, y = min(points)
    u, v = into(np.array([x]), np.array([y]), other.x, other.y, other.turn)
    u, v = np.clip(u, -other.size[0] / 2, other.size[0] / 2), np.clip(v, -other.size[1] / 2, other.size[1] / 2)
    c, s = np.cos(np.radians(other.turn)), np.sin(np.radians(other.turn))
    low, high = max(box.bottom, other.bottom), min(box.top, other.top)
    z = (low + high) / 2 if low <= high else (other.top if box.z > other.z else other.bottom)
    return float(other.x + u[0] * c - v[0] * s), float(other.y + u[0] * s + v[0] * c), float(z)
