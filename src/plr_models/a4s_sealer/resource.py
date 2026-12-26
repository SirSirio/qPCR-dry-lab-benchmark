"""The automated roll plate sealer Azenta a4S (formerly Brooks, 4titude) as PyLabRobot resources, with its 3D models.

    sealer = A4SSealer("sealer")            # for plates of 34 to 53 mm
    sealer = A4SSealer("sealer", adapter="B")       # for flat plates up to 20 mm: they need adapter B, see `adapter_for`
    sealer.tray.open_to(1)                  # the tray comes out and pushes the door open; both belong together
    sealer.plate_place                      # the ResourceHolder on the tray (or on the adapter); its plate travels with the tray
    sealer.show_state("heating")            # what the touch screen says; see STATES
    sealer.show_temperature(170)

One whole sealing, in small steps of your own clock:

    for step in sealer.seal(seconds=2):
        move sealer.parts[step.part] from its .value to step.value within step.seconds, or call sealer.pass_plate(step)

Nothing here takes time or checks rules: who calls it decides how fast, and that the block is up before the tray moves.
Two things on the screen never change: the sealing time (2.0 sec) and the number of seals.
"""

import math
import pathlib
import warnings
from typing import Dict, List, NamedTuple, Optional, Union

from pylabrobot.resources import Coordinate, Plate, Resource

from ..common.parts import Lamp, Machine, Part, PlateNest, SlidingPart, TurningPart, mesh, values

FOLDER = pathlib.Path(__file__).resolve().parent
STATES = {                                  # state -> colour of the status field, of the seal button, and the window over the screen
    "heating": ("heating", "busy", None),
    "ready": ("ready", "ready", None),
    "cooling": ("cooling", "busy", None),
    "sealing": ("ready", "busy", None),
    "warning": ("ready", "busy", "warning"),        # the machine waits for a person
    "error": ("ready", "busy", "error"),
}


class Step(NamedTuple):
    """Either a part that moves to a value (mm or degrees) and stays if it is there already, or a plate that gets its film
    (`part` is then "plate"). The same form as the steps of the Cytomat."""
    part: str
    value: float = 0
    seconds: float = 0
    source: Optional[PlateNest] = None
    target: Optional[PlateNest] = None


class SealFilm(Resource):
    """The piece of film on a sealed plate. It belongs to the plate and goes where the plate goes."""

    def __init__(self, name: str, size_x: float = 122, size_y: float = 78, size_z: float = 0.25, category: str = "seal_film", **more):
        super().__init__(name, size_x, size_y, size_z, category=category, **more)
        self.mesh = mesh(FOLDER / "seal_film.glb")


class SealerTray(SlidingPart):
    """The tray, called shuttle or carrier by the maker. 0 = in, 232 mm = out. It takes the door along."""

    sealer = None       # set by the sealer when all its parts are there

    def _place(self) -> None:
        super()._place()
        if self.sealer is not None:
            self.sealer.door.turn_to(self.sealer.door_angle(self.value))


