"""The shape of the inside of tubes, wells and tips, for the liquids in the picture: half the width at some heights, in mm.

They only decide how high a volume stands in the picture. The protocol does not use them. A thing may bring its own, as `PROFILE`, a list of
(radius, height). Without it, one of these is taken by its size.
"""

from pylabrobot.resources import Container, Tip

from .world import is_round

# A 20 uL filter tip: 0.5 mm wide at the end. PyLabRobot and Opentrons give only its length and its volume. Estimate from the shape of the drawn tip
TIP = ((0.0, 0.27), (4.0, 0.42), (12.0, 0.85), (20.0, 1.35), (28.0, 1.9))
# A 0.2 mL tube of a strip: a cone with a round end, then nearly straight. The usual shape; a maker's drawing was not used
STRIP_TUBE = ((0.0, 0.7), (0.8, 1.25), (10.5, 2.55), (20.0, 2.75))
EPPENDORF = ((0.0, 1.0), (1.2, 1.8), (17.5, 4.6), (37.0, 5.0))


def inside_of(thing: Container | Tip) -> dict:
    """{"kind": "round" or "box", "at": the middle, "profile": [[height, half width in x, half width in y], ...]}"""
    middle = [thing.get_size_x() / 2, thing.get_size_y() / 2]
    if own := getattr(thing, "PROFILE", None):          # src/plr_models/gel_parts: (radius, height) from the floor up
        return _round(middle, 0 if isinstance(thing, Tip) else thing._material_z_thickness or 0, [(z, r) for r, z in own])
    if isinstance(thing, Tip):
        return _round(middle, 0, TIP)
    floor = thing._material_z_thickness or 0
    if not is_round(thing) or thing.max_volume <= 60:
        wide, deep, high = thing.get_size_x() / 2, thing.get_size_y() / 2, thing.get_size_z()
        return {"kind": "box", "at": middle, "profile": [[floor, wide, deep], [high, wide, deep]]}
    return _round(middle, floor, EPPENDORF if thing.max_volume > 600 else STRIP_TUBE)


def _round(middle: list[float], floor: float, profile) -> dict:
    return {"kind": "round", "at": middle, "profile": [[floor + z, r, r] for z, r in profile]}
