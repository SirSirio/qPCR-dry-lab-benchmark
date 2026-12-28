"""How fast an OT-2 is, each number with its source.

"opentrons": read in Opentrons' public source code, github.com/Opentrons/opentrons, version 8.2.0. The file stands behind each number:
    defaults    api/src/opentrons/config/defaults_ot2.py
    driver      api/src/opentrons/drivers/smoothie_drivers/constants.py
    waypoints   api/src/opentrons/motion_planning/waypoints.py
    p20         shared-data/pipette/definitions/2/general/eight_channel/p20/2_1.json and geometry/ and liquid/ beside it
    deck        shared-data/deck/definitions/5/ot2_standard.json
"estimate": nobody publishes it, so it is our choice.
"""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Known:
    value: float
    unit: str
    source: str


KNOWN = {
    # ---- the gantry and the two mounts
    "speed": Known(400, "mm/s", "opentrons, driver: DEFAULT_AXES_SPEED, for all axes together"),
    "x_most": Known(600, "mm/s", "opentrons, defaults: X_MAX_SPEED"),
    "y_most": Known(400, "mm/s", "opentrons, defaults: Y_MAX_SPEED"),
    "z_most": Known(125, "mm/s", "opentrons, defaults: Z_MAX_SPEED"),
    "x_push": Known(3000, "mm/s2", "opentrons, defaults: X_ACCELERATION"),
    "y_push": Known(2000, "mm/s2", "opentrons, defaults: Y_ACCELERATION"),
    "z_push": Known(1500, "mm/s2", "opentrons, defaults: Z_ACCELERATION"),
    "xy_home_speed": Known(80, "mm/s", "opentrons, driver: XY_HOMING_SPEED"),
    "z_home_speed": Known(50, "mm/s", "estimate: it is set in the motor board, not in the public code"),
    "home_rest": Known(1.5, "s", "estimate: each axis leaves its switch and touches it once more, slowly"),
    "between": Known(0.02, "s", "estimate: the motor board answers between two moves"),
    # ---- ways
    "arc_margin": Known(10, "mm", "opentrons, waypoints: DEFAULT_GENERAL_ARC_Z_MARGIN above the highest thing, or above the height that is asked for"),
    "retract_margin": Known(2, "mm", "opentrons, defaults: Z_RETRACT_DISTANCE, so far below its home a mount may travel"),
    # ---- the pipette P20 8-Channel GEN2
    "home_height": Known(237.4, "mm", "opentrons: the home of the mounts, 218 (driver: HOMED_POSITION), and the nozzles 19.4 above it (p20: nozzleOffset)"),
    "press_speed": Known(10, "mm/s", "opentrons, p20: pickUpTipConfigurations"),
    "press_way": Known(11, "mm", "opentrons, p20: pickUpTipConfigurations. The motor stalls when the tip sits, so the nozzle does not go so far"),
    "tip_overlap": Known(8.25, "mm", "opentrons, p20: tipOverlaps, so far a nozzle goes into a tip"),
    "eject_speed": Known(15, "mm/s", "opentrons, p20: dropTipConfigurations"),
    "plunger_home_speed": Known(30, "mm/s", "opentrons, p20: plungerHomingConfigurations"),
    "plunger_top": Known(19.5, "mm", "opentrons, p20: plungerPositionsConfigurations"),
    "plunger_bottom": Known(-8.5, "mm", "opentrons, p20"),
    "plunger_blowout": Known(-13, "mm", "opentrons, p20"),
    "plunger_drop": Known(-31.6, "mm", "opentrons, p20"),
    "ul_per_mm": Known(0.785, "uL/mm", "opentrons, p20: shaftULperMM"),
    "flow": Known(7.6, "uL/s", "opentrons, p20: default flow rate; a program may choose another one"),
    "most_volume": Known(20, "uL", "opentrons, p20"),
    # ---- the fixed trash, seen from the corner of slot 1: the middle of its opening
    "trash_x": Known(265 + 29.285 + 107.11 / 2, "mm", "opentrons, deck: fixedTrash"),
    "trash_y": Known(271.5 - 2.835 + 165.67 / 2, "mm", "opentrons, deck: fixedTrash"),
    "trash_top": Known(82, "mm", "opentrons, deck: fixedTrash"),
    # ---- how things fall
    "gravity": Known(9810, "mm/s2", "physics"),
}


def __getattr__(name: str) -> float:
    """speeds.Z_MOST is KNOWN["z_most"].value"""
    if name.lower() in KNOWN and name.isupper():
        return KNOWN[name.lower()].value
    raise AttributeError(name)


class Straight:
    """One straight move from `start` to `end`, (x, y, z) in mm: soft start, steady speed, soft stop, as the motor board plans it.

    `speed`: along the way. No axis goes faster or pushes harder than it can.
    """

    def __init__(self, start, end, speed: float | None = None):
        self.start, self.end = tuple(start), tuple(end)
        way = [b - a for a, b in zip(self.start, self.end)]
        self.length = math.hypot(*way)
        self.seconds = self.top = self.push = 0.0
        if self.length < 1e-6:
            return
        shares = [abs(one) / self.length for one in way]
        limits = [(share, *(KNOWN[f"{axis}_{what}"].value for what in ("most", "push"))) for share, axis in zip(shares, "xyz") if share > 1e-9]
        top = min([speed or KNOWN["speed"].value, *(most / share for share, most, _ in limits)])
        self.push = min(push / share for share, _, push in limits)
        self.top = min(top, math.sqrt(self.length * self.push))         # a short way never reaches the full speed
        self.seconds = self.length / self.top + self.top / self.push

    def at(self, t: float) -> tuple[float, float, float]:
        """The place after `t` seconds."""
        if t >= self.seconds or not self.seconds:
            return self.end
        ramp = self.top / self.push
        if t < ramp:
            gone = self.push * t * t / 2
        elif t > self.seconds - ramp:
            gone = self.length - self.push * (self.seconds - t) ** 2 / 2
        else:
            gone = self.top * (t - ramp / 2)
        share = gone / self.length
        return tuple(a + (b - a) * share for a, b in zip(self.start, self.end))
