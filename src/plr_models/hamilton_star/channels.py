"""The true shape of the pipetting channels, on the resources that PyLabRobot itself makes and moves.

A channel of PyLabRobot is a box that goes to the front and back and up and down. A real one has two parts: a carriage on the rails of the
arm (front and back only), and the module that goes up and down in it. So:

    PyLabRobot's channel        keeps its size, its place and all that PyLabRobot knows of it, and gets the shape of the module
    its tip mounting shaft      gets the shape of the stop disc, on which the tips sit
    ChannelCarriage             is new, a neighbour of the channel on the arm. Its y is always the y of its channel, its height never changes

Channels 0, 2, 4, 6 hang on the right rail of the arm, 1, 3, 5, 7 on the left one, turned by half a turn.
"""

import json
import re
import weakref
from pathlib import Path
from typing import Dict, List, Optional

from pylabrobot.resources import Coordinate, Resource
from pylabrobot.visualizer3D import Viewer3D

FOLDER = Path(__file__).resolve().parent
SPEC = json.loads((FOLDER / "spec.json").read_text(encoding="utf-8"))
VALUES = {feature["what"]: feature["value"] for feature in SPEC["features"]}
ARM, CHANNEL, SHAFT = "hamilton_legacy_star_dual_rail_arm", "pipette_channel", "tip_mounting_shaft"      # PyLabRobot's own names
NUMBER = re.compile(r"^(.*)pipette_channel_(\d+)$")


def glb(name: str) -> dict:
    return {"path": str(FOLDER / f"{name}.glb"), "units": "m", "up": "Z"}


class ChannelCarriage(Resource):
    """What holds a channel on the arm. It has no place of its own to the front and back: it is where its channel is."""

    @property
    def channel(self) -> Optional[Resource]:
        if self.parent is None:
            return None
        wanted = self.name.replace("channel_carriage_", "pipette_channel_")
        return next((part for part in self.parent.children if part.name == wanted), None)

    @property
    def location(self) -> Optional[Coordinate]:
        channel, own = self.channel, self._location
        return own if own is None or channel is None or channel.location is None else self.beside(channel.location)

    @location.setter
    def location(self, location: Optional[Coordinate]) -> None:
        Resource.location.fset(self, location)

    @staticmethod
    def beside(channel: Coordinate) -> Coordinate:
        """Its place on the arm when the channel is there. Its shape is measured from the underside of the arm, which is z = 0."""
        return Coordinate(channel.x, channel.y, 0)


# Name of a channel -> its carriages. After a restart there is a new robot of the same name, and for PyLabRobot it is equal to the old one: hence
# a list, in which only the very same carriage counts as the same.
_carriages: Dict[str, List["weakref.ref[ChannelCarriage]"]] = {}


def dress_channel(channel: Resource) -> None:
    """Give a channel of the large arm its shape, and its carriage. Does nothing the second time."""
    arm, name = channel.parent, NUMBER.match(channel.name)
    if arm is None or arm.model != ARM or name is None or channel.location is None:
        return
    number = int(name[2])
    side = "left" if number % 2 else "right"
    channel.mesh = glb(f"channel_{side}")
    carriage_name = f"{name[1]}channel_carriage_{number}"
    carriage = next((part for part in arm.children if part.name == carriage_name), None)
    if carriage is None:
        # Two kinds in turn on each side: the motor of one stands in a hole of the next one.
        carriage = ChannelCarriage(carriage_name, channel.get_size_x(), channel.get_size_y(), 296, category="channel_carriage",
                                   model=f"hamilton_star_channel_carriage_{side}_{number // 2 % 2 + 1}")
        arm.assign_child_resource(carriage, location=ChannelCarriage.beside(channel.location))
    carriage.mesh = glb(carriage.model.replace("hamilton_star_channel_", ""))
    known = [ref for ref in _carriages.get(channel.name, []) if ref() is not None and ref() is not carriage]
    _carriages[channel.name] = [*known, weakref.ref(carriage)]
    _follow_in_every_viewer()


def dress_shaft(shaft: Resource) -> None:
    if shaft.parent is not None and shaft.parent.category == CHANNEL:
        shaft.mesh = glb("stop_disc")


def dress_arm(arm: Resource) -> None:
    """The two long screws under the arm that move the carriages. They belong to the arm and stand still on it."""
    if arm.model != ARM:
        return
    out, high, axis = VALUES["spindle from axis"], VALUES["spindle height"], SPEC["arm"]["axis_x"]
    for side, x in (("left", axis - out), ("right", axis + out)):
        name = f"{arm.name}_spindle_{side}"
        if not any(part.name == name for part in arm.children):
            spindle = Resource(name, 12, 628, 12, category="spindle", model="hamilton_star_channel_spindle")
            arm.assign_child_resource(spindle, location=Coordinate(x - 6, 40, high - 6))
        next(part for part in arm.children if part.name == name).mesh = glb("spindle")


def _follow_in_every_viewer() -> None:
    """A viewer that is told where a channel is hears in the same moment where its carriage is.

    The place comes from the message and not from the model: whoever lets the channels glide sends places on the way, and PyLabRobot's
    model knows only where the way ends. So every page that shows moving channels gets it, without knowing of carriages.
    """
    if getattr(Viewer3D._enqueue, "moves_carriages", False):
        return
    enqueue = Viewer3D._enqueue

    def with_carriage(self, name, state):
        enqueue(self, name, state)
        if "location" not in state:
            return
        for ref in _carriages.get(name, ()):
            carriage = ref()
            if carriage is not None and carriage.parent is not None and carriage.get_root() is self.root:
                place = state["location"]
                beside = ChannelCarriage.beside(Coordinate(place["x"], place["y"], place["z"]))
                enqueue(self, carriage.name, {**carriage.serialize_state(), "location": beside.serialize()})

    with_carriage.moves_carriages = True
    Viewer3D._enqueue = with_carriage
