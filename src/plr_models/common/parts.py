"""A machine as a tree of PyLabRobot resources: the standing body, and every part that slides or turns.

The tree is built from spec.json of the machine folder. All places in spec.json are millimetres in the frame of the
MACHINE (origin left, front, bottom; X right, Y back, Z up), with every part as it is drawn in its GLB. This file turns
them into places relative to the parent part, so nobody has to do that by hand.

Nothing here knows the time. Whoever calls `move_to` decides how fast a door opens.
"""

import json
import math
import pathlib
from typing import Dict, List, Optional, Sequence, Tuple, Type, Union

from pylabrobot.resources import Coordinate, Resource, ResourceHolder
from pylabrobot.resources.resource_holder import get_child_location

PLATE_LONG, PLATE_SHORT = 127.76, 85.48     # mm, the footprint of every standard plate
NOTHING = pathlib.Path(__file__).resolve().parent / "nothing.glb"      # an empty model: the viewer then draws no box
AXES = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1), "-x": (-1, 0, 0), "-y": (0, -1, 0), "-z": (0, 0, -1)}


def load_spec(folder: Union[str, pathlib.Path]) -> dict:
    """spec.json of a machine folder. README.md describes the fields."""
    return json.loads((pathlib.Path(folder) / "spec.json").read_text(encoding="utf-8"))


def values(spec: dict) -> dict:
    """What -> value of every feature in spec.json."""
    return {feature["what"]: feature["value"] for feature in spec["features"]}


def mesh(path: Union[str, pathlib.Path]) -> dict:
    """What PyLabRobot's 3D viewer needs to draw a GLB of ours in place of a box."""
    return {"path": str(pathlib.Path(path).resolve()), "units": "m", "up": "Z"}


class Part(Resource):
    """A piece with its own GLB that does not move by itself. It travels with the part that carries it."""

    def __init__(self, name: str, size: Sequence[float], glb: Optional[Union[str, pathlib.Path]] = None,
                 category: str = "machine_part", model: Optional[str] = None):
        super().__init__(name, *size, category=category, model=model)
        if glb is not None:
            self.mesh = mesh(glb)


class MovingPart(Part):
    """What sliding and turning parts have in common: one value in real units (mm or degrees) between two limits.

    `drawn_at` is the value at which the part stands in the GLB. Limits, axis and pivot come from "motions" in spec.json.
    """

    def __init__(self, name: str, size: Sequence[float], glb, motion: dict, model: Optional[str] = None):
        super().__init__(name, size, glb, model=model)
        self.motion = motion
        self.start, self.end = float(motion["from"]), float(motion["to"])
        self.endless = bool(motion.get("endless", False))       # a rotor: any angle is allowed
        self.drawn_at = float(motion.get("drawn_at", self.start))
        axis = motion["axis"]
        self.axis: Tuple[float, ...] = tuple(AXES[axis] if isinstance(axis, str) else axis)
        self._value = self.drawn_at
        self._home: Coordinate = Coordinate.zero()              # place in the parent as drawn; set by Machine

    def _place(self) -> None:
        raise NotImplementedError

    @property
    def value(self) -> float:
        """Where the part stands now, in mm or degrees."""
        return self._value

    @property
    def fraction(self) -> float:
        """The same from 0 (start of the way) to 1 (end)."""
        return (self._value - self.start) / (self.end - self.start)

    def set_value(self, value: float) -> None:
        """Go to a value in mm or degrees. Refuses what the real part cannot do."""
        low, high = sorted((self.start, self.end))
        if not math.isfinite(value) or not self.endless and not low - 1e-6 <= value <= high + 1e-6:
            raise ValueError(f"{self.name} moves from {self.start:g} to {self.end:g} {self.motion['unit']}, not to {value:g}")
        self._value = float(value)
        self._place()

    def move_to(self, fraction: float) -> None:
        """Go to a part of the way: 0 = start, 0.5 = half way, 1 = end."""
        self.set_value(self.start + fraction * (self.end - self.start))


class SlidingPart(MovingPart):
    """A drawer, a tray, a lift, a gate that goes up."""

    def slide_to(self, mm: float) -> None:
        self.set_value(mm)

    def open_to(self, fraction: float) -> None:
        self.move_to(fraction)

    def _place(self) -> None:
        way = self._value - self.drawn_at
        self.location = self._home + Coordinate(*(a * way for a in self.axis))


class TurningPart(MovingPart):
    """A door, a lid, a rotor. It turns about `pivot`, a point on its axis, in its own frame."""

    def __init__(self, name: str, size: Sequence[float], glb, motion: dict, pivot: Coordinate, model: Optional[str] = None):
        super().__init__(name, size, glb, motion, model)
        if sorted(abs(a) for a in self.axis) != [0, 0, 1]:
            raise ValueError(f"{name}: a turn needs the axis x, y or z, with or without a minus")
        self.pivot = pivot

    def turn_to(self, degrees: float) -> None:
        self.set_value(degrees)

    def open_to(self, fraction: float) -> None:
        self.move_to(fraction)

    def _place(self) -> None:
        # Worked out from the drawn place each time, not step by step: a rotor may turn for hours without drifting away.
        angle = (self._value - self.drawn_at) % 360
        x, y, z = (a * angle for a in self.axis)
        self.rotate_to(x=x, y=y, z=z)
        turned = self.rotation.get_rotation_matrix()
        p = (self.pivot.x, self.pivot.y, self.pivot.z)
        moved = [sum(turned[row][i] * p[i] for i in range(3)) for row in range(3)]
        self.location = self._home + self.pivot - Coordinate(*moved)


