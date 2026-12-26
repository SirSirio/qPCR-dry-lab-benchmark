"""The plate centrifuge HighRes Biosolutions MicroSpin as PyLabRobot resources, with its 3D models.

    machine = MicroSpin("centrifuge")
    machine.show_bucket(1)                  # bucket 1 stands at the opening
    machine.door.open_to(1)                 # 0 = closed, 1 = open
    machine.plate_places[1]                 # the ResourceHolder in bucket 1; a plate in it travels with the bucket
    machine.door.open_to(0)
    machine.rotor.turn_to(50); machine.swing_buckets(90)      # one picture of a spin

Nothing here takes time or checks rules: that the door is shut during a spin is the business of who calls it.
"""

import math
import pathlib

from ..common.parts import Machine, TurningPart

FOLDER = pathlib.Path(__file__).resolve().parent


class MicroSpin(Machine):
    """The front with the opening is the side y = 0. An arm comes in from there."""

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
        return math.degrees(math.atan(g))
