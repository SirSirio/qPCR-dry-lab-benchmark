"""What stands on the deck of the OT-2, as PyLabRobot resources with their real shapes.

    deck = OTDeck()
    build_deck(deck)                                        # everything of the protocol at its place
    deck.get_resource("PCR_strip_1")["A1"][0].set_contents(10, CLEAR)
    deck.get_resource("gel1_left_lane1")                    # 8 wells of a gel, A = the back one
    deck.get_resource("eppendorf_LB").set_contents(400, LOADING_BUFFER)

All places come from the shapes: the owner's 3D files, the makers' sizes, and photos. The points to which the owner's protocol sends the tips are in
PROTOCOL_POINTS, and `compare_with_protocol` says how far the two are apart. No rack is moved to make them agree. mm everywhere; sources in spec.json.
"""

import logging
import math
import pathlib
from typing import Dict, List, Optional, Tuple

from pylabrobot.resources import (Coordinate, CrossSectionType, Plate, Resource, Tip, TipSpot, Tube, TubeBottomType, Well, WellBottomType)
from pylabrobot.resources.opentrons import OTDeck
from pylabrobot.resources.tip_rack import StandingTipRack, resting_location
from pylabrobot.resources.trash import Trash

from ..common.parts import NOTHING, load_spec, mesh, values
from .contents import CLEAR, Shown, block, radius_at, round_column, volume_of

HERE = pathlib.Path(__file__).resolve().parent
SIZE = values(load_spec(HERE))
PITCH = 9.0                                 # mm between two tubes of a strip, and two tips of the pipette
GEL_PITCH = PITCH / 2                       # two strips go into one row of the gel, one between the other
ROWS = "ABCDEFGH"
log = logging.getLogger(__name__)

LOADING_BUFFER = (0.02, 0.24, 0.74)         # the blue of the gel in the owner's timelapse, as bright as it is with light behind it
SAMPLE_WITH_BUFFER = (0.06, 0.36, 0.86)
EMPTY_WELL = (0.35, 0.66, 0.75)             # one sees the stand under it
SEEN_BLUE = 0.6                             # mm of blue liquid, after which two thirds of its full colour are there: a guess
DEEP = 0.55                                 # so much darker is a sample in the gel than in a tip: there is no light behind it
MOST_ON_A_WELL = 25.0                       # uL: more than a P20 can bring. PyLabRobot must not stop where the real robot would go on
LADDER = (0.10, 0.28, 0.72)                 # ladders are sold with the same dye in them


def _glb(resource: Resource, name: str) -> None:
    """Draw this file in place of a box. While it is not built yet, the box stays."""
    if (HERE / f"{name}.glb").is_file():
        resource.mesh = mesh(HERE / f"{name}.glb")


class Printed(Resource):
    """A part from the 3D printer. `model` is the name of the shape, `colour` that of the plastic."""

    def __init__(self, name: str, size_x: float, size_y: float, size_z: float, category: str = "printed_part", model: Optional[str] = None,
                 colour: str = "pink"):
        super().__init__(name, size_x, size_y, size_z, category=category, model=model)
        self.colour = colour
        _glb(self, f"{model}_{colour}")

    def serialize(self) -> dict:
        return {**super().serialize(), "colour": self.colour}


class Thing(Resource):
    """Something with a shape of its own that is not printed: the casting stand, the gel."""

    def __init__(self, name: str, size_x: float, size_y: float, size_z: float, category: str = "labware", model: Optional[str] = None):
        super().__init__(name, size_x, size_y, size_z, category=category, model=model)
        _glb(self, model)


# ---------------------------------------------------------------------------------------------------------------- tubes
def _numbers(more: dict) -> dict:
    """What `Shown.serialize` wrote as a text is a number again."""
    return {**more, "max_volume": float(more["max_volume"])}


class _Tube(Shown):
    """What the round tubes have in common. PROFILE is the inside, from its floor up."""
    PROFILE: List[Tuple[float, float]] = []

    def _shape(self, name, layers):
        return round_column(name, layers, self.PROFILE, self.get_size_x() / 2)

    def _floor(self) -> Coordinate:
        return Coordinate(z=self.material_z_thickness)


