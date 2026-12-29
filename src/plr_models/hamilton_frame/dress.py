"""Puts our 3D models on what PyLabRobot calls the STARlet itself: its housing with the deck, the waste block and the parts beside them.

    from src.plr_models.hamilton_frame import dress
    dress(star)             # `improve` of hamilton_star does it already

No place, no size and nothing that the robot reads is changed. A part gets two attributes: `mesh` for PyLabRobot's viewer, and `solid_pieces` for our
collision check (src/plr_collisions/boxes.py). Only for the STARlet: a STAR or STARplus keeps PyLabRobot's shapes.
"""

import json
from pathlib import Path

from pylabrobot.hamilton.star import STARDevice
from pylabrobot.resources import Resource

from src.plr_models.common.parts import mesh

HERE = Path(__file__).resolve().parent
SPEC = json.loads((HERE / "spec.json").read_text(encoding="utf-8"))
MODEL = "STARlet"
SHAPES = {                                  # PyLabRobot's `category` -> our file
    "waste_block": "waste_block.glb",
    "core_grippers": "gripper_holder.glb",
    "autoload_loading_tray": "tray.glb",
    "autoload_sled": "loader.glb",
    "deck": "belt.glb",                     # what PyLabRobot draws for the deck is only what is at its front: a cover, and after `setup()` the belt of the loader
    "left_extension_housing": "left_housing.glb",
}
HOLDER = "hamilton_core_gripper_1000ul_5ml_on_waste"        # the older holder stands beside the block and has another shape


def dress(resource: Resource) -> Resource:
    """Dresses every STARlet in `resource`, and what `setup()` adds to it. Calling it twice does no harm."""
    for star in [resource, *resource.get_all_children()]:
        if isinstance(star, STARDevice) and star.model == MODEL:
            _dress_star(star)
            if not getattr(star, "_dresses_its_frame", False):
                star._dresses_its_frame = True
                star.register_did_assign_resource_callback(_dress_parts)
    return resource


def _dress_star(star: STARDevice) -> None:
    star.mesh = mesh(HERE / "frame.glb")
    star.solid_pieces = pieces("frame")
    _dress_parts(star)


def _dress_parts(resource: Resource) -> None:
    for part in [resource, *resource.get_all_children()]:
        file = SHAPES.get(part.category)
        if file is None or (part.category == "core_grippers" and part.model != HOLDER):
            continue
        part.mesh = mesh(HERE / file)
        if part.category in SPEC["solid_of"]:
            part.solid_pieces = pieces(part.category)


def pieces(what: str) -> list:
    """The solid boxes of the frame, or of one of its parts in the frame of that part: [((x0, y0, z0), (x1, y1, z1)), ...]"""
    entries = SPEC["solid"] if what == "frame" else SPEC["solid_of"][what]
    return [(tuple(entry["box"][:3]), tuple(entry["box"][3:])) for entry in entries]
