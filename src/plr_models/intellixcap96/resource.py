"""The tube decapper and capper Azenta FluidX IntelliXcap 96 as PyLabRobot resources, and the LVL rack that it works on.

    machine = IntelliXcap96("decapper")
    machine.door.open_to(1); machine.tray.open_to(1)        # door up, tray at its load position, 121 mm in front of the machine
    rack = lvl_mx500_rack("samples")                        # 96 tubes with caps
    machine.rack_place.assign_child_resource(rack)          # the rack now travels with the tray

One whole run as a film. You own the clock:

    way = machine.decap()                   # tray in, door shut, caps off, door up, tray out; machine.recap() puts them on again
    way.show(3.2)                           # everything stands where it is 3.2 s after the start; call it with growing times
    way.show(way.seconds)                   # the end

`way` is also a list of all its steps. Or move the parts yourself:

    machine.tray.open_to(0); machine.door.open_to(0)
    machine.lower_head()                                    # down onto the caps
    machine.take_caps()                                     # from now on the caps travel with the head
    machine.turn_caps(90)                                   # one picture of the unscrewing: a quarter turn, positive = open
    machine.head.move_to(0)                                 # see the warning at take_caps

Nothing here takes time or checks rules: that the door is open before the tray moves is the business of who calls it.
It is only the body. The commands of the real machine are in `pylabrobot.azenta.fluidx.FluidXIntelliXcap96`.
"""

import math
import pathlib
from typing import Dict, Iterable, List, NamedTuple, Optional, Tuple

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


class LoadTray(SlidingPart):
    """The tray has two places outside. `open_to(1)` is the load position, 121 mm in front of the machine.

    The manual also gives an extended position of 207 mm (table 3-2): `extend()`. PyLabRobot's driver cannot order it: `extend_tray()`
    raises NotImplementedError, because firmware V49 ignores the command; only its small steps lead there.
    """

    furthest: float = 0.0                       # mm, set by the machine

    def extend(self) -> None:
        self.slide_to(self.furthest)

    def set_value(self, value: float) -> None:
        if self.end < value <= self.furthest:
            self._value = float(value)
            self._place()
        else:
            super().set_value(value)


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


class Step(NamedTuple):
    """What happens at `start` seconds. A part, or "caps" (their turning), goes from `origin` to `value` (mm or degrees) in `seconds`.

    "take" and "give": the caps change hands. "lamp" and "screen": `show` says what they show.
    """
    part: str
    value: float = 0
    seconds: float = 0
    start: float = 0                            # two steps may overlap
    origin: float = 0
    show: Optional[str] = None


class Run(List[Step]):
    """All steps of one run, in the order in which they begin."""

    def __init__(self, machine: "IntelliXcap96", leave: Iterable[str] = ()):
        super().__init__()
        self.machine, self.leave, self._passed = machine, tuple(leave), set()

    @property
    def seconds(self) -> float:
        return max((step.start + step.seconds for step in self), default=0.0)

    def show(self, time: float) -> None:
        """Put everything where it is at this time. The times must grow: caps that changed hands do not go back.

        Large jumps are allowed: the caps still change hands at the right place.
        """
        for number, step in enumerate(self):
            if step.part in ("take", "give") and step.start <= time + 1e-9 and number not in self._passed:
                self._passed.add(number)
                self._pose(step.start)
                (self.machine.take_caps if step.part == "take" else self.machine.give_caps)(leave=self.leave)
        self._pose(time)

    def _pose(self, time: float) -> None:
        for number, step in enumerate(self):
            if step.start > time + 1e-9 or number in self._passed or step.part in ("take", "give"):
                continue
            done = 1.0 if step.seconds <= 0 else min(1.0, (time - step.start) / step.seconds)
            if done == 1:
                self._passed.add(number)        # at its end once and for all; a later step of the same part goes on from there
            if step.part in ("lamp", "screen"):
                self.machine.parts[step.part].show(step.show)
                continue
            value = step.origin + (step.value - step.origin) * done
            if step.part == "caps":
                self.machine.turn_caps(value, only_held=True)
            else:
                self.machine.parts[step.part].set_value(value)


