"""Where everything is: the points that were calibrated on the real robot, each with its name from the original and with the wells that are there.

A point is where the end of the tip goes: (x, y, z) in mm from the front left corner of a slot. If 8 tips are on, it is the place of the BACK one;
the other seven follow towards the front, 9 mm apart, as the tubes of a strip.

PyLabRobot could also calculate the place from the well itself. We do not leave it to that: the numbers below worked on the real robot, and a
printed part never sits exactly where its drawing says. `offsets` shows how far the two are apart.
"""

from dataclasses import dataclass, replace

from pylabrobot.resources import Container, Coordinate
from pylabrobot.resources.opentrons import OTDeck

PITCH = 9.0                         # mm from one tip of the pipette to the next, and from one tube of a strip to the next
GEL_1, GEL_2 = 1, 2                 # slots of the deck
SAMPLES_1, SAMPLES_2 = 7, 8         # strips 1 to 6 and the tubes; strips 7 to 12
TIPS_MAIN, TIPS_AUX = 10, 11

STRIPS = [(6.50, 72.00, 10.75), (15.00, 76.45, 10.75),      # the second strip of each rack stands 4.45 further back,
          (37.85, 72.00, 11.35), (46.82, 76.45, 11.35),     # so on the gel its samples come between those of the first
          (69.20, 72.00, 11.45), (77.70, 76.45, 11.45)]
TUBES = {"PCR_strip_LB": (100.55, 72.00, 11.2),
         "eppendorf_LB": (115.03, 70.75, 8.20),
         "eppendorf_ladder_1": (115.03, 70.75 - 28, 8.10),
         "eppendorf_ladder_2": (115.03, 70.75 - 28 * 2, 8.20)}
LEFT, RIGHT = 9.25, 9.25 + 57       # x of the two rows of wells in a gel
LANES = {"lane1": 74.5, "lane2": 79.0, "lane3_front": 110.5, "lane3_back": 115.0, "ladder": 118.5}     # y
GEL_Z = 16.4
RIGHT_LADDER_Z = 16.5               # the only one that is different, on both gels

POINTS = {f"PCR_strip_{n + 1 + first}": (slot, *at) for slot, first in ((SAMPLES_1, 0), (SAMPLES_2, 6)) for n, at in enumerate(STRIPS)}
POINTS |= {name: (SAMPLES_1, *at) for name, at in TUBES.items()}
POINTS |= {f"gel{gel}_{side}_{lane}": (slot, x, y, RIGHT_LADDER_Z if (side, lane) == ("right", "ladder") else GEL_Z)
           for gel, slot in ((1, GEL_1), (2, GEL_2)) for side, x in (("left", LEFT), ("right", RIGHT)) for lane, y in LANES.items()}
AIR = (SAMPLES_1, 0, 0, 80)         # far above slot 7: only air there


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
        return replace(self, name=f"{self.name}, well {number + 1}", wells=self.wells[number:number + 1], point=self.point - Coordinate(y=number * PITCH))


class Places:
    """The places on one deck. `places.strip(3)`, `places.gel(1, "left", "lane1")`, `places["eppendorf_LB"]`, `places.air`"""

    def __init__(self, deck: OTDeck):
        self.deck = deck
        self.all = {name: Place(name, self._point(*at), containers(deck, name)) for name, at in POINTS.items()}
        self.air = Place("air above slot 7", self._point(*AIR))
        self.tips_main, self.tips_aux = (deck.slots[slot - 1] for slot in (TIPS_MAIN, TIPS_AUX))

    def _point(self, slot: int, x: float, y: float, z: float) -> Coordinate:
        return self.deck.slot_locations[slot - 1] - self.deck.slot_locations[0] + Coordinate(x, y, z)

    def __getitem__(self, name: str) -> Place:
        return self.all[name]

    def strip(self, number: int) -> Place:
        return self.all[f"PCR_strip_{number}"]

    def gel(self, gel: int, side: str, lane: str) -> Place:
        return self.all[f"gel{gel}_{side}_{lane}"]

    def offsets(self) -> dict[str, Coordinate]:
        """Name -> how far the calibrated point is from the bottom of the well as it is drawn."""
        corner = self.deck.slot_locations[0]
        return {name: place.point - (place.wells[0].get_location_wrt(self.deck, "c", "c", "cavity_bottom") - corner)
                for name, place in self.all.items()}


def containers(deck: OTDeck, name: str) -> tuple[Container, ...]:
    """The wells of the thing with this name on the deck, from the back to the front."""
    thing = deck.get_resource(name)
    found = [thing] if isinstance(thing, Container) else [one for one in thing.get_all_children() if isinstance(one, Container)]
    found.sort(key=lambda one: -one.get_location_wrt(deck).y)
    if len(found) != wells_at(name):
        raise ValueError(f"{name} must have {wells_at(name)} wells, not {len(found)}")
    return tuple(found)
