"""The true lab: the machine, what stands on its deck, and what is in every tube, well and tip.

There are two decks with the same things. The program (the protocol, with PyLabRobot's driver) keeps its own one: what it believes. This one is
what is really there, and what the viewer shows. Only commands go from one to the other, like from a computer to a real robot. So a wrong place in
the program really goes wrong here.

All places are mm in the frame of PyLabRobot's `OTDeck`: x to the right, y to the back, z up from the deck.
"""

import itertools
import math
import random
from dataclasses import dataclass

from pylabrobot.resources import Container, Coordinate, Resource, Tip, TipRack, TipSpot, Trash
from pylabrobot.resources.opentrons import OTDeck
from pylabrobot.visualizer3D.facility import Facility

from src.plr_models.common.parts import NOTHING, mesh

from .insides import Inside, inside_of, is_round
from .liquids import Layers, Vessel

ROOM = (2400, 1700, 2300)       # mm: only the space around the machine
NEAR_TIP = 2.0                  # mm: so far a nozzle may be beside the middle of a tip and still take it. The real limit is not published: estimate
TIP_END = 0.45                  # mm: half the width of the end of a tip. A tip that is partly over a well still gives into it
CLING = 0.3                     # mm: so far over the level the end of a tip still draws: the liquid clings to it. Estimate
UNDER_BOTTOM = 3.0              # mm: a tip end that is so far under the bottom of a tube still counts as in it. The check of collisions says the rest
TRASH_FLOOR, TRASH_WALL = 6, 14     # mm above the deck, and from the outside of the box: so near to its wall a tip may lie


@dataclass
class Place:
    """The inside of a tube or a well, on the deck."""
    resource: Container
    x: float
    y: float
    half: tuple[float, float]
    bottom: float
    top: float
    inside: Inside

    def is_under(self, x: float, y: float) -> bool:
        return abs(x - self.x) <= self.half[0] + TIP_END and abs(y - self.y) <= self.half[1] + TIP_END

    def holds(self, x: float, y: float, z: float) -> bool:
        return self.is_under(x, y) and self.bottom - UNDER_BOTTOM <= z <= self.top

    @property
    def holds_most(self) -> float:
        """What fits in. PyLabRobot's `max_volume` of a gel well is larger, because more can be put in: it runs over the gel."""
        return getattr(self.resource, "nominal_volume", None) or self.resource.max_volume

    @property
    def is_slot(self) -> bool:
        """A well in a gel, and no tube."""
        return not is_round(self.resource)

    def in_reach(self, volume: float, z: float) -> float:
        """How much of so much liquid a tip can draw whose end stays at this height: down to there the level falls, and then air comes."""
        return max(volume - self.inside.volume_to(z - CLING - self.bottom), 0)

    def over_the_liquid(self, volume: float, z: float) -> float:
        """mm from the level to the end of the tip. Below 0 it is in the liquid."""
        return z - self.bottom - self.inside.height_of(volume)

    def aside(self, x: float, y: float) -> float:
        """mm from its middle, seen from above."""
        return math.hypot(x - self.x, y - self.y)


