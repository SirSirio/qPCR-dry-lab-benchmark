"""The whole room as one tree of PyLabRobot resources: every machine, every place and every plate.

For the lab that is simulated only inside PyLabRobot (simulated.py). There is no hidden world in that version:
a plate is where it hangs in this tree. A plate changes its place in one of these ways:

    an incubator    PyLabRobot's own `fetch_plate_to_loading_tray` and `take_in_plate`
    the arm         `grip` and `let_go`: PyLabRobot does not do this on a rail
    a stand-in      `carry`
"""

import math

from pylabrobot.brooks.precise_flex.resource_model.pf400_manipulator import SHOULDER_AXIS
from pylabrobot.hamilton.star import STARlet
from pylabrobot.legacy.centrifuge import Centrifuge
from pylabrobot.legacy.storage import Incubator
from pylabrobot.legacy.storage.cytomat.racks import cytomat_c2_tower_shaker_23mm_16
from pylabrobot.resources import Coordinate, Plate, Resource, ResourceHolder
from pylabrobot.resources.resource_holder import get_child_location
from pylabrobot.visualizer3D.facility import Facility

from src.plr_models.common.parts import NOTHING, mesh, values
from src.plr_models.microspin.resource import MicroSpin as MicroSpinModel

from ..rooms.room import CARRIAGE_START, GRIP_ABOVE_SEAT, HEIGHT_AT_Z0, JAW_WIDTH, RAIL_Y, Room
from .incubator import SIZE, new_plate
from .places import SLOTS, STORES, is_bucket

LONG, SHORT = 127.76, 85.48     # mm, the sides of a plate
NEAR = 2                        # mm: so far the gripper may be from the plate, or the plate from the place
GRIPPER_BELOW_WRIST = 51.25     # mm, the driver's gripper_z_offset
FURNITURE = {"incubator": "cytomat_warm", "cold": "cytomat_cold", "centrifuge": "microspin", "robot": "starlet",
             "camera_reader": "cytation5", "capper": "intellixcap", "stacker": "benchcel"}     # machine -> its box in the room


class PlaceTaken(RuntimeError):
    """There is a plate already. Nothing was moved. PyLabRobot itself would put both into the same place."""


class NothingThere(RuntimeError):
    """There is no plate, or no place, where the machine reaches."""


class Nest(ResourceHolder):
    """A place for one plate. The plate may lie along or across; its middle is always the same."""

    def __init__(self, name: str):
        super().__init__(name, LONG, SHORT, 0)

    def get_default_child_location(self, resource: Resource) -> Coordinate:
        along, across = resource.get_size_x(), resource.get_size_y()
        if round(resource.rotation.z / 90) % 2:
            along, across = across, along
        return get_child_location(resource) + Coordinate((LONG - along) / 2, (SHORT - across) / 2, 0)


