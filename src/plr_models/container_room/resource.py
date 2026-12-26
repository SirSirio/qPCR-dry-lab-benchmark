"""The room of the lab as a tree of PyLabRobot resources: container, racks, tables, plate places, and the arm's rail.

    from src.plr_models.container_room.resource import ContainerRoom

    room = ContainerRoom("g")                                   # or "f", a path, or the content of a room file
    room = ContainerRoom("g", look={"ceiling": "hidden"})       # solid, glass or hidden, for each part of the container
    room.carriage.slide_to(250)                                 # mm, as the arm's driver counts the rail
    room.mount_arm(arm)                                         # a PreciseFlex 400 of PyLabRobot: it rides on the carriage
    room.places["turn.left"].assign_child_resource(plate)
    room.assign_child_resource(machine, location=room.corner_of("sealer"))

A machine is not part of the room: `boxes_of_others()` says which boxes of the room file wait for one. After a change of
the room file run build.py once; pieces of a new size need a new GLB. Nothing here knows the time.
"""

import math
import pathlib
from typing import Dict, Iterable, Optional, Union

from pylabrobot.resources import Coordinate, Resource
from pylabrobot.visualizer3D.facility import Facility

from ..common.parts import PLATE_LONG, PLATE_SHORT, Part, PlateNest, SlidingPart, TurningPart, load_spec
from . import pieces

FOLDER = pathlib.Path(__file__).resolve().parent
LOOKS = ("solid", "glass", "hidden")
SEE_INTO = {"wall_front": "glass", "ceiling": "glass"}          # so that a person looks into the room


