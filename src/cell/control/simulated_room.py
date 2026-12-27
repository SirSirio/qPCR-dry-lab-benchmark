"""The whole room as one tree of PyLabRobot resources: every machine, every place and every plate.

For the lab that is simulated only inside PyLabRobot (simulated.py). There is no hidden world in that version:
a plate is where it hangs in this tree. A plate changes its place in one of these ways:

    an incubator    PyLabRobot's own `fetch_plate_to_loading_tray` and `take_in_plate`
    the arm         `grip` and `let_go`: PyLabRobot does not do this on a rail
    a stand-in      `check_carry`, a film of motions.py, and `arrive`

There are two trees of the same space. `tree` is what people see: the 3D models of src/plr_models, PyLabRobot's STARlet and the arm.
`unseen` is for the collision check: the solid pieces of everything that has a model, as boxes, and nothing to click on.
"""

import contextlib

from pylabrobot.brooks.precise_flex.resource_model.pf400_manipulator import SHOULDER_AXIS
from pylabrobot.hamilton.star import STARlet
from pylabrobot.legacy.centrifuge import Centrifuge
from pylabrobot.legacy.storage import Incubator
from pylabrobot.legacy.storage.cytomat.racks import cytomat_c2_tower_shaker_23mm_16
from pylabrobot.resources import Coordinate, Plate, Resource, ResourceHolder, Tip
from pylabrobot.resources.hamilton import hamilton_96_tiprack_300uL_filter
from pylabrobot.resources.nest import nest_1_troughplate_195000uL_Vb
from pylabrobot.visualizer3D.facility import Facility

from src.plr_models.common.parts import NOTHING, PLATE_LONG, PLATE_SHORT, PlateNest, load_spec, mesh
from src.plr_models.container_room.resource import Rail, boxes_of_others, container_mesh, solid_parts, stands
from src.plr_models.cytomat.resource import Thermostat
from src.plr_models.intellixcap96.resource import FOLDER as INTELLIXCAP

from ..rooms.machines import box_in_the_room, turn_of
from ..rooms.room import CARRIAGE_START, GRIP_ABOVE_SEAT, HEIGHT_AT_Z0, JAW_WIDTH, RAIL_Y, Room
from .incubator import SIZE, new_plate
from .machine_models import SHUT_DOOR, TRAYS, solid_shape, stand_up
from .motions import hand_on, hang
from .pipetting import carriers
from .places import SLOTS, STORES, is_bucket
from .robot_gripper import RobotGripper

LONG, SHORT = PLATE_LONG, PLATE_SHORT       # mm, the sides of a plate
NEAR = 2                        # mm: so far the gripper may be from the plate, or the plate from the place
GRIPPER_BELOW_WRIST = 51.25     # mm, the driver's gripper_z_offset
TUBE_RACK = next(thing for thing in load_spec(INTELLIXCAP)["labware"] if thing["name"] == "rack")
CORNERS = 14                    # mm above the seat: so high are the corners and pins that hold a plate, 13 at the sealer
NEW = "new plate"
STACKED = 12                    # new plates in the first rack of the stacker at the start, an estimate: they are only there to be seen


class PlaceTaken(RuntimeError):
    """There is a plate already. Nothing was moved. PyLabRobot itself would put both into the same place."""


class NothingThere(RuntimeError):
    """There is no plate, or no place, where the machine reaches."""


class Lowest:
    """The lowest plate of a stack, as a place for the lab: "stacker.stack1". The plates above it are new and have no name in the lab."""

    def __init__(self, stack):
        self.stack, self._plate = stack, None

    @property
    def resource(self) -> Plate | None:
        return self._plate if self._plate and self._plate.parent is self.stack else None

    def assign_child_resource(self, plate: Plate) -> None:
        """It takes the place of a new one."""
        if self.stack.children and self.stack.children[-1].name.startswith(NEW):
            self.stack.children[-1].unassign()
        self.stack.assign_child_resource(plate)
        self._plate = plate

    def get_absolute_rotation(self):
        return self.stack.get_absolute_rotation()


