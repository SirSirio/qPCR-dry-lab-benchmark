"""Loads PCR samples from 8-tube strips into agarose gels, with an 8-channel P20 on an Opentrons OT-2.

This is the protocol "Load_Gel_from_custom_PCR_rack_holder_p20_multi" in PyLabRobot: the same steps in the same order. Most functions have the
name that they have there; NOTES.md lists the others. The deck, seen from the front:

    slot 10  tips, one column for each strip            slot 11  tips; from one column single tips are taken
    slot  7  strips 1 to 6, loading buffer, ladders     slot  8  strips 7 to 12
    slot  1  gel 1, for strips 1 to 6                   slot  2  gel 2, for strips 7 to 12

A gel has two rows of wells, left and right, and each row takes three strips and one ladder. The wells are 4.5 mm apart and the tips 9 mm, so a
strip fills every second well ("lane"), and the next strip the wells between. The third strip of a row has no partner: its front half goes first,
then its back half into the wells between.

Two words for reading: "loading buffer" (LB) is a heavy, coloured liquid that makes a sample sink into its well. A "ladder" is DNA of known
lengths, the ruler beside the samples. `await` stands before everything that the robot does: go on only when it is done.
"""

from collections.abc import Callable
from dataclasses import dataclass

from pylabrobot.opentrons import OT2
from pylabrobot.resources import TipRack, TipSpot, set_tip_tracking
from pylabrobot.resources.opentrons import OTDeck

from .choices import AIR_GAP_GEL, LB_EXTRA_VOLUME, SINGLE_TIP_ROWS, Choices
from .pipetting import Pipetting
from .places import TIPS_AUX, TIPS_MAIN, Place, Places
from .setup_check import check_setup

GEL_FLOW_RATE = 1.0             # µL/s: so slowly the sample sinks into the well and does not swirl out
LIFT_MM, LIFT_SPEED = 10, 5     # mm and mm/s: so slowly the tip leaves the gel, or it would pull the sample along
MIX_HEIGHT = 1.0                # mm above the bottom of the tube
MIX_CYCLES = 3
OVERLAP_FOR_CHECK = 3.29        # mm that a nozzle goes into a tip, as PyLabRobot's own rack of these tips has it. The robot counts with 8.25


async def main(robot: OT2, deck: OTDeck, choices: Choices = Choices(), say=print) -> None:
    """The whole run.

    `robot`: set up already (`await robot.setup()`). `choices`: for example `Choices(num_PCR_strips=3, Loading_Buffer=False)`. `say` gets each
    comment. If something is missing, it raises `NotReady` before the robot moves. It switches PyLabRobot's tip tracking on, and leaves it on.
    """
    for warning in choices.warnings():
        say(f"⚠ {warning}")
    places = Places(deck)
    check_setup(robot, deck, places, choices)
    work = Work(Pipetting(robot.left_pipette), places, choices, Tips(places, choices), say)

    await robot.home()

    if choices.Loading_Buffer:
        say("✔️ Loading Buffer (LB) will be prepared and added, with mixing + direct gel loading.")
        say("Starting LB preparation in PCR_strip_LB...")
        await fill_lb_strip(work)
        say("LB strip filled. Loading ladders on both gels if requested...")
        await load_ladders_if_requested(work)
        say("Ladders loaded (if requested). Mixing samples with LB and loading gels...")
        for number in choices.strips:
            if number % 3 == 0:                         # the third strip of a row in the gel
                await process_split_strip_with_lb(work, number)
            else:
                await process_single_strip_with_lb(work, number)
        say("✅ LB mixing + gel loading completed.")

    else:
        say("❌ Loading Buffer (LB) step will be skipped (direct sample → gel).")
        say("Loading ladders on both gels (no LB mode)...")
        await load_ladders_if_requested(work)
        for number in choices.strips:
            if number % 3 == 0:
                await load_split_strip(work, number)
            else:
                await load_single_strip(work, number)
        say("✅ Gel loading completed (no LB).")


# ---- what every step needs

@dataclass(frozen=True)
class Column:
    """One column of a tip rack, for one strip."""
    rack: TipRack
    slot: int
    number: int

    def tips(self, first: str, last: str) -> list[TipSpot]:
        return self.rack[f"{first}{self.number}:{last}{self.number}"]


