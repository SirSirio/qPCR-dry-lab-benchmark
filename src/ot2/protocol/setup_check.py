"""Is everything ready? `main` asks this before the robot moves, so that a forgotten rack is not found half way."""

from pylabrobot.opentrons import OT2
from pylabrobot.resources import TipRack, does_volume_tracking
from pylabrobot.resources.opentrons import OTDeck

from .choices import LB_EXTRA_VOLUME, SINGLE_TIP_ROWS, Choices
from .places import TIPS_AUX, TIPS_MAIN, Place, Places

PIPETTE, MOUNT = "p20_multi_gen2", "left"


class NotReady(RuntimeError):
    """Something must be done by a person first. The message has one line for each thing."""


def check_setup(robot: OT2, deck: OTDeck, places: Places, choices: Choices) -> None:
    problems = pipette_problems(robot) + deck_problems(robot, deck, places, choices)
    if not problems:                                        # only then the places and racks are all there to look into
        problems = tip_problems(places, choices)
        if does_volume_tracking():                          # otherwise PyLabRobot does not know what is in a well
            problems += liquid_problems(places, choices)
    if problems:
        raise NotReady("The run cannot begin:\n" + "\n".join(f"- {problem}" for problem in problems))


def pipette_problems(robot: OT2) -> list[str]:
    if not robot.pipettes:
        return ["The robot is not set up, or has no pipette. Call `await robot.setup()` first."]
    if robot.left_pipette is not None and robot.left_pipette.name == PIPETTE:
        return []
    there = " and ".join(f"{pipette.name} on the {pipette.mount}" for pipette in robot.pipettes)
    return [f"The protocol needs the pipette {PIPETTE} (P20 8-channel GEN2) on the {MOUNT} mount. The robot has {there}."]


def deck_problems(robot: OT2, deck: OTDeck, places: Places, choices: Choices) -> list[str]:
    problems = []
    if robot.deck is not deck:
        problems.append("`deck` is not the deck of the robot. Give the same one to both: OT2(..., deck=deck) and main(robot, deck, ...).")
    for slot, rack in ((TIPS_MAIN, places.tips_main), (TIPS_AUX, places.tips_aux)):
        if not isinstance(rack, TipRack):
            problems.append(f"There is no tip rack in slot {slot}.")
    if missing := places.missing(choices):
        problems.append(f"Not on the deck, but the choices need it: {', '.join(missing)}.")
        if ladders := [name for name in missing if name.startswith("gel2") and name.endswith("ladder")]:
            off = ", ".join(f"ladder_{ladder}_{side}_gel2" for ladder, side in choices.ladders(2) if f"gel2_{side}_ladder" in ladders)
            problems.append(f"If gel 2 is not used, switch its ladders off: {off}.")
    return problems


def tip_problems(places: Places, choices: Choices) -> list[str]:
    problems = []
    empty = [column for column in choices.strips if not all(spot.has_tip() for spot in places.tips_main[f"A{column}:H{column}"])]
    if empty:
        problems.append(f"The rack in slot {TIPS_MAIN} must be full in columns 1 to {len(choices.strips)}, one column for each strip. Tips are missing in "
                        f"column {', '.join(map(str, empty))}. Put a new rack there (in PyLabRobot: `rack.fill()`).")
    used = 8 - choices.single_lane_remaining_tips
    spots = [f"{row}{choices.single_lane_column}" for row in SINGLE_TIP_ROWS[used:used + choices.single_tips_needed]]
    if gone := [spot for spot in spots if not places.tips_aux.get_item(spot).has_tip()]:
        problems.append(f"In slot {TIPS_AUX} no tip is left at {', '.join(gone)}. Put new ones there (in PyLabRobot: `rack.fill()`), or change "
                        "`single_lane_remaining_tips` or `single_lane_column`.")
    return problems


def liquid_problems(places: Places, choices: Choices) -> list[str]:
    """Too little in a tube, or too much for a well of the gel."""
    takes, gives = {}, {}                                   # name of a place -> µL for each of its wells
    trace = LB_EXTRA_VOLUME if choices.Loading_Buffer else 0
    for number in choices.strips:
        takes[f"PCR_strip_{number}"] = choices.sample_volume - (choices.lb_volume if choices.Loading_Buffer else 0)
        gives |= {lane.name: choices.sample_volume + trace for lane in places.lanes_of_strip(number)}
    for gel in (1, 2):
        for ladder, side in choices.ladders(gel):
            tube = f"eppendorf_ladder_{ladder}"
            takes[tube] = takes.get(tube, 0) + choices.sample_volume
            gives[f"gel{gel}_{side}_ladder"] = choices.sample_volume
    if choices.Loading_Buffer:
        takes["eppendorf_LB"] = sum(volume + LB_EXTRA_VOLUME for _, volume in choices.lb_transfers())

    problems = []
    for name, volume in takes.items():
        least = min(well.tracker.get_used_volume() for well in places[name].wells)
        if least < volume - 1e-6:
            problems.append(f"{name}: the run takes {volume:.2f} µL{each(places[name])}, and {least:.2f} µL are there. "
                            "(In PyLabRobot: `well.tracker.set_volume(µL)` says what you filled in.)")
    for name, volume in gives.items():
        room = min(well.tracker.get_free_volume() for well in places[name].wells)
        if room < volume - 1e-6:
            problems.append(f"{name}: the run gives {volume:.2f} µL{each(places[name])}, and there is room for {room:.2f} µL.")
    return problems


def each(place: Place) -> str:
    return " in each well" if len(place.wells) > 1 else ""
