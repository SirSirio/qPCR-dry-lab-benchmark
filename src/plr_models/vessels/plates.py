"""Which plates we know, and the true inside of their wells. The numbers with their sources stand in the spec.json of each folder.

    from src.plr_models.vessels import inside_of
    inside_of(plate["A1"][0]).height(50)        # uL -> mm above the lowest point of the inside

The well of a plate has no model name in PyLabRobot, so it is found by its plate. A trough of Hamilton is answered by hamilton_carriers.
"""

import json
from functools import lru_cache
from pathlib import Path
from typing import Dict, Optional

from pylabrobot.resources import Plate, Resource, Well

from src.plr_models import hamilton_carriers

from .shapes import Inside, piled, trough_with_pits

HERE = Path(__file__).parent
FOLDERS = {                                         # PyLabRobot's `model` -> our folder
    "cor_96_wellplate_360uL_Fb": "corning_96_flat",
    "cor_falcon_96_wellplate_250uL_Rb": "falcon_96_u",
    "cor_axy_96_wellplate_500uL_Ub": "axygen_96_v",
    "Eppendorf_96_wellplate_250ul_Vb": "eppendorf_96_pcr",
    "nest_1_troughplate_195000uL_Vb": "nest_1_trough",
}
# The inside alone, without a 3D model of the plate. Bio-Rad HSP9601, from Opentrons (Apache 2.0), shared-data/labware/definitions/2/
# biorad_96_wellplate_200ul_pcr/5.json. It is the PCR plate of our first lab.
ONLY_INSIDE = {
    "biorad_96_wellplate_200uL_Vb": {
        "inside": [["sphere", 0, 1.21, 1.42, 1.42], ["cone", 1.21, 1.87, 2.81, 3.0], ["cone", 1.87, 8.58, 3.0, 4.98],
                   ["cone", 8.58, 10.14, 4.98, 5.44], ["cone", 10.14, 14.57, 5.44, 5.44]],
        "well floor": 1.49, "well middle": [2.73, 2.73]},
}


@lru_cache(maxsize=None)
def values(model: str) -> Optional[Dict[str, object]]:
    """what -> value of a plate that we know, else None."""
    if model in ONLY_INSIDE:
        return ONLY_INSIDE[model]
    if model not in FOLDERS:
        return None
    spec = json.loads((HERE / FOLDERS[model] / "spec.json").read_text(encoding="utf-8"))
    return {feature["what"]: feature["value"] for feature in spec["features"]}


@lru_cache(maxsize=None)
def _inside(model: str, box_floor: float) -> Inside:
    """`box_floor`: how high PyLabRobot's box of the well begins above the underside of the plate."""
    v = values(model)
    if "inside" in v:
        pieces = piled(v["inside"])
    else:
        pieces = trough_with_pits(v["depth"], v["trough at the rim"], v["trough at the floor"], v["pit depth"], v["pit"], v["pit floor"], v["pitch"], v["count"])
    return Inside(pieces, round(v["well floor"] - box_floor, 4), tuple(v["well middle"]))


def inside_of(vessel: Resource):
    """The true inside of a well or of one of Hamilton's troughs; None if we have not measured it.

    What comes back answers `height`, `volume`, `surface`, `rim`, `brimful` and `floor` in the same way for both."""
    plate = vessel.parent
    if isinstance(vessel, Well) and isinstance(plate, Plate) and values(plate.model or "") is not None:
        return _inside(plate.model, vessel.location.z)
    return hamilton_carriers.inside_of(vessel)


def solid_of(plate: Plate) -> list:
    """What of a plate one can bump into: [{"what", "box": [x0, y0, z0, x1, y1, z1]}] in mm, in the frame of PyLabRobot's plate.

    Boxes only: a round well is a square hole as wide as its rim, from its floor up. Its true walls are in `inside_of(well)`. Empty for a
    plate that we do not know."""
    if plate.model not in FOLDERS:
        return []
    return json.loads((HERE / FOLDERS[plate.model] / "spec.json").read_text(encoding="utf-8"))["solid"]
