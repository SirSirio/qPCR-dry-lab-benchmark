"""The tube decapper and capper Azenta FluidX IntelliXcap 96 as PyLabRobot resources, and the LVL rack that it works on.

    machine = IntelliXcap96("decapper")
    machine.door.open_to(1); machine.tray.open_to(1)        # door up, tray in front of the machine
    rack = lvl_mx500_rack("samples")                        # 96 tubes with caps
    machine.rack_place.assign_child_resource(rack)          # the rack now travels with the tray
    machine.tray.open_to(0); machine.door.open_to(0)
    machine.lower_head()                                    # down onto the caps
    machine.turn_caps(-90)                                  # one picture of the unscrewing
    machine.take_caps()                                     # from now on the caps travel with the head
    machine.head.move_to(0)

Nothing here takes time or checks rules: that the door is open before the tray moves is the business of who calls it.
It is only the body. The commands of the real machine are in `pylabrobot.azenta.fluidx.FluidXIntelliXcap96`.
"""

import math
import pathlib
from typing import Dict, Iterable, List, Optional

from pylabrobot.resources import Coordinate, Resource, ResourceHolder
from pylabrobot.resources.itemized_resource import ItemizedResource
from pylabrobot.resources.tube import Tube, TubeBottomType
from pylabrobot.resources.tube_rack import TubeRack
from pylabrobot.resources.utils import create_ordered_items_2d

from ..common.parts import NOTHING, Lamp, Machine, SlidingPart, load_spec, mesh, values

FOLDER = pathlib.Path(__file__).resolve().parent


class SwingDoor(SlidingPart):
    """The door stays upright, but on its way up it swings forward on a circle and comes back. Its value is the lift in mm."""

    def _place(self) -> None:
        super()._place()
        self.location = self.location + Coordinate(0, -self.forward_at(self.value), 0)

    def forward_at(self, lift: float) -> float:
        """How far the door stands in front of its closed place at this lift, in mm."""
        radius, middle = self.motion["arc"]["radius"], self.motion["arc"]["middle"]
        return math.sqrt(radius ** 2 - (lift - middle) ** 2) - math.sqrt(radius ** 2 - middle ** 2)


class ScrewCap(Resource):
    """One screw cap. It sits on a tube or hangs under the head; its parent says where."""

    def __init__(self, name: str, size_x: float, size_y: float, size_z: float, category: str = "tube_cap",
                 model: str = "LVL SAFE screw cap XT", **more):
        super().__init__(name, size_x, size_y, size_z, category=category, model=model, **more)
        self.mesh = mesh(FOLDER / "cap.glb")

    @property
    def position(self) -> str:
        """The tube it came from, for example "A1"."""
        return self.metadata["position"]

    def turn_to(self, degrees: float) -> None:
        """Turn about its own middle. Positive = counter-clockwise from above = unscrewing."""
        self.rotate_to(z=degrees % 360, pivot_coordinate=self.get_anchor("c", "c", "b"))


class LvlTube(Tube):
    """One LVL SAFE MX500 tube.

    PyLabRobot's viewer draws everything that has a `max_volume` as a plain block in the colour of its liquid and never looks
    at its model. So `serialize`, which the viewer reads, leaves the volume empty; a tube made from saved data takes it from
    spec.json again. The price: the liquid in the tube is not seen.
    """

    def __init__(self, *args, max_volume: Optional[float] = None, **more):
        super().__init__(*args, max_volume=max_volume or values(load_spec(FOLDER))["tube working volume"], **more)
        self.mesh = mesh(FOLDER / "tube.glb")

    def serialize(self) -> dict:
        return {**super().serialize(), "max_volume": None}


class LvlTubeRack(TubeRack):
    """An LVL SAFE MX500 rack: 96 tubes of 0.5 mL with external thread. A1 is at the back on the left."""

    def __init__(self, name: str, size_x: float, size_y: float, size_z: float, ordered_items=None, ordering=None,
                 category: str = "tube_rack", model: str = "LVL SAFE MX500 rack", **more):
        if ordered_items is None and ordering is not None:
            # A rack from a file brings its places later, as children. PyLabRobot's TubeRack does not know `ordering` yet.
            ItemizedResource.__init__(self, name, size_x, size_y, size_z, ordering=ordering, category=category, model=model, **more)
        else:
            super().__init__(name, size_x, size_y, size_z, ordered_items=ordered_items, category=category, model=model)
        self.mesh = mesh(FOLDER / "rack.glb")

    def assign_child_resource(self, resource: Resource, location: Optional[Coordinate] = None, reassign: bool = True):
        resource.mesh = mesh(NOTHING)           # a place for a tube: without this the viewer draws a box there
        return super().assign_child_resource(resource, location=location, reassign=reassign)

    def cap_on(self, position: str) -> Optional[ScrewCap]:
        """The cap on this tube, or None when the tube is open."""
        tube = self.get_tube(position)
        return next((c for c in tube.children if isinstance(c, ScrewCap)), None) if tube is not None else None

    def positions(self) -> List[str]:
        return list(self._ordering)

    def capped(self) -> List[str]:
        """The positions of all closed tubes."""
        return [p for p in self.positions() if self.cap_on(p) is not None]


