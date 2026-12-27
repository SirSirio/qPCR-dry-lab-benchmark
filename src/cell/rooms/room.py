"""The room as the programs need it: where each place is, how the arm gets there, and the arm's arithmetic.

Lengths are in mm, angles in degrees. The room's x runs along the rail towards the door, y from the
front wall to the back wall, heights are counted from the floor.

There are two ways to describe the arm:

    way joints      (shoulder, elbow, direction)            as in the room files; direction = where the
                                                            gripper points in the room
    driver joints   (rail, z, shoulder, elbow, wrist)       as the arm's driver wants them

`driver_joints` turns the first into the second. The gripper's place is the middle of its jaws, which is
also the centre of a plate in it.
"""

import difflib
import json
import math
import pathlib
from dataclasses import dataclass

HERE = pathlib.Path(__file__).parent
VERSIONS = ("f", "g")

# The arm, the same in both rooms. Sources: pf400.md and prototypes/container-room/layout_e.py.
UPPER_ARM, FOREARM, TOOL = 302, 289, 162    # shoulder to elbow, elbow to wrist, wrist to the middle of the jaws
CARRIAGE_START = 1452                       # the shoulder's x in the room when the driver says rail 0
RAIL_Y = 1100                               # the shoulder's y in the room, always
HEIGHT_AT_Z0 = 152.52                       # grip height above the floor when the driver says z 0

# How a plate is gripped.
GRIP_ABOVE_SEAT = 25                        # the jaws close this high above the seat of the plate. The pads of the fingers end 16.5 mm further down, and the
                                            # bar behind them 8.4 mm: so it passes above the corners that hold a plate (the sealer's: 13 mm)
LIFT = 10                                   # straight up at the place, before going out with a plate
OVER_THE_EDGE = {"centrifuge": 30, "sealer": 15}    # machine -> so far above that height the arm goes in and out there, and down and up inside:
                                            # the edge of the centrifuge's opening, and the four corners of the sealer's adapter, are higher
                                            # than the seat of the plate (src/plr_models/microspin and a4s_sealer)
IN_FRONT = 220                              # the straight stretch before every place
JAW_WIDTH = {"long": 85.5, "short": 127.8}  # by the sides the jaws touch
JAW_OPEN_MORE = 6                           # open jaws are this much wider


class UnknownPlace(KeyError):
    """A KeyError whose text reads well: KeyError itself would show it in quotation marks."""

    def __str__(self) -> str:
        return self.args[0]


@dataclass(frozen=True)
class Way:
    """One checked way of the arm to a place, for one position of the rail."""
    rail: float                                     # as the driver counts it, -1000 to 1000
    joints: list[tuple[float, float, float]]        # from the fold pose to 220 mm in front of the place
    inward: tuple[int, int]                         # from there straight on in this direction


@dataclass(frozen=True)
class Spot:
    """A place where a plate can stand. `grips` is empty if the arm cannot get there."""
    name: str
    x: float
    y: float
    seat: float                                     # height of the plate's underside
    grips: dict[str, list[Way]]                     # "long" / "short": the sides the jaws touch


class Room:
    """One version of the room. Use `Room.load("g")`."""

    def __init__(self, data: dict):
        self.version: str = data["version"]
        self.fold: tuple[float, float, float] = tuple(data["fold"])
        self.size: tuple[float, float, float] = tuple(data["size"])             # along x, y and up
        self.boxes: dict[str, tuple[float, ...]] = {                            # only for pictures: every solid thing in the
            name: tuple(box) for name, box in data["boxes"].items()}            # room, corner x, y, z and size x, y, z
        self._same_spot: dict[str, str] = data["same_spot"]
        self._spots = {name: _spot(name, entry) for name, entry in data["spots"].items()}

    @classmethod
    def load(cls, version: str) -> "Room":
        if version not in VERSIONS:
            raise ValueError(f"there is no room {version!r}, only {', '.join(VERSIONS)}")
        return cls(json.loads((HERE / f"{version}.json").read_text(encoding="utf-8")))

    def places(self) -> list[str]:
        """The names an experiment may use. Two of them may mean one spot, see `canonical`."""
        return [*self._spots, *self._same_spot]

    def canonical(self, place: str) -> str:
        """The one name of a spot, for locks, journal and plate lists: in room F "robot.out" is "robot.in"."""
        name = self._same_spot.get(place, place)
        if name not in self._spots:
            near = difflib.get_close_matches(str(place), self.places(), 1)
            guess = f" Did you mean {near[0]!r}?" if near else ""
            raise UnknownPlace(f"there is no place {place!r}.{guess} Known places: {', '.join(self.places())}")
        return name

    def spot(self, place: str) -> Spot:
        return self._spots[self.canonical(place)]

    def turning_places(self) -> list[Spot]:
        """Where the arm can put a plate down and take it by its other sides."""
        return [spot for name, spot in self._spots.items() if name.startswith("turn.")]


