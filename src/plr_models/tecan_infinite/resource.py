"""The plate reader Tecan Infinite M Plex as PyLabRobot resources, with its 3D models.

    reader = InfiniteMPlex("reader")
    reader.move_tray(1)                     # 0 = tray inside, 1 = tray outside; the flap goes with it
    reader.plate_place                      # the ResourceHolder on the tray; a plate in it travels with the tray
    reader.lamp.show("green")               # or None
    reader.open_cuvette_door(1)             # by hand: this door has no motor
    reader.move_cuvette(1)                  # the machine does this on the command "Cuvette out"

Nothing here takes time or checks rules: that no arm is over the tray when it moves is the business of who calls it.
"""

import pathlib

from ..common.parts import Lamp, Machine, PlateNest, SlidingPart, TurningPart, values

FOLDER = pathlib.Path(__file__).resolve().parent


class InfiniteMPlex(Machine):
    """The tray comes out of the side y = 0. The long side of the plate looks to the front, well A1 is at the back on the left.

    For an arm: come from above, and only with the tray out. The front wall of the machine stands 31 mm behind the back edge of the
    plate and is 243.5 high: nothing of the gripper that is lower may reach further back than 74 mm behind the middle of the plate.
    The boxes under "solid" in spec.json with "tray out" in their name are true ONLY with the tray at its outer end; with the tray inside
    there is nothing in front of the machine.
    """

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
        self._flap_line = size["flap angle over tray front"]

    def move_tray(self, fraction: float) -> None:
        """0 = tray inside, 1 = outside. The flap has no motor: the tray pushes it open, and it shuts by itself behind the tray."""
        self.slide_tray_to(self.tray.start + fraction * (self.tray.end - self.tray.start))

    def slide_tray_to(self, mm: float) -> None:
        """The same in mm from the place inside."""
        self.tray.slide_to(mm)
        self.flap.turn_to(self.flap_angle(mm))

    def flap_angle(self, mm: float) -> float:
        """Where the flap stands when the tray is this far out: 0 = shut, 90 = lying open under the tray.

        It starts when the tray touches it, follows the push, and falls open ahead of the tray over the last part.
        """
        front = self._front_inside - mm                     # of the tray, behind the front of the machine
        line = self._flap_line
        if front >= line[0][0]:
            return float(line[0][1])
        for (y1, angle1), (y2, angle2) in zip(line, line[1:]):
            if front >= y2:
                return angle1 + (angle2 - angle1) * (y1 - front) / (y1 - y2)
        return float(line[-1][1])

    def open_cuvette_door(self, fraction: float) -> None:
        """The small door in the front, opened by hand. It must be shut before a plate is measured."""
        self.cuvette_door.open_to(fraction)

    def move_cuvette(self, fraction: float) -> None:
        """The holder for the cuvette: 0 = in, 1 = out. The machine moves it on command. Open the door first; what the real machine
        does when the door is shut stands in no document."""
        self.cuvette_holder.open_to(fraction)

    def open_cuvette_port(self, fraction: float) -> None:
        """Both in the right order, for a film: first the door (by hand), then the holder (by the machine)."""
        if not 0 <= fraction <= 1:
            raise ValueError(f"the cuvette port opens from 0 to 1, not to {fraction!r}")
        self.open_cuvette_door(min(1.0, fraction * 1.5))
        self.move_cuvette(max(0.0, fraction * 3 - 2))
