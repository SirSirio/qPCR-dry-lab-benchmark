"""The room of the lab as PyLabRobot resources: racks, tables and stands, the arm's rail, and the container around them.

    room = ContainerRoom("g")                           # all of it, for room g or f, a path, or the content of a room file
    room.rail.carriage.slide_to(250)                    # mm, as the arm's driver counts the rail
    room.rail.mount_arm(arm)                            # PyLabRobot's PreciseFlex 400: it rides on the carriage
    room.places["turn.left"].assign_child_resource(plate)

In a tree of your own:

    for stand in stands("g"):                           # one resource for each rack or table, with all its shelves
        tree.assign_child_resource(stand, stand.corner) # stand.replaces: the boxes of the room file that it stands for
    rail = Rail("g")
    tree.assign_child_resource(rail, rail.corner)
    tree.mesh = container_mesh("g")                     # the container is the look of the room itself, nothing to select

A machine is not part of the room. After a change of a room file run build.py once, see NOTES.md. Nothing here knows the time.
"""

import math
import pathlib
from typing import Dict, List, Optional, Tuple, Union

from pylabrobot.resources import Coordinate, Resource
from pylabrobot.visualizer3D.facility import Facility

from ..common.parts import PLATE_LONG, PLATE_SHORT, PlateNest, SlidingPart, TurningPart, load_spec, mesh, values
from . import pieces

FOLDER = pathlib.Path(__file__).resolve().parent
AnyRoom = Union[str, pathlib.Path, dict]
VIEWS = ("open", "closed")


class Stand(Resource):
    """One rack, table or box of the room: one thing, one model. Its plate places hang in it.

    Its size is the box around all of it, so it says nothing about the space between two shelves: for a check of collisions
    use `solid_parts`.
    """

    def __init__(self, drawn: pieces.Stand, prefix: str = ""):
        super().__init__(prefix + drawn.name, *drawn.size, category="stand", model=drawn.glb[:-4])
        self.mesh = mesh(_glb(drawn.glb))
        self.corner = Coordinate(*drawn.at)             # where it stands in the room
        self.replaces: List[str] = drawn.replaces       # names in the room file
        self.places: Dict[str, PlateNest] = {}
        for place in drawn.places:
            nest = PlateNest(f"{prefix}{place.name}")
            c, s = round(math.cos(math.radians(place.turn))), round(math.sin(math.radians(place.turn)))
            half = Coordinate((c * PLATE_LONG - s * PLATE_SHORT) / 2, (s * PLATE_LONG + c * PLATE_SHORT) / 2, 0)
            nest.rotate(z=place.turn)
            self.assign_child_resource(nest, Coordinate(*place.middle) - half - self.corner)
            self.places[place.name] = nest


class Rail(Resource):
    """The PreciseFlex linear rail. Only its carriage moves; 0 is the middle, as the arm's driver counts."""

    def __init__(self, room: AnyRoom = "g", prefix: str = ""):
        data, spec = pieces.load_room(room), load_spec(FOLDER)
        body, carriage, travel = pieces.rail(data)
        names = pieces.files(data)
        super().__init__(prefix + "rail", *body.size, category="rail", model="PreciseFlex linear rail")
        self.mesh = mesh(_glb(names["rail"]))
        self.corner, self.replaces = Coordinate(*body.at), ["rail"]
        self._values = values(spec)
        motion = next(m for m in spec["motions"] if m["part"] == "carriage")
        motion = {**motion, "from": -travel / 2, "to": travel / 2, "drawn_at": -travel / 2}
        self.carriage = SlidingPart(prefix + "rail_carriage", carriage.size, _glb(names["carriage"]), motion, "PreciseFlex rail carriage")
        home = Coordinate(*carriage.at) - self.corner
        self.assign_child_resource(self.carriage, home)
        self.carriage._home = home
        self.carriage.set_value(motion["rest"])

    def arm_corner(self) -> Coordinate:
        """Where the corner of the arm's foot plate lies on the carriage: middle on middle, the arm looks along the rail."""
        (wide, deep), (plate_x, plate_y) = self._values["carriage size"], self._values["arm foot plate"]
        return Coordinate((wide - plate_x) / 2, (deep - plate_y) / 2, self.carriage.get_size_z())

    def mount_arm(self, arm: Resource) -> None:
        """Screw an arm onto the carriage; from now on it travels with it."""
        self.carriage.assign_child_resource(arm, self.arm_corner())

    def shoulder(self) -> Coordinate:
        """Where the arm's shoulder axis stands now, at the height of the top of the carriage."""
        x, y = self._values["arm shoulder on foot plate"]
        return self.carriage.get_absolute_location() + self.arm_corner() + Coordinate(x, y, 0)


