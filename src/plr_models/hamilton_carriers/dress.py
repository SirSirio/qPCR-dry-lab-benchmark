"""Puts our 3D models on Hamilton's carriers and troughs. Only the picture changes: no place, no size and nothing that the robot reads.

    from src.plr_models.hamilton_carriers import dress
    dress(star)             # everything that stands on its deck, and everything that is put there later

Do it before the viewer starts: PyLabRobot's viewer asks each resource once how it looks. What is put on the deck afterwards is always right.
Every resource without a model here is left alone.
"""

import json
import warnings
from pathlib import Path
from typing import Callable, Dict

from pylabrobot.resources import Resource

from src.plr_models.common.parts import NOTHING

from .inside import inside_of

HERE = Path(__file__).parent
CARRIER = "Trough_CAR_5R60_A00"
TROUGH = "hamilton_1_trough_60mL_Vb"
OFF = 2.0                   # mm: so far beside its pocket nothing can stand


def _model(path: Path, **more) -> dict:
    # `whole` tells our script in the page that nothing of the viewer's own stand-in may be seen beside the model
    return {"path": str(path), "units": "m", "up": "Z", "whole": True, **more}


def _values(folder: str) -> dict:
    spec = json.loads((HERE / folder / "spec.json").read_text(encoding="utf-8"))
    return {feature["what"]: feature["value"] for feature in spec["features"]}


POCKETS = _values("trough_carrier_5x60")["pocket places"]


def _trough(resource: Resource) -> None:
    # `liquid` goes to the page with the model; static/hamilton_liquid.js draws the level from it
    resource.mesh = _model(HERE / "trough_60ml" / "trough.glb", liquid=inside_of(resource).for_the_page())
    _stands_beside_its_pocket(resource)


def _carrier(resource: Resource) -> None:
    resource.mesh = _model(HERE / "trough_carrier_5x60" / "carrier.glb")
    for place in resource.children:         # an empty model: else the viewer lays a coloured sheet into each pocket
        place.mesh = _model(NOTHING)


LOOKS: Dict[str, Callable[[Resource], None]] = {CARRIER: _carrier, TROUGH: _trough}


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
    if place is None or place.location is None or getattr(place.parent, "model", None) != CARRIER:
        return
    off = min((place.location.y - y for y in POCKETS), key=abs)
    if abs(off) > OFF:
        warnings.warn(f"{trough.name!r} stands {abs(off):.0f} mm {'behind' if off > 0 else 'before'} the real pocket of {place.parent.name!r}: "
                      "PyLabRobot's place for it is wrong, and the robot goes to that wrong place. Take another place of this carrier.", stacklevel=2)
