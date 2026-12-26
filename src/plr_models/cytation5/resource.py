"""The imaging plate reader Agilent BioTek Cytation 5 as PyLabRobot resources, with its 3D models.

    reader = Cytation5("reader")
    reader.carrier.open_to(1)               # 0 = inside, 1 = out; the flap in front of it opens and closes by itself
    reader.plate_place                      # the ResourceHolder on the carrier; a plate in it travels with the carrier
    reader.lamp.show("green")               # the small lamp in the eject button
    reader.top_door.open_to(1)              # by hand: the reader's own filter cube
    reader.side_door.open_to(1)             # by hand: objectives and imaging cubes
    reader.cube_slide.open_to(1)            # only with the side door open

Nothing here takes time. Whoever calls it decides how fast the carrier runs.
"""

import pathlib
from typing import Optional

from ..common.parts import Lamp, Machine, SlidingPart, TurningPart, values

FOLDER = pathlib.Path(__file__).resolve().parent


class PlateSlide(SlidingPart):
    """The plate carrier. It pushes the light-blocking flap open; a spring closes the flap behind it."""

    flap: Optional[TurningPart] = None
    pushes = ()                             # pairs: carrier way in mm, angle of the flap

    def _place(self) -> None:
        super()._place()
        if self.flap is not None:
            self.flap.turn_to(self.flap_angle(self.value))

    def flap_angle(self, way: float) -> float:
        """How far the flap is open when the carrier stands here."""
        for (low, before), (high, after) in zip(self.pushes, self.pushes[1:]):
            if way <= high:
                return before + (after - before) * (way - low) / (high - low)
        return self.pushes[-1][1]


class Cytation5(Machine):
    """The front with the carrier is the side y = 0. An arm puts the plate there, long side front to back."""

    def __init__(self, name: str = "cytation5"):
        super().__init__(name, FOLDER, category="plate_reader")
        self.carrier: PlateSlide = self.parts["carrier"]
        self.flap: TurningPart = self.parts["flap"]
        self.top_door: TurningPart = self.parts["top_door"]
        self.side_door: TurningPart = self.parts["side_door"]
        self.cube_slide: SlidingPart = self.parts["cube_slide"]
        self.lamp: Lamp = self.parts["eject_lamp"]
        self.plate_place = self.nests["plate"]
        self.carrier.pushes = values(self.spec)["flap angle by carrier way"]
        self.carrier.flap = self.flap

    def _make(self, folder, entry, motion, corner):
        if entry["name"] == "carrier":
            return PlateSlide(f"{self.name}_carrier", entry["size"], folder / entry["glb"], motion, f"{self.spec['name']} carrier")
        return super()._make(folder, entry, motion, corner)
