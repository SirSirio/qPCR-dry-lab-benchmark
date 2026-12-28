"""Where everything is: the points that were calibrated on the real robot, each with its name from the original and with the wells that are there.

A point is where the end of the tip goes: (x, y, z) in mm from the front left corner of a slot. If 8 tips are on, it is the place of the BACK one;
the other seven follow towards the front, 9 mm apart, as the tubes of a strip.

PyLabRobot could also calculate the place from the well itself. We do not leave it to that: the numbers below worked on the real robot, and a
printed part never sits exactly where its drawing says. `offsets` shows how far the two are apart.
"""

from dataclasses import dataclass, replace

from pylabrobot.resources import Container, Coordinate
from pylabrobot.resources.opentrons import OTDeck

from .choices import Choices

PITCH = 9.0                         # mm from one tip of the pipette to the next, and from one tube of a strip to the next
SAMPLES_1, SAMPLES_2 = 7, 8         # slots of the deck: strips 1 to 6 and the tubes; strips 7 to 12
TIPS_MAIN, TIPS_AUX = 10, 11
AIR = (SAMPLES_1, 0, 0, 80)         # far above slot 7: only air there
POINTS = {}                         # name -> slot, x, y, z

# ---- strips: x, y, z. The second strip of each rack stands 4.45 mm further back, so on the gel its samples come between those of the first.
STRIPS = {1: (6.50, 72.00, 10.75), 2: (15.00, 76.45, 10.75),
          3: (37.85, 72.00, 11.35), 4: (46.82, 76.45, 11.35),
          5: (69.20, 72.00, 11.45), 6: (77.70, 76.45, 11.45)}
for number, (x, y, z) in STRIPS.items():
    POINTS[f"PCR_strip_{number}"] = (SAMPLES_1, x, y, z)
    POINTS[f"PCR_strip_{number + 6}"] = (SAMPLES_2, x, y, z)        # strips 7 to 12: the same, one slot to the right

# ---- loading buffer and ladders, all in slot 7
POINTS["PCR_strip_LB"] = (SAMPLES_1, 100.55, 72.00, 11.20)
POINTS["eppendorf_LB"] = (SAMPLES_1, 115.03, 70.75, 8.20)
POINTS["eppendorf_ladder_1"] = (SAMPLES_1, 115.03, 42.75, 8.10)
POINTS["eppendorf_ladder_2"] = (SAMPLES_1, 115.03, 14.75, 8.20)

# ---- gels: gel 1 stands in slot 1, gel 2 in slot 2. Two rows of wells in each; a lane is every second well of a row.
LEFT, RIGHT = 9.25, 66.25                                           # x of the rows
LANES = {"lane1": 74.5, "lane2": 79.0, "lane3_front": 110.5, "lane3_back": 115.0, "ladder": 118.5}      # y of the back well
for gel in (1, 2):
    for lane, y in LANES.items():
        POINTS[f"gel{gel}_left_{lane}"] = (gel, LEFT, y, 16.4)
        POINTS[f"gel{gel}_right_{lane}"] = (gel, RIGHT, y, 16.4)
    POINTS[f"gel{gel}_right_ladder"] = (gel, RIGHT, LANES["ladder"], 16.5)      # the only one with another height


def wells_at(name: str) -> int:
    """How many wells a place has: 8 for a strip and a lane, 4 for half a lane, 1 for a tube and a ladder."""
    if "eppendorf" in name or "ladder" in name:
        return 1
    return 4 if "lane3" in name else 8


@dataclass(frozen=True)
class Place:
    name: str
    point: Coordinate                       # for the back tip, in the frame of the robot: from the corner of slot 1
    wells: tuple[Container, ...] = ()       # from the back to the front

    def higher(self, mm: float) -> "Place":
        return replace(self, name=f"{self.name}, {mm:g} mm higher", point=self.point + Coordinate(z=mm))

    def back_half(self) -> "Place":
        return replace(self, name=f"{self.name}, back half", wells=self.wells[:4])

    def front_half(self) -> "Place":
        """The four front wells: the back tip then goes to the fifth."""
        return replace(self, name=f"{self.name}, front half", wells=self.wells[4:], point=self.point - Coordinate(y=4 * PITCH))

    def well(self, number: int) -> "Place":
        """One well for a single tip; 0 is the back one."""
        return replace(self, name=f"{self.name}, well {number + 1}", wells=(self.wells[number],), point=self.point - Coordinate(y=number * PITCH))