class Tips:
    """Which tips are next."""

    def __init__(self, places: Places, choices: Choices):
        self.columns = ([Column(places.tips_main, TIPS_MAIN, number) for number in range(1, 13)]
                        + [Column(places.tips_aux, TIPS_AUX, number) for number in range(1, 11)])
        used = 8 - choices.single_lane_remaining_tips
        spots = [f"{row}{choices.single_lane_column}" for row in SINGLE_TIP_ROWS]
        self.singles = spots[used:]
        self.single_rack = places.tips_aux

        for rack in (places.tips_main, places.tips_aux):        # only for PyLabRobot's rough check of a pick-up, see OVERLAP_FOR_CHECK
            for spot in rack.get_all_items():
                if spot.has_tip():
                    spot.get_tip().fitting_depth = OVERLAP_FOR_CHECK
        set_tip_tracking(True)                          # PyLabRobot must remember which tips are gone, or they seem to be in the way later
        for name in spots[:used]:                       # and it must know which ones were taken before this run
            spot = self.single_rack.get_item(name)
            if spot.has_tip():
                spot.tracker.remove_tip(commit=True)

    def next_column(self) -> Column:
        return self.columns.pop(0)

    def next_single(self) -> str:
        if not self.singles:
            raise RuntimeError("No single-channel tips left in configured single lane.")
        return self.singles.pop(0)


@dataclass
class Work:
    """The things that go from function to function."""
    p20m: Pipetting                                     # the pipette
    places: Places                                      # where the strips, tubes and gels are
    choices: Choices
    tips: Tips
    say: Callable[[str], None]


# ---- taking tips

async def pick_full_column_tip(work: Work) -> None:
    """8 fresh tips."""
    column = work.tips.next_column()
    await work.p20m.pick_up_tip(column.tips("A", "H"))
    work.say(f"Picking full 8-channel tips from rack slot {column.slot}, column {column.number}")
    await take_air_gap(work)


async def pick_front_half_tip(work: Work, column: Column) -> None:
    """The 4 front tips of a column. The pipette stands 4 rows further to the front, so its 4 front nozzles find no tip."""
    await work.p20m.pick_up_tip(column.tips("E", "H"))
    work.say(f"Picking front-half tips from rack slot {column.slot}, E{column.number}")
    await take_air_gap(work)


async def pick_back_half_tip(work: Work, column: Column) -> None:
    """The 4 back tips. It works only after the front half: those 4 spots are empty now."""
    await work.p20m.pick_up_tip(column.tips("A", "D"))
    work.say(f"Picking back-half tips from rack slot {column.slot}, A{column.number}")
    await take_air_gap(work)


async def take_air_gap(work: Work) -> None:
    """A little air first. It stays above the liquid and is pushed out after it, so that the whole sample comes out. (It ends in the gel well, too.)"""
    await work.p20m.aspirate(AIR_GAP_GEL, work.places.air)


async def pick_single_tip_column(work: Work) -> None:
    """One tip, for loading buffer or a ladder. No air gap."""
    name = work.tips.next_single()
    work.say(f"Picking single-channel tip from rack 11, well {name}")
    await work.p20m.pick_up_tip(work.tips.single_rack[name])


# ---- into the gel

async def load_gel(work: Work, volume: float, lane: Place) -> None:
    """The end of each loading: into the wells, slowly out again, tips away."""
    await dispense_into_gel(work, volume, lane)
    await slow_lift(work, lane)
    await work.p20m.drop_tip()


async def dispense_into_gel(work: Work, volume: float, lane: Place) -> None:
    """Slow plunger, so that the sample stays in its well."""
    await work.p20m.dispense(volume, lane, flow_rate=GEL_FLOW_RATE)


async def slow_lift(work: Work, lane: Place) -> None:
    """Straight up out of the gel, slowly."""
    await work.p20m.move_to(lane.higher(LIFT_MM), speed=LIFT_SPEED, force_direct=True)


# ---- samples without loading buffer

async def load_single_strip(work: Work, number: int) -> None:
    """All 8 samples of a strip into one lane."""
    strip, [lane] = work.places.strip(number), work.places.lanes_of_strip(number)
    await pick_full_column_tip(work)
    await take_samples_and_load(work, strip, lane)