class PcrTube(_Tube, Well):
    """One 0.2 mL tube of a strip."""
    PROFILE = [tuple(p) for p in SIZE["PCR tube, inside"]]

    def __init__(self, name: str, **more):
        width = 2 * self.PROFILE[-1][0]
        heights = {z: round(volume_of(z, self.PROFILE), 3) for z in (0, *[z for z in range(1, 20)], self.PROFILE[-1][1])}
        own = dict(size_x=width, size_y=width, size_z=SIZE["PCR tube height"], material_z_thickness=SIZE["PCR tube floor"], max_volume=200,
                   bottom_type=WellBottomType.V, height_volume_data=heights)
        super().__init__(name, **_numbers({**own, **more}))
        self.appearance = {"color": 0xE3E8EA}
        self.mesh = mesh(NOTHING)           # the strip is one piece of plastic: drawn there
        self._watch()


class PcrStrip(Plate):
    """8 tubes in one piece with their open caps. A1 = the back tube. For PyLabRobot a strip is a plate with one column.

    `caps`: the side on which the open caps hang."""

    def __init__(self, name: str, caps: str = "left", ordered_items=None, ordering=None, **more):
        rim, length = SIZE["PCR strip width"], SIZE["PCR strip length"]
        if ordered_items is None and ordering is None:
            ordered_items = {}
            half = PcrTube.PROFILE[-1][0]
            for number, row in enumerate(ROWS):
                tube = PcrTube(f"{name}_{row}1")
                tube.location = Coordinate(rim / 2 - half, length / 2 + (3.5 - number) * PITCH - half, 0)
                ordered_items[f"{row}1"] = tube
        own = dict(size_x=rim, size_y=length, size_z=SIZE["PCR tube height"], model="pcr_strip", plate_type="non-skirted")
        super().__init__(name, ordered_items=ordered_items, ordering=ordering, **{**own, **more})
        self.caps = caps
        _glb(self, f"pcr_strip_{caps}")

    def serialize(self) -> dict:
        return {**super().serialize(), "caps": self.caps}


class MicroTube(_Tube, Tube):
    """A 1.5 mL tube with its lid open."""
    PROFILE = [tuple(p) for p in SIZE["1.5 mL tube, inside"]]
    STEP = 5

    def __init__(self, name: str, **more):
        width = 2 * self.PROFILE[-1][0]
        heights = {z: round(volume_of(z, self.PROFILE), 3) for z in (0, *range(1, 37), self.PROFILE[-1][1])}
        own = dict(size_x=width, size_y=width, size_z=SIZE["1.5 mL tube height"], material_z_thickness=SIZE["1.5 mL tube floor"], max_volume=1500,
                   bottom_type=TubeBottomType.V, model="micro_tube", height_volume_data=heights)
        super().__init__(name, **_numbers({**own, **more}))
        self.appearance = {"color": 0xE3E8EA}
        _glb(self, "micro_tube")
        self._watch()


# ---------------------------------------------------------------------------------------------------------------- printed parts
def strip_rack(name: str, numbers: str = "01_16", colour: str = "pink", strips: Optional[Tuple[str, str]] = None) -> Printed:
    """The rack for two strips. `numbers`: which are printed on it, 01_16, 17_32 or 33_48. `strips`: names of the strips in it."""
    rack = Printed(name, *SIZE["rack size"], model=f"rack_{numbers}", colour=colour)
    for strip, (x, y), caps in zip(strips or (), SIZE["rack holes, front one of each strip"], ("left", "right")):
        _put_strip(rack, strip, x, y, caps)
    return rack


def _put_strip(rack: Resource, name: str, x: float, front: float, caps: str) -> None:
    strip = PcrStrip(name, caps)
    rack.assign_child_resource(strip, Coordinate(x - strip.get_size_x() / 2, front + 3.5 * PITCH - strip.get_size_y() / 2, SIZE["strip stands in the rack at"]))


