"""The plate stacker Agilent BenchCel 4R as PyLabRobot resources, with its 3D models.

    machine = BenchCel4RModel("stacker")            # shield=False leaves out the clear safety shields
    machine.stacks[1].assign_child_resource(plate)  # slides in under the other plates, like in the real rack

Whole ways of a plate, as lists of steps: `downstack(n)` takes the lowest plate out of a stack, `place(x, seat, target)` puts it down beside
the machine, `pick(x, seat, source)` takes it from there, `upstack(n)` puts it back under a stack. Play them in small steps of your own clock:

    for wait in machine.play(machine.downstack(1) + machine.place(-140, 200, nest), every=0.05):
        await my_clock.sleep(wait)

or do it yourself: move `machine.parts[step.part]` from its .value to step.value within step.seconds, together with every (part, value) in
`step.together`; call `machine.pass_plate(step)` when step.part is "plate".

The axes have the names, zero points and limits of the real machine and of PyLabRobot's driver (`agilent.benchcel`): x from the middle, z from
the lowest place, theta from straight up with plus to the left, gripper in the units of the machine's screen (-1 open, 6.5 holds a plate).

Nothing here takes time or looks for collisions: that is the business of who calls it.
"""

import math
import pathlib
from typing import Dict, Iterable, Iterator, List, NamedTuple, Optional, Tuple

from pylabrobot.resources import Coordinate, Resource, ResourceStack

from ..common.parts import (NOTHING, PLATE_LONG, PLATE_SHORT, BuiltByMachine, Machine, MovingPart, PlateNest, SlidingPart, TurningPart, mesh,
                            values)

FOLDER = pathlib.Path(__file__).resolve().parent
SIDES = ("left", "right")
TRAVEL = 10.0           # z while the arms stand up and pass under the stacker heads: from 22 on they would touch them
LOWERED = 60.0          # degrees: from here on the arms are lower than the stacker heads at every z
APPROACH = 20.0         # mm above a place beside the machine; the maker's default (0 to 40)


class Step(NamedTuple):
    """One move: a part goes to a value (mm or degrees), others at the same time. Or a plate changes its carrier (`part` is then "plate")."""
    part: str
    value: float = 0
    seconds: float = 0
    source: Optional[Resource] = None
    target: Optional[Resource] = None
    together: Tuple[Tuple[str, float], ...] = ()


def _turned_about(home: Coordinate, pivot: Coordinate, degrees: float) -> Coordinate:
    """Where the corner of a part goes when the part turns about the y axis through `pivot` (in its own frame)."""
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return home + pivot - Coordinate(c * pivot.x + s * pivot.z, pivot.y, -s * pivot.x + c * pivot.z)


def _check_plate(resource: Resource, place: str) -> None:
    """The BenchCel takes standard plates, long side along x. It can not turn a plate."""
    turned = round(resource.rotation.z) % 180
    if turned or abs(resource.get_size_x() - PLATE_LONG) > 2 or abs(resource.get_size_y() - PLATE_SHORT) > 2:
        raise ValueError(f"{place} takes only plates of {PLATE_LONG:g} x {PLATE_SHORT:g} mm with the long side along x; {resource.name} is "
                         f"{resource.get_size_x():g} x {resource.get_size_y():g} mm, turned by {resource.rotation.z:g} degrees")


class LevelFinger(SlidingPart):
    """One of the two orange fingers. It slides to the plate and stays level, whatever the arms do (two belts in each arm)."""

    joint = Coordinate.zero()       # the joint at the end of the arm, in the frame of the arms
    level = 0.0                     # degrees the finger is turned back against the arms

    def _place(self) -> None:
        super()._place()
        straight = self.location
        self.rotate_to(y=self.level % 360)
        self.location = _turned_about(straight, self.joint - straight, self.level)

    def _read_place(self) -> None:
        self.level = (self.rotation.y + 180) % 360 - 180
        self._value = round(self.drawn_at + (self.location.y - self._home.y) * self.axis[1], 6)     # a turn about y leaves y alone


