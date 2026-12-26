"""The whole room as one tree of PyLabRobot resources: every machine, every place and every plate.

For the lab that is simulated only inside PyLabRobot (simulated.py). There is no hidden world in that version:
a plate is where it hangs in this tree. A plate changes its place in one of these ways:

    an incubator    PyLabRobot's own `fetch_plate_to_loading_tray` and `take_in_plate`
    the arm         `grip` and `let_go`: PyLabRobot does not do this on a rail
    a stand-in      `carry`

There are two trees of the same space. `tree` is what people see: the 3D models of src/plr_models, PyLabRobot's STARlet and the arm.
`unseen` is for the collision check: the solid pieces of everything that has a model, as boxes, and nothing to click on.
"""

import math

from pylabrobot.brooks.precise_flex.resource_model.pf400_manipulator import SHOULDER_AXIS
from pylabrobot.hamilton.star import STARlet
from pylabrobot.legacy.centrifuge import Centrifuge
from pylabrobot.legacy.storage import Incubator
from pylabrobot.legacy.storage.cytomat.racks import cytomat_c2_tower_shaker_23mm_16
from pylabrobot.resources import Coordinate, Plate, Resource, ResourceHolder
from pylabrobot.resources.hamilton import hamilton_96_tiprack_300uL_filter
from pylabrobot.resources.nest import nest_1_troughplate_195000uL_Vb
from pylabrobot.resources.resource_holder import get_child_location
from pylabrobot.visualizer3D.facility import Facility

from src.plr_models.common.parts import NOTHING, PLATE_LONG, PLATE_SHORT, load_spec, mesh
from src.plr_models.container_room.resource import Rail, boxes_of_others, container_mesh, solid_parts, stands
from src.plr_models.cytomat.resource import Thermostat
from src.plr_models.intellixcap96.resource import FOLDER as INTELLIXCAP

from ..rooms.machines import box_in_the_room, turn_of
from ..rooms.room import CARRIAGE_START, GRIP_ABOVE_SEAT, HEIGHT_AT_Z0, JAW_WIDTH, RAIL_Y, Room
from .incubator import SIZE, new_plate
from .machine_models import SHUT_DOOR, TRAYS, corner_guides, solid_shape, stand_up
from .motions import hand_on
from .pipetting import carriers
from .places import SLOTS, STORES, is_bucket

LONG, SHORT = PLATE_LONG, PLATE_SHORT       # mm, the sides of a plate
NEAR = 2                        # mm: so far the gripper may be from the plate, or the plate from the place
GRIPPER_BELOW_WRIST = 51.25     # mm, the driver's gripper_z_offset
TUBE_RACK = next(thing for thing in load_spec(INTELLIXCAP)["labware"] if thing["name"] == "rack")
STACKED = 12                    # new plates in the first rack of the stacker at the start, an estimate: they are only there to be seen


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


class Lowest:
    """The lowest plate of a stack, as a place for the lab: "stacker.stack1". The plates above it are new and have no name in the lab."""

    def __init__(self, stack):
        self.stack, self._plate = stack, None

    @property
    def resource(self) -> Plate | None:
        return self._plate if self._plate and self._plate.parent is self.stack else None

    def assign_child_resource(self, plate: Plate) -> None:
        """It takes the place of a new one."""
        if self.stack.children:
            self.stack.children[-1].unassign()
        self.stack.assign_child_resource(plate)
        self._plate = plate

    def get_absolute_rotation(self):
        return self.stack.get_absolute_rotation()


