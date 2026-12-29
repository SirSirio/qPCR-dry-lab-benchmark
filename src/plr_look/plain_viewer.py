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
import math
import os
import secrets
import weakref
from pathlib import Path
from typing import Callable, List, Optional, Tuple

import pylabrobot.hamilton.star.resource_model as star_parts
from pylabrobot.hamilton.star import STARDevice
from pylabrobot.resources import Coordinate, Resource
from pylabrobot.visualizer3D import Viewer3D

from src.plr_collisions.front import Addon, Front
from src.plr_models import hamilton_carriers, vessels
from src.plr_models.common.parts import NOTHING

from .findings import Findings
from .look import View, better_look

# Where somebody stands who works at the robot and looks in under the arm: two steps before its front, a little to the left, with the eyes not much
# higher than the deck. From higher up the arm hides the channels, straight from the front they stand behind each other, and from further left the
# post and the gas spring of the window stand before the tips.
AT_THE_DECK = (-0.56, -1, 0.285)
UNDER_THE_ARM = 334.7 - 22  # mm over the deck's own corner: the underside of the arm, and room for the camera
OPENING = 42            # degrees, for a camera so near
# Files of PyLabRobot for what comes in setup(): the gripper, the loader and its tray.
THEIR_PARTS = ("hamilton_star_iswap_*.glb", "iswap_*.glb", "hamilton_star_autoload_sled.glb", "hamilton_starlet_autoload_loading_tray.glb",
               "starlet_autoload_tray_belt_frame.glb")
ABOVE_DECK = 300        # mm over the deck that belong to the picture: the tips, and the lower half of the channels while they are up
# The front window: in PyLabRobot's model a sheet of 14 mm that begins 324 mm above the table. Hinge and angle are an estimate from the photo of the open
# STARlet in the maker's brochure. The STARlet has a window of its own that is folded up already, see src/plr_models/hamilton_frame.
HOOD = {"models": ["STAR", "STARPlus"], "deep": [-8, 8], "above": 300, "hinge": 552, "turn": 135}
WASTE = ((950, 420, 160), (1075, 130, 400))        # mm on the STARlet: the point that the view "Waste" looks at, and its camera
BENCH = {"device": "device"}     # a white lab bench under what has this category, see static/bench.js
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
    viewer._findings = Findings()           # filled by show_findings, see findings.py
    _dress_all(viewer.root, dress or better_shapes())
    _look_again(viewer)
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


def _look_again(viewer: Viewer3D) -> None:
    """PyLabRobot's viewer asks each thing once what it is and keeps the answer. But the deck of a STAR becomes another one in `setup()`: then it knows
    that it has a loader, and has the belt of it at its front, and no cover. So before each new scene we take back the answers that are no longer true."""
    scene_message = viewer._scene_message

    def with_what_is_true(*arguments, **more):
        for thing in [viewer.root, *viewer.root.get_all_children()]:
            known = viewer._known_models.get(thing.name)
            if known is not None and known.get("model") != getattr(thing, "model", None):
                del viewer._known_models[thing.name]
        return scene_message(*arguments, **more)

    viewer._scene_message = with_what_is_true


def better_shapes() -> Callable[[STARDevice], object]:
    robot = hamilton_carriers.dress
    if importlib.util.find_spec("src.plr_models.hamilton_star") is not None:
        robot = importlib.import_module("src.plr_models.hamilton_star").improve         # the carriers, too

    def dress(star: STARDevice) -> None:
        robot(star)
        vessels.dress(star)
    return dress


def _soon(viewer: Viewer3D) -> List[str]:
    """The addresses at which the page will ask for the shapes that come with `setup()`, so that it can read them before."""
    ours = Path(__file__).resolve().parents[1] / "plr_models"
    files = [NOTHING, *ours.glob("hamilton_star/*.glb"), *ours.glob("hamilton_frame/*.glb"), *ours.glob("vessels/tip_models/*.glb"), *(file for name in THEIR_PARTS for file in Path(star_parts.__file__).parent.glob(name))]
    urls = []
    for path in sorted({os.path.realpath(file) for file in files}):
        name = viewer._mesh_ids.setdefault(path, secrets.token_hex(8) + ".glb")         # as `_register_meshes` does it
        viewer._mesh_files[name] = path
        urls.append(f"mesh/{name}")
    return urls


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
    addon = Addon(look.name, look.folder, {"settings.json": lambda: {**look.data["settings.json"](), "views": views_of(viewer.root), **limits_of(viewer.root), "soon": _soon(viewer), "bench": BENCH}},
                  changes=look.changes)
    before = Front(viewer, [hamilton_carriers.vessel_liquid(), addon, viewer._findings.addon()])
    before.open(behind=viewer.fs_port)
    viewer.fs_port = before.port
    front.append(before)


