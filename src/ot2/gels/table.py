"""Where everything on the deck is: for each step the place where the tips go, and the wells that are there.

A place is where the end of the BACK tip goes, in mm: x to the right and y to the back from the front left corner of a slot, z up from the deck.
The other tips follow towards the front, 9 mm apart, as the tubes of a strip.

The gels and all heights in the strips are the points that the owner calibrated on the real robot. The strips and tubes stand where the printed racks have
their holes: the racks are 31.94 mm apart. (The original counts with 31.35 mm, found by trying; the tubes are wide enough for both.)
"""

from pylabrobot.resources import Container, Coordinate, Resource
from pylabrobot.resources.opentrons import OTDeck

from ..protocol.places import PITCH, Place
from .plan import STRIPS_ON_A_GEL, WELLS_IN_A_LINE

# ---- slots 7 and 8: three racks with two strips each, side by side; in slot 7 a fourth one with the buffer strip and three tubes
RACKS_APART = 31.94
LEFT_STRIP, RIGHT_STRIP = (6.46, 72.00), (15.46, 76.50)     # x, y of the back tube. The right strip stands 4.5 mm further back
STRIP_HEIGHTS = (10.75, 11.35, 11.45)                       # z in the first, second and third rack
BUFFER_STRIP = (3 * RACKS_APART + 6.46, 72.00, 11.20)
TUBES_X = 3 * RACKS_APART + 20.95
TUBES_Y = {"eppendorf_LB": 70.75, "eppendorf_ladder_1": 42.75, "eppendorf_ladder_2": 14.75}
LADDER_HEIGHT = 10.5                                        # 0.75 mm over the inside of the floor: lower, the pipette presses on open lids

# With one tip on the back nozzle the other nozzles hang in front of it, 31 mm higher than the end of the tip. The rims of the 1.5 mL tubes are 47 mm
# high. So over the tube of buffer the tip stays high: it draws from the upper part of the liquid, and no nozzle touches the ladder tubes in front.
# The original goes down to the floor there, and by the shapes the front nozzle then comes down on the rim of the tube of ladder 2.
# In front of ladder 1 there is only the tube of ladder 2: one nozzle goes into its opening, the others pass beside it. So the tip can go deep.
BUFFER_HEIGHT = 17.50
# For a ladder at the left the tip hangs on the 4th nozzle, and three empty nozzles stand behind it, over the open lid of the tube. So the tip goes a
# little to the left there and stays higher: then nothing comes nearer than 2 mm.
FOR_NOZZLE_4 = Coordinate(x=-0.75, z=2.5)

# ---- slots 1 and 2: a gel with two lines of 24 wells, 4.5 mm apart, number 1 at the front, and behind each line a well for the ladder
LINES_X = {1: 9.25, 2: 66.25}
FIRST_WELL_Y, WELLS_APART = 11.5, 4.5
LADDER_WELL_Y = 118.5
GEL_HEIGHT = 16.4                                           # in the well, 2 mm under the top of the gel


class Table:
    """The deck of one run. `table.strip(3, "front")`, `table.wells(1, 2, [7, 5, 3, 1])`, `table.buffer_tube`, ..."""

    def __init__(self, deck: OTDeck):
        self.deck = deck

    def rack(self, slot: int):
        return self.deck.slots[slot - 1]

    def strip(self, number: int, half: str | None = None, tips: int = 8) -> Place:
        """`tips`: with 7, or with 3 for a half strip, the front tube is left out."""
        in_slot = (number - 1) % STRIPS_ON_A_GEL                                   # 0 to 5: the same places in both slots
        rack, right = divmod(in_slot, 2)
        x, y = RIGHT_STRIP if right else LEFT_STRIP
        slot = 7 if number <= STRIPS_ON_A_GEL else 8
        return half_of(self._place(f"PCR_strip_{number}", slot, x + rack * RACKS_APART, y, STRIP_HEIGHTS[rack]), half, tips)

    def buffer_strip(self, half: str | None = None, tips: int = 8) -> Place:
        return half_of(self._place("PCR_strip_LB", 7, *BUFFER_STRIP), half, tips)

    @property
    def buffer_tube(self) -> Place:
        return self._place("eppendorf_LB", 7, TUBES_X, TUBES_Y["eppendorf_LB"], BUFFER_HEIGHT)

    def ladder_tube(self, ladder: str, nozzle: int = 1) -> Place:
        name = f"eppendorf_{ladder}"
        place = self._place(name, 7, TUBES_X, TUBES_Y[name], LADDER_HEIGHT)
        return place if nozzle == 1 else Place(place.name, place.point + FOR_NOZZLE_4, place.wells)

    def wells(self, gel: int, line: int, numbers: list[int]) -> Place:
        """`numbers`: the wells for the tips, from the back to the front."""
        in_line = wells_of(self.deck, gel, line)
        y = FIRST_WELL_Y + (numbers[0] - 1) * WELLS_APART
        point = self._point(gel, LINES_X[line], y, GEL_HEIGHT)
        return Place(f"gel {gel}, line {line}", point, tuple(in_line[number - 1] for number in numbers))

    def ladder_well(self, gel: int, line: int) -> Place:
        return Place(f"gel {gel}, line {line}, ladder", self._point(gel, LINES_X[line], LADDER_WELL_Y, GEL_HEIGHT), (wells_of(self.deck, gel, line)[-1],))

    def air_over(self, place: Place) -> Place:
        """High above a place, where only air is."""
        return Place(f"air over {place.name}", place.point + Coordinate(z=60), ())

    def _place(self, name: str, slot: int, x: float, y: float, z: float) -> Place:
        return Place(name, self._point(slot, x, y, z), tuple(from_the_back(self.deck.get_resource(name), self.deck)))

    def _point(self, slot: int, x: float, y: float, z: float) -> Coordinate:
        return self.deck.slot_locations[slot - 1] - self.deck.slot_locations[0] + Coordinate(x, y, z)


def half_of(strip: Place, half: str | None, tips: int) -> Place:
    place = {None: lambda: strip, "front": strip.front_half, "back": strip.back_half}[half]()
    return Place(place.name, place.point, place.wells[:tips])


def from_the_back(thing: Resource, deck: OTDeck) -> list[Container]:
    """A tube itself, or the tubes of a strip."""
    found = [thing] if isinstance(thing, Container) else [one for one in thing.get_all_children() if isinstance(one, Container)]
    return sorted(found, key=lambda one: -one.get_location_wrt(deck).y)


def wells_of(deck: OTDeck, gel: int, line: int) -> list[Container]:
    """The 24 wells of a line, number 1 (the front one) first, and at the end the one for the ladder."""
    side = {1: "left", 2: "right"}[line]
    rows = [deck.get_resource(f"gel{gel}_{side}_{lane}") for lane in ("lane1", "lane2", "lane3_front", "lane3_back", "ladder")]
    found = sorted((well for row in rows for well in from_the_back(row, deck)), key=lambda well: well.get_location_wrt(deck, y="c").y)
    if len(found) != WELLS_IN_A_LINE + 1:
        raise ValueError(f"line {line} of gel {gel} has {len(found) - 1} wells instead of {WELLS_IN_A_LINE}")
    return found