class SimulatedRoom:
    """`tree` is the root. `incubators` and `centrifuge` are PyLabRobot's machines, with the backends that they get here.
    `models`: machine -> its 3D model. `solids`: name -> box, everything that stands still and is solid, in both trees."""

    def __init__(self, room: Room, incubator_backends: dict, centrifuge: Centrifuge, obstacles: dict | None = None):
        """`obstacles`: name -> (x, y, z, width, depth, height), things that should not be there."""
        self.room, self.centrifuge = room, centrifuge
        self.tree, self.unseen = Facility("room", *room.size), Facility("unseen", *room.size)
        self.watched = False                    # True: somebody looks at the tree, so everything moves in small steps
        self.pictures: list[Resource] = []      # what the collision check leaves out, because its solid pieces are in `unseen`
        self.solids: dict[str, tuple] = {}
        self._shadows: list[Resource] = []      # see show_plates_to_the_check
        self._at_door: str | None = None
        self._arm: Resource | None = None
        self._hand: Resource | None = None
        self._nests: dict[str, ResourceHolder] = {}
        self._inside: set[str] = set()          # machines that have taken their plate in: the place is the same, its name is not
        self._on_its_way: dict[str, str] = {}   # plate -> the place that it is leaving inside a machine
        self._furniture()
        self.models = {}
        for machine in ("camera_reader", "tecan", "sealer", "capper", "freezer", "stacker"):
            self._machine(machine, name="plate_stacker" if machine == "stacker" else machine)      # "stacker" is the nest beside it
        for machine in TRAYS:
            self._nests[machine] = self._nests[f"{machine}.inside"] = next(iter(self.models[machine].nests.values()))
        self._freezer_and_stacker()
        self.incubators = {store: self._incubator(store, incubator_backends[store]) for store in STORES}
        self.microspin = self._centrifuge(centrifuge)
        self._robot()
        for name, (x, y, z, *size) in (obstacles or {}).items():        # what should not be there
            self.solids[name] = (x, y, z, *size)
            self.tree.assign_child_resource(Resource(name, *size), Coordinate(x, y, z))
        for place in dict.fromkeys(map(room.canonical, room.places())):
            if place not in self._nests:        # only the waste bin
                spot = room.spot(place)
                nest = self._nests[place] = Nest(place)
                nest.mesh = mesh(NOTHING)
                self.tree.assign_child_resource(nest, Coordinate(spot.x - LONG / 2, spot.y - SHORT / 2, spot.seat))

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
        self._door.location = Coordinate(x, y, self.microspin.get_absolute_location().z if bucket else z)       # open: inside the solid base

    # ---- the room itself

    def _furniture(self) -> None:
        """Container, racks, tables and the rail of the arm. The cooling thermostat of the cold incubator is a machine with a model of its own."""
        version = self.room.version
        self.tree.mesh = container_mesh(version)        # the container is the look of the room: nothing to click on
        for stand in stands(version):
            if stand.name == "cooler":
                model, box = Thermostat("cooler"), stand.corner
                model.rotate_to(z=180)                  # it looks at the arm, not at the wall
                self._show(model, box + Coordinate(stand.get_size_x(), stand.get_size_y(), 0))
            else:
                self._show(stand, stand.corner)
                for name, nest in stand.places.items():
                    if name in self.room.places():
                        self._nests[name] = nest
                    else:
                        nest.assign_child_resource(supply(name))
        self.rail = Rail(version)
        self._show(self.rail, self.rail.corner)
        for name, box in solid_parts(version).items():
            if not name.startswith("guides of "):
                self._solid(name, box)
            elif (place := name.removeprefix("guides of ")) in self.room.places():      # the others are inside the boxes of the supplies
                for piece, corner in corner_guides(place, self.room.spot(place)).items():
                    self._solid(piece, corner)
        for name, kind in boxes_of_others(version).items():
            if kind == "labware":
                self._solid(name, self.room.boxes[name])
        self._solid("rail", self.room.boxes["rail"])

    def _show(self, resource: Resource, location: Coordinate) -> None:
        self.tree.assign_child_resource(resource, location)
        self.pictures.append(resource)

    def _solid(self, name: str, box: tuple) -> Resource:
        self.solids[name] = tuple(box)
        x, y, z, *size = box
        piece = Resource(name, *size)
        self.unseen.assign_child_resource(piece, Coordinate(x, y, z))
        return piece

    def solid_near(self, place: str) -> list[str]:
        """The solid pieces that belong to a place: its corner guides, or all pieces of its machine."""
        machine = place.split(".")[0]
        return [name for name in self.solids if name.startswith((f"{machine}: ", f"guides of {place},"))]

    def show_plates_to_the_check(self) -> None:
        """The plates in the machines and on the shelves, as boxes in `unseen`: the models, with all that hangs in them, are left out there."""
        for old in self._shadows:
            old.unassign()
        self._shadows = []
        for place in self._reachable():
            plate = self.nest(place).resource
            if plate and place != "waste":
                shadow = Resource(plate.name, plate.get_size_x(), plate.get_size_y(), plate.get_size_z())
                shadow.rotate_to(z=plate.get_absolute_rotation().z)
                self.unseen.assign_child_resource(shadow, plate.get_absolute_location())
                self._shadows.append(shadow)

    # ---- the machines

    def _machine(self, machine: str, parent: Resource | None = None, name: str | None = None):
        """The model stands where its plate place is where the arm goes. Its solid pieces go into the other tree."""
        model = self.models[machine] = stand_up(machine, self.room, parent or self.tree, name)
        self.pictures.append(parent or model)
        corner, turn = model.get_absolute_location(), turn_of(machine, self.room.version)
        for what, box in solid_shape(machine, model).items():
            piece = self._solid(f"{machine}: {what}", box_in_the_room((corner.x, corner.y, corner.z), turn, box[:3], box[3:]))
            if what == SHUT_DOOR:
                self._door, self._door_shut = piece, (piece.location.x, piece.location.y, piece.location.z)
        return model

    def _incubator(self, store: str, backend) -> Incubator:
        """PyLabRobot's incubator is only a frame here. Its tray and its slots are put into the model, where the real ones are."""
        towers = [cytomat_c2_tower_shaker_23mm_16(f"{store}.tower{k}") for k in (1, 2)]
        incubator = Incubator(backend, store, *SIZE, towers, Coordinate.zero())
        incubator.mesh = mesh(NOTHING)                  # the model is the picture, not this box
        for tower in towers:
            tower.unassign()
        self.tree.assign_child_resource(incubator, Coordinate.zero())
        model = self._machine(store, incubator, f"{store}_machine")
        incubator.location, model.location = model.location, Coordinate.zero()
        incubator.loading_tray.unassign()
        self._nests[store] = model.station = _instead(model.nests, "station", incubator.loading_tray)
        for slot in SLOTS:                              # 1 to 16 are tower 1, 17 to 32 are tower 2. The cold one has more, which nobody uses
            tower, level = divmod(slot - 1, 16)
            site = towers[tower].sites[level]
            Resource.unassign_child_resource(towers[tower], site)       # PyLabRobot's own list of its slots stays as it is
            name = f"slot_{tower * model.levels + level + 1}"
            self._nests[f"{store}.slot{slot}"] = _instead(model.nests, name, site)
        backend.model, backend.room = model, self       # it plays the way of the plates: simulated.py
        return incubator

    def _centrifuge(self, centrifuge: Centrifuge):
        """PyLabRobot's centrifuge gets our 3D model, and its two buckets are the ones in the rotor of the model."""
        for old in (centrifuge.bucket1, centrifuge.bucket2):
            old.unassign()
        centrifuge.mesh = mesh(NOTHING)
        self.tree.assign_child_resource(centrifuge, Coordinate.zero())
        model = self._machine("centrifuge", centrifuge, "microspin")
        centrifuge._size_x, centrifuge._size_y, centrifuge._size_z = wide, deep, _ = model.spec["size"]        # PyLabRobot says 381 mm wide
        turned = Coordinate(wide, deep, 0) if model.rotation.z == 180 else Coordinate.zero()
        centrifuge.location, model.location = model.location - turned, turned       # so its frame is where the model stands
        centrifuge.bucket1, centrifuge.bucket2 = model.plate_places[1], model.plate_places[2]
        self._nests |= {"centrifuge.bucket1": centrifuge.bucket1, "centrifuge.bucket2": centrifuge.bucket2}
        centrifuge.backend.model, centrifuge.backend.room = model, self     # it moves the door, the rotor and the buckets: simulated.py
        return model

    def _freezer_and_stacker(self) -> None:
        freezer, stacker = self.models["freezer"], self.models["stacker"]
        self._nests["freezer"] = freezer.transfer
        self._nests |= {f"freezer.slot{k}": nest for k, nest in freezer.slots.items()}
        for k in range(1, 21):                          # the lab knows 20 names, see places.py; the machine has four stacks
            self._nests[f"stacker.stack{k}"] = Lowest(stacker.stacks[(k - 1) % 4 + 1])
        for k in range(STACKED):
            stacker.stacks[1].assign_child_resource(new_plate(f"new plate {k + 1}"))

    def _robot(self) -> None:
        """PyLabRobot's own STARlet, with the carriers of pipetting.py on its deck. Our plate spots stand at its open left side."""
        self.robot = STARlet(simulation=True, name="robot", extension_housing=False)
        self.tree.assign_child_resource(self.robot, Coordinate(*self.room.boxes["starlet"][:3]))
        deck, prefix = self.robot.deck, "robot_"
        for carrier, track in carriers(prefix):
            deck.assign_child_resource(carrier, track=track)
        plates = self.robot.get_resource(f"{prefix}plates")
        self._nests |= {f"robot.deck{k + 1}": site for k, site in plates.sites.items()}

    # ---- the arm

    def add_arm(self, arm: Resource, hand: Resource) -> None:
        """`hand` is the part of the arm in which a plate hangs. A second call changes nothing."""
        self._arm, self._hand = arm, hand
        if arm.parent is None:
            carriage = self.rail.carriage
            foot = Coordinate(CARRIAGE_START - SHOULDER_AXIS.x, RAIL_Y - SHOULDER_AXIS.y, HEIGHT_AT_Z0 + GRIPPER_BELOW_WRIST - SHOULDER_AXIS.z)
            carriage.slide_to(0)
            carriage.assign_child_resource(arm, foot - carriage.get_absolute_location())

    def move_arm(self, rail: float) -> None:
        """PyLabRobot's simulated arm changes only the number of its rail. Here the carriage moves, and the arm rides on it."""
        self.rail.carriage.slide_to(rail)

    # ---- questions

    def where(self, plate: str) -> str:
        """The place of a plate, in the names of `Lab.where`: "incubator.slot3", "arm", "gone"."""
        if not self.tree.has_resource(plate):
            return "gone"
        if plate in self._on_its_way:
            return self._on_its_way[plate]
        hanging = self.tree.get_resource(plate)
        return "arm" if hanging.parent is self._hand else next(
            place for place, nest in self._nests.items() if nest.resource is hanging and self._is_called(place))

    def plate_at(self, place: str) -> Plate | None:
        if leaving := next((name for name, start in self._on_its_way.items() if start == place), None):
            return self.tree.get_resource(leaving)
        plate = self.nest(place).resource
        return plate if plate and self._is_called(place) and plate.name not in self._on_its_way else None

    def _is_called(self, place: str) -> bool:
        """A plate on the tray is at "tecan" or at "tecan.inside": the tray goes in and out with it."""
        machine, _, inner = place.partition(".")
        return machine not in TRAYS or (machine in self._inside) == bool(inner)

    def check_free(self, place: str, plate: str) -> None:
        there = self.plate_at(place)
        if there and there.name != plate:
            raise PlaceTaken(f"{plate} cannot go to {place}: {there.name} is there")

    # ---- plates change their place

    def add(self, name: str, place: str) -> None:
        """A plate that was not in the room before."""
        self.check_free(place, name)
        self._call(place)
        nest = self.nest(place)
        nest.assign_child_resource(new_plate(name))         # every place lies as its machine wants the plates

    def carry(self, start: str, target: str) -> None:
        """A stand-in brings a plate from one place to another."""
        plate = self.plate_at(start)
        if plate is None:
            raise NothingThere(f"there is no plate at {start}")
        self.arrive(plate, target)

    def check_carry(self, start: str, target: str) -> Plate:
        """The plate that `carry` would move. An error if it would be refused."""
        if (plate := self.plate_at(start)) is None:
            raise NothingThere(f"there is no plate at {start}")
        self.check_free(target, plate.name)
        return plate

    def leaving(self, plate: str, start: str | None) -> None:
        """While a machine carries a plate through its inside, it still counts as at `start`. None: it has arrived."""
        self._on_its_way.pop(plate, None)
        if start:
            self._on_its_way[plate] = start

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
                return self.arrive(plate, place)
        raise NothingThere(f"{plate.name} would fall: there is no open place below it")

    def _reachable(self) -> list[str]:
        """Places where the arm finds something. The two buckets share one opening."""
        places = dict.fromkeys(map(self.room.canonical, self.room.places()))
        return [place for place in places if not is_bucket(place) or place == self.at_door]

    def arrive(self, plate: Plate, place: str) -> None:
        """The plate keeps the direction in which it was brought: after a trip it may be turned by 180 degrees."""
        self.check_free(place, plate.name)
        nest = self.nest(place)
        self._on_its_way.pop(plate.name, None)
        self._call(place)
        if place == "waste":            # the bin takes any number of plates, and nobody sees them again
            plate.unassign()
        elif nest.resource is not plate:
            hand_on(plate, nest)

    def _call(self, place: str) -> None:
        """From now on the plate on this tray is inside, or outside again. A plate that begins inside is there from the start."""
        machine, _, inner = place.partition(".")
        if machine in TRAYS:
            (self._inside.add if inner else self._inside.discard)(machine)

    def _hang(self, plate: Plate) -> None:
        """The plate becomes a part of the hand, without moving in the room."""
        turned, plate_turned = self._hand.get_absolute_rotation().z, plate.get_absolute_rotation().z
        away = plate.get_absolute_location() - self._hand.get_absolute_location()
        c, s = math.cos(math.radians(turned)), math.sin(math.radians(turned))
        plate.unassign()
        plate.rotate_to(z=plate_turned - turned)
        self._hand.assign_child_resource(plate, Coordinate(away.x * c + away.y * s, away.y * c - away.x * s, away.z))

    # ---- places

    def nest(self, place: str) -> ResourceHolder:
        return self._nests[place]

    def name_of(self, nest: ResourceHolder) -> str:
        return next(place for place, known in self._nests.items() if known is nest)


