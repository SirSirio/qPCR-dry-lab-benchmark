"""The plate reader Tecan Infinite M Plex as PyLabRobot resources, with its 3D models.

    reader = InfiniteMPlex("reader")
    reader.move_tray(1)                     # 0 = tray inside, 1 = tray outside; the flap goes with it
    reader.plate_place                      # the ResourceHolder on the tray; a plate in it travels with the tray
    reader.lamp.show("green")               # or None
    reader.open_cuvette_port(1)             # the small door is opened by hand, it has no motor

Nothing here takes time or checks rules: that no arm is over the tray when it moves is the business of who calls it.
"""

import pathlib

from ..common.parts import Lamp, Machine, PlateNest, SlidingPart, TurningPart, values

FOLDER = pathlib.Path(__file__).resolve().parent
FLAP_STARTS, FLAP_IS_OPEN = 36.0, 10.0      # mm: how far the front of the tray is behind the front of the machine


class InfiniteMPlex(Machine):
    """The tray comes out of the side y = 0. The long side of the plate looks to the front, well A1 is at the back on the left."""

    def __init__(self, name: str = "infinite_m_plex"):
        super().__init__(name, FOLDER, category="plate_reader")
        self.tray: SlidingPart = self.parts["tray"]
        self.flap: TurningPart = self.parts["flap"]
        self.cuvette_door: TurningPart = self.parts["cuvette_door"]
        self.cuvette_holder: TurningPart = self.parts["cuvette_holder"]
        self.lamp: Lamp = self.parts["lamp"]
        self.plate_place: PlateNest = self.nests["plate"]
        size = values(self.spec)
        self._front_inside = self.tray.end - size["plate centre in front"] - size["tray front from plate centre"]

    def move_tray(self, fraction: float) -> None:
        """0 = tray inside, 1 = outside. The tray pushes the flap open just before it comes through; a spring shuts it again."""
        self.slide_tray_to(self.tray.start + fraction * (self.tray.end - self.tray.start))

    def slide_tray_to(self, mm: float) -> None:
        """The same in mm from the place inside."""
        self.tray.slide_to(mm)
        self.flap.turn_to(self.flap_angle(mm))

    def flap_angle(self, mm: float) -> float:
        """Where the flap stands when the tray is this far out: 0 = shut, 90 = lying open under the tray."""
        front = self._front_inside - mm
        return 90 * min(1.0, max(0.0, (FLAP_STARTS - front) / (FLAP_STARTS - FLAP_IS_OPEN)))

    def open_cuvette_port(self, fraction: float) -> None:
        """The small door first, then the holder for the cuvette swings out behind it. Both by hand."""
        if not 0 <= fraction <= 1:
            raise ValueError(f"the cuvette port opens from 0 to 1, not to {fraction!r}")
        self.cuvette_door.open_to(min(1.0, fraction * 1.5))
        self.cuvette_holder.open_to(max(0.0, fraction * 2 - 1))