class SimulatedRoom:
    """`tree` is the root. `incubators` and `centrifuge` are PyLabRobot's machines, with the backends that they get here."""

    def __init__(self, room: Room, incubator_backends: dict, centrifuge: Centrifuge, obstacles: dict | None = None):
        """`obstacles`: name -> (x, y, z, width, depth, height), things that should not be there."""
        self.room, self.centrifuge = room, centrifuge
        self.tree = Facility("room", *room.size)
        self._at_door: str | None = None
        self._arm: Resource | None = None
        self._hand: Resource | None = None
        self._nests: dict[str, ResourceHolder] = {}
        self.incubators = {store: self._incubator(store, incubator_backends[store]) for store in STORES}
        self._stand("robot", STARlet(simulation=True, name="robot", extension_housing=False))     # our plate spots stand at its open left side
        real = {FURNITURE[machine] for machine in (*STORES, "centrifuge", "robot")}
        self.obstacles = obstacles or {}
        self.solids = {f"{name} (box)": box for name, box in room.boxes.items() if name not in real} | (obstacles or {})
        self.microspin = self._centrifuge(centrifuge)
        for name, (x, y, z, *size) in self.solids.items():      # all other things are plain boxes
            self.tree.assign_child_resource(Resource(name, *size), Coordinate(x, y, z))
        self._nests |= {"centrifuge.bucket1": centrifuge.bucket1, "centrifuge.bucket2": centrifuge.bucket2}
        for place in dict.fromkeys(map(room.canonical, room.places())):
            if is_bucket(place):                # it hangs in the rotor: see `_centrifuge`
                continue
            spot = room.spot(place)
            nest = self._nests.get(place)
            if nest is None:
                nest = self._nests[place] = Nest(place)
                self.tree.assign_child_resource(nest, Coordinate.zero())
            # PyLabRobot does not know where a machine hands over its plates, so each of these places is put where the room has it.
            along_y = place in STORES           # PyLabRobot lays the plate along the tray, and the tray along the way of the shovel
            nest.rotate_to(z=90 if along_y else 0)
            corner = Coordinate(SHORT / 2, -LONG / 2, 0) if along_y else Coordinate(-LONG / 2, -SHORT / 2, 0)
            nest.location = Coordinate(spot.x, spot.y, spot.seat) + corner - nest.parent.get_absolute_location()

    @property
    def at_door(self) -> str | None:
        """The bucket that the arm can reach; None while the door is shut."""
        return self._at_door

    @at_door.setter
    def at_door(self, bucket: str | None) -> None:
        self._at_door = bucket
        if bucket and is_bucket(bucket):
            self.microspin.show_bucket(int(bucket[-1]))
        x, y, z = self._door_shut
        self._door.location = Coordinate(x, y, 0 if bucket else z)      # open: out of the way, inside the solid base

    # ---- the machines

    def _incubator(self, store: str, backend) -> Incubator:
        towers = [cytomat_c2_tower_shaker_23mm_16(f"{store}.tower{k}") for k in (1, 2)]
        incubator = Incubator(backend, store, *SIZE, towers, Coordinate.zero())
        for k, tower in enumerate(towers):
            tower.location = Coordinate(100 + 200 * k, 150, 100)        # estimate, only for the picture
        self._stand(store, incubator)
        self._nests[store] = incubator.loading_tray
        for slot in SLOTS:                                              # 1 to 16 are tower 1, 17 to 32 are tower 2
            self._nests[f"{store}.slot{slot}"] = towers[(slot - 1) // 16].sites[(slot - 1) % 16]
        return incubator

    def _centrifuge(self, centrifuge: Centrifuge) -> MicroSpinModel:
        """PyLabRobot's centrifuge gets our 3D model, and its two buckets are the ones in the rotor of the model.

        The machine stands so that bucket 1 is at the place where the arm hands over. The room was drawn before we knew the
        machine well: measured, the plate is 35 mm deeper inside and 5.5 mm higher. So the machine stands that much nearer to the
        arm than in rooms/*.json, and its frame is that much lower. The ways of the arm stay as they are.
        """
        model = MicroSpinModel("microspin")
        for old in (centrifuge.bucket1, centrifuge.bucket2):
            old.unassign()
        centrifuge.bucket1, centrifuge.bucket2 = model.plate_places[1], model.plate_places[2]
        centrifuge._size_x, centrifuge._size_y, centrifuge._size_z = (wide, deep, _) = model.spec["size"]
        centrifuge.mesh = mesh(NOTHING)                 # the model is the picture, not this box
        spot = self.room.spot("centrifuge.bucket1")
        from_the_back = next(iter(spot.grips.values()))[0].inward[1] < 0       # the arm comes in against y: the front looks that way
        model.rotate_to(z=180 if from_the_back else 0)
        centrifuge.assign_child_resource(model, Coordinate(wide, deep, 0) if from_the_back else Coordinate.zero())
        self.tree.assign_child_resource(centrifuge, Coordinate.zero())
        plate = centrifuge.bucket1.get_absolute_location("c", "c", "b")
        centrifuge.location = corner = Coordinate(spot.x - plate.x, spot.y - plate.y, spot.seat - plate.z)
        x, y, z, w, d, _ = self.solids["microspin_frame (box)"]
        self.solids["microspin_frame (box)"] = (x, y, z, w, d, corner.z - z)
        shell = Resource("centrifuge_shell", wide, deep, 0)
        self.solid_centrifuge = shell               # not in the tree: nobody shall see or select these boxes
        for name, (*at, w, d, h) in _solid_parts(model).items():
            part = Resource(f"centrifuge_{name}", w, d, h)
            shell.assign_child_resource(part, Coordinate(*at))
            if name == "door":
                self._door, self._door_shut = part, at
        shell.rotate_to(z=model.rotation.z)
        self.unseen = Facility("unseen", *self.room.size)       # the same space once more, only for the collision check
        self.unseen.assign_child_resource(shell, corner + model.location)
        centrifuge.backend.model = model                # it moves the door, the rotor and the buckets: simulated.py
        return model

    def _stand(self, machine: str, resource: Resource) -> None:
        self.tree.assign_child_resource(resource, Coordinate(*self.room.boxes[FURNITURE[machine]][:3]))

    def add_arm(self, arm: Resource, hand: Resource) -> None:
        """`hand` is the part of the arm in which a plate hangs. A second call changes nothing."""
        self._arm, self._hand = arm, hand
        if arm.parent is None:
            self.tree.assign_child_resource(arm, Coordinate.zero())
            self.move_arm(0)

    def move_arm(self, rail: float) -> None:
        """PyLabRobot's simulated arm changes only the number of its rail, so we move the whole arm."""
        self._arm.location = Coordinate(CARRIAGE_START + rail - SHOULDER_AXIS.x, RAIL_Y - SHOULDER_AXIS.y,
                                        HEIGHT_AT_Z0 + GRIPPER_BELOW_WRIST - SHOULDER_AXIS.z)

    # ---- questions

    def where(self, plate: str) -> str:
        """The place of a plate, in the names of `Lab.where`: "incubator.slot3", "arm", "gone"."""
        if not self.tree.has_resource(plate):
            return "gone"
        holder = self.tree.get_resource(plate).parent
        return "arm" if holder is self._hand else next(place for place, nest in self._nests.items() if nest is holder)

    def plate_at(self, place: str) -> Plate | None:
        return self._nest(place).resource

    def check_free(self, place: str, plate: str) -> None:
        there = self.plate_at(place)
        if there and there.name != plate:
            raise PlaceTaken(f"{plate} cannot go to {place}: {there.name} is there")

    # ---- plates change their place

    def add(self, name: str, place: str) -> None:
        """A plate that was not in the room before."""
        self.check_free(place, name)
        plate = new_plate(name)
        if place not in STORES and place.split(".")[0] not in STORES:       # there PyLabRobot turns the place, not the plate
            plate.rotate_to(z=self._facing(place))
        self._nest(place).assign_child_resource(plate)

    def carry(self, start: str, target: str) -> None:
        """A stand-in brings a plate from one place to another."""
        plate = self.plate_at(start)
        if plate is None:
            raise NothingThere(f"there is no plate at {start}")
        self._put(plate, target)

    def grip(self, x: float, y: float, height: float, direction: float) -> float | None:
        """The jaws close here. A plate between them now hangs in the hand. Returns its width there, None without a plate."""
        plate, width = self.between_jaws(x, y, height, direction)
        if plate:
            self._hang(plate)
        return width

    def between_jaws(self, x: float, y: float, height: float, direction: float) -> tuple[Plate | None, float | None]:
        """The plate that jaws at this place would grip, and its width there."""
        for place in self._reachable():
            plate = self.plate_at(place)
            if plate and _near(plate, x, y, height - GRIP_ABOVE_SEAT):
                along = round((plate.get_absolute_rotation().z - direction) / 90) % 2 == 0
                return plate, JAW_WIDTH["long" if along else "short"]
        return None, None

    def let_go(self) -> None:
        """The jaws open. The plate now stands at the place where the arm has brought it."""
        plate = next((child for child in self._hand.children if isinstance(child, Plate)), None)
        if plate is None:
            return
        for place in self._reachable():
            spot = self.room.spot(place)
            if _near(plate, spot.x, spot.y, spot.seat):
                return self._put(plate, place)
        raise NothingThere(f"{plate.name} would fall: there is no open place below it")

    def _reachable(self) -> list[str]:
        """Places where the arm finds something. The two buckets share one opening."""
        places = dict.fromkeys(map(self.room.canonical, self.room.places()))
        return [place for place in places if not is_bucket(place) or place == self.at_door]

    def _put(self, plate: Plate, place: str) -> None:
        """The plate keeps the direction in which it was brought: after a trip it may be turned by 180 degrees."""
        self.check_free(place, plate.name)
        nest = self._nest(place)
        turned = round(plate.get_absolute_rotation().z - nest.get_absolute_rotation().z) % 360
        plate.unassign()
        plate.rotate_to(z=turned)
        if place != "waste":            # the bin takes any number of plates, and nobody sees them again
            nest.assign_child_resource(plate)

    def _hang(self, plate: Plate) -> None:
        """The plate becomes a part of the hand, without moving in the room."""
        turned, plate_turned = self._hand.get_absolute_rotation().z, plate.get_absolute_rotation().z
        away = plate.get_absolute_location() - self._hand.get_absolute_location()
        c, s = math.cos(math.radians(turned)), math.sin(math.radians(turned))
        plate.unassign()
        plate.rotate_to(z=plate_turned - turned)
        self._hand.assign_child_resource(plate, Coordinate(away.x * c + away.y * s, away.y * c - away.x * s, away.z))

    # ---- places

    def _nest(self, place: str) -> ResourceHolder:
        """Places inside a machine ("robot.deck2", "tecan.inside") are made when they are needed: one above the other in its box."""
        if place not in self._nests:
            machine, inside = place.split(".")
            x, y, z, w, d, _ = self.room.boxes[FURNITURE.get(machine, machine)]
            level = int("".join(filter(str.isdigit, inside)) or 1)
            nest = self._nests[place] = Nest(place)
            self.tree.assign_child_resource(nest, Coordinate(x + (w - LONG) / 2, y + (d - SHORT) / 2, z + 18 * level))
        return self._nests[place]

    def _facing(self, place: str) -> int:
        """How a plate must lie so that the arm finds the right sides: 0 = along the room, 90 = across."""
        if place not in self.room.places():         # inside a machine: as at its hand-over place
            place = place.split(".")[0]
            place = "robot.in" if place == "robot" else place
        for sides, ways in self.room.spot(place).grips.items():
            across = ways[0].inward[1] != 0
            return 90 if across == (sides == "long") else 0
        return 0


def _solid_parts(model: MicroSpinModel) -> dict[str, tuple]:
    """The centrifuge for the collision check: name -> (x, y, z, width, depth, height), in the frame of the model.

    Boxes around the real opening, and the shut door in it. The sides follow the round body in steps. A little larger than
    the machine everywhere, except inside the chamber: there the check knows only the floor and the axle, not the rotor's arms.
    """
    v, (wide, deep, high) = values(model.spec), model.spec["size"]
    r, half, floor, edge = v["body radius"], v["opening half width"], v["chamber floor"], v["opening bottom"]
    back = r - v["opening back from axis"]                              # so far the opening goes in, seen from above
    lip = r - math.sqrt(v["chamber inner radius"] ** 2 - half ** 2)     # and so deep is its lower edge
    axle, under = r - 15, v["chamber top"]
    inner, corner = edge + 3, 70        # the black lip behind the edge: 259.5 in the middle (measured, 1.5 uncertain), 12 more at its round corners
    parts = {"base": (0, 0, 0, wide, deep, floor), "lip": (r - corner, 0, floor, 2 * corner, lip, inner - floor),
             "lip_left": (r - half, 0, floor, half - corner, lip, inner + 12 - floor), "lip_right": (r + corner, 0, floor, half - corner, lip, inner + 12 - floor),
             "back": (0, axle, floor, wide, deep - axle, high - floor), "cover": (0, back, under, wide, axle - back, high - under),
             "door": (r - half, 0, inner, 2 * half, back, high - inner)}
    steps = (r - math.sqrt(r ** 2 - half ** 2), 35, 60, 90, axle)
    for k, (near, far) in enumerate(zip(steps, steps[1:]), 1):
        out = math.sqrt(r ** 2 - (r - far) ** 2)                        # half the width of the round body there
        parts[f"left{k}"] = (r - out, near, floor, out - half, far - near, high - floor)
        parts[f"right{k}"] = (r + half, near, floor, out - half, far - near, high - floor)
    return parts


def _near(plate: Plate, x: float, y: float, seat: float) -> bool:
    middle = plate.get_absolute_location("c", "c", "b")
    return max(abs(middle.x - x), abs(middle.y - y), abs(middle.z - seat)) <= NEAR
