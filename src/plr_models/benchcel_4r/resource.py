"""The plate stacker Agilent BenchCel 4R as PyLabRobot resources, with its 3D models.

    machine = BenchCel4R("stacker")
    machine.stacks[1].assign_child_resource(plate)        # slides in from below, like the real one
    machine.go_to_stack(1); machine.hold()                # arms up to the lowest plate of stack 1
    machine.gripper_place.assign_child_resource(plate)    # now the plate travels with the robot
    machine.set_axes(**machine.axes_for_place(x=-140, seat=200))      # to a place on the left, 200 mm above the table

The axes have the names, zero points and limits of the real machine and of PyLabRobot's driver (`agilent.benchcel`):
x from the middle, z from the lowest place, theta from straight up with plus to the left, gripper in its own units.

Nothing here takes time or looks for collisions: that is the business of who calls it.
"""

import math
import pathlib
from typing import Dict, Optional

from pylabrobot.resources import Coordinate, Resource, ResourceStack

from ..common.parts import NOTHING, PLATE_LONG, PLATE_SHORT, Machine, SlidingPart, TurningPart, mesh, values

FOLDER = pathlib.Path(__file__).resolve().parent
SIDES = ("left", "right")


def _turned_about(home: Coordinate, pivot: Coordinate, degrees: float) -> Coordinate:
    """Where the corner of a part goes when the part turns about the y axis through `pivot` (in its own frame)."""
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return home + pivot - Coordinate(c * pivot.x + s * pivot.z, pivot.y, -s * pivot.x + c * pivot.z)


class Finger(SlidingPart):
    """One of the two orange fingers. It slides to the plate and stays level, whatever the arms do (two belts in each arm)."""

    joint = Coordinate.zero()       # the joint at the end of the arm, in the frame of the arms
    level = 0.0                     # degrees the finger is turned back against the arms

    def _place(self) -> None:
        super()._place()
        self.rotate_to(y=self.level % 360)
        self.location = _turned_about(self.location, self.joint - self.location, self.level)


class Arms(TurningPart):
    """Both arms, one in front of the plate and one behind it. What hangs at their end is turned back by the same angle."""

    def _place(self) -> None:
        super()._place()
        for child in self.children:
            if isinstance(child, Finger):
                child.level = self._value
                child._place()
            elif child is getattr(self, "nest", None):
                child.rotate_to(y=self._value % 360)
                child.location = _turned_about(self.nest_home, self.joint - self.nest_home, self._value)


class RackStack(ResourceStack):
    """The plates in one rack. The lowest plate is the one the robot can reach: last in, first out, from below.

    `children[-1]` is that lowest plate, as in PyLabRobot's stack, but here a new plate lifts all others.
    """

    def __init__(self, name: str, room: float):
        super().__init__(name, "z")
        self.room = room                                    # mm of plates that the maker allows in one rack
        self.mesh = mesh(NOTHING)

    @property
    def lowest(self) -> Optional[Resource]:
        return self.children[-1] if self.children else None

    def assign_child_resource(self, resource: Resource, location: Optional[Coordinate] = None, reassign: bool = True):
        if location is None:
            above = self.children[-1] if self.children else None
            lift = 0.0 if above is None else self._actual_resource_height(resource) - self._nesting_overlap(above, resource)
            if self.get_size_z() + self._actual_resource_height(resource) > self.room + 1e-6:
                raise ValueError(f"{self.name} is full: {len(self.children)} plates")
            for plate in self.children:
                plate.location += Coordinate(0, 0, lift)
            location = Coordinate((PLATE_LONG - resource.get_size_x()) / 2, (PLATE_SHORT - resource.get_size_y()) / 2, 0)
        Resource.assign_child_resource(self, resource, location=location, reassign=reassign)

    def unassign_child_resource(self, resource: Resource):
        super().unassign_child_resource(resource)           # refuses every plate but the lowest
        if self.children:
            drop = self.children[-1].location.z
            for plate in self.children:
                plate.location -= Coordinate(0, 0, drop)


