"""What would the arm and the channels of a STARlet run into? Every command is looked at on its whole way, before it is shown.

    from src.plr_models.hamilton_star.collisions import watch
    seen = watch(star)                              # before or after setup(). Then run the script as always
    ...
    for finding in seen.findings:
        print(finding)                              # Step 3, dispense into plate A1 to H1, on the way down: the tips of channels 0 to 7 ...

    watch(star, say=print)                          # tells each finding at once
    watch(star, say=lambda _: show_findings(viewer, seen.findings, say=str))        # in a page with `show_star`: src/plr_look
    watch(star, stop=True)                          # an error ends the script there, before the next command
    watch(star, really={"plate": (0, 0, 10)})       # the true plate stands 10 mm higher than the script believes

It listens to this one simulated robot and changes nothing that it does. The way comes from `trip` in motion.py, the same that moves the picture: up,
then the arm and the channels at the same time, then down. It is looked at in steps of about 1 mm.

`error`: something goes through something, or a tip misses its place. `warning`: it touches, up to half a millimetre deep; our sizes are not more exact.
A tip in its own well, in liquid or on its own spot is right, and nothing is said.

The boxes of the robot stand in spec.json (`solid`). Those of the things on the deck come from `solid_boxes` of src/plr_collisions, so from
`solid_pieces` of a carrier or a plate if it has them. Near the walls of its own well a tip is compared with their true shape by `can_stand` of
src/plr_models/vessels. Without that package the box of the well has to do.

Not looked at: what the gripper and the 96-head do by themselves (only how the arm carries them), and the arm against its own channels.
"""

import asyncio
import importlib
import importlib.util
import inspect
import re
from dataclasses import dataclass, field
from typing import Callable, Dict, Iterable, List, NamedTuple, Optional, Sequence, Tuple

import numpy as np
from pylabrobot.resources import Carrier, Container, Coordinate, ItemizedResource, Resource, TipRack, TipSpot, Trash
from pylabrobot.resources.hamilton.tip_creators import TipDropMethod

from src.plr_collisions.boxes import Box, solids, stands
from src.plr_collisions.check import TOUCH, Finding

from .channels import ARM, GRIPPER, HEAD96, SPEC, VALUES, IswapColumn
from .motion import trip



def _if_there(name: str):
    return importlib.import_module(name) if importlib.util.find_spec(name) is not None else None


vessels = _if_there("src.plr_models.vessels")
FRAME_PIECES = _if_there("src.plr_models.hamilton_frame") and importlib.import_module("src.plr_models.hamilton_frame.dress").SPEC["solid"]

STEP = 0.8                  # mm between two looks: a wall of 1 mm must not slip through between two of them
AXIS = VALUES["axis of the channels"]                   # x of the channels in the frame of the arm
PITCH = VALUES["channel pitch"]
DISC, SEEN = VALUES["stop disc length"], VALUES["steel seen below the sleeve"]
SEAT = 8.0                  # mm that a stop disc goes into its tip
FREE_STEPS = (8.0, 4.0, 2.0, 0.5)       # mm over the floor, see `_room`
PARKED = 2.0                # mm: so far a channel may reach into our box of the parked gripper. Racks at the last place of a carrier are used every day with the gripper beside them,
                            # and there our box of it reaches 1.1 mm into the channels
OWN = 1.5                   # mm: nearer to the middle of a spot than this, it is the channel's own tip
WIDE = 2000.0
# PyLabRobot has the frame of the robot only as a picture. hamilton_frame knows it as boxes. Without that package only these two count, measured in the picture, in mm
# from the corner of the deck.
FRAME = (("deck", (-WIDE, 60, -50), (WIDE, 564, 100)), ("duct at the back", (-WIDE, 564, 100), (WIDE, 628, 183)))
# The case at the left is hollow: the 96-head hangs in it. Its box in PyLabRobot is full, so it counts only if somebody has given it its true pieces.
HOLLOW = ("left_extension_housing", "left_side_panel")
PLAIN = {"waste_block": "the waste block", "autoload_sled": "the loader", "autoload_loading_tray": "the loading tray", "core_grippers": "the small grippers at the waste block",
         "left_extension_housing": "the case at the left"}
BEHIND = ("the arm behind the deck",)                       # it runs on a rail there
PHASES = ("on the way up", "on the way across", "on the way down")


class StarCollision(Exception):
    """Raised by `watch(star, stop=True)`."""


@dataclass(frozen=True)
class StarFinding(Finding):
    """A finding of src/plr_collisions, so its page can show it. `at` and `boxes` count from the corner of the room, the text from the deck."""
    level: str = "error"
    step: str = ""
    text: str = ""

    def __str__(self) -> str:
        return f"{self.step}: {self.text}" if self.step else self.text


class _Part(NamedTuple):
    """A box of the robot. `x` counts from the axis of the channels; y and z from the axis and the stop disc of its channel, or from the deck."""
    name: str
    channel: Optional[int]
    low: Tuple[float, float, float]
    high: Tuple[float, float, float]
    up_and_down: bool = True


class _Thing(NamedTuple):
    """A box on the deck. `owner`: the resource it belongs to."""
    name: str
    owner: Optional[Resource]
    low: Tuple[float, float, float]
    high: Tuple[float, float, float]


@dataclass
class _Tip:
    resource: Resource
    length: float = 0.0                 # below the stop disc
    end: float = 0.5                    # radius of its lower end
    slices: List[tuple] = field(default_factory=list)       # (z from, z to, radius), z from its lower end; radius: the widest there

    def __post_init__(self):
        whole = self.resource.get_size_z()
        self.length = whole - SEAT
        try:
            outside = vessels.tip_shape(self.resource).outside
        except (AttributeError, ValueError):                # no such package, or it does not know this tip
            self.slices = [(0.0, whole, self.resource.get_size_x() / 2)]
        else:
            self.end = outside[0][1]
            self.slices = [(a, b, max(r, q)) for (a, r), (b, q) in zip(outside, outside[1:]) if b > a]