class Lamp(Resource):
    """A lamp with one GLB per colour. The one that shines stands in its place; the others hide inside the body.

    The viewer cannot change the colour of a drawn part, but it can move one. `hide_by` says where the dark ones go.
    The unlit lamp itself belongs to the body.
    """

    def __init__(self, name: str, size: Sequence[float], glbs: Dict[str, pathlib.Path], hide_by: Coordinate):
        super().__init__(name, *size, category="lamp")
        self.mesh = mesh(NOTHING)
        self.hide_by = hide_by
        self.showing: Optional[str] = None
        self.colours: Dict[str, Part] = {}
        for colour, glb in glbs.items():
            self.colours[colour] = Part(f"{name}_{colour}", size, glb, category="lamp_colour")
            self.assign_child_resource(self.colours[colour], location=hide_by)

    def show(self, colour: Optional[str]) -> None:
        """Light one colour, or None for off."""
        if colour is not None and colour not in self.colours:
            raise ValueError(f"{self.name} has the colours {', '.join(self.colours)}, not {colour!r}")
        self.showing = colour
        for name, part in self.colours.items():
            part.location = Coordinate.zero() if name == colour else self.hide_by


class PlateNest(ResourceHolder):
    """The place where a robot puts a plate. Its middle is the middle of the plate; its height is the seat of the plate.

    The viewer draws only a faint line around it. A second plate is refused.
    """

    def __init__(self, name: str):
        super().__init__(name, PLATE_LONG, PLATE_SHORT, 0, category="plate_nest")
        self.mesh = mesh(NOTHING)

    def get_default_child_location(self, resource: Resource) -> Coordinate:
        along, across = resource.get_size_x(), resource.get_size_y()
        if round(resource.rotation.z / 90) % 2:
            along, across = across, along
        return get_child_location(resource) + Coordinate((PLATE_LONG - along) / 2, (PLATE_SHORT - across) / 2, 0)

    def assign_child_resource(self, resource: Resource, location: Optional[Coordinate] = None, reassign: bool = True):
        self.check_can_drop_resource_here(resource, reassign=reassign)
        return super().assign_child_resource(resource, location=location, reassign=reassign)


class Machine(Resource):
    """The whole machine. It is the standing body itself (body.glb); the parts in spec.json hang in it.

    A machine folder makes a small subclass with names for its parts:

        class MyMachine(Machine):
            def __init__(self, name="my_machine"):
                super().__init__(name, FOLDER)
                self.door = self.parts["door"]
    """

    def __init__(self, name: str, folder: Union[str, pathlib.Path], category: str = "machine"):
        folder = pathlib.Path(folder)
        self.spec = load_spec(folder)
        super().__init__(name, *self.spec["size"], category=category, model=self.spec["name"])
        self.mesh = mesh(folder / self.spec.get("body", "body.glb"))
        self.parts: Dict[str, Resource] = {}
        self.nests: Dict[str, PlateNest] = {}
        motions = {motion["part"]: motion for motion in self.spec["motions"]}
        corners: Dict[Optional[str], Coordinate] = {None: Coordinate.zero()}
        for entry in self.spec.get("parts", []):        # a parent stands before its children in the list
            part_name, parent = entry["name"], entry.get("on")
            corner = Coordinate(*entry["at"])
            part = self._make(folder, entry, motions.get(part_name), corner)
            home = corner - corners[parent]
            (self.parts[parent] if parent else self).assign_child_resource(part, location=home)
            if isinstance(part, MovingPart):
                part._home = home
                part.set_value(part.motion.get("rest", part.start))
            self.parts[part_name], corners[part_name] = part, corner
        for entry in self.spec.get("hand_over", []):
            nest = PlateNest(f"{name}_{entry['name']}")
            middle, turn = Coordinate(*entry["at"]), entry.get("turn", 0)
            c, s = round(math.cos(math.radians(turn)), 9), round(math.sin(math.radians(turn)), 9)
            half_x, half_y = PLATE_LONG / 2, PLATE_SHORT / 2
            corner = middle - Coordinate(c * half_x - s * half_y, s * half_x + c * half_y, 0)
            parent = entry.get("on")
            nest.rotate(z=turn)
            (self.parts[parent] if parent else self).assign_child_resource(nest, location=corner - corners[parent])
            self.nests[entry["name"]] = nest

    def _make(self, folder: pathlib.Path, entry: dict, motion: Optional[dict], corner: Coordinate) -> Resource:
        full, size = f"{self.name}_{entry['name']}", entry["size"]
        model = f"{self.spec['name']} {entry['name']}"
        if "colours" in entry:
            glbs = {colour: folder / glb for colour, glb in entry["colours"].items()}
            return Lamp(full, size, glbs, Coordinate(*entry["hide_by"]))
        glb = folder / entry["glb"] if entry.get("glb") else None
        if motion is None:
            return Part(full, size, glb, model=model)
        if motion["kind"] == "slide":
            return SlidingPart(full, size, glb, motion, model)
        if motion["kind"] == "turn":
            return TurningPart(full, size, glb, motion, Coordinate(*motion["pivot"]) - corner, model)
        raise ValueError(f"motion of {entry['name']}: kind is slide or turn, not {motion['kind']!r}")

    def moving_parts(self) -> List[str]:
        """Names of all parts that slide or turn."""
        return [name for name, part in self.parts.items() if isinstance(part, MovingPart)]