def buffer_rack(name: str, colour: str = "pink", strip: Optional[str] = "PCR_strip_LB",
                tubes: Tuple[str, ...] = ("eppendorf_LB", "eppendorf_ladder_1", "eppendorf_ladder_2")) -> Printed:
    """The holder for the strip with loading buffer and three 1.5 mL tubes, from the back: loading buffer, ladder 1, ladder 2."""
    rack = Printed(name, *SIZE["buffer rack size"], model="buffer_rack", colour=colour)
    if strip:
        _put_strip(rack, strip, *SIZE["buffer rack hole, front one of the strip"], "left")
    for tube, y in zip(tubes, SIZE["buffer rack tubes, from the back"]):
        tube = MicroTube(tube)
        half = tube.get_size_x() / 2
        rack.assign_child_resource(tube, Coordinate(SIZE["buffer rack tubes, x"] - half, y - half, SIZE["buffer rack tube floor"]))
    return rack


def rack_holder(name: str, colour: str = "pink") -> Printed:
    """The plate adapter: it lies in a slot of the deck, and four racks stand on its blocks."""
    return Printed(name, *SIZE["rack holder size"], model="rack_holder", colour=colour)


def put_rack(holder: Printed, rack: Printed, place: int) -> None:
    """`place` 0 to 3, from the left."""
    x, y, z = SIZE["first rack on the holder"]
    holder.assign_child_resource(rack, Coordinate(x + place * SIZE["racks apart"], y, z))


# ---------------------------------------------------------------------------------------------------------------- gel
class GelWell(Shown, Well):
    """The slit that one tooth of the comb leaves in the gel. The tooth for the ladder is narrower than the others.

    `nominal_volume` is what fits in: 11 uL, or 6 uL for the ladder. More can be put in, as on the real robot: then it runs out over the gel. The
    picture shows it, and the log says it.
    """
    STEP = 0.25

    def __init__(self, name: str, ladder: bool = False, **more):
        x, y, z = SIZE["ladder well" if ladder else "gel well"]
        own = dict(size_x=x, size_y=y, size_z=z, material_z_thickness=0, max_volume=MOST_ON_A_WELL, nominal_volume=round(x * y * z, 2),
                   bottom_type=WellBottomType.FLAT, cross_section_type=CrossSectionType.RECTANGLE, height_volume_data={0.0: 0.0, z: x * y * z})
        super().__init__(name, **_numbers({**own, **more}))
        self.appearance = {"color": 0x1B5CA6}
        self.mesh = mesh(NOTHING)           # the slits are drawn in the gel
        self._watch()

    def set_contents(self, volume, colour):
        super().set_contents(volume, colour)
        if volume > self.nominal_volume + 0.5:
            log.warning("%s holds %.1f uL, and %.1f uL are in it: the rest runs out over the gel", self.name, self.nominal_volume, volume)

    def _shape(self, name, layers):
        """The gel is clear, so from above one sees the sample wherever it lies in the well: the more of it, the bluer. Our gel is drawn as one
        sees it and not clear, so the colour goes up to the top of the well. What does not fit in lies around the well."""
        volume = sum(part for part, _ in layers)
        colour = next(colour for _, colour in reversed(layers) if colour)
        x, y, z = self.get_size_x(), self.get_size_y(), self.get_size_z()
        share = 1 - math.exp(-volume / (x * y) / SEEN_BLUE)
        seen = tuple(empty + (DEEP * full - empty) * share for empty, full in zip(EMPTY_WELL, colour))
        over = max(0, volume - self.nominal_volume)
        return block(name, (x, y, z - 0.1), seen, spilled=0.25 * over ** 0.5 if over > 0.5 else 0)

    def _floor(self) -> Coordinate:
        return Coordinate.zero()