class State(NamedTuple):
    """Where the robot is, in mm on the deck: x of all channels, y and height of the stop disc of each."""
    x: float
    y: Tuple[float, ...]
    z: Tuple[float, ...]


def watch(star, say: Optional[Callable[[StarFinding], object]] = None, stop: bool = False, really: Optional[Dict[str, Sequence[float]]] = None,
          name: Optional[Callable[[str], str]] = None) -> "Watch":
    """See the top of this file. `really`: name of a resource -> how far (x, y, z in mm) it stands from where the script believes it.
    `name`: makes the name of a step from the command in words, for a page that counts its steps in another way."""
    return Watch(star, say, stop, really or {}, name)


class Watch:
    def __init__(self, star, say, stop, really, name=None):
        self.name = name or (lambda words: f"Step {self.commands}, {words}")
        self.star, self.say, self.stop, self.really = star, say, stop, {name: tuple(map(float, by)) for name, by in really.items()}
        self.findings: List[StarFinding] = []
        self.commands = 0
        self._step, self._said, self._through, self._error = "", set(), set(), None
        self._listening = False
        self._rooms: Dict[tuple, Tuple[float, float]] = {}
        self._free_from: Dict[tuple, Dict[float, bool]] = {}
        self._known: Dict[int, tuple] = {}                  # where everything stands on the deck, found once for each way
        self._held: List[Resource] = []
        self._stood, self._still, self._spots, self._tips_at = None, [], [], {}
        _Ears(self)

    def forget(self) -> None:
        """Something may have moved. All places count from the corner of the robot: it need not stand in a room."""
        self._known = {id(self.star): (Coordinate.zero(), self.star.rotation)}

    # ------------------------------------------------------------ one way
    def way(self, start: State, end: State, tips: Sequence[Optional[_Tip]], step: Optional[str] = None, **how) -> List[StarFinding]:
        """Look at the way from `start` to `end`. `how`: what `trip` wants to know, such as `press` and `stairs`."""
        step = self._step if step is None else step
        way = trip([(start.x, 0, 0), *((0, y, z) for y, z in zip(start.y, start.z))], [(end.x, 0, 0), *((0, y, z) for y, z in zip(end.y, end.z))], **how)
        self._held = [tip.resource for tip in tips if tip]
        phase, x, y, z = _looks(way, start.x != end.x or start.y != end.y)
        self.forget()
        things, parts, found = self._things(), self._parts(tips), []
        aims = {0: self._aims(start, tips), 2: self._aims(end, tips)}
        aims[1] = {k: aim for k, aim in aims[0].items() if aims[2].get(k) is aim}         # it stays in its vessel, or over it
        found += self._too_close(y, x, z, step, phase)
        found += self._each_other(x, y, z, parts, step, phase, not found)
        for one in (0, 1, 2):
            some = np.flatnonzero(phase == one)
            if some.size:
                found += self._against_things(x[some], y[some], z[some], parts, tips, things, aims[one], step, one)
        if (phase == 2).any() or aims[1]:
            found += self._arrivals(end, tips, aims[2], step)
        through = {one["channel"] for one in found if one["phase"] == 2 and one["thing"].startswith("the floor of") and one["kind"] == "collision"}
        self._through = {(step, channel) for channel in through} | {one for one in self._through if one[0] == step}
        found = [one for one in found if "text" in one or one["phase"] == 1 or (step, one["channel"]) not in self._through or one["part"] != "the tip"]       # what lies under that floor
        return self._tell(_together(found))

    def _parts(self, tips) -> List[_Part]:
        """Everything of the robot that moves, as boxes."""
        parts = []
        solid = SPEC["solid"]
        for k, tip in enumerate(tips):
            for piece in solid:
                name, frame, box = piece["what"], piece["frame"], piece["box"]
                if frame not in ("channel", "carriage"):
                    continue
                low, high = tuple(box[:3]), tuple(box[3:])
                if k % 2:                                   # it hangs on the left rail, turned by half a turn
                    low, high = (-high[0], -high[1], low[2]), (-low[0], -low[1], high[2])
                if frame == "carriage":
                    base = self._arm_height
                    parts.append(_Part("the " + name.replace(",", " of its"), k, (*low[:2], low[2] + base), (*high[:2], high[2] + base), False))
                elif name != "stop disc" or tip is None:
                    if name == "sleeve" and tip is None:    # without a tip its end reaches lower
                        low = (*low[:2], SEEN - DISC)
                    parts.append(_Part("the " + name, k, (*low[:2], low[2] + DISC), (*high[:2], high[2] + DISC)))
            for z0, z1, r in tip.slices if tip else ():
                parts.append(_Part("the tip", k, (-r, -r, z0 - tip.length), (r, r, z1 - tip.length)))
        arm = self.star.pipettes.arm.resource
        for one in [arm, *arm.children]:
            frame = "arm" if one is arm else "head96" if one.category == HEAD96 else "iswap column" if isinstance(one, IswapColumn) else None
            at = Coordinate(0, 0, 0) if one is arm else one.location
            middle = one.get_size_x() / 2 if frame == "iswap column" else 0
            for piece in solid:
                if piece["frame"] == frame:
                    low, high = _shifted(piece["box"][:3], piece["box"][3:], (at.x + middle, at.y + middle, at.z))
                    name = "arm behind the deck" if "behind" in piece["what"] else "arm" if one is arm else piece["what"].split(",")[0]
                    parts.append(self._of_the_arm(f"the {name}", low, high))
        head = next((one for one in arm.children if one.category == GRIPPER), None)
        if head is not None:
            corner = arm.get_location_wrt(self.star)
            for _, box in solids(head, self._known):
                low, high = _corners(box)
                parts.append(self._of_the_arm("the gripper", *_shifted(low, high, (-corner.x, -corner.y, -corner.z))))
        return parts

    def _of_the_arm(self, name: str, low, high) -> _Part:
        at = self.star.pipettes.arm.resource.location
        return _Part(name, None, *_shifted(low, high, (-AXIS, at.y, at.z)), False)

    @property
    def _arm_height(self) -> float:
        return self.star.pipettes.arm.resource.location.z

    def _at(self, resource: Resource) -> np.ndarray:
        """Where the corner of a thing really is, in mm on the deck."""
        return np.array(stands(resource, self._known)[0].vector()) - stands(self.star.deck, self._known)[0].vector() + self._off(resource)

    def _things(self) -> List[_Thing]:
        """What stands on the deck, really."""
        now = [(id(one), one.location and one.location.vector()) for one in _places(self.star, self.star.pipettes.arm.resource)]
        if now != self._stood:                              # this is the slow part, and nearly always all of it stands as before
            self._rooms.clear(), self._free_from.clear()
            self._stood, self._still, self._spots, self._tips_at = now, self._still_things(), self._find_spots(), {}
        things, carried = list(self._still), {id(tip) for tip in self._held}
        for spot, _ in self._spots:
            for tip in spot.children if isinstance(spot, TipSpot) else ():
                if id(tip) not in carried:                  # a command takes it, and for PyLabRobot it hangs in the rack until that is over
                    if id(tip) not in self._tips_at:
                        at = self._at(tip)
                        self._tips_at[id(tip)] = _Thing(f"the tip in {_named(spot)}", spot, tuple(at), tuple(at + _size(tip)))
                    things.append(self._tips_at[id(tip)])
        return things

    def _still_things(self) -> List[_Thing]:
        """All but the tips."""
        star, deck, known = self.star, self.star.deck, self._known
        racks = [one for one in _all(deck) if isinstance(one, TipRack)]
        leave = {id(star.pipettes.arm.resource), *map(id, racks), *(id(one) for one in star.children if one.category in HOLLOW and not hasattr(one, "solid_pieces"))}
        corner = np.array(stands(deck, known)[0].vector())
        outside = np.array(stands(star, known)[0].vector()) - corner
        if FRAME_PIECES and hasattr(star, "solid_pieces"):
            things = [_Thing(f"the {piece['what']}", None, *_shifted(piece["box"][:3], piece["box"][3:], outside)) for piece in FRAME_PIECES]
        else:
            things = [_Thing(f"the {name}", None, low, high) for name, low, high in FRAME]
        for child in star.children:
            things += [_Thing(_named(owner), owner, *_shifted(*_corners(box), self._off(owner) - corner)) for owner, box in solids(child, known, leave)]
        for rack in racks:
            at = self._at(rack)
            things.append(_Thing(rack.name, rack, tuple(at), tuple(at + _size(rack))))
        return things

    def _find_spots(self) -> List[tuple]:
        """Every well, trough, tip spot and waste, and where the script believes it: so without `really`."""
        corner = np.array(stands(self.star.deck, self._known)[0].vector())
        return [(one, Coordinate(*(np.array(stands(one, self._known)[0].vector()) - corner))) for one in _all(self.star.deck) if isinstance(one, (Container, TipSpot))]

    def _off(self, resource: Optional[Resource]) -> np.ndarray:
        """How far a thing stands from where the script believes it."""
        off = np.zeros(3)
        while resource is not None and self.really:
            off = off + self.really.get(resource.name, (0, 0, 0))
            resource = resource.parent
        return off

    # ------------------------------------------------------------ what each channel wants
    def _aims(self, state: State, tips) -> Dict[int, Resource]:
        """Channel -> the well, trough, spot or waste that the script believes under it. It may go in there, and nowhere else."""
        aims, spots = {}, self._spots
        for k, y in enumerate(state.y):
            best = None
            for one, at in spots:
                long, deep = one.get_size_x(), one.get_size_y()
                if isinstance(one, Trash):                  # PyLabRobot's waste for tips has no width
                    at, long = Coordinate(at.x - 20, at.y, at.z), long + 40
                if at.x <= state.x <= at.x + long and at.y <= y <= at.y + deep and (best is None or long * deep < best[0]):
                    best = long * deep, one
            if best:
                aims[k] = best[1]
        return aims

    def _may(self, part: _Part, thing: _Thing, aims: Dict[int, Resource], tips) -> bool:
        """Is this contact looked at more closely in `_arrivals`, or is it meant?"""
        aim = aims.get(part.channel)
        if aim is None or part.name not in ("the tip", "the sleeve", "the stop disc"):
            return False
        if isinstance(thing.owner, Carrier) and not hasattr(thing.owner, "solid_pieces") and _is_in(aim, thing.owner):
            return True                                     # PyLabRobot's box of a carrier is full; a real one is open under its places
        if isinstance(aim, Trash):
            return thing.owner is aim or getattr(thing.owner, "category", "") == "waste_block"
        if isinstance(aim, TipSpot):
            return thing.owner is aim.parent or thing.owner is aim and tips[part.channel] is None       # a second tip in the same hole is an error
        return _holds(thing.owner, aim)

    # ------------------------------------------------------------ the comparisons
    def _against_things(self, x, y, z, parts, tips, things, aims, step, phase) -> List[dict]:
        low, high = (np.array([getattr(thing, end) for thing in things]) for end in ("low", "high"))
        found = []
        same = np.array([thing.name for thing in things])
        for part in parts:
            at = np.zeros((len(x), 3))
            at[:, 0] = x
            if part.channel is not None:
                at[:, 1] = y[:, part.channel]
                if part.up_and_down:
                    at[:, 2] = z[:, part.channel]
            mine_low, mine_high = at + part.low, at + part.high
            near = np.flatnonzero(((mine_low.min(0) < high + 0.05) & (mine_high.max(0) > low - 0.05)).all(1))
            for n in near:
                thing = things[n]
                if part.name in BEHIND and thing.owner is None or self._may(part, thing, aims, tips):
                    continue
                apart = np.maximum(low[n] - mine_high, mine_low - high[n])          # for each look and each axis
                gap = apart.max(1)
                k = int(gap.argmin())
                if gap[k] > -0.05:                          # beside each other, as things stand on a deck
                    continue
                over = (same == thing.name) & ((low[:, :2] < high[n][:2] + 1) & (high[:, :2] > low[n][:2] - 1)).all(1)          # a wall may consist of several boxes
                first = int(np.flatnonzero(gap <= max(gap[k], -TOUCH) + 1e-9)[0]) if gap[k] < -TOUCH else k
                found.append(dict(kind="collision" if gap[k] < -TOUCH else "touches", part=part.name, channel=part.channel, thing=thing.name, deep=float(-gap[k]), phase=phase, step=step,
                                  higher=float((high[over][:, 2].max() - mine_low[:, 2])[gap < 0].max()), when=first / max(len(x) - 1, 1),
                                  at=(np.maximum(mine_low[first], low[n]) + np.minimum(mine_high[first], high[n])) / 2, boxes=((mine_low[first], mine_high[first]), (low[n], high[n]))))
        return found

    def _too_close(self, y, x, z, step, phase) -> List[dict]:
        """The carriages: their motors stand in holes of each other, which boxes cannot say. The robot's own rule is one width from axis to axis."""
        apart = y[:, :-1] - y[:, 1:]                        # look, pair
        pairs = np.flatnonzero(apart.min(0) < PITCH - 0.03)
        if not pairs.size:
            return []
        n, k = np.unravel_index(apart.argmin(), apart.shape)
        at = np.array([x[n], (y[n, k] + y[n, k + 1]) / 2, z[n, k:k + 2].max() + 80])
        box = at - (4.5, 4.5, 80), at + (4.5, 4.5, 80)
        names = " and ".join(f"{a} and {a + 1}" for a in pairs) if len(pairs) < 3 else f"{pairs[0]} to {pairs[-1] + 1}"
        text = f"channels {names} would " + (f"stand {apart[n, k]:.1f} mm apart, and {PITCH:g} mm from axis to axis is the least" if apart[n, k] > 0 else "pass each other, and they hang on one arm")
        return [dict(kind="collision", part=f"channel {k}", channel=None, thing=f"channel {k + 1}", deep=float(PITCH - apart[n, k]), phase=int(phase[n]), step=step, text=text,
                     when=n / max(len(y) - 1, 1), at=at, boxes=(box, box))]

    def _each_other(self, x, y, z, parts, step, phase, neighbours) -> List[dict]:
        """Sleeves, modules and tips of the channels with each other and with the gripper, which hangs on the same arm."""
        found, between = [], {}
        moving = [part for part in parts if part.channel is not None and part.up_and_down]
        gripper = [part for part in parts if part.name == "the gripper"]
        for i, one in enumerate(moving):
            for other in [two for two in moving[i + 1:] if neighbours and 0 < two.channel - one.channel <= 2] + gripper:
                aside = max(other.low[0] - one.high[0], one.low[0] - other.high[0])
                if aside > 0:                               # they pass each other in x, wherever they are
                    continue
                pair = one.channel, other.channel
                if pair not in between:                     # how they stand to each other at each look, and the least and the most of it
                    dy, dz = (way[:, one.channel] - (way[:, other.channel] if other.channel is not None else 0) for way in (y, z))
                    between[pair] = dy, dz, dy.min(), dy.max(), dz.min(), dz.max()
                dy, dz, y0, y1, z0, z1 = between[pair]
                if max(other.low[1] - one.high[1] - y1, one.low[1] + y0 - other.high[1], other.low[2] - one.high[2] - z1, one.low[2] + z0 - other.high[2]) > 0:
                    continue
                gap = np.maximum.reduce([np.full(len(x), aside), other.low[1] - one.high[1] - dy, one.low[1] + dy - other.high[1],
                                         other.low[2] - one.high[2] - dz, one.low[2] + dz - other.high[2]])
                k = int(gap.argmin())
                if gap[k] < (-PARKED if other.channel is None else -0.1):
                    at = np.array([x[k], y[k, one.channel], z[k, one.channel]])
                    base = np.array([x[k], *((y[k, other.channel], z[k, other.channel]) if other.channel is not None else (0, 0))])
                    boxes = ((at + one.low, at + one.high), (base + other.low, base + other.high))
                    found.append(dict(kind="collision" if gap[k] < -TOUCH else "touches", part=one.name, channel=one.channel, deep=float(-gap[k]), phase=int(phase[k]), step=step,
                                      thing="the gripper" if other.channel is None else f"{other.name[4:]} of channel {other.channel}", when=k / max(len(x) - 1, 1),
                                      at=(np.maximum(boxes[0][0], boxes[1][0]) + np.minimum(boxes[0][1], boxes[1][1])) / 2, boxes=boxes))
        return found

    def _arrivals(self, state: State, tips, aims, step) -> List[dict]:
        """Where the lower ends stand after the way down: in the right well, over the floor, free of the walls; on the right tip, at the right depth."""
        found = []
        for k, aim in aims.items():
            if isinstance(aim, Trash):
                continue
            tip, corner, size = tips[k], self._at(aim), _size(aim)
            beside = np.array([state.x, state.y[k]]) - corner[:2] - size[:2] / 2
            end = state.z[k] - (tip.length if tip else 0)
            here = np.array([state.x, state.y[k], end])

            def add(kind, text, deep, part="the tip" if tip else "the stop disc", thing=_named(aim)):
                box = (here - (0.5, 0.5, 0), here + (0.5, 0.5, tip.length if tip else 8.0))
                found.append(dict(kind=kind, part=part, channel=k, thing=thing, deep=float(deep), phase=2, step=step, text=text, when=1.0, at=here, boxes=(box, (corner, corner + size))))

            if isinstance(aim, TipSpot):
                if aim.children and tip is None:
                    held = aim.children[0]
                    top = self._at(held)[2] + held.get_size_z()
                    seat = top - end
                    if np.hypot(*beside) > OWN:
                        add("collision", f"{{who}} would miss the tip in {{where}} by {np.hypot(*beside):.1f} mm", np.hypot(*beside))
                    elif abs(seat - SEAT) > 0.15 and seat > 0:
                        add("collision" if abs(seat - SEAT) > 1 else "touches", f"{{who}} would go {seat:.1f} mm into the tip in {{where}}, and {SEAT:g} mm is right", abs(seat - SEAT))
                elif tip is not None and np.hypot(*beside) > OWN:
                    add("collision", f"{{who}} would miss the hole of {{where}} by {np.hypot(*beside):.1f} mm", np.hypot(*beside))
                continue
            if end > corner[2] + size[2]:                   # it stays above
                continue
            out = np.abs(beside) - size[:2] / 2
            if out.max() > 0:
                add("collision", f"{{who}} would miss {{where}}: beside it by {out.max():.1f} mm", out.max())
                continue
            one_of = aim.parent if isinstance(aim.parent, ItemizedResource) else aim        # all wells of a plate have one shape
            key = id(one_of), aim.model, *size, tip and tip.resource.model, *np.round([end - corner[2], *beside], 2)
            if key not in self._rooms:                      # the true shape takes a while, and the same place comes again
                self._rooms[key] = self._room(tip, aim, end - corner[2], beside, self._free_from.setdefault(key[:-3] + key[-2:], {}))
            deep, wall = self._rooms[key]
            for kind, much, what in ((None, deep, "the floor"), (None, wall, "the wall")):
                if much > -0.05:
                    kind = "collision" if much > TOUCH else "touches"
                    does = f"go {much:.1f} mm through" if kind == "collision" else f"touch, {much:.1f} mm deep," if much >= 0.05 else "touch, with 0.0 mm of room,"
                    add(kind, f"{{who}} would {does} {what} of {{where}}", max(much, 0.0), thing=f"{what} of {_named(aim)}")
        return found

    @staticmethod
    def _room(tip: Optional[_Tip], vessel: Resource, height: float, beside, free_from: Dict[float, bool]) -> Tuple[float, float]:
        """(mm below the floor, mm in the wall); below zero there is so much room. `height`: of the lower end over PyLabRobot's box of the vessel.
        `free_from`: what is known of this place already. A tip that is free at one height is free above it, too (see `lowest` in vessels), and the
        level of a trough is another one for each command: so the slow comparison is made at a few heights, and not for each level again."""
        if tip is not None and vessels is not None:
            inside = vessels.inside_of(vessel)
            try:
                over = height - inside.floor
                step = next((one for one in FREE_STEPS if one <= over), None)
                if step is not None:
                    if step not in free_from:
                        free_from[step] = vessels.can_stand(tip.resource, vessel, step, *map(float, beside)).beside > 0.1
                    if free_from[step]:
                        return -over, -0.1
                stand = vessels.can_stand(tip.resource, vessel, max(over, 0.0), *map(float, beside))
                return -over, -stand.beside
            except (AttributeError, ValueError):            # it does not know this vessel, or this tip
                pass
        radius = tip.end if tip else 3.5
        try:
            floor = vessel.material_z_thickness or 0.0
        except NotImplementedError:
            floor = 0.0
        return floor - height, float(max(np.abs(beside) + radius - np.array([vessel.get_size_x(), vessel.get_size_y()]) / 2))

    # ------------------------------------------------------------ in words
    def _tell(self, found: List[dict]) -> List[StarFinding]:
        told = []
        corner = self.star.deck.get_location_wrt(self.star.get_root())
        move = np.array([corner.x, corner.y, corner.z])
        for one in found:
            key = one["step"], one["part"], one["thing"], one["kind"]
            if key in self._said:
                continue
            self._said.add(key)
            text = f"{PHASES[one['phase']]} {_words(one)}, at x {one['at'][0]:.0f}, y {one['at'][1]:.0f}, height {one['at'][2]:.0f} mm on the deck"
            finding = StarFinding(kind=one["kind"], part=_who(one), thing=one["things"], at=tuple(map(float, one["at"] + move)), depth=one["deep"], gap=0.0, when=one["when"], stop=one["when"],
                                  boxes=tuple(_box(name, *(np.asarray(end) + move for end in ends)) for name, ends in zip((_who(one), one["things"]), one["boxes"])),
                                  level="error" if one["kind"] == "collision" else "warning", step=one["step"], text=text)
            told.append(finding)
            self.findings.append(finding)
            if self.say:
                self.say(finding)
            if self.stop and finding.level == "error" and self._error is None:
                self._error = StarCollision(str(finding))
        return told

    def raise_error(self) -> None:
        error, self._error = self._error, None
        if error is not None:
            raise error

    @property
    def errors(self) -> List[StarFinding]:
        return [one for one in self.findings if one.level == "error"]

    @property
    def warnings(self) -> List[StarFinding]:
        return [one for one in self.findings if one.level == "warning"]


