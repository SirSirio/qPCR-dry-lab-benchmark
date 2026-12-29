"""One call that gives a STARlet and all that stands on its deck their better shapes."""

import importlib.util

from pylabrobot.resources import Resource

from .channels import CHANNEL, GRIPPER, HEAD96, SHAFT, dress_arm, dress_channel, dress_gripper, dress_head96, dress_shaft

# The carriers and troughs are a package of their own. Without it only the arm and the channels change.
dress_carriers = None
if importlib.util.find_spec("src.plr_models.hamilton_carriers") is not None:
    from src.plr_models.hamilton_carriers import dress as dress_carriers

# The same for the housing with its window, the deck and the waste block.
dress_frame = None
if importlib.util.find_spec("src.plr_models.hamilton_frame") is not None:
    from src.plr_models.hamilton_frame import dress as dress_frame


def improve(star: Resource) -> Resource:
    """Better shapes for the frame, the deck, the channels, the arm, the carriers and the troughs of `star`: for what is there now, and for all that comes later.

    PyLabRobot makes the arm and the channels only in `setup()`, so it does not matter whether this is called before or after it.
    It changes no size and no place, only what the 3D viewer draws. Calling it twice does no harm.
    """
    _dress_all(star)
    if dress_carriers is not None:
        dress_carriers(star)                # sees by itself to what comes later
    if dress_frame is not None:
        dress_frame(star)                   # this one, too
    if not getattr(star, "_improves_newcomers", False):         # a mark on the robot itself: for PyLabRobot two new robots are equal
        star._improves_newcomers = True
        star.register_did_assign_resource_callback(_dress_all)
    return star


def _dress_all(resource: Resource) -> None:
    for part in [resource, *resource.get_all_children()]:
        _dress(part)


def _dress(part: Resource) -> None:
    if part.category == "x_arm":
        dress_arm(part)
    elif part.category == CHANNEL:
        dress_channel(part)
    elif part.category == SHAFT:
        dress_shaft(part)
    elif part.category == HEAD96:
        dress_head96(part)
    elif part.category == GRIPPER:
        dress_gripper(part)
