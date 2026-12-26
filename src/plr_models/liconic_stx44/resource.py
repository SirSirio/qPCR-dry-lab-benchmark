"""The automated plate freezer Liconic StoreX STX44-DF as PyLabRobot resources, with its 3D models.

    freezer = LiconicSTX44("freezer")
    freezer.transfer                            # the place behind the machine where a robot puts a plate and takes it
    freezer.slots[1] ... freezer.slots[44]      # 1 to 22: left stacker from below, 23 to 44: right stacker
    freezer.slot(2, 5)                          # the same place as PyLabRobot's Liconic driver counts: cassette 2, position 5

One whole transport, in small steps of your own clock:

    for step in freezer.store(7):               # or freezer.fetch(7)
        move freezer.parts[step.part] from its .value to step.value within step.seconds, or call freezer.pass_plate(step)

By hand:

    freezer.gate.open_to(1)                     # the steel gate at the back goes down
    freezer.face("gate")                        # the handler turns to the gate, past the right side
    freezer.lift_to_transfer(above=False)       # its shovel stands 3 mm under a plate on the transfer station
    freezer.push_shovel(1)                      # 0 = drawn in, 1 = out: the crank turns and takes the shovel along
    freezer.on_shovel                           # a plate here travels with the handler

The outside is the design of 2026, the handler was measured in the maker's film of the 2010 design (see NOTES.md).
There is no carousel: two standing stackers, and one handler that lifts, turns and pushes. Nothing here takes time or
checks rules: that the gate is open while the handler turns to it is the business of who calls it; `store` and `fetch` do it.
A gripper reaches a plate on `transfer` only at its long sides: the inner short side stands 3 mm before the cover.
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


class Crank(TurningPart):
    """The arm that pushes the shovel. Its pin stands in a slot of the shovel, so the shovel always goes along."""

    moved: Optional[Callable[[float], None]] = None

    def _place(self) -> None:
        super()._place()
        if self.moved:
            self.moved(self.value)


class LiconicSTX44(Machine):
    """The front with the people's door is the side y = 0. A robot works at the back."""

    def __init__(self, name: str = "liconic_stx44"):
        super().__init__(name, FOLDER, category="freezer")
        self.door: TurningPart = self.parts["door"]
        self.glass_door: TurningPart = self.parts["glass_door"]     # stands behind the door: open the door wide first
        self.gate: SlidingPart = self.parts["gate"]
        self.lift: SlidingPart = self.parts["lift"]
        self.turntable: TurningPart = self.parts["turntable"]
        self.shovel: SlidingPart = self.parts["shovel"]
        self.crank: Crank = self.parts["crank"]
        self.transfer: PlateNest = self.nests["transfer"]
        self.on_shovel: PlateNest = self.nests["on_shovel"]
        self._numbers = values(self.spec)
        self.levels: int = self._numbers["levels"]
        self.slots: Dict[int, PlateNest] = {n: self.nests[f"slot_{n}"] for n in range(1, 2 * self.levels + 1)}
        angle = self._numbers["stacker angle"]
        self.headings = {"left": self.turntable.start, "right": self.turntable.start + 2 * angle, "gate": self.turntable.end}
        self.crank.moved = self._take_shovel_along
        self._take_shovel_along(self.crank.value)

    def _make(self, folder, entry, motion, corner):
        if entry["name"] != "crank":
            return super()._make(folder, entry, motion, corner)
        return Crank(f"{self.name}_crank", entry["size"], folder / entry["glb"], motion, Coordinate(*motion["pivot"]) - corner, f"{self.spec['name']} crank")

    def _take_shovel_along(self, degrees: float) -> None:
        start, arm = self._numbers["crank start angle"], self._numbers["crank arm"]
        begin, now = (math.sin(math.radians(a)) for a in (start, start + degrees))
        self.shovel.slide_to(min(max(arm * (now - begin), 0), self.shovel.end))

    # ------------------------------------------------------------------------------------------------ places
    def slot(self, cassette: int, position: int) -> PlateNest:
        """The place as the Liconic driver counts: cassette 1 = left, 2 = right, position 1 = the lowest of 22."""
        return self.slots[self.number(cassette, position)]

    def number(self, cassette: int, position: int) -> int:
        """Cassette and position -> slot number 1 to 44."""
        if cassette not in (1, 2) or position not in range(1, self.levels + 1):
            raise ValueError(f"the freezer has cassette 1 and 2 with positions 1 to {self.levels}, not cassette {cassette!r}, position {position!r}")
        return (cassette - 1) * self.levels + position

    def cassette_and_position(self, slot: int) -> Tuple[int, int]:
        """Slot number 1 to 44 -> cassette and position."""
        return (1 if self.stacker_of(slot) == "left" else 2), (slot - 1) % self.levels + 1

    def stacker_of(self, slot: int) -> str:
        """In which stacker a slot is: "left" or "right", as seen from the people's door."""
        if slot not in self.slots:
            raise ValueError(f"the freezer has slots 1 to {len(self.slots)}, not {slot!r}")
        return "left" if slot <= self.levels else "right"

    def face(self, where: str) -> None:
        """Turn the handler to the "left" or "right" stacker or to the "gate"."""
        if where not in self.headings:
            raise ValueError(f"the handler looks to {', '.join(self.headings)}, not to {where!r}")
        self.turntable.turn_to(self.headings[where])

    def height_at_transfer(self, above: bool) -> float:
        """Height of the lift with the shovel just under a plate on the transfer station, or after lifting it off."""
        low = self._numbers["transfer height"] - self._numbers["shovel under the plate"]
        return low + (self._numbers["get and put movement"] if above else 0)

    def height_at_slot(self, slot: int, above: bool) -> float:
        """The same for a slot: before the shovel takes the plate off the clips, or after."""
        self.stacker_of(slot)                                       # refuses a wrong number
        level = (slot - 1) % self.levels
        lift = self._numbers["pick and place movement"]
        seat = self._numbers["lowest level"] + level * self._numbers["level pitch"]
        return seat + (lift / 2 if above else -lift / 2)

    def lift_to_transfer(self, above: bool) -> None:
        self.lift.slide_to(self.height_at_transfer(above))

    def lift_to_slot(self, slot: int, above: bool) -> None:
        self.lift.slide_to(self.height_at_slot(slot, above))

    def push_shovel(self, fraction: float) -> None:
        """Turn the crank by this part of its way (0 to 1). The shovel goes along, slower near the end."""
        self.crank.move_to(fraction)

    # ------------------------------------------------------------------------------------------------ transport
    def _transport(self, slot: int, storing: bool) -> List[Step]:
        """All moves of one transport, starting from where the parts stand now. The order is that of the maker's film."""
        state = {name: self.parts[name].value for name in ("gate", "lift", "turntable", "crank")}
        stacker, nest, steps = self.stacker_of(slot), self.slots[slot], []
        ready, seat = self.height_at_transfer(above=False), {self.transfer: self._numbers["transfer height"]}
        seat[nest] = (self.height_at_slot(slot, above=False) + self.height_at_slot(slot, above=True)) / 2
        short_way, short_time = self._numbers["get and put movement"], self._numbers["short lift time"]

        def go(part: str, value: float) -> None:
            moving: MovingPart = self.parts[part]
            way, state[part] = abs(value - state[part]), value
            if way > 1e-6:
                seconds = way / abs(moving.end - moving.start) * moving.motion["seconds"]
                if part == "lift":              # a short lift is slow: it hardly gets going
                    seconds = max(seconds, short_time * min(way / short_way, 1))
                steps.append(Step(part, value, seconds))

        def exchange(place: PlateNest, below: float, above: float, take: bool) -> None:
            """Shovel in, lift or lower the plate, shovel out. The plate changes its carrier where both have the same height."""
            go("crank", self.crank.end)
            go("lift", seat[place])
            steps.append(Step("plate", source=place, target=self.on_shovel) if take else Step("plate", source=self.on_shovel, target=place))
            go("lift", above if take else below)
            go("crank", 0)

        def at_gate(take: bool) -> None:
            """Turning to the gate and back needs the open gate, and this height: tower and plate swing through the window."""
            low, high = self.height_at_transfer(False), self.height_at_transfer(True)
            go("lift", low if take else high)
            go("gate", self.gate.end)
            go("turntable", self.headings["gate"])
            exchange(self.transfer, low, high, take)
            go("turntable", self.headings[stacker])
            go("gate", 0)

        def at_slot(take: bool) -> None:
            low, high = self.height_at_slot(slot, False), self.height_at_slot(slot, True)
            go("turntable", self.headings[stacker])
            go("lift", low if take else high)
            exchange(nest, low, high, take)

        if state["turntable"] > self.headings["right"] + 1e-6:      # somebody left it at the gate
            go("crank", 0)
            go("lift", ready)
            go("gate", self.gate.end)
            go("turntable", self.headings["right"])
            go("gate", 0)
        go("crank", 0)
        for visit, take in ((at_gate, True), (at_slot, False)) if storing else ((at_slot, True), (at_gate, False)):
            visit(take)
        go("lift", ready)
        return steps

    def store(self, slot: int) -> List[Step]:
        """All moves that bring a plate from the transfer station into this slot (1 to 44)."""
        return self._transport(slot, storing=True)

    def fetch(self, slot: int) -> List[Step]:
        """All moves that bring the plate of this slot (1 to 44) to the transfer station."""
        return self._transport(slot, storing=False)

    @staticmethod
    def pass_plate(step: Step) -> None:
        """Carry out a step whose part is "plate": the plate changes its carrier. It stays where it is and keeps its direction."""
        if step.source is None or step.target is None or step.source.resource is None:
            raise ValueError("there is no plate to pass on")
        plate = step.source.resource
        step.target.check_can_drop_resource_here(plate)         # refuses before the plate has left its old place
        step.source.unassign_child_resource(plate)
        step.target.assign_child_resource(plate)