# ---------------------------------------------------------------- arithmetic
def _looks(way, across: bool):
    """The times at which the way is looked at: arrays of phase (0 up, 1 across, 2 down), x, y and z of all channels."""
    ends = np.cumsum([0.0, *(seconds for _, seconds in way._phases)])
    times = sorted({*np.arange(0, way.seconds, 0.004), *ends, way.seconds})
    places = np.array([way.at(t) for t in times])                                   # look, part, axis
    far = np.concatenate([[0.0], np.abs(np.diff(places, axis=0)).max((1, 2)).cumsum()]) + 1e-9 * np.arange(len(times))        # mm of the quickest part
    looks = np.union1d(np.arange(0, far[-1], STEP), np.interp(ends, times, far))
    places = np.stack([[np.interp(looks, far, places[:, part, axis]) for axis in range(3)] for part in range(places.shape[1])]).transpose(2, 0, 1)
    times = np.interp(looks, far, times)
    x, y, z = places[:, 0, 0], places[:, 1:, 1], places[:, 1:, 2]
    if across:
        phase = np.searchsorted(ends[1:3], times - 1e-6, side="left")
    else:                                                   # only up or down, and perhaps some up and some down: that is down
        phase = np.full(len(times), 2 if (z[-1] < z[0]).any() else 0)
    return phase, x, y, z


