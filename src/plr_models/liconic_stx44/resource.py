"""The automated plate freezer Liconic StoreX STX44-DF as PyLabRobot resources, with its 3D models.

    freezer = LiconicSTX44("freezer")
    freezer.gate.open_to(1)                     # the steel gate at the back goes down
    freezer.face("gate")                        # the handler turns to the gate, past the right side
    freezer.lift_to_transfer(above=False)       # its shovel stands just under a plate on the transfer station
    freezer.push_shovel(1)                      # 0 = drawn in, 1 = out; the crank moves with it
    freezer.lift_to_transfer(above=True)        # 12 mm up: the shovel has the plate
    freezer.push_shovel(0); freezer.face("left"); freezer.gate.open_to(0)
    freezer.lift_to_slot(7, above=True); freezer.push_shovel(1); freezer.lift_to_slot(7, above=False)

    freezer.transfer                            # the place where a robot puts a plate and takes it
    freezer.on_shovel                           # a plate here travels with the handler
    freezer.slots[1] ... freezer.slots[44]      # 1 to 22: left stacker from below, 23 to 44: right stacker

There is no carousel: two standing stackers, and one handler that lifts, turns and pushes. Nothing here takes time or
checks rules: that the gate is open while the handler turns to it is the business of who calls it.
"""

import math
import pathlib
from typing import Dict

from ..common.parts import Machine, PlateNest, SlidingPart, TurningPart, values

FOLDER = pathlib.Path(__file__).resolve().parent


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
        self.crank: TurningPart = self.parts["crank"]
        self.transfer: PlateNest = self.nests["transfer"]
        self.on_shovel: PlateNest = self.nests["on_shovel"]
        self._numbers = values(self.spec)
        self.levels: int = self._numbers["levels"]
        self.slots: Dict[int, PlateNest] = {n: self.nests[f"slot_{n}"] for n in range(1, 2 * self.levels + 1)}
        angle = self._numbers["stacker angle"]
        self.headings = {"left": self.turntable.start, "right": self.turntable.start + 2 * angle, "gate": self.turntable.end}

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
        """Turn the crank by this part of its way (0 to 1). Its pin takes the shovel along, slower near the end."""
        self.crank.move_to(fraction)
        start, arm = self._numbers["crank start angle"], self._numbers["crank arm"]
        begin, now = (math.sin(math.radians(a)) for a in (start, start + self.crank.value))
        self.shovel.slide_to(min(arm * (now - begin), self.shovel.end))