class GelLane(Plate):
    """The wells for one strip, or half a strip: 9 mm apart, A1 = the back one. The wells of another strip lie between them."""

    def __init__(self, name: str, wells: int = 8, ordered_items=None, ordering=None, **more):
        x, y, z = SIZE["gel well"]
        if ordered_items is None and ordering is None:
            ordered_items = {}
            for number in range(wells):
                well = GelWell(f"{name}_{ROWS[number]}1")
                well.location = Coordinate(0, (wells - 1 - number) * PITCH, 0)
                ordered_items[f"{ROWS[number]}1"] = well
        own = dict(size_x=x, size_y=(wells - 1) * PITCH + y, size_z=z, model="gel_lane", plate_type="non-skirted")
        super().__init__(name, ordered_items=ordered_items, ordering=ordering, **{**own, **more})
        self.mesh = mesh(NOTHING)


# Which of the 24 sample teeth of the comb a lane takes: the back one of them, and how many. Tooth 0 is the front one. Behind tooth 23 comes the ladder.
LANES = {"lane1": (14, 8), "lane2": (15, 8), "lane3_front": (22, 4), "lane3_back": (23, 4)}


def gel(number: int, colour: str = "pink", wedges: bool = False) -> Printed:
    """The gel adapter with the casting stand, the clear tray and the gel on it. The lanes are called gel1_left_lane1 and so on.

    `wedges`: two cut pieces of a strip hold the adapter in its slot. In the owner's timelapse gel 1 has them."""
    adapter = Printed(f"gel{number}_adapter", *SIZE["gel adapter size"], model="gel_adapter", colour=colour)
    stand = Thing(f"gel{number}_casting_stand", *SIZE["casting stand size"], model="casting_stand")
    adapter.assign_child_resource(stand, Coordinate(*SIZE["casting stand on the adapter"]))
    tray = Thing(f"gel{number}_tray", *SIZE["gel tray size"], model="gel_tray")
    stand.assign_child_resource(tray, Coordinate(*SIZE["gel tray in the stand"]))
    agarose = Thing(f"gel{number}", *SIZE["gel size"], category="gel", model="gel")
    tray.assign_child_resource(agarose, Coordinate(*SIZE["gel in the tray"]))
    x, y, z = SIZE["gel well"]
    floor = SIZE["gel size"][2] - z
    first = SIZE["front tooth of the comb in the gel"]
    for side, middle in zip(("left", "right"), SIZE["combs in the gel, x"]):
        for lane, (back, wells) in LANES.items():
            front = first + (back - 2 * (wells - 1)) * GEL_PITCH
            agarose.assign_child_resource(GelLane(f"gel{number}_{side}_{lane}", wells), Coordinate(middle - x / 2, front - y / 2, floor))
        ladder = GelWell(f"gel{number}_{side}_ladder", ladder=True)
        back = first + 23 * GEL_PITCH + SIZE["ladder tooth behind the last one"]
        agarose.assign_child_resource(ladder, Coordinate(middle - x / 2, back - ladder.get_size_y() / 2, floor))
    if wedges:
        for side, (left, front) in zip(("left", "right"), SIZE["wedges on the gel adapter"]):
            wedge = Thing(f"wedge_{side}", *SIZE["wedge"], model="strip_wedge")
            adapter.assign_child_resource(wedge, Coordinate(left, front - wedge.get_size_y(), 0))
    return adapter


# ---------------------------------------------------------------------------------------------------------------- tips and trash
class FilterTip20(Shown, Tip):
    """An Opentrons 20 uL filter tip. `show` draws what is in it."""
    PROFILE = [tuple(p) for p in SIZE["tip, inside"]]

    def __init__(self, name: str, **more):
        own = dict(diameter=SIZE["tip collar"], size_z=SIZE["tip length"], has_filter=True, maximal_volume=20, fitting_depth=SIZE["tip overlap"],
                   model="opentrons_filter_tip_20ul")
        super().__init__(name, **{**own, **more})
        self.appearance = {"color": 0xC8CED2}
        _glb(self, "tip")

    def _shape(self, name, layers):
        return round_column(name, layers, self.PROFILE, self.get_size_x() / 2)

    def _floor(self) -> Coordinate:
        return Coordinate.zero()


