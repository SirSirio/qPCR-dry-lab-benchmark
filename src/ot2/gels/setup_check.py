"""Is everything ready? `main` asks this before the robot moves, so that a forgotten thing is not found half way."""

from pylabrobot.opentrons import OT2
from pylabrobot.resources import Coordinate, TipRack, does_volume_tracking
from pylabrobot.resources.opentrons import OTDeck

from ..protocol.places import Place
from ..protocol.setup_check import NotReady, pipette_problems
from .plan import LEFT_IN_LADDER_TUBE, Plan, half_of, loads_of
from .table import Table
from .tips import SINGLE_TIPS, STRIP_TIPS, Tips

OVERLAP_FOR_CHECK = 3.29        # mm that a nozzle goes into a tip, as PyLabRobot's own rack of these tips has it. The robot counts with 8.25


# ---- PyLabRobot's racks

def take_out_used_tips(deck: OTDeck, tips: Tips) -> None:
    """The racks on PyLabRobot's deck are full at first. The spots of the tips that were used before are empty."""
    for slot in (STRIP_TIPS, SINGLE_TIPS):
        rack = deck.slots[slot - 1]
        for name in tips.gone(slot) if rack is not None else ():
            spot = rack.get_item(name)
            if spot.tip:
                spot.unassign_tip()


def set_overlap_for_check(deck: OTDeck) -> None:
    """Before each pick up PyLabRobot looks roughly whether something stands in the way. With 8.25 mm, as a rack may have it, that is too careful: it refuses
    the front tips of column 12, because the empty nozzles pass only 9 mm above the tube of buffer. The robot goes to the same places with both."""
    for slot in (STRIP_TIPS, SINGLE_TIPS):
        rack = deck.slots[slot - 1]
        for spot in rack.get_all_items() if rack is not None else ():
            if spot.tip:
                spot.tip.fitting_depth = OVERLAP_FOR_CHECK


# ---- the check

def check_setup(robot: OT2, deck: OTDeck, plan: Plan) -> None:
    """Raises NotReady with one plain sentence for each thing that a person must do first."""
    problems = [message.text for message in plan.messages if message.level == "stop"]
    problems = problems or pipette_problems(robot) + tips_that_hang(robot) + deck_problems(robot, deck, plan)
    problems = problems or pick_up_problems(robot, plan, Table(deck))
    if not problems and does_volume_tracking():         # otherwise PyLabRobot does not know what is in a tube
        problems = liquid_problems(Table(deck), plan)
    if problems:
        raise NotReady("The run cannot begin:\n" + "\n".join(f"- {problem}" for problem in problems))


def deck_problems(robot: OT2, deck: OTDeck, plan: Plan) -> list[str]:
    problems = []
    if robot.deck is not deck:
        problems.append("`deck` is not the deck of the robot. Give the same one to both: OT2(..., deck=deck) and main(robot, deck, ...).")
    for slot in (STRIP_TIPS, SINGLE_TIPS):
        needed, rack = [name for step in plan.steps if step.slot == slot for name in step.tips], deck.slots[slot - 1]
        if not isinstance(rack, TipRack):
            problems.append(f"There is no tip rack in slot {slot}.")
        elif gone := [name for name in needed if not rack.get_item(name).tip]:
            problems.append(f"The rack in slot {slot} has no tip at {', '.join(gone)}, but the plan takes them. Another run may have used them since the plan "
                            "was made. Make a new plan, or put a new rack there.")
    names = [f"PCR_strip_{step.strip}" for step in plan.steps if step.strip] + [f"gel{step.gel}" for step in plan.steps if step.gel]
    names += [f"eppendorf_{step.ladder}" for step in plan.steps if step.ladder] + ["eppendorf_LB", "PCR_strip_LB"] * bool(plan.buffer_per_tube)
    if missing := [name for name in dict.fromkeys(names) if not deck.has_resource(name)]:
        problems.append(f"Not on the deck, but the plan needs it: {', '.join(missing)}.")
    return problems


def tips_that_hang(robot: OT2) -> list[str]:
    if not robot.left_pipette or not robot.left_pipette.has_tip:
        return []
    return ["Tips from a run that was stopped are still on the pipette. Throw them away first: `await robot.home()`, then "
            "`await robot.left_pipette.discard_tips(allow_nonzero_volume=True)`."]


def pick_up_problems(robot: OT2, plan: Plan, table: Table) -> list[str]:
    """Asks PyLabRobot about every pick up of the run, one after the other, with the tips gone that are taken before. Nothing moves. At the end all tips are
    back in their places."""
    taken = []
    try:
        for step in plan.steps:
            spots = [table.rack(step.slot).get_item(name) for name in step.tips]
            try:
                robot.left_pipette._check_tip_pickup(spots, spots[0].tip, Coordinate.zero(), range(len(spots)))
            except ValueError as error:
                return [f"PyLabRobot refuses the pick up of step {step.n}, slot {step.slot}, {step.tips[0]} to {step.tips[-1]}: {error}. Put a new rack there."]
            for spot in spots:
                taken.append((spot, spot.tip, spot.tip.location))
                spot.unassign_tip()
    finally:
        for spot, tip, location in taken:
            spot.assign_tip(tip)
            tip.location = location
    return []


def liquid_problems(table: Table, plan: Plan) -> list[str]:
    empty = {strip: table.front_tube(strip, half) for sample in plan.choices.empty_tubes for strip, half in loads_of(plan.choices.strips)
             if half_of(strip, half)[0] == sample}
    least = {f"strip {step.strip}": (but(table.strip(step.strip), empty.get(step.strip)), plan.choices.in_tube) for step in plan.steps if step.strip}
    least |= {step.ladder.replace("_", " "): (table.ladder_tube(step.ladder), plan.ladder_needed(step.ladder) - LEFT_IN_LADDER_TUBE)
              for step in plan.steps if step.ladder}
    if plan.buffer_per_tube:
        least["the tube of loading buffer"] = table.buffer_tube, plan.buffer_needed
    problems = [f"In {name} there must be at least {volume:.4g} µL, and {there(place):.4g} µL are there."
                for name, (place, volume) in least.items() if there(place) < volume - 1e-6]
    problems += [f"The front tube for the ladder, {number} in strip {strip}, must be empty, and {there(place):.4g} µL are there."
                 for number, (strip, place) in zip(plan.choices.empty_tubes, empty.items()) if there(place)]
    filled = {(step.gel, step.line) for step in plan.steps if step.wells and any(w.tracker.volume for w in table.wells(step.gel, step.line, step.wells).wells)}
    problems += [f"There is something in the wells of line {line} of gel {gel} already. Put a new gel there." for gel, line in sorted(filled)]
    return problems


def but(place: Place, left_out: Place | None) -> Place:
    """The same place without one of its wells."""
    return Place(place.name, place.point, tuple(well for well in place.wells if not left_out or well is not left_out.wells[0]))


def there(place: Place) -> float:
    return min(well.tracker.volume for well in place.wells)
