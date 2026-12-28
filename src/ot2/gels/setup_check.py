"""Is everything ready? `main` asks this before the robot moves, so that a forgotten thing is not found half way."""

from pylabrobot.opentrons import OT2
from pylabrobot.resources import TipRack, does_volume_tracking
from pylabrobot.resources.opentrons import OTDeck

from ..protocol.places import Place
from ..protocol.setup_check import NotReady, pipette_problems
from .plan import LEFT_IN_LADDER_TUBE, Plan
from .table import Table
from .tips import SINGLE_TIPS, STRIP_TIPS


def check_setup(robot: OT2, deck: OTDeck, plan: Plan) -> None:
    """Raises NotReady with one plain sentence for each thing that a person must do first."""
    problems = [message.text for message in plan.messages if message.level == "stop"]
    problems = problems or pipette_problems(robot) + deck_problems(robot, deck, plan)
    if not problems and does_volume_tracking():         # otherwise PyLabRobot does not know what is in a tube
        problems = liquid_problems(Table(deck, plan), plan)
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
        elif gone := [name for name in needed if not rack.get_item(name).has_tip()]:
            problems.append(f"The rack in slot {slot} has no tip at {', '.join(gone)}, but the plan takes them. Make a new plan, or put a new rack there.")
    names = [f"PCR_strip_{step.strip}" for step in plan.steps if step.strip] + [f"gel{step.gel}" for step in plan.steps if step.gel]
    names += [f"eppendorf_{step.ladder}" for step in plan.steps if step.ladder] + ["eppendorf_LB", "PCR_strip_LB"] * bool(plan.buffer_per_tube)
    if missing := [name for name in dict.fromkeys(names) if not deck.has_resource(name)]:
        problems.append(f"Not on the deck, but the plan needs it: {', '.join(missing)}.")
    return problems


def liquid_problems(table: Table, plan: Plan) -> list[str]:
    least = {f"strip {step.strip}": (table.strip(step.strip), plan.choices.in_tube) for step in plan.steps if step.strip}
    least |= {step.ladder.replace("_", " "): (table.ladder_tube(step.ladder), plan.ladder_needed(step.ladder) - LEFT_IN_LADDER_TUBE)
              for step in plan.steps if step.ladder}
    if plan.buffer_per_tube:
        least["the tube of loading buffer"] = table.buffer_tube, plan.buffer_needed
    problems = [f"In {name} there must be at least {volume:.4g} µL, and {there(place):.4g} µL are there."
                for name, (place, volume) in least.items() if there(place) < volume - 1e-6]
    filled = {(step.gel, step.line) for step in plan.steps if step.strip and any(w.tracker.volume for w in table.wells(step.gel, step.line, step.wells).wells)}
    problems += [f"There is something in the wells of line {line} of gel {gel} already. Put a new gel there." for gel, line in sorted(filled)]
    return problems


def there(place: Place) -> float:
    return min(well.tracker.volume for well in place.wells)
