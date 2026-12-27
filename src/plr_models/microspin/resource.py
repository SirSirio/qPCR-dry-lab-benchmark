"""The plate centrifuge HighRes Biosolutions MicroSpin as PyLabRobot resources, with its 3D models.

    machine = MicroSpinModel("centrifuge")
    machine.show_bucket(1)                  # bucket 1 stands at the opening
    machine.door.open_to(1)                 # 0 = closed, 1 = open
    machine.plate_places[1]                 # the ResourceHolder in bucket 1; a plate in it travels with the bucket
    machine.door.open_to(0)
    machine.rotor.turn_to(50); machine.swing_buckets(90)      # one picture of a spin

Nothing here takes time or checks rules: that the door is shut during a spin is the business of who calls it.
This is only the picture of the machine. The driver is PyLabRobot's own `MicroSpin(...)` in pylabrobot.legacy.centrifuge.
"""

import math
import pathlib

from ..common.parts import Machine, TurningPart

FOLDER = pathlib.Path(__file__).resolve().parent


class MicroSpinModel(Machine):
    """The front with the opening is the side y = 0. An arm comes in from there.

    `plate_places`: the holders in the buckets. **The way in is over a lip**: a black edge behind the opening stands 8 mm higher than the
    seat, and higher still near the corners. Bring a plate in high, lower it behind the lip, open the fingers, and leave upwards.
    Nothing may reach below z = 264 while it is above the lip. NOTES.md has all heights; `spec["solid"]` has the boxes.
    """

    def __init__(self, name: str = "microspin"):
        super().__init__(name, FOLDER, category="centrifuge")
        self.door: TurningPart = self.parts["door"]
        self.rotor: TurningPart = self.parts["rotor"]
        self.buckets = {1: self.parts["bucket_1"], 2: self.parts["bucket_2"]}
        self.plate_places = {1: self.nests["plate_1"], 2: self.nests["plate_2"]}

    def show_bucket(self, number: int) -> None:
        """Turn the rotor so that this bucket stands at the opening, hanging down. Like the command `open 1` or `open 2`."""
        if number not in self.buckets:
            raise ValueError(f"the MicroSpin has bucket 1 and bucket 2, not {number!r}")
        self.swing_buckets(0)
        self.rotor.turn_to(0 if number == 1 else 180)

    def swing_buckets(self, degrees: float) -> None:
        """Both buckets: 0 = hanging down, 90 = straight out."""
        for bucket in self.buckets.values():
            bucket.turn_to(degrees)

    @staticmethod
    def swing_at(g: float) -> float:
        """How far a free bucket swings out at this force, in degrees. At 60 g it is already 89."""
        if not 0 <= g < math.inf:
            raise ValueError(f"the force is a number of g from 0 up, not {g}")
        return math.degrees(math.atan(g))


MicroSpin = MicroSpinModel      # the first name of this class; it is also the name of PyLabRobot's driver, so better not use it
