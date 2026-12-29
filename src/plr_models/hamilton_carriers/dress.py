"""Puts our 3D models on Hamilton's carriers and troughs. Only the picture changes: no place, no size and nothing that the robot reads.

    from src.plr_models.hamilton_carriers import dress
    dress(star)             # everything that stands on its deck, and everything that is put there later

Do it before the viewer starts: PyLabRobot's viewer asks each resource once how it looks. What is put on the deck afterwards is always right.
Every resource without a model here is left alone.

A dressed thing gets two attributes. `mesh` is read by PyLabRobot's viewer. `solid_pieces` is read by our own collision check
(src/plr_collisions/boxes.py) and says which parts of its box are really solid: the walls, and not the air between them.
"""

import json
import warnings
from pathlib import Path
from typing import Callable, Dict, List

from pylabrobot.resources import Resource

from src.plr_models.common.parts import NOTHING

from .inside import inside_of

HERE = Path(__file__).parent
TROUGH_CARRIER, TROUGH = "Trough_CAR_5R60_A00", "hamilton_1_trough_60mL_Vb"
CARRIERS = {                # PyLabRobot's `model` -> our folder
    TROUGH_CARRIER: "trough_carrier_5x60",
    "hamilton_tip_carrier_L5": "tip_carrier_5",
    "hamilton_plate_carrier_L5_ac": "plate_carrier_5_ac",
}
OFF = 2.0                   # mm: so far beside its pocket nothing can stand


def _model(path: Path, **more) -> dict:
    # `whole` tells our script in the page that nothing of the viewer's own stand-in may be seen beside the model
    return {"path": str(path), "units": "m", "up": "Z", "whole": True, **more}


def _spec(folder: str) -> dict:
    return json.loads((HERE / folder / "spec.json").read_text(encoding="utf-8"))


def _pieces(folder: str) -> List[tuple]:
    return [(tuple(entry["box"][:3]), tuple(entry["box"][3:])) for entry in _spec(folder)["solid"]]


PIECES = {folder: _pieces(folder) for folder in ("trough_60ml", *CARRIERS.values())}
POCKETS = next(feature["value"] for feature in _spec("trough_carrier_5x60")["features"] if feature["what"] == "pocket places")


def _trough(resource: Resource) -> None:
    # `liquid` goes to the page with the model; static/hamilton_liquid.js draws the level from it
    resource.mesh = _model(HERE / "trough_60ml" / "trough.glb", liquid=inside_of(resource).for_the_page())
    resource.solid_pieces = PIECES["trough_60ml"]
    _stands_beside_its_pocket(resource)


def _carrier(resource: Resource) -> None:
    folder = CARRIERS[resource.model]
    resource.mesh = _model(HERE / folder / "carrier.glb")
    resource.solid_pieces = PIECES[folder]
    for place in resource.children:         # an empty model: else the viewer lays a coloured sheet on each place
        place.mesh = _model(NOTHING)


LOOKS: Dict[str, Callable[[Resource], None]] = {TROUGH: _trough, **dict.fromkeys(CARRIERS, _carrier)}


def dress(resource: Resource) -> Resource:
    """Dresses `resource`, all that stands in it, and all that will be put into it. Calling it twice does no harm."""
    _dress_all(resource)
    if not getattr(resource, "_dresses_newcomers", False):
        resource._dresses_newcomers = True
        resource.register_did_assign_resource_callback(_dress_all)      # also called for what comes to its children
    return resource


def _dress_all(resource: Resource) -> None:
    for each in (resource, *resource.get_all_children()):
        look = LOOKS.get(getattr(each, "model", None))
        if look is not None:
            look(each)


def _stands_beside_its_pocket(trough: Resource) -> None:
    """PyLabRobot 1.0.0b1 has the 4th place of this carrier 7 mm too far back. The robot goes where PyLabRobot says, so we change nothing and say it."""
    place = trough.parent
    if place is None or place.location is None or getattr(place.parent, "model", None) != TROUGH_CARRIER:
        return
    off = min((place.location.y - y for y in POCKETS), key=abs)
    if abs(off) > OFF:
        warnings.warn(f"{trough.name!r} stands {abs(off):.0f} mm {'behind' if off > 0 else 'before'} the real pocket of {place.parent.name!r}: "
                      "PyLabRobot's place for it is wrong, and the robot goes to that wrong place. Take another place of this carrier.", stacklevel=2)
