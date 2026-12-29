"""The true shape of the pipetting channels, on the resources that PyLabRobot itself makes and moves.

A channel of PyLabRobot is a box that goes to the front and back and up and down. A real one has two parts: a carriage on the rails of the
arm (front and back only), and the module that goes up and down in it. So:

    PyLabRobot's channel        keeps its size, its place and all that PyLabRobot knows of it, and gets the shape of the module
    its tip mounting shaft      gets the shape of the stop disc, on which the tips sit
    its arm, its 96-head        get theirs; the shafts of the head are drawn with the head
    its iswap head              gets the round shaft that comes down with the gripper
    ChannelCarriage             is new, a neighbour of the channel on the arm. Its y is always the y of its channel, its height never changes
    IswapColumn                 is new, the same for the gripper
    SleeveEnd                   is new, the lowest part of the black sleeve. Without a tip it reaches down to the steel ring

Channels 0, 2, 4, 6 hang on the right rail of the arm, 1, 3, 5, 7 on the left one, turned by half a turn. The last one on each side stands in front,
where one sees it whole. It has a finer shape than those behind it.
"""

import json
import re
import weakref
from pathlib import Path
from typing import Dict, List, Optional

from pylabrobot.resources import Coordinate, Resource
from pylabrobot.resources.n_channel_pipettes import TipMountingShaft
from pylabrobot.visualizer3D import Viewer3D

from src.plr_models.common.parts import NOTHING, mesh

FOLDER = Path(__file__).resolve().parent
SPEC = json.loads((FOLDER / "spec.json").read_text(encoding="utf-8"))
VALUES = {feature["what"]: feature["value"] for feature in SPEC["features"]}
ARM, CHANNEL, SHAFT, HEAD96, GRIPPER = "hamilton_legacy_star_dual_rail_arm", "pipette_channel", "tip_mounting_shaft", "head96", "iswap_head"       # PyLabRobot's own names
NUMBER = re.compile(r"^(.*)pipette_channel_(\d+)$")


def glb(name: str) -> dict:
    return mesh(FOLDER / f"{name}.glb")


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


class IswapColumn(ChannelCarriage):
    """What holds the gripper on the arm, in the same way. PyLabRobot has a shape for it in its package and does not draw it; ours has its sizes."""

    @property
    def channel(self) -> Optional[Resource]:
        return None if self.parent is None else next((part for part in self.parent.children if part.category == GRIPPER), None)


class SleeveEnd(Resource):
    """The lowest part of the sleeve, a child of the channel. A tip pushes it up into the sleeve; its place says so, because the viewer hears of new places
    at once and of new shapes only with a new scene."""

    @property
    def location(self) -> Optional[Coordinate]:
        shaft = None if self.parent is None else next((part for part in self.parent.children if isinstance(part, TipMountingShaft)), None)
        if self._location is None or shaft is None:
            return self._location
        return Coordinate(0, 0, 0.2 if shaft.has_tip() else VALUES["steel seen below the sleeve"] - VALUES["stop disc length"])

    @location.setter
    def location(self, location: Optional[Coordinate]) -> None:
        Resource.location.fset(self, location)


# Name of a channel, or of the head of the gripper -> its carriages. After a restart there is a new robot of the same name, and for PyLabRobot it is equal to the old one: hence
# a list, in which only the very same carriage counts as the same.
_carriages: Dict[str, List["weakref.ref[ChannelCarriage]"]] = {}


def dress_channel(channel: Resource) -> None:
    """Give a channel of the large arm its shape, and its carriage. Does nothing the second time."""
    arm, name = channel.parent, NUMBER.match(channel.name)
    if arm is None or arm.model != ARM or name is None or channel.location is None:
        return
    number = int(name[2])
    side = "left" if number % 2 else "right"
    there = {part.name: part for part in arm.children}
    in_front = f"{name[1]}pipette_channel_{number + 2}" not in there
    channel.mesh = glb(f"channel_{side}" if in_front else f"channel_{side}_plain")
    carriage_name = f"{name[1]}channel_carriage_{number}"
    carriage = there.get(carriage_name)
    if carriage is None:
        carriage = ChannelCarriage(carriage_name, channel.get_size_x(), channel.get_size_y(), 296, category="channel_carriage",
                                   model=f"hamilton_star_channel_carriage_{side}")
        arm.assign_child_resource(carriage, location=ChannelCarriage.beside(channel.location))
    # Two kinds in turn on each side: the motor of one stands in a hole of the next. The fine one in front is of the second kind, which is right for 4, 8, 12 and 16 channels.
    carriage.mesh = glb(f"carriage_{side}" if in_front else f"carriage_{side}_plain_{number // 2 % 2 + 1}")
    _follow(channel, carriage)
    if not any(isinstance(part, SleeveEnd) for part in channel.children):
        end = SleeveEnd(f"{name[1]}sleeve_end_{number}", channel.get_size_x(), channel.get_size_y(), 8.5, category="sleeve_end", model="hamilton_star_sleeve_end")
        end.mesh = glb("sleeve_end")
        channel.assign_child_resource(end, location=Coordinate(0, 0, 0))
    before = there.get(f"{name[1]}pipette_channel_{number - 2}")            # PyLabRobot makes them one by one: until now that one was in front
    if before is not None and before.mesh == glb(f"channel_{side}"):
        dress_channel(before)


def dress_gripper(head: Resource) -> None:
    """The gripper of the large arm: a column on the left rails, and in it the shaft that goes up and down with the hand."""
    arm = head.parent
    if arm is None or arm.model != ARM or head.location is None:
        return
    head.mesh = glb("iswap_shaft")
    column = next((part for part in arm.children if isinstance(part, IswapColumn)), None)
    if column is None:
        column = IswapColumn(head.name.replace(GRIPPER, "iswap_column"), head.get_size_x(), head.get_size_y(), 417, category="iswap_column", model="hamilton_star_iswap_column")
        column.mesh = glb("iswap_column")
        arm.assign_child_resource(column, location=ChannelCarriage.beside(head.location))
    _follow(head, column)


def _follow(leader: Resource, carriage: ChannelCarriage) -> None:
    known = [ref for ref in _carriages.get(leader.name, []) if ref() is not None and ref() is not carriage]
    _carriages[leader.name] = [*known, weakref.ref(carriage)]
    _follow_in_every_viewer()


def dress_shaft(shaft: Resource) -> None:
    if shaft.parent is not None and shaft.parent.category == CHANNEL:
        shaft.mesh = glb("stop_disc")


def dress_arm(arm: Resource) -> None:
    """The bars with their rails, the front plate, the troughs for the cables, the two long screws of the carriages: all one piece, all moves with X."""
    if arm.model == ARM:
        arm.mesh = glb("arm")


def dress_head96(head: Resource) -> None:
    """The head with its 96 stop discs in one piece. A tip hangs on its shaft as before."""
    head.mesh = glb("head96")
    for shaft in head.children:
        if shaft.category == SHAFT:
            shaft.mesh = mesh(NOTHING)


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
