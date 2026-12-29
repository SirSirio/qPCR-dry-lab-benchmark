"""The outside of Hamilton's tips, and whether a tip can stand at a place in a well without touching anything.

    can_stand(tip, well, height=1.0)                # bool(...) is the answer; .why says what is in the way, .beside how many mm are free
    can_stand(tip, well, height=1.0, x=2.0)         # 2 mm to the right of where PyLabRobot sees the middle of the well
    lowest(tip, well)                               # how deep it comes, and what stops it there

`tip` is one of PyLabRobot's tips or its `model`. `height` is that of the lower end above the lowest point of the real inside. The robot counts from
PyLabRobot's floor, which is not always the same: `robot_height(well, liquid_height)` turns the one into the other.

The tip hangs straight down. What stands above its collar is the black sleeve of the channel, 8.6 mm wide, and it is looked at, too.
"""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import List, Tuple, Union

from pylabrobot.resources import Resource

from .plates import inside_of
from .shapes import Inside

TABLE = json.loads((Path(__file__).parent / "tips.json").read_text(encoding="utf-8"))
FINE = 0.25                 # mm: so often a vessel is looked at whose walls are not made of simple pieces


@dataclass(frozen=True)
class Tip:
    model: str
    length: float
    orifice: float
    collar: float
    outside: Tuple[Tuple[float, float], ...]        # (mm above the lower end, radius); two points at one height are a step
    uncertainty: float                              # mm, of the radii

    def radius(self, z: float) -> float:
        """The widest at this height above its lower end."""
        found = [r + (q - r) * ((z - a) / (b - a) if b > a else 1.0) for (a, r), (b, q) in zip(self.outside, self.outside[1:]) if a <= z <= b]
        return max(found, default=0.0)

    def with_channel(self) -> "Tip":
        """The tip and the sleeve of the channel that sits on it."""
        sleeve = TABLE["sleeve"]
        more = ((self.length, sleeve["radius"]), (self.length + sleeve["length"], sleeve["radius"]))
        return Tip(self.model, self.length, self.orifice, self.collar, self.outside + more, self.uncertainty)


@dataclass(frozen=True)
class Stand:
    """Whether it can stand there. `beside`: mm from the tip to the nearest wall, level with it; below 0 it would be in the wall. `at`: how high above
    the lower end of the tip that is. `below`: mm from the lower end down to the lowest point of the inside."""
    ok: bool
    why: str
    beside: float
    at: float
    below: float

    def __bool__(self) -> bool:
        return self.ok


@lru_cache(maxsize=None)
def _tip(model: str) -> Tip:
    entry = TABLE["tips"].get(model)
    if entry is None:
        raise ValueError(f"the shape of the tip {model!r} is not known. Known are: {', '.join(TABLE['tips'])}")
    return Tip(model, entry["length"], entry["orifice"], entry["collar"], tuple(map(tuple, entry["outside"])), entry["outside_uncertainty"])


def tip_shape(tip: Union[Resource, str]) -> Tip:
    return _tip(tip if isinstance(tip, str) else tip.model)


def _known(vessel: Resource):
    inside = inside_of(vessel)
    if inside is None:
        raise ValueError(f"the inside of {vessel.name!r} is not known")
    return inside


def robot_height(vessel: Resource, liquid_height: float) -> float:
    """PyLabRobot's `liquid_height` counts from the floor that it believes in. This is the height above the real lowest point."""
    try:
        believed = vessel.material_z_thickness or 0.0
    except NotImplementedError:                             # PyLabRobot does not know its floor, and its robot refuses such a well
        raise ValueError(f"PyLabRobot does not know the floor of {vessel.name!r}, so it has no height there") from None
    return liquid_height + believed - _known(vessel).floor