class World:
    """`model`: the OT-2 with `deck` in it. `contents`: name of a tube or well -> liquid -> uL, at the start."""

    def __init__(self, model: Resource, deck: OTDeck, contents: dict[str, dict[str, float]]):
        self.model, self.deck = model, deck
        for flat in (deck, *deck.children):             # PyLabRobot draws them as blue sheets in the metal of the real deck
            if flat.get_size_z() < 1:
                flat.mesh = mesh(NOTHING)
        vessels = [thing for thing in _all(deck) if isinstance(thing, Container) and not isinstance(thing, Trash)]
        self.places = [place for thing in vessels if (place := self._place(thing))]
        by_name = {place.resource.name: place.resource for place in self.places}
        if unknown := contents.keys() - by_name.keys():
            raise ValueError(f"there is nothing on the deck with the name {', '.join(sorted(unknown))}")
        self.vessels = {name: Vessel(**contents.get(name, {})) for name in by_name}
        for name, resource in by_name.items():
            resource.tracker.set_volume(self.vessels[name].volume)
        self.racks = [thing for thing in _all(deck) if isinstance(thing, TipRack)]
        for rack in self.racks:
            _stand_up(rack)
        for thing in _all(deck):
            _without_picture(thing)
        self._spots = [(spot, *self._stands(spot)) for rack in self.racks for spot in rack.get_all_items()]
        self.tips: dict[int, Layers] = {}           # id of a tip -> what is in it
        self._fallen = itertools.count()
        self._chance = random.Random(1)             # tips lie in the trash in every run in the same way

    # ---- the tree that the viewer shows

    def room(self, bench: Resource) -> Facility:
        """The machine on a bench, in the middle of a small space."""
        tree = Facility("room", *ROOM)
        tree.assign_child_resource(bench, Coordinate((ROOM[0] - bench.get_size_x()) / 2, (ROOM[1] - bench.get_size_y()) / 2, 0))
        x = (ROOM[0] - self.model.get_size_x()) / 2
        y = (ROOM[1] - self.model.get_size_y()) / 2
        tree.assign_child_resource(self.model, Coordinate(x, y, bench.get_size_z()))
        return tree

    # ---- finding things

    def _place(self, container: Container) -> Place | None:
        if not container.max_volume or not hasattr(container, "tracker"):
            return None
        low = container.get_location_wrt(self.deck, "c", "c", "b")
        try:
            low = container.get_location_wrt(self.deck, "c", "c", "cavity_bottom")
        except NotImplementedError:                 # nobody said how thick its bottom is
            pass
        top = container.get_location_wrt(self.deck, "c", "c", "t")
        return Place(container, low.x, low.y, (container.get_size_x() / 2, container.get_size_y() / 2), low.z, top.z, Inside(inside_of(container)))

    def under(self, x: float, y: float, z: float) -> Place | None:
        """The tube or well in which this point lies."""
        found = [place for place in self.places if place.holds(x, y, z)]
        return min(found, key=lambda place: place.aside(x, y), default=None)

    def below(self, x: float, y: float) -> Place | None:
        """The same, from any height: over which tube is it?"""
        found = [place for place in self.places if place.is_under(x, y)]
        return min(found, key=lambda place: place.aside(x, y), default=None)

    def spots(self) -> list[tuple[TipSpot, float, float, float]]:
        """Every tip that stands in a rack: its spot, the middle, and the height of its upper end."""
        return [one for one in self._spots if one[0].children]

    def _stands(self, spot: TipSpot) -> tuple[float, float, float]:
        """Racks stand still, so this is worked out once."""
        at = (spot.tip or spot).get_location_wrt(self.deck, "c", "c", "t" if spot.tip else "b")
        return at.x, at.y, at.z if spot.tip else at.z + spot.make_tip().get_size_z()

    def tip_at(self, x: float, y: float, z: float, reach: float) -> TipSpot | None:
        """The tip that a nozzle at this place goes into: its upper end is at `z`, or up to `reach` mm above it."""
        for spot, tip_x, tip_y, top in self.spots():
            if abs(tip_x - x) <= NEAR_TIP and abs(tip_y - y) <= NEAR_TIP and -0.5 <= top - z <= reach:
                return spot
        return None

    def empty_spot(self, x: float, y: float) -> TipSpot | None:
        return next((spot for spot, at_x, at_y, _ in self._spots
                     if not spot.children and abs(at_x - x) <= NEAR_TIP and abs(at_y - y) <= NEAR_TIP), None)

    def of(self, tip: Tip) -> Layers:
        return self.tips.setdefault(id(tip), Layers())

    # ---- the trash

    @property
    def trash(self) -> Trash:
        return next(thing for thing in _all(self.deck) if isinstance(thing, Trash) and not any(isinstance(child, Trash) for child in thing.children))

    def throw(self, tip: Tip) -> tuple[Coordinate, Coordinate, float, float]:
        """The tip hangs in the trash now, still where it was. Returns from where it falls, to where, and how far it leans then: about x and about y, in
        degrees. They lie criss-cross, as thrown tips do."""
        trash = self.trash
        at = tip.get_absolute_location() - trash.get_absolute_location()
        tip.unassign()
        trash.assign_child_resource(tip, at)
        count = next(self._fallen)
        lie = TRASH_FLOOR + 3 + min(count * 0.16, 45)              # the pile grows. A tip is 5 mm thick, and there is much air between them
        x, y = at.x + self._chance.uniform(-30, 30), at.y + self._chance.uniform(-25, 25)
        lean = self._chance.uniform(84, 94) * (1 if y > trash.get_size_y() / 2 else -1)     # its upper end falls towards the middle: it lies inside
        turn = self._chance.uniform(5, 75) * (-1 if x > trash.get_size_x() / 2 else 1)
        long = tip.get_size_z()
        ends = long * math.sin(math.radians(turn)), -long * math.sin(math.radians(lean)) * math.cos(math.radians(turn))
        x, y = (min(max(v, TRASH_WALL - min(end, 0)), whole - TRASH_WALL - max(end, 0)) for v, end, whole in
                zip((x, y), ends, (trash.get_size_x(), trash.get_size_y())))
        return at, Coordinate(x, y, lie), lean, turn


def _without_picture(thing: Resource) -> None:
    """The printed parts of src/plr_models draw their liquids as things of the tree. The viewer would build its whole scene anew for each new level;
    here a script of the page draws them (static/liquids.js), so they can rise and fall softly."""
    if hasattr(thing, "show") and hasattr(thing, "PROFILE") or hasattr(thing, "set_contents"):
        thing.show = lambda layers: None
        for child in list(thing.children):
            if child.category == "liquid":
                child.unassign()


def _stand_up(rack: TipRack) -> None:
    """PyLabRobot hangs the tips of an Opentrons rack 39 mm too low, so they would stand out of the underside of the deck: it takes the lower end of
    a tip's place for the place of its collar. Its own driver counts from the lower end, too, and is right. A rack that has it right stays."""
    for spot in rack.get_all_items():
        if (tip := spot.tip) and tip.location.z + tip.get_size_z() < 1:
            tip.location += Coordinate(0, 0, tip.get_size_z())


def _all(resource: Resource):
    yield resource
    for child in resource.children:
        yield from _all(child)
