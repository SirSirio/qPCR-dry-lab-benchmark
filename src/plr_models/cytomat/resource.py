"""The automated incubators Thermo Scientific Cytomat 2 C450-LiN (warm) and C425-LiN (cold) as PyLabRobot resources.

    machine = CytomatC450("incubator")
    machine.station                         # the ResourceHolder behind the machine, where a robot puts or takes a plate
    machine.slot(1, 16)                     # tower 1 (left, seen from the door), level 16 from below
    machine.door.open_to(1); machine.glass_door.open_to(1)      # people's side
    machine.gate.open_to(1)                 # the small gate over the station
    machine.towers[1].turn_to(90)           # one moment of the shaking; machine.towers[1].stop() = standing still

One whole transport, in small steps of your own clock:

    for step in machine.fetch(1, 16):       # or machine.store(1, 16)
        move machine.parts[step.part] from its .value to step.value within step.seconds, or call machine.pass_plate(step)

Nothing here takes time or checks rules.
"""

import math
import pathlib
from typing import Callable, Dict, List, NamedTuple, Optional, Tuple

from pylabrobot.resources import Coordinate

from ..common.parts import Machine, MovingPart, PlateNest, SlidingPart, TurningPart, values

FOLDER = pathlib.Path(__file__).resolve().parent


class Step(NamedTuple):
    """Either a part that moves to a value (mm or degrees), or a plate that changes its carrier (`part` is then "plate")."""
    part: str
    value: float = 0
    seconds: float = 0
    source: Optional[PlateNest] = None
    target: Optional[PlateNest] = None


class Door(TurningPart):
    """The people's door. It pulls the hose with the cables of the display along."""

    moved: Optional[Callable[[float], None]] = None

    def _place(self) -> None:
        super()._place()
        if self.moved:
            self.moved(self.value)


class ShakingTower(MovingPart):
    """The cage of a Tower Shaker. It does not turn: all of it goes round on a small circle, like a hand that shakes a dish."""

    def __init__(self, name, size, glb, motion, model=None):
        super().__init__(name, size, glb, motion, model)
        self.radius, self.shaking = float(motion["radius"]), False

    def turn_to(self, degrees: float) -> None:
        """Where on the circle the tower is now. Any angle is allowed."""
        self.shaking = True
        self.set_value(degrees)

    def stop(self) -> None:
        """Back to the middle. Only there the shovel fits in."""
        self.shaking = False
        self.set_value(0)

    def move_to(self, fraction: float) -> None:
        self.turn_to(self.start + fraction * (self.end - self.start))

    def _place(self) -> None:
        angle, r = math.radians(self.value), self.radius if self.shaking else 0
        self.location = self._home + Coordinate(r * math.cos(angle), r * math.sin(angle), 0)