class IntelliXcap96(Machine):
    """The front with the tray is the side y = 0. An arm puts the rack there, with its long side to the front.

    Four corners of the tray stand 6.5 mm above the seat of the rack. The fingers of a PF400 are longer than the gap between them, so
    the underside of the fingers must stay 8 mm or more above the seat (39.5 mm above the table). See NOTES.md.
    """

    STATES = {"ready": ("green", "home"), "scanning": ("green", "scanning"), "decapping": ("green", "decapping"),
              "recapping": ("green", "recapping"), "standby": ("orange", "standby"), "error": ("red", "error"), "recovery": ("red", "recovery")}

    def __init__(self, name: str = "intellixcap96"):
        super().__init__(name, FOLDER, category="decapper")
        self.door: SwingDoor = self.parts["door"]
        self.tray: LoadTray = self.parts["tray"]                    # 0 = in the machine, 1 = load position in front of it
        self.tray.furthest = values(self.spec)["tray way to the extended stage"]
        self.head: SlidingPart = self.parts["head"]                 # 0 = up, 1 = as low as it goes
        self.drivers: SlidingPart = self.parts["drivers"]           # the 96 cap drivers go down a little further than the head
        self.lamp: Lamp = self.parts["lamp"]                        # "green", "orange", "red" or None
        self.screen: Lamp = self.parts["screen"]                    # "home", "home_caps", "scanning", ... see parts in spec.json
        self.rack_place = self.nests["rack"]
        self.show_state("ready")

    def _make(self, folder, entry, motion, corner):
        if entry["name"] == "door":
            return SwingDoor(f"{self.name}_door", entry["size"], folder / entry["glb"], motion, f"{self.spec['name']} door")
        if entry["name"] == "tray":
            return LoadTray(f"{self.name}_tray", entry["size"], folder / entry["glb"], motion, f"{self.spec['name']} tray")
        return super()._make(folder, entry, motion, corner)

    def show_state(self, state: str) -> None:
        """Lamp and screen together, so that they never contradict each other: "ready", "scanning", "decapping", "recapping", "standby",
        "error", "recovery". Ready says on the screen whether caps are held. During work the real green lamp flashes."""
        if state not in self.STATES:
            raise ValueError(f"{self.name} knows the states {', '.join(self.STATES)}, not {state!r}")
        lamp, screen = self.STATES[state]
        self.lamp.show(lamp)
        self.screen.show("home_caps" if state == "ready" and self.caps else screen)

    @property
    def rack(self) -> Optional[Resource]:
        """What stands on the tray."""
        return self.rack_place.resource

    @property
    def caps(self) -> Dict[str, ScrewCap]:
        """The caps that hang under the head, by the tube they came from."""
        return {c.position: c for c in self.drivers.children if isinstance(c, ScrewCap)}

    def head_way_to(self, rack: "LvlTubeRack") -> float:
        """How far the head goes down, in mm, until its drivers stand on the caps of this rack, with the drivers up in the head."""
        if not isinstance(rack, LvlTubeRack):
            raise ValueError(f"{rack.name} has no screw caps that this head knows")
        v = values(self.spec)
        return v["cap driver end z"] - v["stage height"] - v["tube floor above rack base"] - v["tube height with cap"]

    def lower_head(self) -> None:
        """Down to the caps of the rack on the tray. Refuses a plate: the head would come down on it."""
        if self.rack is None:
            raise ValueError("there is no rack on the tray")
        way = self.head_way_to(self.rack)
        self.drivers.slide_to(0)
        self.head.slide_to(way)

    def turn_caps(self, degrees: float, only_held: bool = False) -> None:
        """Turn all caps, on the tubes or under the head, about their own middle. Positive = unscrewing."""
        caps = list(self.caps.values())
        if not only_held and isinstance(self.rack, LvlTubeRack):
            caps += [self.rack.cap_on(p) for p in self.rack.capped()]
        for cap in caps:
            cap.turn_to(degrees)

    def take_caps(self, leave: Iterable[str] = ()) -> None:
        """The caps leave the tubes and hang under the head. `leave` = positions whose cap stays on its tube (a fault).

        For PyLabRobot's 3D viewer: it now builds its scene again. A part that jumps to its last place in the same moment stays wrong on the
        screen for good. Wait 0.5 s before `head.move_to(0)`, or move the head in small steps, as `decap()` does.
        """
        rack, left = self._rack_under_the_head(), set(leave)
        self._know(rack, left)
        if self.caps:
            raise ValueError("the head already holds caps")
        for position in rack.capped():
            if position not in left:
                _hand_over(rack.cap_on(position), self.drivers)

    def give_caps(self, leave: Iterable[str] = ()) -> None:
        """The caps go onto the tubes that stand under them now. `leave` = positions whose cap stays in the head (a fault).

        The warning at `take_caps` about the 3D viewer holds here too.
        """
        rack, left = self._rack_under_the_head(), set(leave)
        self._know(rack, left)
        going = {p: c for p, c in self.caps.items() if p not in left}
        for position in going:
            if rack.get_tube(position) is None or rack.cap_on(position) is not None:
                raise ValueError(f"no open tube at {position}")
        for position, cap in going.items():
            _hand_over(cap, rack.get_tube(position))

    # ------------------------------------------------------------------------------------------------ whole runs
    def _run(self, word: str, leave: Iterable[str]) -> Run:
        """The order of the maker's video. `clock` is when the next step begins."""
        rack, off = self.rack, word == "decapping"
        way, clock, v = Run(self, leave), 0.0, values(self.spec)
        down = self.head_way_to(rack) - self.drivers.end if rack is not None else 0
        if rack is None:
            raise ValueError("there is no rack on the tray")
        self._know(rack, way.leave)
        if off and self.caps or not off and not self.caps:
            raise ValueError("the head already holds caps" if off else "the head holds no caps")
        state = {name: self.parts[name].value for name in ("door", "tray", "head", "drivers")}

        def go(part: str, value: float, seconds: Optional[float] = None, start: Optional[float] = None) -> float:
            """One move; without `seconds` at the speed of the part. Returns when it is finished."""
            nonlocal clock
            far = abs(value - state[part])
            if far < 1e-6:
                return clock
            if seconds is None:
                moving = self.parts[part]
                seconds = far / abs(moving.end - moving.start) * moving.motion["seconds"]
            begin = clock if start is None else start
            way.append(Step(part, value, seconds, begin, state[part]))
            state[part] = value
            clock = max(clock, begin + seconds)
            return begin + seconds

        def turn(degrees: float) -> None:
            way.append(Step("caps", degrees, turning, clock, 0))

        turning, rise = v["time of unscrewing"], v["head rise while unscrewing"]
        angle = 360 * v["turns of a cap"]
        go("head", 0)
        go("drivers", 0)
        if state["tray"] > 0:
            go("door", self.door.end)
            go("tray", 0)
        way.append(Step("screen", start=clock, show="scanning"))
        go("door", 0)
        clock += v["time of scanning before the head goes down"]
        go("head", down if off else down - rise)
        way.append(Step("screen", start=clock, show=word))
        go("drivers", self.drivers.end)
        if off:
            way.append(Step("take", start=clock))
            turn(angle)
            go("head", down - rise, turning)            # the head follows the caps upwards
        else:
            turn(-angle)
            go("head", down, turning)
            way.append(Step("give", start=clock))
        go("drivers", 0, v["time of the drivers up"])
        go("head", 0)
        busy = clock
        go("door", self.door.end)
        go("tray", self.tray.end)
        way.append(Step("screen", start=clock, show="home_caps" if off or way.leave else "home"))
        flash, end = v["time of one flash"], clock
        way += [Step("lamp", start=i * flash, show=None if i % 2 else "green") for i in range(math.ceil(end / flash))]
        way.append(Step("lamp", start=end, show="green"))
        way.sort(key=lambda step: step.start)           # steps that begin together keep their order
        return way

    def decap(self, leave: Iterable[str] = ()) -> Run:
        """All moves that take the caps off the rack on the tray, from wherever tray and door are. `leave`: see `take_caps`."""
        return self._run("decapping", leave)

    def recap(self, leave: Iterable[str] = ()) -> Run:
        """All moves that screw the held caps onto the rack on the tray. No video shows it: it is `decap` backwards (estimate)."""
        return self._run("recapping", leave)

    @staticmethod
    def _know(rack: "LvlTubeRack", positions: Iterable[str]) -> None:
        unknown = sorted(set(positions) - set(rack.positions()))
        if unknown:
            raise ValueError(f"the rack has no position {', '.join(unknown)}")

    def _rack_under_the_head(self) -> "LvlTubeRack":
        if not isinstance(self.rack, LvlTubeRack):
            raise ValueError("there is no rack with screw cap tubes on the tray")
        if self.tray.value > 0.5 or abs(self.head.value + self.drivers.value - self.head_way_to(self.rack)) > 0.5:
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
