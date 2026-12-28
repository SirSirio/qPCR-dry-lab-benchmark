"""The shape of the inside of tubes, wells and tips: how high a volume stands in them, in the picture and for the end of a tip.

A thing may bring its own shape, as `PROFILE`, a list of (radius, height) in mm. Without it, one of these is taken by its size.
"""

import math
from functools import cached_property

from pylabrobot.resources import Container, Tip, Well

# A 20 uL filter tip: 0.5 mm wide at the end. PyLabRobot and Opentrons give only its length and its volume. Estimate from the shape of the drawn tip
TIP = ((0.0, 0.27), (4.0, 0.42), (12.0, 0.85), (20.0, 1.35), (28.0, 1.9))
# A 0.2 mL tube of a strip: a cone with a round end, then nearly straight. The usual shape; a maker's drawing was not used
STRIP_TUBE = ((0.0, 0.7), (0.8, 1.25), (10.5, 2.55), (20.0, 2.75))
EPPENDORF = ((0.0, 1.0), (1.2, 1.8), (17.5, 4.6), (37.0, 5.0))


def is_round(container: Container) -> bool:
    return not (isinstance(container, Well) and container.cross_section_type.value == "rectangle")


def inside_of(thing: Container | Tip) -> dict:
    """{"kind": "round" or "box", "at": the middle, "profile": [[height, half width in x, half width in y], ...]}"""
    middle = [thing.get_size_x() / 2, thing.get_size_y() / 2]
    floor = 0 if isinstance(thing, Tip) else thing._material_z_thickness or 0
    if own := getattr(thing, "PROFILE", None):          # src/plr_models/gel_parts
        return _round(middle, floor, [(z, r) for r, z in own])
    if isinstance(thing, Tip):
        return _round(middle, 0, TIP)
    if not is_round(thing) or thing.max_volume <= 60:
        wide, deep, high = thing.get_size_x() / 2, thing.get_size_y() / 2, thing.get_size_z()
        return {"kind": "box", "at": middle, "profile": [[floor, wide, deep], [high, wide, deep]]}
    return _round(middle, floor, EPPENDORF if thing.max_volume > 600 else STRIP_TUBE)


def _round(middle: list[float], floor: float, profile) -> dict:
    return {"kind": "round", "at": middle, "profile": [[floor + z, r, r] for z, r in profile]}


class Inside:
    """Volume and height. Heights in mm over the floor of the inside, volumes in uL (a cubic millimetre)."""

    def __init__(self, shape: dict):
        self._factor = 4 if shape["kind"] == "box" else math.pi
        floor = shape["profile"][0][0]
        self._profile = [(z - floor, wide, deep) for z, wide, deep in shape["profile"]]

    @cached_property
    def height(self) -> float:
        return self._profile[-1][0]

    def volume_to(self, height: float) -> float:
        """How much stands below this height, if it is full to there."""
        whole = 0.0
        for (z0, a0, b0), (z1, a1, b1) in zip(self._profile, self._profile[1:]):
            if height <= z0:
                break
            share = min((height - z0) / (z1 - z0), 1)
            a, b = a0 + (a1 - a0) * share, b0 + (b1 - b0) * share
            middle = (a0 + a) / 2 * (b0 + b) / 2
            whole += self._factor * (z1 - z0) * share / 6 * (a0 * b0 + 4 * middle + a * b)     # exact for straight walls
        return whole

    def height_of(self, volume: float) -> float:
        """How high so much stands."""
        low, high = 0.0, self.height
        for _ in range(40):
            half = (low + high) / 2
            low, high = (half, high) if self.volume_to(half) < volume else (low, half)
        return high