class Places:
    """The places on one deck. `places.strip(3)`, `places.gel(1, "left", "lane1")`, `places["eppendorf_LB"]`, `places.air`

    `all` has those that the deck really has. Not every run needs both gels and 12 strips: see `missing`.
    """

    def __init__(self, deck: OTDeck):
        self.deck = deck
        self.all = {name: Place(name, self._point(*at), containers(deck, name)) for name, at in POINTS.items() if deck.has_resource(name)}
        self.air = Place("air above slot 7", self._point(*AIR))
        self.tips_main, self.tips_aux = deck.slots[TIPS_MAIN - 1], deck.slots[TIPS_AUX - 1]

    def _point(self, slot: int, x: float, y: float, z: float) -> Coordinate:
        return self.deck.slot_locations[slot - 1] - self.deck.slot_locations[0] + Coordinate(x, y, z)

    def __getitem__(self, name: str) -> Place:
        return self.all[name]

    def strip(self, number: int) -> Place:
        return self.all[f"PCR_strip_{number}"]

    def gel(self, gel: int, side: str, lane: str) -> Place:
        return self.all[f"gel{gel}_{side}_{lane}"]

    def lanes_of_strip(self, number: int) -> list[Place]:
        """Where a strip goes: one lane, or for the third strip of a row the front and the back lane."""
        return [self.gel(*lane) for lane in lanes_of_strip(number)]

    def missing(self, choices: Choices) -> list[str]:
        """What the run needs and the deck does not have."""
        return [name for name in needed(choices) if name not in self.all]

    def offsets(self) -> dict[str, Coordinate]:
        """Name -> how far the calibrated point is from the bottom of the well as it is drawn."""
        corner = self.deck.slot_locations[0]
        return {name: place.point - (place.wells[0].get_location_wrt(self.deck, "c", "c", "cavity_bottom") - corner)
                for name, place in self.all.items()}


def lanes_of_strip(number: int) -> list[tuple[int, str, str]]:
    """(gel, side, lane). Strips 1 to 3 go to the left row of gel 1, 4 to 6 to its right row, 7 to 9 and 10 to 12 the same on gel 2."""
    gel = 1 if number <= 6 else 2
    side = "left" if number in (1, 2, 3, 7, 8, 9) else "right"
    lanes = {1: ["lane1"], 2: ["lane2"], 0: ["lane3_front", "lane3_back"]}[number % 3]
    return [(gel, side, lane) for lane in lanes]


def needed(choices: Choices) -> list[str]:
    """The names of all places that a run with these choices goes to."""
    names = ["eppendorf_LB", "PCR_strip_LB"] if choices.Loading_Buffer else []
    for gel in (1, 2):
        for ladder, side in choices.ladders(gel):
            names += [f"eppendorf_ladder_{ladder}", f"gel{gel}_{side}_ladder"]
    for number in choices.strips:
        names += [f"PCR_strip_{number}"] + [f"gel{gel}_{side}_{lane}" for gel, side, lane in lanes_of_strip(number)]
    return list(dict.fromkeys(names))


def containers(deck: OTDeck, name: str) -> tuple[Container, ...]:
    """The wells of the thing with this name on the deck, from the back to the front."""
    thing = deck.get_resource(name)
    found = [thing] if isinstance(thing, Container) else [one for one in thing.get_all_children() if isinstance(one, Container)]
    found.sort(key=lambda one: -one.get_location_wrt(deck).y)
    if len(found) != wells_at(name):
        raise ValueError(f"{name} must have {wells_at(name)} wells, not {len(found)}")
    return tuple(found)