class DeepTipSpot(TipSpot):
    """A spot as Opentrons counts it: its floor is the lower end of the tip. PyLabRobot would hang the tip 39 mm too low."""

    def _rest(self, tip: Tip) -> Coordinate:
        return Coordinate((self.get_size_x() - tip.get_size_x()) / 2, (self.get_size_y() - tip.get_size_y()) / 2, 0)

    def assign_child_resource(self, resource, location=None, reassign=True):
        if isinstance(resource, Tip) and location in (None, resting_location(self, resource)):
            location = self._rest(resource)
        super().assign_child_resource(resource, location=location, reassign=reassign)


class TipRack20(StandingTipRack):
    """Opentrons 96 filter tip rack, 20 uL. The numbers are those of Opentrons' own definition, so nothing is loaded from the internet."""

    def __init__(self, name: str, ordered_items=None, ordering=None, with_tips: bool = True, **more):
        if ordered_items is None and ordering is None:
            ordered_items = {}
            wide, (x0, y0, z0) = SIZE["tip diameter"], SIZE["tip A1 in the rack"]
            for column in range(12):
                for number, row in enumerate(ROWS):
                    spot = DeepTipSpot(f"{name}_{row}{column + 1}", wide, wide, make_tip=FilterTip20, size_z=SIZE["tip length"],
                                       category="tip_place")          # for "tip_spot" the viewer paints a white block over the hole
                    spot.appearance = {"color": 0x101010}
                    spot.location = Coordinate(x0 + column * PITCH - wide / 2, y0 - number * PITCH - wide / 2, z0)
                    spot.mesh = mesh(NOTHING)
                    ordered_items[f"{row}{column + 1}"] = spot
        own = dict(size_x=SIZE["tip rack size"][0], size_y=SIZE["tip rack size"][1], size_z=SIZE["tip rack size"][2],
                   model="Opentrons OT-2 96 Filter Tip Rack 20 uL")
        super().__init__(name, ordered_items=ordered_items, ordering=ordering, with_tips=with_tips, **{**own, **more})
        _glb(self, "tip_rack")


def dress_trash(deck: OTDeck) -> None:
    """The fixed trash is there already, as PyLabRobot's box; it gets its real shape. A second Trash inside it counts the tips."""
    outer = deck.slots[11]
    if isinstance(outer, Trash):
        _glb(outer, "trash")
        if outer.parent is not None:
            outer.parent.mesh = mesh(NOTHING)           # the holder of slot 12 has the height of the trash, and would be drawn as a glass box
        for inner in outer.children:
            if hasattr(outer, "mesh"):
                inner.mesh = mesh(NOTHING)


# ---------------------------------------------------------------------------------------------------------------- the whole deck
RACKS = ("01_16", "17_32", "33_48")


def build_deck(deck: OTDeck, strips: int = 12, gels: int = 2, tips: bool = True, filled: bool = True) -> OTDeck:
    """Everything where the protocol has it: slot 1, 2 gels; 7, 8 samples; 10, 11 tips; 12 trash.

    `strips`: how many of the 12 stand there (the racks are always complete). `filled`: samples, loading buffer and ladders are in their
    tubes; without it the tubes are empty, and you fill them with `set_contents`.
    """
    if not 0 <= strips <= 12 or not 0 <= gels <= 2:
        raise ValueError(f"the deck has room for 0 to 12 strips and 0 to 2 gels, not for {strips} and {gels}")
    for number, colour in ((1, "pink"), (2, "green"))[:gels]:
        deck.assign_child_at_slot(gel(number, colour, wedges=number == 1), number)
    for tray, (slot, colour) in enumerate(((7, "pink"), (8, "green"))):
        holder = rack_holder(f"rack_holder_{tray + 1}", colour)
        deck.assign_child_at_slot(holder, slot)
        for place, numbers in enumerate(RACKS):
            first = 6 * tray + 2 * place + 1
            names = tuple(f"PCR_strip_{n}" for n in (first, first + 1) if n <= strips)
            put_rack(holder, strip_rack(f"rack_{3 * tray + place + 1}", numbers, strips=names), place)
        if tray == 0:
            put_rack(holder, buffer_rack("buffer_rack"), 3)
    deck.assign_child_at_slot(TipRack20("tiprack_20_main", with_tips=tips), 10)
    deck.assign_child_at_slot(TipRack20("tiprack_20_aux", with_tips=tips), 11)
    dress_trash(deck)
    if filled:
        fill(deck)
    return deck