class Bin:
    """The waste bin as a place. A plate that is let go above it falls onto those that are there; nobody gets it out again."""

    BOTTOM, HOLDS = 5, 25       # mm above the floor; so many plates are shown, the oldest ones vanish

    def __init__(self, stand: Resource):
        self._stand, self.falling, self.plates = stand, None, []

    @property
    def resource(self) -> Plate | None:
        """Only while it still falls: then it is just below the open fingers."""
        return self.falling

    def take(self, plate: Plate) -> tuple[Coordinate, Coordinate]:
        """The plate hangs in the bin now, still where it was. Returns from where it falls, and to where: about the middle of the bin."""
        at, turn = plate.get_absolute_location() - self._stand.get_absolute_location(), plate.get_absolute_rotation().z
        plate.unassign()
        plate.rotate_to(z=turn)
        if len(self.plates) == self.HOLDS:
            self.plates.pop(0).unassign()
            for other in self.plates:
                other.location -= Coordinate(0, 0, plate.get_size_z())
        self._stand.assign_child_resource(plate, at)
        self.plates.append(plate)
        self.falling = plate
        count = len(self.plates) - 1            # they do not lie exactly on each other
        middle = plate.get_absolute_location("c", "c", "b") - self._stand.get_absolute_location()
        goal = Coordinate(self._stand.get_size_x() / 2 + (0, 5, -4, 3)[count % 4], self._stand.get_size_y() / 2 + (0, -6, 8, 4)[count % 4],
                          self.BOTTOM + count * plate.get_size_z())
        return at, at + goal - middle

    def lies_at(self, plate: Plate, place: Coordinate, landed: bool) -> None:
        plate.location = place
        if landed and self.falling is plate:
            self.falling = None