def _named(resource: Resource) -> str:
    """plate A1, and not plate_well_A1. What the script did not name itself gets a plain name."""
    above = resource.parent
    if resource.category in PLAIN:
        return PLAIN[resource.category]
    return f"{above.name} {resource.name.split('_')[-1]}" if isinstance(above, ItemizedResource) else resource.name


def _corners(box: Box) -> Tuple[tuple, tuple]:
    """The upright box around a box that may be turned."""
    c, s = abs(np.cos(np.radians(box.turn))), abs(np.sin(np.radians(box.turn)))
    x, y = (c * box.size[0] + s * box.size[1]) / 2, (s * box.size[0] + c * box.size[1]) / 2
    return (box.x - x, box.y - y, box.bottom), (box.x + x, box.y + y, box.top)


def _all(resource: Resource) -> List[Resource]:
    return resource.get_all_children()


def _places(resource: Resource, arm: Resource) -> Iterable[Resource]:
    """What can be put somewhere else: all but the arm and the wells and spots of a plate or rack."""
    if resource is not arm:
        yield resource
        if not isinstance(resource, ItemizedResource):
            for child in resource.children:
                yield from _places(child, arm)


def _size(resource: Resource) -> np.ndarray:
    return np.array([resource.get_size_x(), resource.get_size_y(), resource.get_size_z()])


