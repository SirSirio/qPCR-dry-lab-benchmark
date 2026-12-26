"""The automated roll plate sealer Azenta a4S (formerly Brooks, 4titude) as PyLabRobot resources, with its 3D models.

    sealer = A4SSealer("sealer")
    sealer.tray.open_to(1)                  # the tray comes out and pushes the door open; both belong together
    sealer.plate_place                      # the ResourceHolder on the tray; a plate in it travels with the tray
    sealer.tray.open_to(0)                  # in; the springs shut the door
    sealer.press_on(44)                     # the hot block comes down on a plate that is 44 mm high
    sealer.heater.open_to(0)                # and goes up again
    sealer.feed_film()                      # the roll turns by the film for one plate
    sealer.status.show("heating")           # what the touch screen says: heating, ready, cooling
    sealer.seal_button.show("busy")         # ready (green) or busy (pale)

Nothing here takes time or checks rules: who calls it decides how fast, and that the block is up before the tray moves.
"""

import math
import pathlib

from pylabrobot.resources import Coordinate

from ..common.parts import Lamp, Machine, Part, SlidingPart, TurningPart, mesh, values

FOLDER = pathlib.Path(__file__).resolve().parent


class SealerTray(SlidingPart):
    """The tray, called shuttle or carrier by the maker. 0 = in, 232 mm = out. It takes the door along."""

    sealer = None       # set by the sealer when all its parts are there

    def _place(self) -> None:
        super()._place()
        if self.sealer is not None:
            self.sealer.door.turn_to(self.sealer.door_angle(self.value))


class A4SSealer(Machine):
    """The front with the door is the side y = 0. The tray comes out there, and an arm brings the plate there.

    `roll`: how much film is on the machine, "full" (250 mm), "half" (189 mm) or "small" (128 mm, on the lower support).
    Choose it when the sealer is made: the 3D viewer does not notice a later change.
    """

    def __init__(self, name: str = "a4s", roll: str = "full"):
        super().__init__(name, FOLDER, category="plate_sealer")
        self.door: TurningPart = self.parts["door"]
        self.tray: SealerTray = self.parts["tray"]
        self.heater: SlidingPart = self.parts["heater"]
        self.film_roll: TurningPart = self.parts["film_roll"]
        self.film: Part = self.parts["film"]
        self.hatch: SlidingPart = self.parts["hatch"]           # the inspection door that a person takes off
        self.status: Lamp = self.parts["status"]
        self.seal_button: Lamp = self.parts["seal_button"]
        self.plate_place = self.nests["plate"]
        self._sizes = values(self.spec)
        self._put_on(roll)
        self.tray.sealer = self
        self.status.show("ready")
        self.seal_button.show("ready")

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

    def door_angle(self, tray_out: float) -> float:
        """How far the tray holds the door open, in degrees. The door has springs and no motor.

        The lower edge of the white bar on the tray pushes against the two ribs inside the door. While the tray is further
        in than the ribs the door is shut; once the bar has passed the hinge the ribs lie flat under the tray.
        """
        v = self._sizes
        hinge_y, hinge_z = v["door hinge"]
        ahead = v["tray travel"] - v["bar front"] - tray_out - hinge_y       # from the hinge back to the bar
        above = v["bar heights"][0] - hinge_z
        ribs = v["door slide edge"] - hinge_z + 0.4                          # from the hinge to the edge of the ribs, a little air
        held = v["door angle open"] - math.degrees(math.atan2(ahead, above) + math.acos(min(1, ribs / math.hypot(ahead, above))))
        return max(0.0, held)

    def press_on(self, plate_height: float) -> None:
        """The hot block goes down until it touches a plate of this height (with its adapter) on the tray."""
        v = self._sizes
        if not v["lowest plate without adapter"] <= plate_height <= v["highest plate"]:
            raise ValueError(f"the a4S seals plates of {v['lowest plate without adapter']} to {v['highest plate']} mm, not {plate_height:g}")
        self.heater.slide_to(min(self.heater.end, v["heater bottom"] - v["seat height"] - plate_height))

    def feed_film(self, mm: float = None) -> None:
        """Turn the roll by a length of film; without a number by the film for one plate."""
        mm = self._sizes["film length per seal"] if mm is None else mm
        self.film_roll.turn_to((self.film_roll.value + math.degrees(mm / (self.roll_diameter / 2))) % 360)