def views_of(root: Resource) -> List[dict]:
    """The views for the buttons, the first one first. A box is two corners in mm in the frame of `root`."""
    star = next((one for one in [root, *root.get_all_children()] if isinstance(one, STARDevice)), None)
    if star is None:
        return [{"name": "Everything", "box": None, "from": (-0.45, -1, 0.7)}]
    work = work_box(star)
    labware = star.deck.get_all_children()
    into = [_under_the_arm(star, f"Into the {name}", next(thing for thing in labware if thing.category == name), steep, beside)
            # 12 mm to the right of a trough: else the first channel stands before all the others
            for name, steep, beside in (("trough", 58, 12), ("plate", 64, 0)) if any(thing.category == name for thing in labware)]
    for one in into:
        if one["name"] == "Into the trough":
            _while_they_draw(star, one, next(thing for thing in labware if thing.category == "trough"))
    low, high = work
    waste = [_into_the_waste(star)] if star.model == "STARlet" else []        # of the others we have not built the waste
    return [_view(View("At the deck", work, AT_THE_DECK)),
            _view(View("Near", _near(star, work), AT_THE_DECK)),
            *into,
            _with_the_arm(star),
            *waste,
            _view(View("Whole robot", _box(star), (-0.45, -1, 0.35)))]


def _into_the_waste(star: STARDevice) -> dict:
    """From the right front corner, inside the housing and under the arm, which stands over the waste when the tips fall: the steel on which the tips slide down, and the bag in which they lie."""
    at, eye = (_place(star) + Coordinate(*point) for point in WASTE)
    return {"name": "Waste", "box": None, "from": None, "at": (at.x, at.y, at.z), "eye": (eye.x, eye.y, eye.z), "opening": 58}


def _under_the_arm(star: STARDevice, name: str, thing: Resource, steep: float, beside: float) -> dict:
    """A camera held under the arm, before the labware and close to it. From above one sees only the arm, and it is not cut open. Here one looks into the
    vessel also while the channels work in it. `steep`: degrees; `beside`: mm."""
    low, high = _box(thing)
    at = ((low[0] + high[0]) / 2, (low[1] + high[1]) / 2, high[2])
    up = _place(star.deck).z + UNDER_THE_ARM - at[2]
    return {"name": name, "box": None, "from": None, "at": at, "eye": (at[0] + beside, at[1] - up / math.tan(math.radians(steep)), at[2] + up), "opening": OPENING}


def _while_they_draw(star: STARDevice, view: dict, trough: Resource) -> None:
    """Eight tips fill a trough of 19 mm: from before it one would see only the black tubes. From its right side one sees them go in, on both sides of its middle wall."""
    low, high = _box(trough)
    x, y, z = (low[0] + high[0]) / 2, (low[1] + high[1]) / 2, high[2]
    view["over"] = low, high
    view["work"] = {"at": (x - 4, y - 5, z - 30), "eye": (x + 81, y - 5, z + 95), "opening": 45}


def _with_the_arm(star: STARDevice) -> dict:
    """Before the arm, and always along with it: x counts from its left end."""
    deck = _place(star.deck)
    return {"name": "Channels and arm", "box": None, "from": None, "along": True, "eye": (22, deck.y - 358, deck.z + 219), "at": (152, deck.y + 132, deck.z + 229), "opening": 42}


def limits_of(root: Resource) -> dict:
    """Where the camera cannot go. `levels`: the heights of the deck and of the bench. `walls`: boxes behind which there would be nothing in the picture but a grey sheet."""
    star = next((one for one in [root, *root.get_all_children()] if isinstance(one, STARDevice)), None)
    if star is None:
        return {}
    levels = [_place(star.deck).z + 100, _place(star).z]        # the plate on which the carriers stand lies 100 mm over the deck's own corner
    if not hasattr(star, "solid_pieces") or importlib.util.find_spec("src.plr_models.hamilton_frame") is None:
        return {"levels": levels}
    at = _place(star)
    pieces = importlib.import_module("src.plr_models.hamilton_frame.dress").SPEC["solid"]
    boxes = [piece["box"] for piece in pieces if piece["what"].startswith("side sheet")]
    walls = [((at.x + x0, at.y + y0, at.z + z0), (at.x + x1, at.y + y1, at.z + z1)) for x0, y0, z0, x1, y1, z1 in boxes]
    return {"levels": levels, "walls": walls}


def _near(star: STARDevice, work: Tuple[tuple, tuple]) -> Tuple[tuple, tuple]:
    """Only what stands on the carriers, and the tips over it."""
    boxes = [_box(thing) for thing in star.deck.get_all_children() if thing.category in ("tip_rack", "plate", "trough", "tube_rack") and
             any("carrier" in str(above.category) for above in _above(thing))]
    if not boxes:
        return work
    low, high = (tuple(pick(box[end][k] for box in boxes) for k in range(3)) for end, pick in ((0, min), (1, max)))
    return low, (high[0], high[1], max(high[2], work[1][2] - 45))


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
    at = _place(thing)
    return (at.x, at.y, at.z), (at.x + thing.get_absolute_size_x(), at.y + thing.get_absolute_size_y(), at.z + thing.get_absolute_size_z())


def _place(thing: Resource) -> Coordinate:
    """Its corner as the viewer sees it. `get_absolute_location` refuses a robot that stands in no room, because then nobody gave it a place."""
    root = thing.get_root()
    return (root.location or Coordinate.zero()) + (Coordinate.zero() if thing is root else thing.get_location_wrt(root))


def _view(view: View) -> dict:
    return {"name": view.name, "box": view.box, "from": view.from_}
