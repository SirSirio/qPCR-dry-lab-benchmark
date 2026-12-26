"""The automated incubators Thermo Scientific Cytomat 2 C450-LiN (warm) and C425-LiN (cold) as PyLabRobot resources.

    machine = CytomatC450("incubator")
    machine.station                         # the ResourceHolder behind the machine, where a robot puts or takes a plate
    machine.slot(1, 16)                     # tower 1 (left, seen from the door), level 16 from below
    machine.door.open_to(1); machine.glass_door.open_to(1)      # people's side
    machine.gate.open_to(1)                 # the small gate over the station
    machine.towers[1].turn_to(90)           # one moment of the shaking; machine.towers[1].stop() = standing still

One whole transport as a film. You own the clock:

    way = machine.fetch(1, 16)              # or machine.store(1, 16)
    way.show(3.2)                           # everything stands where it is 3.2 s after the start; call it with growing times
    way.show(way.seconds)                   # the end

`way` is also a list of all its steps, for whoever wants to move the parts one by one. Nothing here takes time or checks rules.
"""

import math
import pathlib
from typing import Callable, Dict, List, NamedTuple, Optional, Tuple

from pylabrobot.resources import Coordinate

from ..common.parts import Machine, MovingPart, PlateNest, SlidingPart, TurningPart, values

FOLDER = pathlib.Path(__file__).resolve().parent


class Step(NamedTuple):
    """A part moves from `origin` to `value` (mm or degrees); or, if `part` is "plate", a plate changes its carrier."""
    part: str
    value: float = 0
    seconds: float = 0
    start: float = 0                        # seconds after the start of the transport; two steps may overlap
    origin: float = 0
    source: Optional[PlateNest] = None
    target: Optional[PlateNest] = None


class Transport(List[Step]):
    """All steps of one transport, in the order in which they begin. One after the other they work too, it only takes longer."""

    def __init__(self, machine: "Cytomat"):
        super().__init__()
        self.machine, self._passed = machine, set()

    @property
    def seconds(self) -> float:
        return max((step.start + step.seconds for step in self), default=0.0)

    def show(self, time: float) -> None:
        """Put everything where it is at this time. The times must grow: a plate that was put down is not picked up again."""
        for number, step in enumerate(self):
            if time < step.start - 1e-9:
                continue
            if step.part != "plate":
                done = 1.0 if step.seconds <= 0 else min(1.0, (time - step.start) / step.seconds)
                self.machine.parts[step.part].set_value(step.origin + (step.value - step.origin) * done)
            elif number not in self._passed:
                self._passed.add(number)
                self.machine.pass_plate(step)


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

    def _read_place(self) -> None:
        away = self.location - self._home
        self.shaking = math.hypot(away.x, away.y) > self.radius / 2
        self._value = round(math.degrees(math.atan2(away.y, away.x)) % 360, 6) if self.shaking else 0.0