def _shifted(low, high, by) -> Tuple[tuple, tuple]:
    return tuple(float(a + b) for a, b in zip(low, by)), tuple(float(a + b) for a, b in zip(high, by))


def _box(name: str, low, high) -> Box:
    return Box(name, *(float(v) for v in (low + high) / 2), size=tuple(float(v) for v in high - low))


def _is_in(resource: Optional[Resource], other: Resource) -> bool:
    while resource is not None and resource is not other:
        resource = resource.parent
    return resource is not None


def _holds(owner: Optional[Resource], vessel: Resource) -> bool:
    """Is `owner` the vessel itself, or the plate of this well?"""
    return owner is vessel or owner is vessel.parent and hasattr(owner, "get_all_items")


# ---------------------------------------------------------------- words
def _together(found: List[dict]) -> List[dict]:
    """One line for what eight channels do in the same way. The deepest counts, and the first moment. A tip that hits a plate goes on into its carrier: only the first is told."""
    groups: Dict[tuple, dict] = {}
    for one in found:
        thing = one["thing"]
        family = re.sub(r"[A-P][0-9]+$", "", thing)          # the eight wells of a column are one
        if " of channel " in thing:
            family = "channel"
        key = one["part"], family, one["kind"], one["phase"], "channel" in one and one["channel"] is None and one["part"]
        known = groups.get(key)
        if known is None:
            groups[key] = {**one, "channels": {one["channel"]}, "all things": [thing]}
            continue
        channels, things = known["channels"] | {one["channel"]}, known["all things"] + [thing] * (thing not in known["all things"])
        worst = max(known, one, key=lambda each: each["deep"])
        groups[key] = {**worst, "when": min(known["when"], one["when"]), "channels": channels, "all things": things, "higher": max(known.get("higher", 0), one.get("higher", 0))}
    worse = {(one["part"], one["all things"][0]) for one in groups.values() if one["kind"] == "collision"}
    groups = {key: one for key, one in groups.items() if one["kind"] == "collision" or (one["part"], one["all things"][0]) not in worse}
    told = sorted(groups.values(), key=lambda one: (one["kind"] != "collision", one["phase"], one["when"], -one["deep"]))
    for one in told:
        names = one["all things"]
        one["things"] = names[0] if len(names) == 1 else f"{names[0]} to {names[-1].split()[-1]}"
    return told