class BenchCel4R(Machine):
    """The front is the side y = 0. The robot hands plates over to the left and to the right of the machine.

    There is no fixed hand-over place: it is a point outside that somebody teaches. `axes_for_place` says whether the arms
    reach it, and how. Stacks, racks, clamps, shelves and lamps are counted 1 to 4 from the left, as on the machine.
    """

    def __init__(self, name: str = "benchcel"):
        super().__init__(name, FOLDER, category="stacker")
        self.numbers: dict = values(self.spec)
        self.carriage: SlidingPart = self.parts["carriage"]
        self.head: SlidingPart = self.parts["head"]
        self.arms: Arms = self.parts["arms"]
        self.fingers = (self.parts["finger_front"], self.parts["finger_back"])
        self.gripper_place = self.nests["in_gripper"]
        count = range(1, 5)
        self.racks = {n: self.parts[f"rack_{n}"] for n in count}
        self.clamps = {n: [self.parts[f"clamp_{n}_{side}"] for side in SIDES] for n in count}
        self.shelves = {n: [self.parts[f"shelf_{n}_{side}"] for side in SIDES] for n in count}
        self.lamps = {n: self.parts[f"lamp_{n}"] for n in count}

        n = self.numbers
        self.middle, self.line, self.arm_length = n["width"] / 2, n["centre line from front"], n["arm tip joint from pivot"]
        self.grip_drop = n["robot grip above plate underside"]
        pivot = Coordinate(self.middle, self.line, n["arm pivot height"])
        corner = Coordinate(*next(p["at"] for p in self.spec["parts"] if p["name"] == "arms"))
        joint = pivot + Coordinate(0, 0, self.arm_length) - corner
        self.arms.joint, self.arms.nest, self.arms.nest_home = joint, self.gripper_place, self.gripper_place.location
        for finger in self.fingers:
            finger.joint = joint
        self.plate_height = self.spec["hand_over"][0]["at"][2]      # underside of a held plate, arms up, z = 0

        seat, room = n["rack seat height"], n["plates per rack"] * n["plate height behind that number"]
        self.stacks: Dict[int, RackStack] = {}
        for i in count:
            stack = RackStack(f"{name}_stack_{i}", room)
            rack_corner = Coordinate(*next(p["at"] for p in self.spec["parts"] if p["name"] == f"rack_{i}"))
            place = Coordinate(self.stack_x(i) - PLATE_LONG / 2, self.line - PLATE_SHORT / 2, seat)
            self.racks[i].assign_child_resource(stack, location=place - rack_corner)
            self.stacks[i] = stack
        self.open_gripper()

    def _make(self, folder: pathlib.Path, entry: dict, motion: Optional[dict], corner: Coordinate) -> Resource:
        part = super()._make(folder, entry, motion, corner)
        # The shared Machine builds plain sliding and turning parts. Arms and fingers are the same, plus "stay level".
        if entry["name"] == "arms":
            part.__class__ = Arms
        elif entry["name"].startswith("finger"):
            part.__class__ = Finger
        return part

    # ---------------------------------------------------------------------------------------------- where things are
    def stack_x(self, number: int) -> float:
        """Middle of stack 1 to 4, in mm from the left side of the machine."""
        if number not in (1, 2, 3, 4):
            raise ValueError(f"the BenchCel 4R has the stacks 1 to 4, not {number!r}")
        return self.middle + self.numbers["stack pitch"] * (number - 2.5)

    @property
    def axes(self) -> Dict[str, float]:
        """Where the robot stands, with the names of PyLabRobot's driver."""
        low = self.numbers["gripper limits"][0]
        return {"x": self.carriage.value, "z": self.head.value, "theta": self.arms.value, "gripper": low + 2 * self.fingers[0].value}

    # ---------------------------------------------------------------------------------------------- the robot
    def set_axes(self, x: Optional[float] = None, z: Optional[float] = None, theta: Optional[float] = None,
                 gripper: Optional[float] = None) -> None:
        """Put the robot there. What is left out stays. Refuses what is beyond the limits of the real machine, before anything moves."""
        low = self.numbers["gripper limits"][0]
        wanted = [(self.carriage, x), (self.head, z), (self.arms, theta)]
        wanted += [(finger, None if gripper is None else (gripper - low) / 2) for finger in self.fingers]
        for part, value in wanted:
            if value is not None:
                before = part.value
                part.set_value(value)                       # raises when it is too far
                part.set_value(before)
        for part, value in wanted:
            if value is not None:
                part.set_value(value)

    def open_gripper(self) -> None:
        self.set_axes(gripper=self.numbers["gripper limits"][0])

    def hold(self, width: float = PLATE_SHORT) -> None:
        """Close the fingers until the pins touch a plate of this width (front to back)."""
        self.set_axes(gripper=self.numbers["gripper limits"][0] + self.numbers["pin gap when open"] - width)

    def axes_for_stack(self, number: int) -> Dict[str, float]:
        """Arms straight up, at the lowest plate of a rack."""
        return {"x": self.stack_x(number) - self.middle, "z": self.numbers["rack seat height"] - self.plate_height, "theta": 0.0}

    def go_to_stack(self, number: int) -> None:
        self.set_axes(**self.axes_for_stack(number))

    def axes_for_place(self, x: float, seat: float) -> Dict[str, float]:
        """x, z and theta to put a plate at a place beside the machine.

        x = middle of the plate, seat = height of its underside, both in mm in the frame of the machine. The middle of the
        plate must be on the line `self.line` behind the front. Level arms are taken when they reach, otherwise the arms
        point down or up as little as possible. ValueError when the place is out of reach.
        """
        left = x < self.middle
        low, high = self.numbers["z limits"]
        level = self.plate_height - self.arm_length         # height of the plate with level arms and z = 0
        z = min(max(seat - level, low), high)
        rise = (seat - level - z) / self.arm_length         # what the angle has to give
        if abs(rise) > 1:
            raise ValueError(f"a seat {seat:g} mm high is out of reach")
        theta = math.degrees(math.acos(rise))
        reach = self.arm_length * math.sin(math.radians(theta))
        carriage = x - self.middle + (reach if left else -reach)
        if abs(carriage) > self.numbers["x limit"] + 1e-6 or theta > self.numbers["theta limit"] + 1e-6:
            raise ValueError(f"a plate at x = {x:g}, {seat:g} mm high, is out of reach: the carriage would have to go to {carriage:.1f}, "
                             f"the arms to {theta:.0f} degrees")
        return {"x": carriage, "z": z, "theta": theta if left else -theta}

    # ---------------------------------------------------------------------------------------------- the stacks
    def open_clamps(self, number: int, fraction: float = 1.0) -> None:
        """Bend the two grip tabs of a rack outwards: 0 = they hold the lowest plate, 1 = open."""
        for clamp in self.clamps[number]:
            clamp.open_to(fraction)

    def extend_shelves(self, number: int, fraction: float = 1.0) -> None:
        """Push the two shelves under the stack: 0 = pulled back, 1 = under the plates."""
        for shelf in self.shelves[number]:
            shelf.open_to(fraction)

    def take_rack(self, number: int) -> Resource:
        """Lift a rack with its plates off the machine. Give it to `put_rack` to put it back."""
        rack = self.racks[number]
        if rack.parent is self:
            self.unassign_child_resource(rack)
        return rack

    def put_rack(self, number: int) -> None:
        rack = self.racks[number]
        place = next(p["at"] for p in self.spec["parts"] if p["name"] == f"rack_{number}")
        if rack.parent is not self:
            self.assign_child_resource(rack, location=Coordinate(*place))

    def show(self, number: int, colour: Optional[str]) -> None:
        """The ring around the rack button: green = plates unloaded, blue = loaded, red = clamps open without a rack, None = off."""
        self.lamps[number].show(colour)

