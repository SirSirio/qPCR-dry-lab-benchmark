"""Puts our 3D models on the plates that we know, with the liquid at its true level. Only the picture changes: no place, no size, no volume.

    from src.plr_models.vessels import dress, well_liquid
    dress(star)                                                         # all plates on its deck, and those that are put there later
    Front(Viewer3D(star, open_browser=False), [well_liquid()])          # the page that draws the liquid

`dress(star, clear=True)` shows the Corning plate in the clear version of the same mould. The number that PyLabRobot has for it (3603) is a
black plate with a clear bottom: in that one the level is seen from above, but not from the side.

Do it before the viewer starts: PyLabRobot's viewer asks each resource once how it looks. Every other plate is left alone.
"""

from functools import partial

from pylabrobot.resources import Plate, Resource

from src.plr_models.common.parts import NOTHING

from .plates import FOLDERS, HERE, inside_of


def dress(resource: Resource, clear: bool = False) -> Resource:
    """Dresses `resource`, all that stands in it, and all that will be put into it. Calling it twice does no harm."""
    _dress_all(resource, clear)
    if not getattr(resource, "_dresses_new_plates", False):
        resource._dresses_new_plates = True
        resource.register_did_assign_resource_callback(partial(_dress_all, clear=clear))
    return resource


def _dress_all(resource: Resource, clear: bool) -> None:
    for each in (resource, *resource.get_all_children()):
        if isinstance(each, Plate) and each.model in FOLDERS:
            _plate(each, clear)


def _model(path, **more) -> dict:
    # `whole` tells the script in the page that nothing of the viewer's own stand-in may be seen beside the model
    return {"path": str(path), "units": "m", "up": "Z", "whole": True, **more}


def _plate(plate: Plate, clear: bool) -> None:
    folder = HERE / FOLDERS[plate.model]
    other = folder / "plate_clear.glb"
    plate.mesh = _model(other if clear and other.is_file() else folder / "plate.glb")
    shape = inside_of(plate.get_all_items()[0]).for_the_page()          # the same for all: so the viewer sends it once for a kind of plate
    for well in plate.get_all_items():
        well.mesh = _model(NOTHING, wells=shape)                        # the walls belong to the plate; the well itself is only its liquid