def over_the_edge(place: str) -> int:
    """mm that the arm goes in and out higher at this place than it grips; 0 at most places."""
    return OVER_THE_EDGE.get(place.split(".")[0], 0)


def _spot(name: str, entry: dict) -> Spot:
    grips = {grip: [Way(way["rail"], [tuple(joints) for joints in way["joints"]], tuple(way["inward"])) for way in ways]
             for grip, ways in entry["grips"].items()}
    return Spot(name, entry["x"], entry["y"], entry["seat"], grips)


# ---- the arm's arithmetic

def driver_joints(rail: float, height: float, shoulder: float, elbow: float,
                  direction: float) -> tuple[float, float, float, float, float]:
    """Way joints and a grip height above the floor, as the driver wants them."""
    return rail, height - HEIGHT_AT_Z0, shoulder, elbow, direction - shoulder - elbow


def forward(rail: float, z: float, shoulder: float, elbow: float, wrist: float) -> tuple[float, float, float, float]:
    """Driver joints -> the gripper's x, y, grip height and direction in the room.

    The direction is the plain sum of the angles and may lie outside 0 to 360.
    """
    a, b, c = (math.radians(angle) for angle in (shoulder, shoulder + elbow, shoulder + elbow + wrist))
    x = CARRIAGE_START + rail + UPPER_ARM * math.cos(a) + FOREARM * math.cos(b) + TOOL * math.cos(c)
    y = RAIL_Y + UPPER_ARM * math.sin(a) + FOREARM * math.sin(b) + TOOL * math.sin(c)
    return x, y, z + HEIGHT_AT_Z0, shoulder + elbow + wrist


def inverse(x: float, y: float, height: float, direction: float,
            rail: float) -> list[tuple[float, float, float, float, float]]:
    """The gripper's place in the room -> driver joints, so that `forward(*joints)` gives the place again.

    The elbow can point to either side, so there are up to two answers, the one with an elbow angle
    below 180 first. Answers the joints cannot reach are left out; none at all means out of reach.
    """
    turn = math.radians(direction)
    wx = x - TOOL * math.cos(turn) - CARRIAGE_START - rail      # the wrist, seen from the shoulder
    wy = y - TOOL * math.sin(turn) - RAIL_Y
    cosine = (wx * wx + wy * wy - UPPER_ARM ** 2 - FOREARM ** 2) / (2 * UPPER_ARM * FOREARM)
    if abs(cosine) > 1:
        return []
    answers = []
    for bend in (math.acos(cosine), -math.acos(cosine)):
        shoulder = math.degrees(math.atan2(wy, wx) - math.atan2(FOREARM * math.sin(bend),
                                                                UPPER_ARM + FOREARM * math.cos(bend)))
        shoulder = (shoulder + 180) % 360 - 180
        elbow = math.degrees(bend) % 360
        if abs(shoulder) <= 93 and 12 <= elbow <= 348:          # the joints' limits, as in layout_e.py
            answers.append(driver_joints(rail, height, shoulder, elbow, direction))
    return answers


def way_in(spot: Spot, way: Way, steps: int = 5) -> list[tuple[float, float, float]]:
    """The straight stretch after `way`, as way joints: from 220 mm in front to the spot, steps + 1 points.

    Backwards it is the way out. The elbow stays on the side where the way ended.
    """
    _, elbow_at_end, direction = way.joints[-1]
    points = []
    for k in range(steps + 1):
        off = IN_FRONT * (steps - k) / steps
        answers = inverse(spot.x - off * way.inward[0], spot.y - off * way.inward[1], 0, direction, way.rail)
        same_side = [(shoulder, elbow, direction) for _, _, shoulder, elbow, _ in answers
                     if (elbow < 180) == (elbow_at_end < 180)]
        if not same_side:
            raise ValueError(f"{spot.name} cannot be reached straight on from rail {way.rail}")
        points += same_side
    return points