class Cytomat(Machine):
    """What both incubators have in common. People open the door at y = 0; the robot comes to the station behind y = 511."""

    ABOVE, BELOW = 3.0, 4.0         # mm: how far the shovel lifts a plate off its place, and how deep it goes in under it (estimate)

    def __init__(self, name: str, folder: pathlib.Path):
        super().__init__(name, folder, category="incubator")
        numbers = values(self.spec)
        self.door: Door = self.parts["door"]
        self.glass_door: TurningPart = self.parts["glass_door"]
        self.gate: SlidingPart = self.parts["gate"]
        self.handler: SlidingPart = self.parts["handler"]
        self.lift: SlidingPart = self.parts["lift"]
        self.arm: TurningPart = self.parts["arm"]
        self.shovel: SlidingPart = self.parts["shovel"]
        self.station, self.shovel_plate = self.nests["station"], self.nests["shovel_plate"]
        self.towers: Dict[int, ShakingTower] = {k: self.parts[f"tower_{k}"] for k in (1, 2) if f"tower_{k}" in self.parts}
        self.levels = sum(n.startswith("slot_") for n in self.nests) // 2
        self._tower_x: Tuple[float, float] = tuple(numbers["tower centres x"])
        self._heights = {entry["name"]: entry["at"][2] for entry in self.spec["hand_over"]}
        # the hose hangs between two elbows, one on the cabinet and one on the door
        up, low = numbers["hose upper elbow y, z"], numbers["hose lower elbow y, z"]
        x = numbers["hose outer x"] - 15
        self._hose_top = Coordinate(x, (up[0] + up[1]) / 2, up[2] + 16)
        self._hose_low = Coordinate(x, (low[0] + low[1]) / 2 + 0.5, low[3] - 12)
        self.door.moved = self._lean_hose
        self._lean_hose(self.door.value)

    def _make(self, folder, entry, motion, corner):
        full, model = f"{self.name}_{entry['name']}", f"{self.spec['name']} {entry['name']}"
        if entry["name"] == "door":
            return Door(full, entry["size"], folder / entry["glb"], motion, Coordinate(*motion["pivot"]) - corner, model)
        if motion is not None and motion["kind"] == "orbit":
            return ShakingTower(full, entry["size"], folder / entry["glb"], motion, model)
        return super()._make(folder, entry, motion, corner)

    def _lean_hose(self, degrees: float) -> None:
        """Turn the hose, which is drawn hanging straight down, so that it points from its upper to its lower elbow."""
        px, py, _ = self.door.motion["pivot"]
        a = math.radians(degrees)
        dx, dy = self._hose_low.x - px, self._hose_low.y - py
        end = (px + dx * math.cos(a) - dy * math.sin(a), py + dx * math.sin(a) + dy * math.cos(a), self._hose_low.z)
        way = [e - t for e, t in zip(end, (self._hose_top.x, self._hose_top.y, self._hose_top.z))]
        long = math.sqrt(sum(w * w for w in way))
        lean_x = math.degrees(math.asin(way[1] / long))
        lean_y = math.degrees(math.atan2(-way[0], -way[2]))
        hose = self.parts["door_hose"]
        hose.rotate_to(x=lean_x, y=lean_y, z=0)
        turned = hose.rotation.get_rotation_matrix()
        hold = (hose.get_size_x() / 2, hose.get_size_y() / 2, hose.get_size_z())       # the upper end, in the frame of the hose
        hose.location = self._hose_top - Coordinate(*(sum(turned[i][k] * hold[k] for k in range(3)) for i in range(3)))

    # ------------------------------------------------------------------------------------------------ places
    def slot(self, tower: int, level: int) -> PlateNest:
        """The place for a plate. Tower 1 is the left one seen from the people's door; level 1 is the lowest."""
        if tower not in (1, 2) or not 1 <= level <= self.levels:
            raise ValueError(f"{self.name} has tower 1 and 2 with levels 1 to {self.levels}, not tower {tower!r}, level {level!r}")
        return self.nests[f"slot_{(tower - 1) * self.levels + level}"]

    # ------------------------------------------------------------------------------------------------ transport
    def _to(self, part: str, value: float, state: Dict[str, float]) -> List[Step]:
        """A move, with its share of the time the whole way takes. Nothing if the part already stands there."""
        moving: MovingPart = self.parts[part]
        way = abs(value - state[part])
        state[part] = value
        return [Step(part, value, way / abs(moving.end - moving.start) * moving.motion["seconds"])] if way > 1e-6 else []

    def _transport(self, first: PlateNest, last: PlateNest, tower: int, level: int) -> List[Step]:
        state = {n: self.parts[n].value for n in ("gate", "handler", "lift", "arm", "shovel")}
        at_gate = self.handler.end
        slot_height, seat = self._heights[f"slot_{(tower - 1) * self.levels + level}"], self._heights["station"]
        steps = self._to("shovel", 0, state)

        def go(part, value):
            steps.extend(self._to(part, value, state))

        def visit(nest, height, take):
            """In under the plate and up, or in above the place and down."""
            go("lift", height - self.BELOW if take else height + self.ABOVE)
            go("shovel", self.shovel.end)
            if take:
                go("lift", height)
                steps.append(Step("plate", source=nest, target=self.shovel_plate))
                go("lift", height + self.ABOVE)
            else:
                go("lift", height)
                steps.append(Step("plate", source=self.shovel_plate, target=nest))
                go("lift", height - self.BELOW)
            go("shovel", 0)

        def at_station(take):
            go("handler", at_gate)                  # only in front of the gate is there room to turn, and only with the gate open
            go("lift", seat - self.BELOW if take else seat + 8)
            go("gate", self.gate.end)
            go("arm", 0)
            visit(self.station, seat, take)
            go("lift", seat + 8)
            go("arm", 180)
            go("gate", 0)

        def at_tower(take):
            if state["arm"] != 180:
                go("handler", at_gate)
                go("arm", 180)
            go("handler", self._tower_x[tower - 1])
            visit(first if take else last, slot_height, take)
        if first is self.station:
            at_station(True)
            at_tower(False)
        else:
            at_tower(True)
            at_station(False)
        go("handler", at_gate)
        go("lift", 300)
        go("arm", 90)
        return steps

    def fetch(self, tower: int, level: int) -> List[Step]:
        """All moves that bring a plate from its slot to the station, in the order seen in the maker's video."""
        return self._transport(self.slot(tower, level), self.station, tower, level)

    def store(self, tower: int, level: int) -> List[Step]:
        """All moves that bring a plate from the station to a slot."""
        return self._transport(self.station, self.slot(tower, level), tower, level)

    @staticmethod
    def pass_plate(step: Step) -> None:
        """Carry out a step whose part is "plate": the plate changes its carrier. It stays where it is and keeps its direction."""
        if step.source is None or step.target is None or step.source.resource is None:
            raise ValueError("there is no plate to pass on")
        plate = step.source.resource
        step.source.unassign_child_resource(plate)
        step.target.assign_child_resource(plate)


class CytomatC450(Cytomat):
    """Cytomat 2 C450-LiN, 4 to 50 °C, with two Tower Shakers: 2 x 16 slots of 23 mm for plates up to 18 mm."""

    def __init__(self, name: str = "cytomat_c450"):
        super().__init__(name, FOLDER)


class CytomatC425(Cytomat):
    """Cytomat 2 C425-LiN, 4 to 25 °C, with two plain stackers: 2 x 21 slots of 23 mm. The maker sells no Tower Shaker for it."""

    def __init__(self, name: str = "cytomat_c425"):
        super().__init__(name, FOLDER / "c425")


class Thermostat(Machine):
    """The cooling thermostat that stands beside the C425-LiN and is joined to it by two hoses of 2 m."""

    def __init__(self, name: str = "cytomat_thermostat"):
        super().__init__(name, FOLDER / "thermostat", category="thermostat")
