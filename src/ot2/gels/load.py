"""Loads the samples of PCR strips into agarose gels, with an 8-channel P20 on an Opentrons OT-2.

What happens is worked out before, in plan.py: which sample goes where, how much, with which tips. This file only does it, one step after the other:

    buffer      one tip fills the buffer strip from the tube of loading buffer
    ladder      one tip loads a ladder at the end of a line
    strip       8 tips: loading buffer into the 8 tubes, mix, and with the same tips into 8 wells of the gel
    half        the same with 4 tips, for half a strip

A ladder at the left end of a line takes the place of the first sample. A single tip does not reach that well of the gel, so there are two steps before
the strip: "mix" brings buffer to the samples with 7 tips (3 for a half strip), and "ladder" fills the empty front tube of the strip. Then all go
into the gel together.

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
            elif step.kind == "ladder" and step.at == "start":
                await put_ladder_into_strip(work, step)
            elif step.kind == "ladder":
                await load_ladder(work, step)
            elif step.kind == "mix":
                await mix_samples(work, step)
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
    await take_tips(work, step)
    await work.p20m.aspirate(work.plan.ladder_volume, work.table.ladder_tube(step.ladder))
    await into_the_gel(work, work.plan.ladder_volume, work.table.ladder_well(step.gel, step.line))
    await work.p20m.drop_tip()


async def put_ladder_into_strip(work: Work, step: Step) -> None:
    """Into the front tube, which the person has left empty."""
    await take_tips(work, step)
    for portion in work.plan.start_ladder_portions:
        await work.p20m.aspirate(portion, work.table.ladder_tube(step.ladder))
        await work.p20m.dispense(portion, work.table.front_tube(step.strip, step.half))
    await work.p20m.drop_tip()


async def mix_samples(work: Work, step: Step) -> None:
    """All tubes of a strip, or of half of one, but not the front one: a ladder comes there, and it gets no buffer."""
    samples = work.table.strip(step.strip, step.half, without_front=True)
    await take_tips(work, step)
    await work.p20m.aspirate(AIR, work.table.air_over(samples))
    await mix_with_buffer(work, work.table.buffer_strip(step.half, without_front=True), samples)
    await work.p20m.drop_tip()


async def load_samples(work: Work, step: Step) -> None:
    """A whole strip, or half of one."""
    p20m, plan, samples = work.p20m, work.plan, work.table.strip(step.strip, step.half)
    await take_tips(work, step)
    await p20m.aspirate(AIR, work.table.air_over(samples))              # it stays above the liquid, and in the tip until the end
    if plan.buffer_per_tube and not step.mixed_before:
        await mix_with_buffer(work, work.table.buffer_strip(step.half), samples)
    await p20m.aspirate(plan.choices.to_load, samples)
    await into_the_gel(work, plan.choices.to_load + AIR_INTO_THE_GEL, work.table.wells(step.gel, step.line, step.wells))
    await p20m.drop_tip()


# ---- what the steps have in common

async def take_tips(work: Work, step: Step) -> None:
    """The memory comes first: if the run is stopped in this moment, the tips count as used."""
    rack = work.table.rack(step.slot)
    work.tips.used(step.slot, *step.tips)
    try:
        await work.p20m.pick_up_tip([rack.get_item(name) for name in step.tips])
    except OpentronsError:                              # the robot was asked, and nobody knows how far it has come
        raise
    except (ValueError, RuntimeError, NoTipError):      # PyLabRobot has refused before it asked the robot: the tips are still there
        work.tips.not_used(step.slot, *step.tips)
        raise


async def mix_with_buffer(work: Work, buffer: Place, samples: Place) -> None:
    p20m, plan = work.p20m, work.plan
    await p20m.aspirate(plan.buffer_per_tube, buffer)
    await p20m.dispense(plan.buffer_per_tube, samples)
    for _ in range(MIX_CYCLES):                                         # at the bottom: there the heavy buffer lies
        await p20m.aspirate(plan.to_mix, samples)
        await p20m.dispense(plan.to_mix, samples)


async def into_the_gel(work: Work, volume: float, wells: Place) -> None:
    """Slowly in, and slowly straight up again. Only the liquid goes out: the air stays in the tip, so no bubble lifts the sample out of its well."""
    await work.p20m.dispense(volume, wells, flow_rate=INTO_THE_GEL)
    await work.p20m.move_to(wells.higher(LIFT_MM), speed=LIFT_SPEED, force_direct=True)