def can_stand(tip: Union[Resource, str], vessel: Resource, height: float, x: float = 0.0, y: float = 0.0, spare: float = 0.0) -> Stand:
    """`x`, `y`: from the middle of PyLabRobot's box of the vessel, where the robot goes. `spare`: so many mm must stay free beside and below."""
    shape, inside = tip_shape(tip).with_channel(), _known(vessel)
    if height < spare:
        return Stand(False, f"it would stand {spare - height:.2f} mm too deep: in the floor" if height < 0 else f"only {height:.2f} mm above the floor", 0.0, 0.0, height)
    if height >= inside.rim:
        return Stand(True, "it is above the rim", float("inf"), 0.0, height)
    beside, at = min(_gaps(shape, inside, _from_real_middle(vessel, inside, x, y), height))
    if beside < spare or beside < 0:
        part = "the channel" if at >= shape.length else "the collar" if at >= shape.length - shape.collar else "its end" if at == 0 else "its side"
        where = f"{height + at:.1f} mm above the floor"
        return Stand(False, f"{part} is {-beside:.2f} mm in the wall, {where}" if beside < 0 else f"{part} is only {beside:.2f} mm from the wall, {where}", beside, at, height)
    return Stand(True, "free", beside, at, height)


def lowest(tip: Union[Resource, str], vessel: Resource, x: float = 0.0, y: float = 0.0, spare: float = 0.0) -> Tuple[float, str]:
    """(height, what stops it): so deep the lower end comes at this place. A tip gets thinner downwards and a well wider upwards, so whatever is
    free at one height is free above it, too."""
    first = can_stand(tip, vessel, spare, x, y, spare)
    if first:
        return spare, "the floor"
    low, high, stopped = spare, _known(vessel).rim, first
    for _ in range(40):
        half = (low + high) / 2
        there = can_stand(tip, vessel, half, x, y, spare)
        low, high, stopped = (low, half, stopped) if there else (half, high, there)
    return high, stopped.why.split(" is ")[0] + " at the wall" if high < _known(vessel).rim - 1e-6 else "it does not go in"


def _from_real_middle(vessel: Resource, inside, x: float, y: float) -> Tuple[float, float]:
    """The place in the frame that `room` counts in: the middle of a well, the corner of a trough of Hamilton."""
    x, y = vessel.get_size_x() / 2 + x, vessel.get_size_y() / 2 + y
    return (x - inside.middle[0], y - inside.middle[1]) if isinstance(inside, Inside) else (x, y)


def _gaps(shape: Tip, inside, place: Tuple[float, float], height: float) -> List[Tuple[float, float]]:
    """(mm beside, mm above the lower end) at all heights that count. Between two bends of the tip and of the wall the gap changes evenly or, in a
    sphere, is larger than at both ends. So the narrowest place is always at a bend, and nothing between is missed."""
    simple = isinstance(inside, Inside)
    bends = {0.0, inside.rim - height} | {z for z, _ in shape.outside}
    if simple:
        bends |= {end - height for piece in inside.pieces for end in (piece.low, piece.high)}
    else:
        bends |= {end - height for end, _ in inside.rings} | {FINE * k for k in range(int((inside.rim - height) / FINE) + 1)}
    found = []
    for z in sorted(b for b in bends if 0 <= b <= inside.rim - height + 1e-9):
        level = min(z + height, inside.rim)
        if simple:                                          # at a step of the wall: the narrower side of it
            free = min(piece.room(level, *place) for piece in inside.pieces if piece.low - 1e-9 <= level <= piece.high + 1e-9)
        else:
            free = _room_in_outline(inside, level, *place)
        found.append((free - shape.radius(z), z))
    return found


def _room_in_outline(inside, height: float, x: float, y: float) -> float:
    """The same for a trough of Hamilton, whose inside is a list of (y, half) around a middle line."""
    x = abs(x - inside.middle)
    line = [(half, at) for at, half in inside.outline(height)]
    corners = [(0.0, line[0][1]), *line, (0.0, line[-1][1])]
    near = min(_to_piece(x, y, a, b) for a, b in zip(corners, corners[1:]))
    widths = [a[0] + (b[0] - a[0]) * ((y - a[1]) / (b[1] - a[1])) for a, b in zip(line, line[1:]) if a[1] < b[1] and a[1] <= y <= b[1]]
    return near if widths and x < min(widths) else -near


def _to_piece(x: float, y: float, a: Tuple[float, float], b: Tuple[float, float]) -> float:
    """From a point to a piece of a line."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    long = dx * dx + dy * dy
    share = min(1.0, max(0.0, ((x - a[0]) * dx + (y - a[1]) * dy) / long)) if long else 0.0
    return ((x - a[0] - share * dx) ** 2 + (y - a[1] - share * dy) ** 2) ** 0.5