class GripperNest(PlateNest):
    """The place between the fingers."""

    def check_can_drop_resource_here(self, resource: Resource, *, reassign: bool = True) -> None:
        super().check_can_drop_resource_here(resource, reassign=reassign)
        _check_plate(resource, self.name)


class WiperArms(TurningPart):
    """Both arms, one in front of the plate and one behind it. What hangs at their end is turned back by the same angle."""

    joint = Coordinate.zero()
    nest: Optional[PlateNest] = None
    nest_home = Coordinate.zero()

    def _place(self) -> None:
        super()._place()
        for child in self.children:
            if isinstance(child, LevelFinger):
                child.level = self._value
                child._place()
        if self.nest is not None:
            self.nest.rotate_to(y=self._value % 360)
            self.nest.location = _turned_about(self.nest_home, self.joint - self.nest_home, self._value)


class RackStack(BuiltByMachine, ResourceStack):
    """The plates in one rack. `lowest` is the one the robot can reach: last in, first out, from below.

    `value` is the height of the whole stack: 0 = the lowest plate hangs in the clamps, -6.5 = it stands on the shelves. The stack moves as
    one piece. Take the lowest plate away by hand, and the others come down by one plate. In the steps of the robot they stay where they are.
    """

    LOW, HIGH = -80.0, 20.0

    def __init__(self, name: str, room: float):
        super().__init__(name, "z")
        self.room = room                                    # mm of plates that the maker allows in one rack
        self.home = Coordinate.zero()
        self.stay = False                                   # True while the robot takes the lowest plate out from under the others
        self.mesh = mesh(NOTHING)

    @property
    def lowest(self) -> Optional[Resource]:
        return self.children[-1] if self.children else None

    @property
    def value(self) -> float:
        """Height of the underside of the lowest plate over the place in the clamps, in mm."""
        return round(self.location.z - self.home.z + (self.lowest.location.z if self.lowest else 0), 6) if self.location else 0.0

    def set_value(self, mm: float) -> None:
        if not math.isfinite(mm) or not self.LOW <= mm <= self.HIGH:
            raise ValueError(f"{self.name} moves from {self.LOW:g} to {self.HIGH:g} mm, not to {mm:g}")
        self.location = self.home + Coordinate(0, 0, mm - (self.lowest.location.z if self.lowest else 0))

    lift_to = set_value

    def pitch(self, plate: Resource) -> float:
        """How much higher the stack gets when this plate slides in at the bottom."""
        if self.lowest is None:
            return self._actual_resource_height(plate)
        return self.pitch_between(self.lowest, plate)

    def pitch_between(self, upper: Resource, lower: Resource) -> float:
        return self._actual_resource_height(lower) - self._nesting_overlap(upper, lower)

    def assign_child_resource(self, resource: Resource, location: Optional[Coordinate] = None, reassign: bool = True):
        """A new plate comes in at the bottom. It takes the height of the plate that was the lowest; the stack goes up by one plate."""
        if location is None:                                # with a location: loading of saved data
            _check_plate(resource, self.name)
            if self.get_size_z() + self.pitch(resource) > self.room + 1e-6:
                raise ValueError(f"{self.name} is full: {len(self.children)} plates")
            height, below = self.value, (self.lowest.location.z - self.pitch(resource) if self.lowest else 0)
            location = Coordinate((PLATE_LONG - resource.get_size_x()) / 2, (PLATE_SHORT - resource.get_size_y()) / 2, below)
            Resource.assign_child_resource(self, resource, location=location, reassign=reassign)
            self.set_value(height)
        else:
            Resource.assign_child_resource(self, resource, location=location, reassign=reassign)

    def unassign_child_resource(self, resource: Resource):
        height = self.value
        super().unassign_child_resource(resource)           # refuses every plate but the lowest
        if not self.stay:
            self.set_value(height if self.children else 0)


