"""The imaging plate reader Agilent BioTek Cytation 5 as PyLabRobot resources, with its 3D models.

    reader = Cytation5("reader")
    reader.carrier.open_to(1)               # 0 = inside, 1 = out; the flap in front of it opens and closes by itself
    reader.plate_place                      # the ResourceHolder on the carrier; a plate in it travels with the carrier
    reader.lamp.show("green")               # the small lamp in the eject button
    reader.top_door.open_to(1)              # by hand: the reader's own filter cube
    reader.side_door.open_to(1)             # by hand: objectives and imaging cubes
    reader.cube_slide.open_to(1)            # only with the side door open

Nothing here takes time. Whoever calls it decides how fast the carrier runs.

**How an arm takes a plate** (carrier out, all in mm in the frame of the machine; more in NOTES.md):
hold the LONG sides, come from the front or from above. Behind y = -23 the carrier has raised rails, 14 mm above the seat,
where the fingers would be. So the fingers end in front of y = -25 and their underside stays above z = 194. With the straight
fingers of a PF400 (107.8 long) that means: grip 20 mm in front of the middle of the plate. Then lift 5 mm, go 15 mm to the
front, and only then up: the housing hangs over the back edge of the plate.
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
    """The front with the carrier is the side y = 0. An arm puts the plate there, long side front to back.

    `plate_place` is the seat on the carrier. It refuses plates higher than 25.4 mm (the maker's limit, with lid).
    The raised rails beside the back end of the plate stand in the way of straight fingers: see the top of this file.
    """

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