def _who(one: dict) -> str:
    channels = sorted(k for k in one["channels"] if k is not None)
    if not channels:
        return one["part"]
    part = one["part"]
    if len(channels) == 1:
        return f"{part} of channel {channels[0]}"
    row = f"{channels[0]} to {channels[-1]}" if len(channels) > 2 and channels == list(range(channels[0], channels[-1] + 1)) else ", ".join(map(str, channels[:-1])) + f" and {channels[-1]}"
    return f"{part}s of channels {row}" if not part.endswith(("motor", "bearings", "belt")) else f"{part} of channels {row}"


def _words(one: dict) -> str:
    if "text" in one:
        where = one["things"].replace("the floor of ", "").replace("the wall of ", "")
        return one["text"].format(who=_who(one), where=where)
    if one["kind"] == "touches":
        return f"{_who(one)} would touch {one['things']} ({one['deep']:.1f} mm)"
    if one["phase"] == 1 and one.get("higher"):
        return f"{_who(one)} would hit {one['things']}: {one['higher']:.1f} mm too low"
    return f"{_who(one)} would go {one['deep']:.1f} mm into {one['things']}"


# ---------------------------------------------------------------- listening to the robot
class _Ears:
    """Hears what the simulated robot is told, on this one robot only. PyLabRobot's simulator says where a command ends; the way in between is worked out here from
    the numbers in the command, as the page does it. Works beside a page that lets the picture glide: a command is looked at before it is carried out."""

    def __init__(self, seen: Watch):
        self.seen, self.star = seen, seen.star
        self.deep = 0                                       # commands inside one another
        self.quiet = False                                  # the way of this command is known already
        self.start: Optional[State] = None                  # before the moves that are not looked at yet
        self.waiting = None
        self.zero = None
        setup = self.star.setup

        async def with_ears(*args, **kwargs):
            done = await setup(*args, **kwargs)
            self._listen()
            return done
        self.star.setup = with_ears
        if self._ready():
            self._listen()

    def _ready(self) -> bool:
        pipettes = getattr(self.star, "pipettes", None)
        arm = getattr(getattr(pipettes, "arm", None), "resource", None)
        return bool(arm is not None and arm.model == ARM and pipettes.resources)

    # ------------------------------------------------------------ what is told
    def _listen(self) -> None:
        if self.seen._listening or not self._ready():
            return
        self.seen._listening = True
        pipettes = self.star.pipettes
        arm = pipettes.arm
        write_x, write_yz, answer = arm.update_location_by_reference_point, pipettes.update_location_by_reference_point, pipettes.answer
        pick, drop = pipettes._unchecked_fw_pick_up_tips, pipettes._unchecked_fw_drop_tips

        def x(*args, **kwargs):
            self._moves(across=True)
            write_x(*args, **kwargs)

        def yz(channel, y=None, z=None):
            now = self.now()
            if channel < len(now.y):
                self._moves(across=y is not None and abs(y - now.y[channel]) > 0.05, up=z is not None and z > now.z[channel] + 0.05, down=z is not None and z < now.z[channel] - 0.05)
            write_yz(channel, y=y, z=z)

        async def heard(module, command, **sent):
            if module == "C0" and command in ("AS", "DS") and not self.quiet:
                self._liquid(command, sent)
                return await self._quietly(answer(module, command, **sent))
            return await answer(module, command, **sent)

        async def picked(*args, **sent):
            self._pick(sent)
            return await self._quietly(pick(*args, **sent))

        async def dropped(*args, **sent):
            self._drop(sent)
            return await self._quietly(drop(*args, **sent))

        arm.update_location_by_reference_point, pipettes.update_location_by_reference_point = x, yz
        pipettes.answer, pipettes._unchecked_fw_pick_up_tips, pipettes._unchecked_fw_drop_tips = heard, picked, dropped
        for feature in (arm, pipettes):
            for name in dir(type(feature)):
                if not name.startswith(("_", "request_")) and inspect.iscoroutinefunction(getattr(type(feature), name)) and name not in ("answer", "recorded", "initialize"):
                    setattr(feature, name, self._command(name, getattr(feature, name)))

    async def _quietly(self, command):
        self.quiet = True
        try:
            return await command
        finally:
            self.quiet = False

    def _command(self, name: str, command):
        async def run(*args, **kwargs):
            if self.deep == 0:
                self.seen.raise_error()
                self.seen.commands += 1
                self.seen._step = self.seen.name(_what(name, args, kwargs))
            self.deep += 1
            try:
                done = await command(*args, **kwargs)
            finally:
                self.deep -= 1
                if self.deep == 0:
                    self.look()
            if self.deep == 0:
                self.seen.raise_error()
            return done
        return run

    # ------------------------------------------------------------ where it is
    def now(self) -> State:
        """PyLabRobot answers this for one channel after the other, each time through the whole tree. All hang on the arm, which never leaves its y and height."""
        pipettes = self.star.pipettes
        if self.zero is None or len(self.zero) != len(pipettes.resources):
            self.zero = [(pipettes._modelled_y(k) - one.location.y, pipettes._modelled_z(k) - one.location.z) for k, one in enumerate(pipettes.resources)]
        return State(pipettes.arm.resource.location.x + AXIS, *zip(*((float(one.location.y + y), float(one.location.z + z)) for one, (y, z) in zip(pipettes.resources, self.zero))))

    def tips(self) -> List[Optional[_Tip]]:
        pipettes = self.star.pipettes
        held = [pipettes.get_mounted_tip(k) for k in range(len(pipettes.resources))]
        return [_Tip(tip) if tip is not None else None for tip in held]

    def _moves(self, across: bool = False, up: bool = False, down: bool = False) -> None:
        """A place is about to change. Moves that a robot does together are one way: up, across, down. What does not fit after the others begins a new one."""
        if self.quiet:
            return
        if self.start is not None:
            now = self.now()
            been_across = abs(now.x - self.start.x) > 0.05 or any(abs(a - b) > 0.05 for a, b in zip(now.y, self.start.y))
            been_down = any(b < a - 0.05 for a, b in zip(self.start.z, now.z))
            if up and (been_across or been_down) or across and been_down:
                self.look()
        if self.start is None:
            self.start = self.now()
            try:                                            # if nothing more comes, it is looked at before the page has shown much of it
                self.waiting = asyncio.get_running_loop().call_later(0.01, self.look)
            except RuntimeError:
                pass

    def look(self) -> None:
        """The moves that are not looked at yet."""
        if self.waiting is not None:
            self.waiting.cancel()
        start, self.start, self.waiting = self.start, None, None
        if start is not None and self.now() != start:
            self.seen.way(start, self.now(), self.tips())

    # ------------------------------------------------------------ commands that do more than they say
    def _raised(self, state: State, used: Iterable[int], height: float, tips) -> State:
        """`height`: so high the lowest point of each channel has to be before anything goes across."""
        z = list(state.z)
        for k in used:
            z[k] = max(z[k], height + (tips[k].length if tips[k] else 0))
        return state._replace(z=tuple(z))

    def _over(self, state: State, used: Sequence[int], xs, ys, tenth: float = 0.1) -> State:
        """Channels that are not used are pushed aside, as the robot does it."""
        y = list(state.y)
        for k in used:
            y[k] = int(ys[k]) * tenth
        for k in range(used[0] - 1, -1, -1):
            y[k] = max(y[k], y[k + 1] + PITCH)
        for k in range(used[-1] + 1, len(y)):
            y[k] = min(y[k], y[k - 1] - PITCH)
        return state._replace(x=int(xs[used[-1]]) * tenth, y=tuple(y))

    def _down_and_up(self, used, over: State, low: Dict[int, float], high: Dict[int, float], tips, tips_after=None, **how) -> None:
        start = self.now()
        ready = over._replace(z=tuple(max(a, b) for a, b in zip(start.z, over.z)))
        bottom = ready._replace(z=tuple(low.get(k, z) for k, z in enumerate(ready.z)))
        if ready.z != start.z:
            self.seen.way(start, start._replace(z=ready.z), tips)
        self.seen.way(start._replace(z=ready.z), bottom, tips, **how)
        self.seen.way(bottom, bottom._replace(z=tuple(high.get(k, z) for k, z in enumerate(bottom.z))), tips if tips_after is None else tips_after)

    def _liquid(self, command: str, sent: dict) -> None:
        self.look()
        used = [k for k, on in enumerate(sent["tm"]) if on]
        tips, start = self.tips(), self.now()
        hang = {k: tips[k].length if tips[k] else 0.0 for k in used}
        over = self._raised(self._over(start, used, sent["xp"], sent["yp"]), used, int(sent["th"]) / 10, tips)
        low = {}
        for n, k in enumerate(used):
            depth = int(sent["ip"][n]) / 10 * (-1 if int(sent["it"][n]) else 1)
            low[k] = max(int(sent["zl"][n]) / 10 - depth, int(sent["zx"][n]) / 10) + hang[k]
        self._down_and_up(used, over, low, {k: int(sent["te"]) / 10 + hang[k] for k in used}, tips)

    def _pick(self, sent: dict) -> None:
        self.look()
        used, tips = [k for k, on in enumerate(sent["tip_pattern"]) if on], self.tips()
        over = self._raised(self._over(self.now(), used, sent["x_positions"], sent["y_positions"]), used, sent["minimum_traverse_height_start"] / 10, tips)
        after = list(tips)
        self.seen.forget()
        self.seen._things()
        for k, spot in self.seen._aims(over, tips).items():
            if k in used and isinstance(spot, TipSpot) and spot.children:
                after[k] = _Tip(spot.children[0])
        low = {k: sent["end_tip_pick_up_process"] / 10 for k in used}
        high = {k: sent["minimum_traverse_height_start"] / 10 + (after[k].length if after[k] else 0) for k in used}
        self._down_and_up(used, over, low, high, tips, after)

    def _drop(self, sent: dict) -> None:
        self.look()
        used, tips = [k for k, on in enumerate(sent["tip_pattern"]) if on], self.tips()
        over = self._raised(self._over(self.now(), used, sent["x_positions"], sent["y_positions"]), used, sent["minimum_traverse_height_start"] / 10, tips)
        # Into a rack the height is meant for the stop disc, into the waste for the end of the tip.
        hang = {k: tips[k].length if tips[k] and sent["discarding_method"] is not TipDropMethod.DROP else 0.0 for k in used}
        after = [None if k in used else tip for k, tip in enumerate(tips)]
        low = {k: sent["end_tip_deposit_process"] / 10 + hang[k] for k in used}
        self._down_and_up(used, over, low, {k: max(low[k], sent["minimum_traverse_height_end"] / 10) for k in used}, tips, after)


def _what(name: str, args, kwargs) -> str:
    """The command in words: dispense into plate A1 to H1."""
    words = {"pick_up_tips": "pick up tips from", "drop_tips": "put tips into", "discard_tips": "throw the tips away", "aspirate": "aspirate from", "dispense": "dispense into"}
    text = words.get(name, name.replace("_", " "))
    things = next((value for value in [*args, *kwargs.values()] if isinstance(value, (list, tuple)) and value and all(isinstance(one, Resource) for one in value)), [])
    names = list(dict.fromkeys(map(_named, things)))
    if not names:
        return text
    return f"{text} {names[0]}" + (f" to {names[-1].split()[-1]}" if len(names) > 1 else "")
