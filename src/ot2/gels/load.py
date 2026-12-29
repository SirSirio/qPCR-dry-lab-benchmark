"""Loads the samples of PCR strips into agarose gels, with an 8-channel P20 on an Opentrons OT-2.

What happens is worked out before, in plan.py: which sample goes where, how much, with which tips. This file only does it, one step after the other:

    buffer      one tip fills the buffer strip from the tube of loading buffer
    ladder      one tip loads a ladder: into the narrow well at the right end of a line, or into the first well at the left
    strip       8 tips: loading buffer into the 8 tubes, mix, and with the same tips into 8 wells of the gel
    half        the same with 4 tips, for half a strip

Where a ladder takes the first well, the strip comes with 7 tips (or 3), and the front nozzle has none. The tip that stays in the rack brings the ladder right
after it, on the 4th nozzle: with the back one the pipette would have to stand further to the front than it can go.

`await` stands before everything that the robot does: go on only when it is done.

`robot`, `deck`, the racks and wells are PyLabRobot's own. But `p20m` is a small layer of ours, ../protocol/pipetting.py: `p20m.aspirate(5, place)` goes
to the place and STAYS there. PyLabRobot's own call is `robot.left_pipette.aspirate(wells, volume=5)`, and it goes up after each stroke: then one can
neither mix in the tube nor leave the gel slowly. Side by side: the table "From Opentrons to PyLabRobot" in ../protocol/NOTES.md.
"""

from collections.abc import Callable
from dataclasses import dataclass

from pylabrobot.opentrons import OT2, OpentronsError
from pylabrobot.resources import set_tip_tracking
from pylabrobot.resources.errors import NoTipError
from pylabrobot.resources.opentrons import OTDeck

from ..protocol.pipetting import Pipetting
from ..protocol.places import Place
from .plan import AIR, AIR_INTO_THE_GEL, INTO_THE_GEL, MIX_CYCLES, Plan, Step
from .setup_check import check_setup, set_overlap_for_check, take_out_used_tips
from .table import Table
from .tips import Tips

LIFT_MM, LIFT_SPEED = 10, 5     # mm, mm/s: so slowly the tips leave the gel, or they would pull the sample along


@dataclass
class Work:
    """The things that go from function to function."""
    p20m: Pipetting                                     # the pipette
    table: Table                                        # where everything is
    plan: Plan                                          # how much of everything
    tips: Tips                                          # which tips are gone


async def main(robot: OT2, deck: OTDeck, plan: Plan, tips: Tips, say: Callable[[str], None] = print) -> None:
    """The whole run. `robot` is set up already (`await robot.setup()`). Raises `NotReady` before the robot moves, if something is missing."""
    set_tip_tracking(True)                              # PyLabRobot must remember, too, which tips are gone
    tips.read_again()                                   # another run may have used some since the plan was made
    take_out_used_tips(deck, tips)
    set_overlap_for_check(deck)
    check_setup(robot, deck, plan)
    work = Work(Pipetting(robot.left_pipette), Table(deck), plan, tips)

    await robot.home()
    try:
        for step in plan.steps:
            say(step.text)
            if step.kind == "buffer":
                await fill_buffer_strip(work, step)
            elif step.kind == "ladder":
                await load_ladder(work, step)
            else:
                await load_samples(work, step)
        say("Done. The gels are loaded.")
    finally:                                            # also after a stop: what could not be written into the file before is tried once more
        if trouble := tips.write_late():
            say(trouble)


# ---- the steps

async def fill_buffer_strip(work: Work, step: Step) -> None:
    """Later all 8 tips can take loading buffer from here at once. What fits into the tip goes in one portion."""
    p20m, table = work.p20m, work.table
    await take_tips(work, step)
    for tube in range(8):
        for portion in work.plan.buffer_portions:
            await p20m.aspirate(portion, table.buffer_tube)
            await p20m.dispense(portion, table.buffer_strip().well(tube))
    await p20m.drop_tip()


async def load_ladder(work: Work, step: Step) -> None:
    """With one tip straight from its tube into the gel. No air and no buffer comes with it."""
    p20m, plan, table = work.p20m, work.plan, work.table
    if step.at == "end":
        nozzle, volume, well = 1, plan.ladder_volume, table.ladder_well(step.gel, step.line)
    else:
        nozzle, volume, well = 4, plan.choices.to_load, table.wells(step.gel, step.line, [1])
    await take_tips(work, step, nozzle)
    await p20m.aspirate(volume, table.ladder_tube(step.ladder, nozzle))
    await into_the_gel(work, volume, well)
    await p20m.drop_tip()


async def load_samples(work: Work, step: Step) -> None:
    """A whole strip, or half of one. All with the same tips."""
    p20m, plan, samples = work.p20m, work.plan, work.table.strip(step.strip, step.half, len(step.tips))
    await take_tips(work, step)
    await p20m.aspirate(AIR, work.table.air_over(samples))              # it stays above the liquid, and in the tip until the end
    if plan.buffer_per_tube:
        await p20m.aspirate(plan.buffer_per_tube, work.table.buffer_strip(step.half, len(step.tips)))
        await p20m.dispense(plan.buffer_per_tube, samples)
        for _ in range(MIX_CYCLES):                                     # at the bottom: there the heavy buffer lies
            await p20m.aspirate(plan.to_mix, samples)
            await p20m.dispense(plan.to_mix, samples)
    await p20m.aspirate(plan.choices.to_load, samples)
    await into_the_gel(work, plan.choices.to_load + AIR_INTO_THE_GEL, work.table.wells(step.gel, step.line, step.wells))
    await p20m.drop_tip()


# ---- what the steps have in common

async def take_tips(work: Work, step: Step, nozzle: int = 1) -> None:
    """The memory comes first: if the run is stopped in this moment, the tips count as used."""
    rack = work.table.rack(step.slot)
    work.tips.used(step.slot, *step.tips)
    try:
        await work.p20m.pick_up_tip([rack.get_item(name) for name in step.tips], nozzle)
    except OpentronsError:                              # the robot was asked, and nobody knows how far it has come
        raise
    except (ValueError, RuntimeError, NoTipError):      # PyLabRobot has refused before it asked the robot: the tips are still there
        work.tips.not_used(step.slot, *step.tips)
        raise


async def into_the_gel(work: Work, volume: float, wells: Place) -> None:
    """Slowly in, and slowly straight up again. Only the liquid goes out: the air stays in the tip, so no bubble lifts the sample out of its well."""
    await work.p20m.dispense(volume, wells, flow_rate=INTO_THE_GEL)
    await work.p20m.move_to(wells.higher(LIFT_MM), speed=LIFT_SPEED, force_direct=True)