class IntelliXcap96(Machine):
    """The front with the tray is the side y = 0. An arm puts the rack there, with its long side to the front."""

    def __init__(self, name: str = "intellixcap96"):
        super().__init__(name, FOLDER, category="decapper")
        self.door: SwingDoor = self.parts["door"]
        self.tray: SlidingPart = self.parts["tray"]                 # 0 = in the machine, 1 = in front of it
        self.head: SlidingPart = self.parts["head"]                 # 0 = up, 1 = as low as it goes
        self.lamp: Lamp = self.parts["lamp"]                        # "green", "orange", "red" or None
        self.screen: Lamp = self.parts["screen"]                    # "home", "scanning", "decapping", "recapping" or None
        self.rack_place = self.nests["rack"]
        self.screen.show("home")
        self.lamp.show("green")

    def _make(self, folder, entry, motion, corner):
        if entry["name"] == "door":
            return SwingDoor(f"{self.name}_door", entry["size"], folder / entry["glb"], motion, f"{self.spec['name']} door")
        return super()._make(folder, entry, motion, corner)

    @property
    def rack(self) -> Optional[Resource]:
        """What stands on the tray."""
        return self.rack_place.resource

    @property
    def caps(self) -> Dict[str, ScrewCap]:
        """The caps that hang under the head, by the tube they came from."""
        return {c.position: c for c in self.head.children if isinstance(c, ScrewCap)}

    def head_way_to(self, rack: "LvlTubeRack") -> float:
        """How far the head goes down, in mm, until its drivers stand on the caps of this rack."""
        v = values(self.spec)
        top = v["tube floor above rack base"] + v["tube height with cap"] if isinstance(rack, LvlTubeRack) else rack.get_size_z()
        return v["cap driver end z"] - v["stage height"] - top

    def lower_head(self) -> None:
        """Down to the caps of the rack on the tray."""
        if self.rack is None:
            raise ValueError("there is no rack on the tray")
        self.head.slide_to(self.head_way_to(self.rack))

    def turn_caps(self, degrees: float) -> None:
        """Turn all caps, on the tubes or under the head, about their own middle. Positive = unscrewing."""
        caps = list(self.caps.values())
        if isinstance(self.rack, LvlTubeRack):
            caps += [self.rack.cap_on(p) for p in self.rack.capped()]
        for cap in caps:
            cap.turn_to(degrees)

    def take_caps(self, leave: Iterable[str] = ()) -> None:
        """The caps leave the tubes and hang under the head. `leave` = positions whose cap stays on its tube (a fault)."""
        rack, left = self._rack_under_the_head(), set(leave)
        self._know(rack, left)
        if self.caps:
            raise ValueError("the head already holds caps")
        for position in rack.capped():
            if position not in left:
                _hand_over(rack.cap_on(position), self.head)

    def give_caps(self, leave: Iterable[str] = ()) -> None:
        """The caps go onto the tubes that stand under them now. `leave` = positions whose cap stays in the head (a fault)."""
        rack, left = self._rack_under_the_head(), set(leave)
        self._know(rack, left)
        going = {p: c for p, c in self.caps.items() if p not in left}
        for position in going:
            if rack.get_tube(position) is None or rack.cap_on(position) is not None:
                raise ValueError(f"no open tube at {position}")
        for position, cap in going.items():
            _hand_over(cap, rack.get_tube(position))

    @staticmethod
    def _know(rack: "LvlTubeRack", positions: Iterable[str]) -> None:
        unknown = sorted(set(positions) - set(rack.positions()))
        if unknown:
            raise ValueError(f"the rack has no position {', '.join(unknown)}")

    def _rack_under_the_head(self) -> "LvlTubeRack":
        if not isinstance(self.rack, LvlTubeRack):
            raise ValueError("there is no rack with screw cap tubes on the tray")
        if self.tray.value > 0.5 or abs(self.head.value - self.head_way_to(self.rack)) > 0.5:
            raise ValueError("the caps change hands only when the tray is in and the head is down: use lower_head()")
        return self.rack


def _hand_over(cap: ScrewCap, to: Resource) -> None:
    """Give the cap another parent without moving it: it stays where it is in the room."""
    middle = cap.get_absolute_location("c", "c", "b") - to.get_absolute_location()
    degrees = cap.rotation.z
    cap.unassign()
    cap.rotate_to(z=0)
    to.assign_child_resource(cap, location=middle - cap.get_anchor("c", "c", "b"))
    cap.turn_to(degrees)


def _labware(name: str) -> List[float]:
    return next(item["size"] for item in load_spec(FOLDER)["labware"] if item["name"] == name)


def lvl_mx500_rack(name: str, capped: bool = True) -> LvlTubeRack:
    """A full LVL SAFE MX500 rack. Heights of the caps, tubes and rack are those of the maker's drawings."""
    v = values(load_spec(FOLDER))
    size_x, size_y, size_z = _labware("rack")
    tube_x, tube_y, tube_z = _labware("tube")
    pitch, floor = v["cap pitch"], v["tube floor above rack base"]
    holders = create_ordered_items_2d(
        ResourceHolder, 12, 8, dx=size_x / 2 - 5.5 * pitch - tube_x / 2, dy=size_y / 2 - 3.5 * pitch - tube_y / 2, dz=floor,
        item_dx=pitch, item_dy=pitch, name_prefix=name, size_x=tube_x, size_y=tube_y, size_z=0)
    rack = LvlTubeRack(name, size_x, size_y, size_z, ordered_items=holders)
    cap_x, cap_y, cap_z = _labware("cap")
    for position, holder in holders.items():
        tube = LvlTube(f"{name}_tube_{position}", tube_x, tube_y, tube_z,
                       material_z_thickness=v["tube bottom thickness"], model="LVL SAFE MX500 tube", bottom_type=TubeBottomType.U)
        holder.assign_child_resource(tube)
        if capped:
            tube.assign_child_resource(ScrewCap(f"{name}_cap_{position}", cap_x, cap_y, cap_z, metadata={"position": position}),
                                       location=Coordinate((tube_x - cap_x) / 2, (tube_y - cap_y) / 2, v["tube height with cap"] - cap_z))
    return rack