def stands(room: AnyRoom = "g", prefix: str = "") -> List[Stand]:
    """All racks, tables and boxes of a room. Put each one at its `corner`."""
    return [Stand(drawn, prefix) for drawn in pieces.stands(pieces.load_room(room))]


def solid_parts(room: AnyRoom = "g") -> Dict[str, Tuple[float, ...]]:
    """Every post, shelf, leg and nest as its own box, name -> (x, y, z, width, depth, height): for a check of collisions."""
    return pieces.solid_parts(pieces.load_room(room))


def boxes_of_others(room: AnyRoom = "g") -> Dict[str, str]:
    """Boxes of the room file that these models leave to others: name -> "machine", "labware" or "unknown"."""
    return pieces.boxes_of_others(pieces.load_room(room))


def container_mesh(room: AnyRoom = "g", view: str = "open") -> dict:
    """The container as the `mesh` of a resource that has the size of the room.

    "open": walls, ceiling and doors are seen only from inside, so the camera looks through whatever stands in its way.
    "closed": the whole container, also from outside. Its two door leaves are parts of `ContainerRoom`.
    """
    if view not in VIEWS:
        raise ValueError(f"the container can be shown {' or '.join(VIEWS)}, not {view!r}")
    return mesh(_glb(pieces.files(pieces.load_room(room))[f"container_{view}"]))


class ContainerRoom(Facility):
    """The whole room. Its frame is the frame of the room file: x along the rail to the door, y to the back wall, z up."""

    def __init__(self, room: AnyRoom = "g", name: str = "container_room", view: str = "open"):
        """`view`: "open" to watch the lab, "closed" for a container with doors that turn, see `container_mesh`."""
        self.data = pieces.load_room(room)
        super().__init__(name, *self.data["size"])
        self.mesh = container_mesh(self.data, view)
        self.stands: Dict[str, Stand] = {}
        self.places: Dict[str, PlateNest] = {}
        self.doors: Dict[str, TurningPart] = {}
        for stand in stands(self.data):
            self.assign_child_resource(stand, stand.corner)
            self.stands[stand.name] = stand
            self.places.update(stand.places)
        self.rail = Rail(self.data)
        self.assign_child_resource(self.rail, self.rail.corner)
        if view == "closed":
            for piece in pieces.doors(self.data):
                self._hang(piece)

    def _hang(self, piece: pieces.Piece) -> None:
        """A door leaf. spec.json gives the hinge for the size of room that stands there."""
        spec = load_spec(FOLDER)
        motion = next(m for m in spec["motions"] if m["part"] == piece.name)
        (x, y, _), (length, width, _), corner = motion["pivot"], self.data["size"], Coordinate(*piece.at)
        hinge = Coordinate(x - spec["size"][0] + length, y if piece.name == "door_front" else y - spec["size"][1] + width, 0)
        leaf = TurningPart(piece.name, piece.size, _glb(pieces.files(self.data)[piece.name]), motion, hinge - corner, piece.name)
        self.assign_child_resource(leaf, corner)
        leaf._home = corner
        leaf.set_value(0)
        self.doors[piece.name] = leaf

    def corner_of(self, box: str) -> Coordinate:
        """The left, front, bottom corner of a box of the room file: there a machine stands."""
        return Coordinate(*self.data["boxes"][box][:3])


def _glb(name: str) -> pathlib.Path:
    path = FOLDER / "glb" / name
    if not path.is_file():
        raise FileNotFoundError(f"{name} is not there. The room file has changed: run build.py, see NOTES.md")
    return path