def fill(deck: OTDeck, sample: float = 10, buffer: float = 1000, ladder: float = 500) -> None:
    """What the operator pipettes by hand before the run, in uL. How much is a guess; loading buffer is sold in tubes of 1 mL."""
    for thing in deck.get_all_children():
        if isinstance(thing, PcrTube) and not thing.name.startswith("PCR_strip_LB"):
            thing.set_contents(sample, CLEAR)
    deck.get_resource("eppendorf_LB").set_contents(buffer, LOADING_BUFFER)
    for number in (1, 2):
        deck.get_resource(f"eppendorf_ladder_{number}").set_contents(ladder, LADDER)


# ---------------------------------------------------------------------------------------------------------------- the truth
# Where the end of the (back) tip goes in the owner's protocol 013: slot, x, y, z from the corner of the slot. The robot ran with these numbers, but they
# are no measurement of the racks: the x of the strips are 6.50 + n x 31.35, and the real racks stand 31.94 apart. See NOTES.md.
PROTOCOL_POINTS: Dict[str, Tuple[int, float, float, float]] = {
    f"PCR_strip_{6 * tray + number}": (slot, x, y, z) for tray, slot in enumerate((7, 8)) for number, x, y, z in (
        (1, 6.50, 72.00, 10.75), (2, 15.00, 76.45, 10.75), (3, 37.85, 72.00, 11.35), (4, 46.82, 76.45, 11.35), (5, 69.20, 72.00, 11.45),
        (6, 77.70, 76.45, 11.45))}
PROTOCOL_POINTS |= {"PCR_strip_LB": (7, 100.55, 72.00, 11.20), "eppendorf_LB": (7, 115.03, 70.75, 8.20), "eppendorf_ladder_1": (7, 115.03, 42.75, 8.10),
               "eppendorf_ladder_2": (7, 115.03, 14.75, 8.20)}
PROTOCOL_POINTS |= {f"gel{slot}_{side}_{lane}": (slot, x, y, 16.5 if (side, lane) == ("right", "ladder") else 16.4) for slot in (1, 2)
               for side, x in (("left", 9.25), ("right", 66.25))
               for lane, y in (("lane1", 74.5), ("lane2", 79.0), ("lane3_front", 110.5), ("lane3_back", 115.0), ("ladder", 118.5))}


def containers(thing: Resource) -> list:
    """The tubes or wells of a thing on the deck, from the back to the front. A tube is its own."""
    if isinstance(thing, Shown):
        return [thing]
    return sorted((one for one in thing.get_all_children() if isinstance(one, Shown)), key=lambda one: -one.location.y)


def compare_with_protocol(deck: OTDeck) -> List[dict]:
    """For every tube and well: the point of the protocol minus the same point of the shapes, and whether the end of a tip there is inside.

    `inside`: the whole round end of the tip is between the walls at its own height; below the floor, at the height of the floor.
    """
    found, end = [], SIZE["tip end diameter"] / 2
    for name, (slot, x, y, z) in PROTOCOL_POINTS.items():
        corner = deck.slot_locations[slot - 1]
        for number, well in enumerate(containers(deck.get_resource(name))):
            floor = well.get_location_wrt(deck, "c", "c", "cavity_bottom") - corner
            dx, dy, dz = x - floor.x, y - PITCH * number - floor.y, z - floor.z
            if isinstance(well, GelWell):
                room = min(well.get_size_x() / 2 - abs(dx), well.get_size_y() / 2 - abs(dy)) - end
            else:
                room = radius_at(max(dz, 0), well.PROFILE) - (dx * dx + dy * dy) ** 0.5 - end
            found.append({"place": name, "well": number + 1, "dx": round(dx, 2), "dy": round(dy, 2), "dz": round(dz, 2),
                          "room": round(room, 2), "inside": room >= 0 and dz >= 0})
    return found