class ContainerRoom(Facility):
    """The room. Its frame is the frame of the room file: x along the rail to the door, y to the back wall, z up."""

    def __init__(self, room: Union[str, pathlib.Path, dict] = "g", name: str = "container_room",
                 look: Optional[Dict[str, str]] = None, skip: Iterable[str] = ()):
        """`look`: how parts of the container are shown. `skip`: names of pieces another model brings along."""
        self.data = pieces.load_room(room)
        super().__init__(name, *self.data["size"])
        self.spec = load_spec(FOLDER)
        self.values = {f["what"]: f["value"] for f in self.spec["features"]}
        self.motions = {m["part"]: m for m in self.spec["motions"]}
        self.pieces: Dict[str, Part] = {}
        self.groups: Dict[str, Resource] = {}
        self.places: Dict[str, PlateNest] = {}
        self._build_container({**SEE_INTO, **(look or {})})
        self._build_rail()
        left_out = set(skip)
        for piece in pieces.furniture(self.data):
            if piece.name not in left_out:
                self._put(Part(self._full(piece.name), piece.size, _glb(piece.glb), "bench", piece.glb[:-4]), piece)
        for place in pieces.plate_places(self.data):
            self._add_place(place)

    # ---- building the tree
    def _full(self, name: str) -> str:
        return f"{self.name} {name}"

    def _group(self, name: str) -> Resource:
        """A resource without size that holds what belongs together: one eye in the viewer's list hides all of it."""
        if name not in self.groups:
            self.groups[name] = Resource(self._full(name + " (group)"), 0, 0, 0, category="group")
            self.assign_child_resource(self.groups[name], location=Coordinate.zero())
        return self.groups[name]

    def _put(self, part: Part, piece: pieces.Piece) -> None:
        """Into its group, so that its left, front, bottom corner stands at `piece.at` after the turn."""
        wide, deep, _ = piece.size
        shift = {0: (0, 0), 90: (deep, 0), 180: (wide, deep), 270: (0, wide)}[piece.turn]
        part.rotate(z=piece.turn)
        self._group(_group_of(piece)).assign_child_resource(part, location=Coordinate(*piece.at) + Coordinate(*shift, 0))
        self.pieces[piece.name] = part

    def _build_container(self, look: Dict[str, str]) -> None:
        shell = {piece.name: piece for piece in pieces.container(self.data)}
        unknown = [f"{part}={how}" for part, how in look.items() if part not in shell or how not in LOOKS]
        if unknown:
            raise ValueError(f"unknown look {', '.join(unknown)}. Parts: {', '.join(shell)}. Looks: {', '.join(LOOKS)}")
        for name, piece in shell.items():
            how = look.get(name, "solid")
            if how == "hidden":
                continue
            glb = _glb(piece.glb if how == "solid" else piece.glass)
            if name in self.motions:
                part = TurningPart(self._full(name), piece.size, glb, self.motions[name], self._hinge(name, piece), piece.kind)
                self._put(part, piece)
                part._home = Coordinate(*piece.at)
                part.set_value(0)
            else:
                self._put(Part(self._full(name), piece.size, glb, "bench", f"{piece.kind} {how}"), piece)

    def _hinge(self, name: str, piece: pieces.Piece) -> Coordinate:
        """The pivot of a door in its own frame. spec.json gives it for the size of room that stands there."""
        pivot, drawn, now = self.motions[name]["pivot"], self.spec["size"], self.data["size"]
        y = pivot[1] if name == "door_front" else pivot[1] - drawn[1] + now[1]
        return Coordinate(pivot[0] - drawn[0] + now[0], y, 0) - Coordinate(*piece.at)

    def _build_rail(self) -> None:
        body, carriage, travel = pieces.rail(self.data)
        motion = {**self.motions["carriage"], "from": -travel / 2, "to": travel / 2, "drawn_at": -travel / 2}
        self.rail = Part(self._full("rail"), body.size, _glb(body.glb), "machine_part", "PreciseFlex linear rail")
        self.assign_child_resource(self.rail, location=Coordinate(*body.at))
        self.carriage = SlidingPart(self._full("carriage"), carriage.size, _glb(carriage.glb), motion, "PreciseFlex rail carriage")
        home = Coordinate(*carriage.at) - Coordinate(*body.at)
        self.rail.assign_child_resource(self.carriage, location=home)
        self.carriage._home = home
        self.carriage.set_value(motion["rest"])

    def _add_place(self, place: pieces.PlatePlace) -> None:
        nest = PlateNest(self._full(f"place {place.name}"))
        c, s = round(math.cos(math.radians(place.turn))), round(math.sin(math.radians(place.turn)))
        corner = Coordinate((c * PLATE_LONG - s * PLATE_SHORT) / 2, (s * PLATE_LONG + c * PLATE_SHORT) / 2, 0)
        nest.rotate(z=place.turn)
        self.assign_child_resource(nest, location=Coordinate(*place.middle) - corner)
        self.places[place.name] = nest

    # ---- using it
    def boxes_of_others(self) -> Dict[str, str]:
        """Boxes of the room file that this model leaves to others: name -> "machine", "labware" or "unknown"."""
        return pieces.boxes_of_others(self.data)

    def corner_of(self, box: str) -> Coordinate:
        """The left, front, bottom corner of a box of the room file."""
        return Coordinate(*self.data["boxes"][box][:3])

    def arm_corner(self) -> Coordinate:
        """Where the corner of the arm's foot plate lies on the carriage: middle on middle, the arm looks along the rail."""
        (wide, deep), (plate_x, plate_y) = self.values["carriage size"], self.values["arm foot plate"]
        return Coordinate((wide - plate_x) / 2, (deep - plate_y) / 2, self.carriage.get_size_z())

    def mount_arm(self, arm: Resource) -> None:
        """Screw an arm onto the carriage; from now on it travels with it."""
        self.carriage.assign_child_resource(arm, location=self.arm_corner())

    def shoulder(self) -> Coordinate:
        """Where the arm's shoulder axis stands now, on the top of the carriage."""
        x, y = self.values["arm shoulder on foot plate"]
        return self.carriage.get_absolute_location() + self.arm_corner() + Coordinate(x, y, 0)


def _glb(name: str) -> pathlib.Path:
    path = FOLDER / "glb" / name
    if not path.is_file():
        raise FileNotFoundError(f"{name} is not there. The room file has changed: run build.py, see NOTES.md")
    return path


def _group_of(piece: pieces.Piece) -> str:
    container = ("floor", "wall", "ceiling", "end_wall", "frame", "door_front", "door_back")
    if piece.kind in container:
        return "container"
    if piece.kind.startswith("guides"):
        return "plate guides"
    first = piece.name.replace(" ", "_").split("_")[0]
    return {"cyto": "cytomat frame", "cytomat": "cytomat frame"}.get(first, first)