class BenchCel4RModel(Machine):
    """The front is the side y = 0. The robot hands plates over to the left and to the right of the machine, never at the front.

    There is no fixed hand-over place: it is a point outside that somebody teaches. `axes_for_place` says whether the arms
    reach it, and how. Stacks, racks, clamps, shelves and lamps are counted 1 to 4 from the left, as on the machine.
    """

    def __init__(self, name: str = "benchcel", shield: bool = True):
        super().__init__(name, FOLDER, category="stacker")
        self.numbers: dict = values(self.spec)
        self.carriage: SlidingPart = self.parts["carriage"]
        self.head: SlidingPart = self.parts["head"]
        self.arms: WiperArms = self.parts["arms"]
        self.fingers = (self.parts["finger_front"], self.parts["finger_back"])
        count = range(1, 5)
        self.racks = {n: self.parts[f"rack_{n}"] for n in count}
        self.clamps = {n: [self.parts[f"clamp_{n}_{side}"] for side in SIDES] for n in count}
        self.shelves = {n: [self.parts[f"shelf_{n}_{side}"] for side in SIDES] for n in count}
        self.lamps = {n: self.parts[f"lamp_{n}"] for n in count}
        if not shield:
            for side in SIDES:
                self.unassign_child_resource(self.parts.pop(f"shield_{side}"))

        n = self.numbers
        self.middle, self.line, self.arm_length = n["width"] / 2, n["centre line from front"], n["arm tip joint from pivot"]
        corners = {entry["name"]: Coordinate(*entry["at"]) for entry in self.spec["parts"]}
        self.gripper_place = self._gripper_nest(corners["arms"])
        self.plate_height = self.spec["hand_over"][0]["at"][2]      # underside of a held plate, arms up, z = 0
        self.stacks: Dict[int, RackStack] = {}
        for i in count:
            stack = RackStack(f"{name}_stack_{i}", n["plates per rack"] * n["plate height behind that number"])
            stack.home = Coordinate(self.stack_x(i) - PLATE_LONG / 2, self.line - PLATE_SHORT / 2, n["rack seat height"]) - corners[f"rack_{i}"]
            self.racks[i].assign_child_resource(stack, location=stack.home)
            self.stacks[i] = self.parts[f"stack_{i}"] = stack
        self.open_gripper()

    def _make(self, folder, entry, motion, corner):
        kinds = {"arms": WiperArms, "finger_front": LevelFinger, "finger_back": LevelFinger}
        if entry["name"] not in kinds:
            return super()._make(folder, entry, motion, corner)
        where = [Coordinate(*motion["pivot"]) - corner] if motion["kind"] == "turn" else []
        return kinds[entry["name"]](f"{self.name}_{entry['name']}", entry["size"], folder / entry["glb"], motion, *where,
                                    model=f"{self.spec['name']} {entry['name']}")

    def _gripper_nest(self, corner: Coordinate) -> GripperNest:
        """The nest that `Machine` made, but one that looks at the plate, and that the arms keep level."""
        plain = self.nests["in_gripper"]
        nest = GripperNest(plain.name)
        place = plain.location
        self.arms.unassign_child_resource(plain)
        self.arms.assign_child_resource(nest, location=place)
        self.nests["in_gripper"] = nest
        joint = Coordinate(self.middle, self.line, self.numbers["arm pivot height"] + self.arm_length) - corner
        self.arms.joint, self.arms.nest, self.arms.nest_home = joint, nest, place
        for finger in self.fingers:
            finger.joint = joint
        return nest

    # ---------------------------------------------------------------------------------------------- where things are
    def stack_x(self, number: int) -> float:
        """Middle of stack 1 to 4, in mm from the left side of the machine."""
        if number not in (1, 2, 3, 4):
            raise ValueError(f"the BenchCel 4R has the stacks 1 to 4, not {number!r}")
        return self.middle + self.numbers["stack pitch"] * (number - 2.5)

    @property
    def axes(self) -> Dict[str, float]:
        """Where the robot stands, with the names of PyLabRobot's driver."""
        return {"x": self.carriage.value, "z": self.head.value, "theta": self.arms.value,
                "gripper": self.numbers["gripper limits"][0] + 2 * self.fingers[0].value}

    @property
    def pin_gap(self) -> float:
        """Distance of the points of the front and the back fingers. One unit of the gripper = 1 mm is our estimate."""
        return self.numbers["pin gap when open"] + self.numbers["gripper open, plate, stack"][0] - self.axes["gripper"]

    # ---------------------------------------------------------------------------------------------- the robot
    def set_axes(self, x: Optional[float] = None, z: Optional[float] = None, theta: Optional[float] = None,
                 gripper: Optional[float] = None) -> None:
        """Put the robot there. What is left out stays. Refuses what is beyond the limits of the real machine, before anything moves."""
        wanted = [(self.carriage, x), (self.head, z), (self.arms, theta)]
        wanted += [(finger, None if gripper is None else self._finger_way(gripper)) for finger in self.fingers]
        wanted = [(part, value) for part, value in wanted if value is not None]
        for part, value in wanted:
            low, high = sorted((part.start, part.end))
            if not low - 1e-6 <= value <= high + 1e-6:      # also refuses "not a number"
                raise ValueError(f"{part.name} moves from {low:g} to {high:g} {part.motion['unit']}, not to {value:g}")
        for part, value in wanted:
            part.set_value(value)

    def _finger_way(self, gripper: float) -> float:
        return (gripper - self.numbers["gripper limits"][0]) / 2

    def open_gripper(self) -> None:
        """-1, the maker's value for "open"."""
        self.set_axes(gripper=self.numbers["gripper open, plate, stack"][0])

    def hold(self, stack: bool = False) -> None:
        """Close the fingers: 6.5 for one plate, 7.0 for a whole stack. The pins then press against the plate above its skirt."""
        self.set_axes(gripper=self.numbers["gripper open, plate, stack"][2 if stack else 1])

    def axes_for_stack(self, number: int) -> Dict[str, float]:
        """Arms straight up, with the grip on the lowest plate that hangs in the clamps."""
        return {"x": self.stack_x(number) - self.middle, "z": round(self.numbers["rack seat height"] - self.plate_height, 3), "theta": 0.0}

    def go_to_stack(self, number: int) -> None:
        self.set_axes(**self.axes_for_stack(number))

    def axes_for_place(self, x: float, seat: float) -> Dict[str, float]:
        """x, z and theta to put a plate at a place beside the machine.

        x = middle of the plate, seat = height of its underside, both in mm in the frame of the machine. The middle of the
        plate must be on the line `self.line` behind the front. Level arms are taken when they reach, otherwise the arms
        point down or up as little as possible. z stays at 0 or above: the maker asks for more than -1.5. theta has one decimal,
        as PyLabRobot's viewer. ValueError when the place is out of reach. The robot comes from above, see APPROACH.
        """
        left = x < self.middle
        low, high = 0.0, self.numbers["z limits"][1]
        level = self.plate_height - self.arm_length         # height of the plate with level arms and z = 0
        rise = (seat - level - min(max(seat - level, low), high)) / self.arm_length     # what the angle has to give
        if abs(rise) > 1:
            raise ValueError(f"a seat {seat:g} mm high is out of reach")
        theta = math.degrees(math.acos(rise))
        theta = (math.ceil(theta * 10 - 1e-6) if rise < 0 else math.floor(theta * 10 + 1e-6)) / 10      # away from the limit of z
        z = seat - level - self.arm_length * math.cos(math.radians(theta))
        reach = self.arm_length * math.sin(math.radians(theta))
        carriage = x - self.middle + (reach if left else -reach)
        if abs(carriage) > self.numbers["x limit"] + 1e-6 or theta > self.numbers["theta limit"] + 1e-6:
            raise ValueError(f"a plate at x = {x:g}, {seat:g} mm high, is out of reach: the carriage would have to go to {carriage:.1f}, "
                             f"the arms to {theta:.1f} degrees")
        return {"x": carriage, "z": min(z, high), "theta": theta if left else -theta}

    # ---------------------------------------------------------------------------------------------- whole ways of a plate
    def _planner(self):
        """Collects steps. It knows where every part will stand by then, so that nothing has to move for the planning."""
        plan: List[Step] = []
        state = {name: part.value for name, part in self.parts.items() if isinstance(part, (MovingPart, RackStack))}

        def go(seconds: Optional[float] = None, **targets: float) -> None:
            """These parts move at the same time. `gripper`, `clamps_1`, `shelves_1` stand for a pair."""
            moves: Dict[str, float] = {}
            for name, value in targets.items():
                kind, _, number = name.partition("_")
                if name == "gripper":
                    moves.update(finger_front=self._finger_way(value), finger_back=self._finger_way(value))
                elif kind in ("clamps", "shelves"):
                    for side in SIDES:
                        part = f"{'clamp' if kind == 'clamps' else 'shelf'}_{number}_{side}"
                        moves[part] = value * self.parts[part].end
                else:
                    moves[name] = value
            moves = {name: value for name, value in moves.items() if abs(value - state[name]) > 1e-6}
            if not moves:
                return
            if seconds is None:                             # each part with the speed of its motion in spec.json; the slowest counts
                timed = [(self.parts[n], abs(v - state[n])) for n, v in moves.items() if isinstance(self.parts[n], MovingPart)]
                seconds = max(way / abs(p.end - p.start) * p.motion["seconds"] for p, way in timed)
            state.update(moves)
            (first, value), *others = moves.items()
            plan.append(Step(first, value, round(seconds, 3), together=tuple(others)))
        return plan, state, go

    def _go_up(self, go, state, x: float) -> None:
        """Arms straight up under a stack, on a way below the stacker heads."""
        if abs(state["arms"]) > 1e-6:
            go(arms=math.copysign(min(abs(state["arms"]), LOWERED), state["arms"]))     # away from the place outside, at the same height
            go(head=TRAVEL)
            go(arms=0, carriage=x)
        elif abs(state["carriage"] - x) > 1e-6:
            go(head=min(state["head"], TRAVEL))
            go(carriage=x)

    def downstack(self, number: int) -> List[Step]:
        """Take the lowest plate out of a stack. At the end the robot holds it under the stacker heads, arms up.

        As in the lab video and with the maker's method "hold with shelf": the stack falls onto the shelves, the robot lifts all of it and hangs
        it into the clamps, takes a better grip, and lowers the whole stack until the second plate stands on the shelves.
        Clamps and shelves can not be seen in the video; when they move is our conclusion from the heights.
        """
        stack = self.stacks[number]
        plates = list(reversed(stack.children))             # the lowest first
        if not plates:
            raise ValueError(f"{stack.name} is empty")
        if self.gripper_place.resource is not None:
            raise ValueError(f"the robot already holds {self.gripper_place.resource.name}")
        n, name = self.numbers, f"stack_{number}"
        opened, _, tight = n["gripper open, plate, stack"]
        grip = self.axes_for_stack(number)["z"]
        shelf, lifted, low = -n["shelves under the seat"], n["stack lifted over the seat"], n["low grip under the normal one"]
        plan, state, go = self._planner()
        go(gripper=opened)
        self._go_up(go, state, self.axes_for_stack(number)["x"])
        go(head=grip - n["waiting place under the grip"])
        go(0.15, **{f"shelves_{number}": 1})
        go(0.1, **{f"clamps_{number}": 1})
        go(0.2, **{"head": grip + shelf - low, name: shelf})                    # the stack falls on the shelves (or stands there already)
        go(0.2, gripper=tight)
        go(0.4, **{"head": grip + lifted - low, name: lifted})
        go(0.15, **{f"shelves_{number}": 0})
        go(0.2, **{"head": grip - low, name: 0})
        go(0.1, **{f"clamps_{number}": 0})
        go(0.2, gripper=opened)
        go(0.2, head=grip)
        go(0.2, gripper=tight)
        go(0.1, **{f"clamps_{number}": 1})
        down = shelf - (stack.pitch_between(plates[1], plates[0]) if len(plates) > 1 else 0)
        go(0.4, **{"head": grip + down, name: down})
        if len(plates) > 1:
            go(0.15, **{f"shelves_{number}": 1})
        plan.append(Step("plate", source=stack, target=self.gripper_place))
        go(0.8, head=TRAVEL)
        if len(plates) == 1:
            go(0.1, **{f"clamps_{number}": 0})
        return plan

    def upstack(self, number: int) -> List[Step]:
        """Put the plate in the gripper under a stack. At the end all plates hang in the clamps, and the robot stands empty under the heads."""
        stack, plate = self.stacks[number], self._held()
        n, name = self.numbers, f"stack_{number}"
        opened, _, tight = n["gripper open, plate, stack"]
        grip = self.axes_for_stack(number)["z"]
        if stack.get_size_z() + stack.pitch(plate) > stack.room + 1e-6:
            raise ValueError(f"{stack.name} is full: {len(stack.children)} plates")
        plan, state, go = self._planner()
        self._go_up(go, state, self.axes_for_stack(number)["x"])
        go(0.1, **{f"clamps_{number}": 1 if not stack.children or stack.value < 0 else 0})
        touch = stack.value - stack.pitch(plate) if stack.children else 0.0
        go(head=grip + touch)
        go(0.2, gripper=tight)
        go(0.1, **{f"clamps_{number}": 1})                                      # now the robot carries the whole stack
        plan.append(Step("plate", touch, source=self.gripper_place, target=stack))
        state[name] = touch
        go(0.15, **{f"shelves_{number}": 0})
        go(0.4, **{"head": grip, name: 0})
        go(0.1, **{f"clamps_{number}": 0})
        go(0.2, gripper=opened)
        go(0.8, head=TRAVEL)
        return plan

    def place(self, x: float, seat: float, target: Resource) -> List[Step]:
        """Put the held plate down beside the machine. `target` is the holder there; x and seat as in `axes_for_place`."""
        self._held(planned=True)
        return self._visit(x, seat, self.gripper_place, target)

    def pick(self, x: float, seat: float, source: Resource) -> List[Step]:
        """Take a plate from a holder beside the machine. At the end the robot stands with it above that place."""
        return self._visit(x, seat, source, self.gripper_place)

    def _visit(self, x, seat, source, target) -> List[Step]:
        there = self.axes_for_place(x, seat)
        opened, plate, _ = self.numbers["gripper open, plate, stack"]
        above = min(there["z"] + APPROACH, self.numbers["z limits"][1])
        taking = target is self.gripper_place
        plan, state, go = self._planner()
        if not taking:                                      # it comes from a stack, or already holds the plate
            state.update(finger_front=self._finger_way(plate), finger_back=self._finger_way(plate))
        elif state["finger_front"] > self._finger_way(opened) + 1e-6:
            go(gripper=opened)
        if abs(state["arms"]) < LOWERED:
            go(head=min(state["head"], TRAVEL))
        go(carriage=there["x"])
        half = math.copysign(LOWERED, there["theta"])
        if abs(state["arms"] - there["theta"]) > 90:        # first the arms go down, and only then the head may go up
            go(arms=half)
        go(arms=there["theta"], head=above)
        go(head=there["z"])
        if taking:
            go(0.2, gripper=plate)
        plan.append(Step("plate", source=source, target=target))
        if not taking:
            go(0.2, gripper=opened)
        go(head=above)
        return plan

    def _held(self, planned: bool = False) -> Optional[Resource]:
        if self.gripper_place.resource is None and not planned:
            raise ValueError("the robot holds no plate")
        return self.gripper_place.resource

    def pass_plate(self, step: Step) -> None:
        """Carry out a step whose part is "plate": the plate changes its carrier and stays where it is."""
        plate = getattr(step.source, "lowest", None) if isinstance(step.source, RackStack) else getattr(step.source, "resource", None)
        if plate is None:
            raise ValueError("there is no plate to pass on")
        lands = self._landing(step.target, plate, step.value)
        now = plate.get_absolute_location()
        jump = math.dist((now.x, now.y, now.z), (lands.x, lands.y, lands.z))
        if jump > 5:
            raise ValueError(f"{plate.name} would jump by {jump:.0f} mm: the robot does not stand where {step.target.name} is")
        if isinstance(step.source, RackStack):
            step.source.stay = True
        try:
            step.target.assign_child_resource(plate)
        finally:
            if isinstance(step.source, RackStack):
                step.source.stay = False
        if isinstance(step.target, RackStack):
            step.target.set_value(step.value)
        elif isinstance(step.source, RackStack) and not step.source.children:
            step.source.set_value(0)

    @staticmethod
    def _landing(target: Resource, plate: Resource, height: float) -> Coordinate:
        """Where the corner of the plate will be in this carrier."""
        if isinstance(target, RackStack):
            rack = target.parent.get_absolute_location()
            return rack + target.home + Coordinate((PLATE_LONG - plate.get_size_x()) / 2, (PLATE_SHORT - plate.get_size_y()) / 2, height)
        return target.get_absolute_location() + target.get_default_child_location(plate)

    def play(self, steps: Iterable[Step], every: float = 0.05) -> Iterator[float]:
        """Carry out steps in small moves. After each small move it gives the seconds that this move takes: wait that long, by your own clock."""
        for step in steps:
            if step.part == "plate":
                self.pass_plate(step)
                continue
            moves = [(self.parts[name], self.parts[name].value, value) for name, value in ((step.part, step.value), *step.together)]
            count = max(1, math.ceil(step.seconds / every - 1e-9))
            for i in range(1, count + 1):
                for part, start, end in moves:
                    part.set_value(end if i == count else start + (end - start) * i / count)
                yield step.seconds / count

    # ---------------------------------------------------------------------------------------------- the stacks, by hand
    def open_clamps(self, number: int, fraction: float = 1.0) -> None:
        """Bend the two grip tabs of a rack outwards: 0 = they hold the lowest plate, 1 = open. In reality the stack then falls."""
        for clamp in self.clamps[number]:
            clamp.open_to(fraction)

    def extend_shelves(self, number: int, fraction: float = 1.0) -> None:
        """Push the two shelves under the stack: 0 = pulled back, 1 = under the plates."""
        for shelf in self.shelves[number]:
            shelf.open_to(fraction)

    def take_rack(self, number: int) -> Resource:
        """Lift a rack with its plates off the machine. `put_rack` puts it back. Refused while the stack stands on the shelves."""
        rack, stack = self.racks[number], self.stacks[number]
        if stack.children and stack.value < -1e-6:
            raise ValueError(f"{stack.name} stands on the shelves: the machine must first hang it back into the clamps (unload)")
        if rack.parent is self:
            self.unassign_child_resource(rack)
        return rack

    def put_rack(self, number: int) -> None:
        rack = self.racks[number]
        place = next(p["at"] for p in self.spec["parts"] if p["name"] == f"rack_{number}")
        if rack.parent is not self:
            self.assign_child_resource(rack, location=Coordinate(*place))

    def show(self, number: int, colour: Optional[str]) -> None:
        """The ring around the rack button: green = rack may be unlocked, green flashing (call it in turns with None) = unlocked, take it off,
        blue = loaded, on the shelves, red = clamps open without a rack, None = off."""
        self.lamps[number].show(colour)


BenchCel4R = BenchCel4RModel        # the first name of this class. PyLabRobot's driver is called BenchCel4R too: better use the new one
