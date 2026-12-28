"""The deck of the protocol without any beauty: simple wells with the right names at the calibrated points. For tests, and to try the protocol
before the printed parts are there. The operator's work is here, too: `fill` puts samples, loading buffer and ladders in."""

from pylabrobot.resources import Container, Coordinate, Resource
from pylabrobot.resources.opentrons import OTDeck, opentrons_96_filtertiprack_20ul

from .choices import STRIPS_ON_DECK, Choices
from .places import PITCH, POINTS, TIPS_AUX, TIPS_MAIN, wells_at

FLOOR = 0.5                                                                 # mm of plastic under the liquid
SIZES = {"PCR_strip": (5, 18, 200), "eppendorf": (9, 28, 1500), "gel": (3, 4, 20)}   # width, height in mm, µL. Only for this plain deck


def plain_deck() -> OTDeck:
    deck = OTDeck()
    floors = {slot: Resource(f"slot_{slot}", 127.76, 85.48, 0) for slot in sorted({slot for slot, *_ in POINTS.values()})}
    for slot, floor in floors.items():
        deck.assign_child_at_slot(floor, slot)
    for name, (slot, x, y, z) in POINTS.items():
        width, height, holds = next(size for kind, size in SIZES.items() if name.startswith(kind))
        row = Resource(name, width, (wells_at(name) - 1) * PITCH + width, height)
        floors[slot].assign_child_resource(row, Coordinate(x - width / 2, y - (wells_at(name) - 1) * PITCH - width / 2, z - FLOOR))
        for number in range(wells_at(name)):
            well = Container(f"{name}_{'ABCDEFGH'[number]}", width, width, height, material_z_thickness=FLOOR, max_volume=holds)
            row.assign_child_resource(well, Coordinate(0, (wells_at(name) - 1 - number) * PITCH, 0))
    deck.assign_child_at_slot(opentrons_96_filtertiprack_20ul("tips_main"), TIPS_MAIN)
    deck.assign_child_at_slot(opentrons_96_filtertiprack_20ul("tips_aux"), TIPS_AUX)
    return deck


def fill(places, choices: Choices) -> None:
    """What the operator pipettes by hand before the run. How much is our choice: enough for the run, and 5 µL more in each tube."""
    more = 5
    for number in range(1, min(choices.num_PCR_strips, STRIPS_ON_DECK) + 1):
        for well in places.strip(number).wells:
            well.tracker.set_volume(choices.sample_volume + more)
    for name, volume in {"eppendorf_LB": 8 * choices.lb_total_per_well, "eppendorf_ladder_1": 4 * choices.sample_volume,
                         "eppendorf_ladder_2": 4 * choices.sample_volume}.items():
        places[name].wells[0].tracker.set_volume(volume + more)