class Cytomat(Machine):
    """What both incubators have in common. People open the door at y = 0; the robot comes to the station behind y = 511."""

    # mm, all estimates. Between two plates of 18 mm in a tower are 5 mm: the shovel, 2 mm thick, must find room there.
    BELOW = 2.4                     # the shovel comes in this far under the seat of the plate
    LIFT_IN_TOWER = 2.5             # and lifts it this far; the next shelf is close above
    LIFT_AT_STATION = 5.0           # here it must clear the corners of the station, which stand 3 mm higher than the seat
    TURN_HEIGHT = 222.0             # below 220 the arm would touch the sill of the gate when it turns to the station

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
        return self.nests[f"slot_{self.slot_number(tower, level)}"]

    def slot_number(self, tower: int, level: int) -> int:
        """The number the real machine and PyLabRobot's driver use: tower 1 from below, then tower 2 from below.

        Tower 2 begins at 17 in the C450 (16 levels) and at 22 in the C425 (21 levels). So the same number is another place there.
        """
        if tower not in (1, 2) or not 1 <= level <= self.levels:
            raise ValueError(f"{self.name} has tower 1 and 2 with levels 1 to {self.levels}, not tower {tower!r}, level {level!r}")
        return (tower - 1) * self.levels + level

    def tower_and_level(self, number: int) -> Tuple[int, int]:
        """The way back: slot number -> (tower, level)."""
        if not 1 <= number <= 2 * self.levels:
            raise ValueError(f"{self.name} has the slots 1 to {2 * self.levels}, not {number!r}")
        tower, level = divmod(number - 1, self.levels)
        return tower + 1, level + 1

    # ------------------------------------------------------------------------------------------------ transport
    def _transport(self, first: PlateNest, last: PlateNest, tower: int, level: int) -> Transport:
        """The way of a plate, in the order seen in the maker's video. `clock` is when the next step begins."""
        way, clock = Transport(self), 0.0
        state = {name: self.parts[name].value for name in ("gate", "handler", "lift", "arm", "shovel")}
        numbers = values(self.spec)
        grip_time, short_lift = numbers["time to take or put down a plate"], numbers["time of a short lift"]
        at_gate, out = self.handler.end, self.shovel.end
        number, seat = self.slot_number(tower, level), self._heights["station"]

        def go(part: str, value: float, seconds: Optional[float] = None, start: Optional[float] = None) -> float:
            """One move; its time is its share of the whole way. Returns when it is finished."""
            nonlocal clock
            moving: MovingPart = self.parts[part]
            far = abs(value - state[part])
            if far < 1e-6:
                return clock
            if seconds is None:
                seconds = far / abs(moving.end - moving.start) * moving.motion["seconds"]
                if part == "lift":
                    seconds = max(seconds, short_lift)
            begin = clock if start is None else start
            way.append(Step(part, value, seconds, begin, state[part]))
            state[part] = value
            clock = max(clock, begin + seconds)
            return begin + seconds

        def take(nest: PlateNest, height: float, up: float) -> None:
            """In under the plate, slowly up, and back with it."""
            go("lift", height - self.BELOW)
            go("shovel", out)
            whole = self.BELOW + up
            go("lift", height, grip_time * self.BELOW / whole)
            way.append(Step("plate", start=clock, source=nest, target=self.shovel_plate))
            go("lift", height + up, grip_time * up / whole)
            go("shovel", 0)

        def put(nest: PlateNest, height: float, up: float) -> None:
            """In above the place, slowly down, and back without the plate."""
            go("lift", height + up)
            go("shovel", out)
            whole = self.BELOW + up
            go("lift", height, grip_time * up / whole)
            way.append(Step("plate", start=clock, source=self.shovel_plate, target=nest))
            go("lift", height - self.BELOW, grip_time * self.BELOW / whole)
            go("shovel", 0)

        def rest() -> None:
            """From wherever the parts were left: shovel in, arm to the towers, column in front of the gate."""
            go("shovel", 0)
            if state["arm"] != 180:
                go("handler", at_gate)
                go("lift", self.TURN_HEIGHT)
                if state["arm"] < 90:
                    go("gate", self.gate.end)
                go("arm", 180)

        rest()
        if first is self.station:
            go("handler", at_gate)
            go("lift", self.TURN_HEIGHT)
            go("gate", self.gate.end)
            go("arm", 0)
            take(first, seat, self.LIFT_AT_STATION)
            go("lift", self.TURN_HEIGHT)
            go("arm", 180)
            begin = clock
            go("gate", 0)                                       # closes while the column drives away
            clock = go("handler", self._tower_x[tower - 1], start=begin)
            put(last, self._heights[f"slot_{number}"], self.LIFT_IN_TOWER)
            go("lift", self.TURN_HEIGHT)
            go("handler", at_gate)
        else:
            go("handler", self._tower_x[tower - 1])
            take(first, self._heights[f"slot_{number}"], self.LIFT_IN_TOWER)
            go("lift", self.TURN_HEIGHT)                        # first down, then to the side
            begin = clock
            go("handler", at_gate)
            go("gate", self.gate.end, start=begin + 0.2)        # opens while the column still drives
            go("arm", 0)
            put(last, seat, self.LIFT_AT_STATION)
            go("lift", self.TURN_HEIGHT)
            go("arm", 180)
            go("gate", 0)
        return way

    def fetch(self, tower: int, level: int) -> Transport:
        """All moves that bring a plate from its slot to the station."""
        return self._transport(self.slot(tower, level), self.station, tower, level)

    def store(self, tower: int, level: int) -> Transport:
        """All moves that bring a plate from the station to a slot. The video shows only its first half; the rest is `fetch` backwards."""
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
    """Cytomat 2 C425-LiN, 4 to 25 °C, here with two plain stackers: 2 x 21 slots of 23 mm.

    Thermo's order lists offer the Tower Shaker for the C450 and C470 only; its brochure of 2025 marks the C425 as able too.
    """

    def __init__(self, name: str = "cytomat_c425"):
        super().__init__(name, FOLDER / "c425")


class Thermostat(Machine):
    """The cooling thermostat that stands beside the C425-LiN and is joined to it by two hoses of 2 m."""

    def __init__(self, name: str = "cytomat_thermostat"):
        super().__init__(name, FOLDER / "thermostat", category="thermostat")