class SimulatedRoom:
    """`tree` is the root. `incubators` and `centrifuge` are PyLabRobot's machines, with the backends that they get here.
    `models`: machine -> its 3D model. `solids`: name -> box, everything that stands still and is solid, in both trees."""

    def __init__(self, room: Room, incubator_backends: dict, centrifuge: Centrifuge, obstacles: dict | None = None):
        """`obstacles`: name -> (x, y, z, width, depth, height), things that should not be there."""
        self.room, self.centrifuge = room, centrifuge
        self.tree, self.unseen = Facility("room", *room.size), Facility("unseen", *room.size)
        self.watched = False                    # True: somebody looks at the tree, so everything moves in small steps
        self.gripper: RobotGripper | None = None
        self.drop = None                        # shows how a plate falls into the bin, if somebody looks: simulated.py
        self.pictures: list[Resource] = []      # what the collision check leaves out, because its solid pieces are in `unseen`
        self.solids: dict[str, tuple] = {}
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
        self.obstacles = obstacles or {}
        self.microspin = self._centrifuge(centrifuge)
        self._robot()
        for name, (x, y, z, *size) in self.obstacles.items():        # what should not be there
            if self.tree.has_resource(name) or name in self.solids:
                raise ValueError(f"OBSTACLES: the name {name!r} belongs to a thing of the room already. Choose another one")
            self.solids[name] = (x, y, z, *size)
            self.tree.assign_child_resource(Resource(name, *size), Coordinate(x, y, z))
        for place in dict.fromkeys(map(room.canonical, room.places())):
            if place not in self._nests:        # only the waste bin
                self.bin = self._nests[place] = Bin(self.tree.get_resource("waste_bin"))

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
                self._nests |= stand.places
        self.rail = Rail(version)
        self._show(self.rail, self.rail.corner)
        for name, box in solid_parts(version, rail_at=0).items():
            if name != "rail_carriage":                 # it goes with the arm, right under its foot
                self._solid(name, box)
        for name, kind in boxes_of_others(version).items():
            if kind == "labware":
                self._supply(name)

    def _supply(self, name: str) -> None:
        """What waits on a shelf for a person or the pipetting robot: "tips_2", "empty_tubes_1", "buffer_1", ... Nobody moves it here."""
        x, y, z, wide, deep, _ = box = self.room.boxes[name]
        self._solid(name, box)
        thing = supply(name)
        if tips := [part for part in thing.get_all_children() if isinstance(part, Tip)]:        # they reach down to the shelf, not through it
            thing.location = Coordinate.zero()
            z -= min(tip.get_absolute_location("c", "c", "b").z for tip in tips)
        rack = next(rack for rack in self.pictures if x >= rack.location.x and x + wide <= rack.location.x + rack.get_size_x()
                    and y >= rack.location.y and y + deep <= rack.location.y + rack.get_size_y())
        middle = Coordinate(x + (wide - thing.get_size_x()) / 2, y + (deep - thing.get_size_y()) / 2, z)
        rack.assign_child_resource(thing, middle - rack.location)

    def _show(self, resource: Resource, location: Coordinate) -> None:
        self.tree.assign_child_resource(resource, location)
        self.pictures.append(resource)

    def _solid(self, name: str, box: tuple) -> Resource:
        self.solids[name] = tuple(box)
        x, y, z, *size = box
        piece = Resource(name, *size)
        self.unseen.assign_child_resource(piece, Coordinate(x, y, z))
        return piece

    def solid_near(self, spot) -> tuple[list[str], list[str]]:
        """The solid pieces that belong to a place: low ones, such as corners and pins around the plate, and all higher ones of its machine."""
        machine = spot.name.split(".")[0]
        own = [name for name in self.solids if name.startswith((f"{machine}: ", f"guides of {spot.name},"))]
        low = [name for name in own if self.solids[name][2] + self.solids[name][5] <= spot.seat + CORNERS]
        return low, [name for name in own if name not in low]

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
            stacker.stacks[1].assign_child_resource(new_plate(f"{NEW} {k + 1}"))

    def _robot(self) -> None:
        """PyLabRobot's own STARlet, with the carriers of pipetting.py on its deck. Our plate spots stand at its open left side."""
        self.robot = STARlet(simulation=True, name="robot", extension_housing=False)
        self.tree.assign_child_resource(self.robot, Coordinate(*self.room.boxes["starlet"][:3]))
        deck, prefix = self.robot.deck, "robot_"
        for carrier, track in carriers(prefix):
            deck.assign_child_resource(carrier, track=track)
        plates = self.robot.get_resource(f"{prefix}plates")
        self._nests |= {f"robot.deck{k + 1}": site for k, site in plates.sites.items()}

    async def watch(self) -> None:
        """Somebody is going to look: from now on everything moves in small steps, and the pipetting robot gets its gripper."""
        if not self.gripper:
            gripper = RobotGripper(self.robot)
            await gripper.draw()
            self.pictures.append(gripper.picture)       # the check must find the same with a viewer and without
            self.gripper = gripper
        self.watched = True

    @contextlib.contextmanager
    def filled(self, boxes: dict[str, tuple]):
        """For the collision check, this space is full meanwhile: name -> (x, y, z, width, depth, height)."""
        pieces = []
        try:
            for name, (x, y, z, *size) in boxes.items():
                pieces.append(piece := Resource(name, *size))
                self.unseen.assign_child_resource(piece, Coordinate(x, y, z))
            yield
        finally:
            for piece in pieces:
                piece.unassign()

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
        if hanging in self.bin.plates:
            return "gone"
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
        """A plate that was not in the room before. In an incubator it lies the other way round: so it stands right on the pipetting robot
        in `sample_and_read`, in both rooms. Another turning place on the way, and it stands turned there: `turned_on_the_robot`."""
        self.check_free(place, name)
        self._call(place)
        nest = self.nest(place)
        plate = new_plate(name)                 # every place lies as its machine wants the plates
        if "slot" in place and place.split(".")[0] in STORES:
            plate.rotate_to(z=180)
        nest.assign_child_resource(plate)

    def turned_on_the_robot(self) -> list[str]:
        """The plates on the deck whose A1 is where the program believes H12 to be."""
        plates = [nest.resource for place, nest in self._nests.items() if place.startswith("robot.deck") and nest.resource]
        return [plate.name for plate in plates if round(plate.rotation.z) % 360 == 180]

    def check_carry(self, start: str, target: str) -> Plate:
        """The plate that a machine is to bring from one place to another. An error if that cannot be."""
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
            hang(plate, self._hand)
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
        if place == "waste":            # the bin takes any number of plates
            start, end = self.bin.take(plate)
            if self.drop:
                self.drop(plate, start, end)
            else:
                self.bin.lies_at(plate, end, True)
            return
        self.check_free(place, plate.name)
        nest = self.nest(place)
        self._on_its_way.pop(plate.name, None)
        self._call(place)
        if nest.resource is not plate:
            hand_on(plate, nest)

    def _call(self, place: str) -> None:
        """From now on the plate on this tray is inside, or outside again. A plate that begins inside is there from the start."""
        machine, _, inner = place.partition(".")
        if machine in TRAYS:
            (self._inside.add if inner else self._inside.discard)(machine)

    # ---- places

    def nest(self, place: str) -> ResourceHolder:
        return self._nests[place]

    def name_of(self, nest: ResourceHolder) -> str:
        return next(place for place, known in self._nests.items() if known is nest)


def supply(name: str) -> Resource:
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
    """PyLabRobot's own holder takes the place of one in a model, so that a plate lies there exactly the same way.

    A holder lays a plate into its own corner, whatever its size is. PyLabRobot's slots are drawn for a plate that lies across, and the
    holders of the models for one that lies along: so only the corner and the direction of the model count, and the size is made the same.
    """
    nest = nests[name]
    parent, corner, turn = nest.parent, nest.location, nest.rotation.z
    nest.unassign()
    holder.rotate_to(z=turn)
    holder._size_x, holder._size_y = LONG, SHORT
    holder.mesh = mesh(NOTHING)
    parent.assign_child_resource(holder, corner)
    nests[name] = holder
    return holder


def _near(plate: Plate, x: float, y: float, seat: float) -> bool:
    middle = plate.get_absolute_location("c", "c", "b")
    return max(abs(middle.x - x), abs(middle.y - y), abs(middle.z - seat)) <= NEAR
