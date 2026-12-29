"""The better look for a plain Viewer3D of PyLabRobot that shows a Hamilton STAR, with one call and without another server in the program.

    viewer = Viewer3D(room, open_browser=False)
    show_star(viewer)                   # anywhere between these two lines, or after the second
    await viewer.start()

The address of the viewer stays `viewer.url`, and whoever reads `viewer.fs_port` later, such as the overlay in src/twin, gets the page with the
look. For this a small server (Front) stands before the viewer's own one. What the page shows first is worked out from what stands on the deck
when the page is opened, so the call may come before the robot has its carriers.
"""

import importlib
import importlib.util
import weakref
from typing import Callable, List, Optional, Tuple

from pylabrobot.hamilton.star import STARDevice
from pylabrobot.resources import Resource
from pylabrobot.visualizer3D import Viewer3D

from src.plr_collisions.front import Addon, Front
from src.plr_models import hamilton_carriers

from .look import View, better_look

# Where somebody stands who works at the robot and looks in under the arm: two steps before its front, a little to the left, with the eyes not much
# higher than the deck. From higher up the arm hides the channels, and straight from the front they stand behind each other.
AT_THE_DECK = (-0.62, -1, 0.28)
INTO = (0.3, -0.55, 1)       # along the trough and steeply down, to see how high the liquid stands
ABOVE_DECK = 300        # mm over the deck that belong to the picture: the tips, and the lower half of the channels while they are up
# The front window: in PyLabRobot's model a sheet of 14 mm that begins 324 mm above the table. Hinge and angle are an estimate from the photo of the open
# STARlet in the maker's brochure; the true window with its frame, its lamp and its gas springs is not modelled.
HOOD = {"models": ["STARlet", "STAR", "STARPlus"], "deep": [-8, 8], "above": 300, "hinge": 552, "turn": 135}
PANELS = ("#twin-workflow", "#twin-drawer")       # they lie over the picture, so its middle is the middle of what they leave free


def show_star(viewer: Viewer3D, dress: Optional[Callable[[STARDevice], object]] = None) -> Viewer3D:
    """Gives the page of this viewer the look of this folder. Returns the viewer.

    `dress` is called once for every robot in the room, now and when one comes later (a script that starts again brings a new one). It gives the
    robot better shapes. Without it, `improve` of src/plr_models/hamilton_star is taken if that folder is there, and else `dress` of
    src/plr_models/hamilton_carriers. The level of the liquid in the troughs is always drawn.
    """
    if getattr(viewer, "_shows_star", False):
        return viewer
    viewer._shows_star = True
    _dress_all(viewer.root, dress or _better_shapes())
    front: List[Front] = []
    start_files, stop = viewer._start_file_server, viewer.stop

    def start_with_front() -> None:
        start_files()
        _put_before(viewer, front)

    async def stop_both() -> None:
        while front:
            front.pop().close()
        await stop()

    viewer.stop = stop_both
    if viewer._httpd is not None:           # it runs already
        _put_before(viewer, front)
    else:
        viewer._start_file_server = start_with_front
    return viewer


def _better_shapes() -> Callable[[STARDevice], object]:
    if importlib.util.find_spec("src.plr_models.hamilton_star") is None:
        return hamilton_carriers.dress
    return importlib.import_module("src.plr_models.hamilton_star").improve


def _dress_all(root: Resource, dress: Callable[[STARDevice], object]) -> None:
    done: List[weakref.ref] = []            # by identity: for PyLabRobot two new robots are equal

    def look_at(thing: Resource) -> None:
        for one in [thing, *thing.get_all_children()]:
            if isinstance(one, STARDevice) and not any(known() is one for known in done):
                done.append(weakref.ref(one))
                dress(one)

    look_at(root)
    root.register_did_assign_resource_callback(look_at)


def _put_before(viewer: Viewer3D, front: List[Front]) -> None:
    look = better_look(numbers=True, menu=False, closed_panels=True, beside=PANELS, solid=True, hood=HOOD)
    addon = Addon(look.name, look.folder, {"settings.json": lambda: {**look.data["settings.json"](), "views": views_of(viewer.root)}},
                  changes=look.changes)
    before = Front(viewer, [hamilton_carriers.vessel_liquid(), addon])
    before.open(behind=viewer.fs_port)
    viewer.fs_port = before.port
    front.append(before)


def views_of(root: Resource) -> List[dict]:
    """The views for the buttons, the first one first. A box is two corners in mm in the frame of `root`."""
    star = next((one for one in [root, *root.get_all_children()] if isinstance(one, STARDevice)), None)
    if star is None:
        return [{"name": "Everything", "box": None, "from": (-0.45, -1, 0.7)}]
    work = work_box(star)
    troughs = [thing for thing in star.deck.get_all_children() if thing.category == "trough"]
    return [_view(View("At the deck", work, AT_THE_DECK)),
            _view(View("Near", _near(star, work), AT_THE_DECK)),
            *[_view(View("Into the trough", _box(trough), INTO)) for trough in troughs[:1]],
            _view(View("Whole robot", _box(star), (-0.45, -1, 0.35))),
            _view(View("From above", work, (0, -0.06, 1)))]


def _near(star: STARDevice, work: Tuple[tuple, tuple]) -> Tuple[tuple, tuple]:
    """Only what stands on the carriers, and the tips over it."""
    boxes = [_box(thing) for thing in star.deck.get_all_children() if thing.category in ("tip_rack", "plate", "trough", "tube_rack") and
             any("carrier" in str(above.category) for above in _above(thing))]
    if not boxes:
        return work
    low, high = (tuple(pick(box[end][k] for box in boxes) for k in range(3)) for end, pick in ((0, min), (1, max)))
    return low, (high[0], high[1], max(high[2], work[1][2] - 90))


def _above(thing: Resource):
    while thing.parent is not None:
        thing = thing.parent
        yield thing


def work_box(star: STARDevice) -> Tuple[tuple, tuple]:
    """All carriers on the deck and the room for the tips above them. Without a carrier, the whole deck."""
    carriers = [thing for thing in star.deck.children if "carrier" in str(thing.category)]
    boxes = [_box(thing) for thing in carriers] or [_box(star.deck)]
    low = tuple(min(box[0][k] for box in boxes) for k in range(3))
    high = tuple(max(box[1][k] for box in boxes) for k in range(3))
    return low, (high[0], high[1], max(high[2], low[2] + ABOVE_DECK))


def _box(thing: Resource) -> Tuple[tuple, tuple]:
    at = thing.get_absolute_location()
    return (at.x, at.y, at.z), (at.x + thing.get_absolute_size_x(), at.y + thing.get_absolute_size_y(), at.z + thing.get_absolute_size_z())


def _view(view: View) -> dict:
    return {"name": view.name, "box": view.box, "from": view.from_}