async def load_split_strip(work: Work, number: int) -> None:
    """The front half of a strip into one lane, then the back half into the wells between. Both take their tips from the same column."""
    strip, [front_lane, back_lane] = work.places.strip(number), work.places.lanes_of_strip(number)
    column = work.tips.next_column()

    await pick_front_half_tip(work, column)
    work.say(f"Split strip {number}: front half using rack {column.slot}, column {column.number}")
    await take_samples_and_load(work, strip.front_half(), front_lane)

    await pick_back_half_tip(work, column)
    work.say(f"Split strip {number}: back half using rack {column.slot}, column {column.number}")
    await take_samples_and_load(work, strip.back_half(), back_lane)


async def take_samples_and_load(work: Work, samples: Place, lane: Place) -> None:
    volume = work.choices.sample_volume
    await work.p20m.aspirate(volume, samples)
    await load_gel(work, volume + AIR_GAP_GEL, lane)


# ---- samples with loading buffer

async def fill_lb_strip(work: Work) -> None:
    """One tip carries loading buffer from its Eppendorf tube into the 8 wells of a strip, so that later all 8 tips can take it at once."""
    choices, p20m = work.choices, work.p20m
    tube, lb_strip = work.places["eppendorf_LB"], work.places["PCR_strip_LB"]

    await pick_single_tip_column(work)
    work.say(f"Filling LB strip: {choices.lb_total_per_well:.2f} µL per well for {choices.num_PCR_strips} strips.")
    for well, volume in choices.lb_transfers():
        await p20m.aspirate(volume + LB_EXTRA_VOLUME, tube)
        await p20m.dispense(volume, lb_strip.well(well))
    await p20m.drop_tip()


async def process_single_strip_with_lb(work: Work, number: int) -> None:
    """All 8 samples of a strip: mix with loading buffer, then into one lane."""
    strip, [lane] = work.places.strip(number), work.places.lanes_of_strip(number)
    await pick_full_column_tip(work)
    await mix_with_lb_and_load(work, work.places["PCR_strip_LB"], strip, lane)


async def process_split_strip_with_lb(work: Work, number: int) -> None:
    """The third strip of a row: the same, but the front half first and then the back half."""
    strip, [front_lane, back_lane] = work.places.strip(number), work.places.lanes_of_strip(number)
    lb_strip, column = work.places["PCR_strip_LB"], work.tips.next_column()

    await pick_front_half_tip(work, column)
    work.say(f"LB: split strip {number} front half using rack {column.slot}, column {column.number}")
    await mix_with_lb_and_load(work, lb_strip.front_half(), strip.front_half(), front_lane)

    await pick_back_half_tip(work, column)
    work.say(f"LB: split strip {number} back half using rack {column.slot}, column {column.number}")
    await mix_with_lb_and_load(work, lb_strip.back_half(), strip.back_half(), back_lane)


async def mix_with_lb_and_load(work: Work, lb_wells: Place, samples: Place, lane: Place) -> None:
    """Loading buffer into the samples, mix, and with the same tips into the gel."""
    choices, p20m = work.choices, work.p20m
    await p20m.aspirate(choices.lb_volume + LB_EXTRA_VOLUME, lb_wells)

    above_the_bottom = samples.higher(MIX_HEIGHT)
    await p20m.dispense(choices.lb_volume, above_the_bottom)
    for _ in range(MIX_CYCLES):
        await p20m.aspirate(choices.mix_volume, above_the_bottom)
        await p20m.dispense(choices.mix_volume, above_the_bottom)

    await p20m.aspirate(choices.sample_volume, samples, force_direct=True)      # straight down to the bottom, without leaving the tube
    await load_gel(work, choices.sample_volume + AIR_GAP_GEL, lane)


# ---- ladders

async def load_ladders_if_requested(work: Work) -> None:
    """At most one ladder for each side of each gel."""
    for gel in (1, 2):
        if sides := work.choices.both_ladders(gel):
            raise RuntimeError(f"Both Ladder 1 and Ladder 2 selected for {sides[0].upper()} lane on gel {gel}. Please select only one.")
        for ladder, side in work.choices.ladders(gel):
            work.say(f"Loading Ladder {ladder} into {side.upper()} ladder lane on gel {gel}...")
            await load_ladder_from(work, work.places[f"eppendorf_ladder_{ladder}"], work.places.gel(gel, side, "ladder"))


async def load_ladder_from(work: Work, tube: Place, lane: Place) -> None:
    """As much ladder as of a sample, with a single tip, and no air with it."""
    await pick_single_tip_column(work)
    await work.p20m.aspirate(work.choices.sample_volume, tube)
    await load_gel(work, work.choices.sample_volume, lane)