def supply(name: str) -> Resource:
    """What waits on the shelves for a person or the pipetting robot: "tips_2", "empty_tubes_1", "buffer_1", ... Nobody moves it here."""
    if name.startswith("tips"):
        return hamilton_96_tiprack_300uL_filter(name.replace("_", " "))
    if name.startswith("buffer"):
        return nest_1_troughplate_195000uL_Vb(name.replace("_", " "))
    if "tubes" in name:                 # without its 96 tubes: six such racks would be half of all that the viewer has to draw
        rack = Resource(name.replace("_", " "), *TUBE_RACK["size"], category="tube_rack", model=TUBE_RACK["name"])
        rack.mesh = mesh(INTELLIXCAP / "rack.glb")
        return rack
    return new_plate(name.replace("_", " "))


def _instead(nests: dict, name: str, holder: ResourceHolder) -> ResourceHolder:
    """PyLabRobot's own holder takes the place of one in a model, so that a plate lies there exactly the same way."""
    nest = nests[name]
    parent, corner, turn = nest.parent, nest.location, nest.rotation.z
    nest.unassign()
    c, s = round(math.cos(math.radians(turn))), round(math.sin(math.radians(turn)))
    x, y = (LONG - holder.get_size_x()) / 2, (SHORT - holder.get_size_y()) / 2
    holder.rotate_to(z=turn)
    holder.mesh = mesh(NOTHING)
    parent.assign_child_resource(holder, corner + Coordinate(c * x - s * y, s * x + c * y, 0))
    nests[name] = holder
    return holder


def _near(plate: Plate, x: float, y: float, seat: float) -> bool:
    middle = plate.get_absolute_location("c", "c", "b")
    return max(abs(middle.x - x), abs(middle.y - y), abs(middle.z - seat)) <= NEAR