class A4SSealer(Machine):
    """The front with the door is the side y = 0. The tray comes out there, and an arm brings the plate there, from above.

    `roll`: how much film is on the machine, "full" (250 mm), "half" (185 mm) or "small" (128 mm, on the lower support).
    `adapter`: None, or "B" for flat plates of 4 to 20 mm (the side with 384 holes is up). The plate then stands 30.7 mm higher.
    Choose both when the sealer is made: the 3D viewer does not notice a later change.
    """

    def __init__(self, name: str = "a4s", roll: str = "full", adapter: Optional[str] = None):
        super().__init__(name, FOLDER, category="plate_sealer")
        if adapter not in (None, "B"):
            raise ValueError(f"there is a model of adapter 'B' only, not of {adapter!r}")
        self._sizes = values(self.spec)
        self.adapter = adapter
        if adapter is None:                 # what is not there does not stand in the tree
            self.parts.pop("adapter").unassign()
            self.nests.pop("plate_on_adapter").unassign()
        else:
            self.nests.pop("plate").unassign()
        self.plate_place: PlateNest = next(iter(self.nests.values()))
        self.plate_place.register_did_assign_resource_callback(self._look_at)

        self.door: TurningPart = self.parts["door"]
        self.tray: SealerTray = self.parts["tray"]
        self.heater: SlidingPart = self.parts["heater"]
        self.film_roll: TurningPart = self.parts["film_roll"]
        self.film: Part = self.parts["film"]
        self.hatch: SlidingPart = self.parts["hatch"]           # the inspection door that a person takes off
        self.status: Lamp = self.parts["status"]
        self.seal_button: Lamp = self.parts["seal_button"]
        self.message: Lamp = self.parts["message"]
        self.set_temperature: Lamp = self.parts["set_temperature"]
        self._put_on(roll)
        self.tray.sealer = self
        self.show_state("ready")
        self.show_temperature(170)

    def _make(self, folder, entry, motion, corner):
        if entry["name"] == "tray":
            return SealerTray(f"{self.name}_tray", entry["size"], folder / entry["glb"], motion, f"{self.spec['name']} tray")
        return super()._make(folder, entry, motion, corner)

    def _put_on(self, roll: str) -> None:
        """Give the film roll and the film that hangs from it the shape and the place of this size."""
        choices = self.spec["roll_choices"]
        if roll not in choices:
            raise ValueError(f"the rolls are {', '.join(choices)}, not {roll!r}")
        choice = choices[roll]
        self.roll, self.roll_diameter = roll, choice["diameter"]
        for part, what in ((self.film_roll, "roll"), (self.film, "film")):
            part.mesh = mesh(FOLDER / choice[what])
            part._size_x, part._size_y, part._size_z = choice[f"{what}_size"]
            part._local_size_z = part._size_z
        corner = Coordinate(*choice["roll_at"])
        self.film_roll._home, self.film_roll.pivot = corner, Coordinate(*choice["pivot"]) - corner
        self.film_roll.turn_to(0)
        self.film.location = Coordinate(*choice["film_at"])

    # ------------------------------------------------------------------------------------------------ plates
    def adapter_for(self, plate: Union[Plate, float]) -> Optional[str]:
        """Which of the maker's adapters a plate of this height needs: "A", "B" or None. PCR plates always need "B", its other side up."""
        v, height = self._sizes, plate if isinstance(plate, (int, float)) else plate.get_size_z()
        if height > v["highest plate"]:
            raise ValueError(f"the a4S seals plates up to {v['highest plate']} mm, not {height:g}")
        if height >= v["lowest plate without adapter"]:
            return None
        return "B" if height <= v["highest plate for adapter B"] else "A"

    def _look_at(self, plate: Resource) -> None:
        if plate.parent is not self.plate_place or not isinstance(plate, Plate):
            return
        needed = self.adapter_for(plate)
        if needed != self.adapter:
            here = f"adapter {self.adapter}" if self.adapter else "no adapter"
            warnings.warn(f"{plate.name} is {plate.get_size_z():g} mm high and needs {f'adapter {needed}' if needed else 'no adapter'} in the a4S. "
                          f"{self.name} has {here}: the real machine would not seal it. Its place is at another height then.", stacklevel=2)

    def _top_of_the_plate(self) -> float:
        """How high the plate that is there ends above the bare tray."""
        if self.plate_place.resource is None:
            raise ValueError(f"there is no plate in {self.name}")
        seat = self._sizes["adapter B, seat of a flat plate"] if self.adapter else 0
        return seat + self.plate_place.resource.get_size_z()

    def put_film_on(self, plate: Plate) -> SealFilm:
        """The plate is sealed from now on. A second film goes on the first one, as in the real machine."""
        films = [child for child in plate.children if isinstance(child, SealFilm)]
        film = SealFilm(f"{plate.name}_film{len(films) + 1 if films else ''}")
        plate.assign_child_resource(film, location=Coordinate((plate.get_size_x() - film.get_size_x()) / 2, (plate.get_size_y() - film.get_size_y()) / 2,
                                                              plate.get_size_z() + 0.05 + len(films) * film.get_size_z()))
        return film

    @staticmethod
    def is_sealed(plate: Plate) -> bool:
        return any(isinstance(child, SealFilm) for child in plate.children)

    # ------------------------------------------------------------------------------------------------ motions
    def door_angle(self, tray_out: float) -> float:
        """How far the tray holds the door open, in degrees. The door has springs and no motor: the white bar at the front of the
        tray pushes against two ribs inside it. Measured points, straight lines between them."""
        way = self._sizes["door follows the tray"]
        for (a, first), (b, last) in zip(way, way[1:]):
            if tray_out <= b:
                return first + (last - first) * (tray_out - a) / (b - a)
        return way[-1][1]

    def _down_on(self, height: float) -> float:
        """How far the block goes down for a plate that ends this high above the tray."""
        v = self._sizes
        if not v["lowest plate without adapter"] <= height <= v["highest plate"]:
            raise ValueError(f"with its adapter a plate must be {v['lowest plate without adapter']} to {v['highest plate']} mm high, not {height:g}")
        return min(self.heater.end, v["heater bottom"] - v["seat height"] - height)

    def press_on(self, plate_height: Optional[float] = None) -> None:
        """The hot block goes down until it touches the plate. Without a number: the plate that is there. Otherwise its height
        above the tray, with the adapter."""
        self.heater.slide_to(self._down_on(self._top_of_the_plate() if plate_height is None else plate_height))

    def feed_film(self, mm: Optional[float] = None) -> None:
        """Turn the roll by a length of film; without a number by the film for one plate. The tray pulls it while it goes out."""
        self.film_roll.turn_to((self.film_roll.value + self._roll_turn(mm)) % 360)

    def _roll_turn(self, mm: Optional[float] = None) -> float:
        return math.degrees((self._sizes["film length per seal"] if mm is None else mm) / (self.roll_diameter / 2))

    def seal(self, seconds: float = 2.0) -> List[Step]:
        """All moves that seal the plate on the tray: in, block down, wait, film, block up, out. The roll turns while the tray goes out.
        Takes about 11 s with 2 s of pressing. Show the states yourself: "sealing" before, "ready" after."""
        v = self._sizes
        if not v["shortest sealing time"] <= seconds <= v["longest sealing time"]:
            raise ValueError(f"the sealing time is {v['shortest sealing time']:g} to {v['longest sealing time']:g} s, not {seconds:g}")
        down = self._down_on(self._top_of_the_plate())
        state: Dict[str, float] = {name: self.parts[name].value for name in ("tray", "heater", "film_roll")}
        steps: List[Step] = []

        def go(part: str, value: float) -> None:
            moving = self.parts[part]
            way = abs(value - state[part])
            state[part] = value
            if way > 1e-6:
                steps.append(Step(part, value, way / abs(moving.end - moving.start) * moving.motion["seconds"]))
        go("heater", 0)
        go("tray", 0)
        go("heater", down)
        steps.append(Step("heater", down, seconds))
        steps.append(Step("plate", source=self.plate_place, target=self.plate_place))
        go("heater", 0)
        pieces, first, turn = 24, state["film_roll"], self._roll_turn()
        for i in range(1, pieces + 1):
            go("tray", self.tray.end * i / pieces)
            steps.append(Step("film_roll", first + turn * i / pieces))
        return steps

    def pass_plate(self, step: Step) -> None:
        """Carry out a step whose part is "plate": the film stays on the plate."""
        if step.target is None or step.target.resource is None:
            raise ValueError("there is no plate to put a film on")
        self.put_film_on(step.target.resource)

    # ------------------------------------------------------------------------------------------------ screen
    def show_state(self, state: str) -> None:
        """Set the status field, the seal button and the message window together, so that they always fit each other."""
        if state not in STATES:
            raise ValueError(f"the states are {', '.join(STATES)}, not {state!r}")
        for lamp, colour in zip((self.status, self.seal_button, self.message), STATES[state]):
            lamp.show(colour)

    def show_temperature(self, degrees: float) -> None:
        """The set temperature on the screen. There are models for 100, 160, 165, 170, 175 and 180 °C; for any other it shows "- - -"."""
        name = f"{degrees:g}"
        self.set_temperature.show(name if name in self.set_temperature.colours else "other")
