"""Loads PCR samples from 8-tube strips into agarose gels, with an 8-channel P20 on an Opentrons OT-2.

This is the protocol "Load_Gel_from_custom_PCR_rack_holder_p20_multi" in PyLabRobot. Each function has the name of the one it comes from, and does
the same steps in the same order. What the deck looks like:

    slot 10  tips, one column for each strip            slot 11  tips; from one column single tips are taken
    slot  7  strips 1 to 6, loading buffer, ladders     slot  8  strips 7 to 12
    slot  1  gel 1 (strips 1 to 6)                      slot  2  gel 2 (strips 7 to 12)

A gel has two rows of wells, left and right, and each row takes three strips and one ladder. The wells are 4.5 mm apart and the tips 9 mm, so a
strip fills every second well and the next strip the wells between. The third strip of a row must do that alone: its front half goes first, its
back half then into the wells between.
"""

from dataclasses import dataclass

from pylabrobot.opentrons import OT2
from pylabrobot.resources import TipRack, set_tip_tracking
from pylabrobot.resources.opentrons import OTDeck

from .choices import AIR_GAP_GEL, LB_EXTRA_VOLUME, STRIPS_ON_DECK, TIP_HOLDS, Choices
from .pipetting import Pipetting
from .places import Place, Places

GEL_FLOW_RATE = 1.0             # µL/s: so slowly the sample sinks into the well and does not swirl out
LIFT_MM, LIFT_SPEED = 10, 5     # mm and mm/s: so slowly the tip leaves the gel, or it would pull the sample along
MIX_HEIGHT = 1.0                # mm above the bottom of the tube
MIX_CYCLES = 3
SINGLE_TIP_ROWS = "HGFEDCBA"    # from the front to the back: so the nozzles without a tip never stand over a tip


@dataclass
class Tips:
    """Which tips are next. The original counts them in `column_tip_counter` and `single_tip_index`."""
    columns: list[tuple[TipRack, int]]      # for whole strips: (rack, column)
    single_rack: TipRack
    single_column: int
    columns_used: int = 0
    singles_used: int = 0

    def next_column(self) -> tuple[TipRack, int]:
        if self.columns_used >= len(self.columns):
            raise RuntimeError("No multichannel tips left in available racks.")
        return self.columns[self.columns_used]


@dataclass
class Work:
    """What every step needs: the pipette, the places, the choices, the tips, and somebody to tell."""
    p20m: Pipetting
    places: Places
    choices: Choices
    tips: Tips
    say: object


async def main(robot: OT2, deck: OTDeck, choices: Choices = Choices(), say=print) -> None:
    """The whole run. `robot` is set up already (`await robot.setup()`); `say` gets each comment of the protocol."""
    for warning in choices.warnings():
        say(f"⚠ {warning}")
    places = Places(deck)
    work = Work(Pipetting(robot.left_pipette), places, choices, prepare_tips(places, choices), say)

    await robot.home()

    if choices.Loading_Buffer:
        say("✔️ Loading Buffer (LB) will be prepared and added, with mixing + direct gel loading.")
        say("Starting LB preparation in PCR_strip_LB...")
        await fill_lb_strip(work)
        say("LB strip filled. Loading ladders on both gels if requested...")
        await load_ladders_if_requested(work)
        say("Ladders loaded (if requested). Mixing samples with LB and loading gels...")
    else:
        say("❌ Loading Buffer (LB) step will be skipped (direct sample → gel).")
        say("Loading ladders on both gels (no LB mode)...")
        await load_ladders_if_requested(work)

    for number in range(1, min(choices.num_PCR_strips, STRIPS_ON_DECK) + 1):
        split = number % 3 == 0             # the third strip of each row in the gel
        if choices.Loading_Buffer:
            await (process_split_strip_with_lb if split else process_single_strip_with_lb)(work, number)
        else:
            await (load_split_strip if split else load_single_strip)(work, number)

    say("✅ LB mixing + gel loading completed." if choices.Loading_Buffer else "✅ Gel loading completed (no LB).")


def prepare_tips(places: Places, choices: Choices) -> Tips:
    """The order in which tips are used, and what PyLabRobot must know of the column from which single tips were taken before."""
    set_tip_tracking(True)                  # PyLabRobot must remember which tips are gone, or it sees them in the way of the next pick up
    main_rack, aux_rack = places.tips_main, places.tips_aux
    columns = [(main_rack, column) for column in range(1, 13)] + [(aux_rack, column) for column in range(1, 11)]
    used = 8 - choices.single_lane_remaining_tips
    for row in SINGLE_TIP_ROWS[:used]:
        spot = aux_rack.get_item(f"{row}{choices.single_lane_column}")
        if spot.has_tip():
            spot.tracker.remove_tip(commit=True)
    return Tips(columns, aux_rack, choices.single_lane_column, singles_used=used)


# ---- taking tips

async def pick_full_column_tip(work: Work) -> None:
    """8 fresh tips."""
    rack, column = work.tips.next_column()
    await work.p20m.pick_up_tip(rack[f"A{column}:H{column}"])
    work.say(f"Picking full 8-channel tips from {rack.name}, column {column}")
    work.tips.columns_used += 1
    await take_air_gap(work)


async def pick_front_half_tip(work: Work, rack: TipRack, column: int) -> None:
    """The 4 front tips of a column: the pipette stands 4 rows further to the front, so its 4 front nozzles find no tip."""
    await work.p20m.pick_up_tip(rack[f"E{column}:H{column}"])
    work.say(f"Picking front-half tips from {rack.name}, E{column}")
    await take_air_gap(work)


async def pick_back_half_tip(work: Work, rack: TipRack, column: int) -> None:
    """The 4 back tips. It works only after the front half: those 4 spots are empty now."""
    await work.p20m.pick_up_tip(rack[f"A{column}:D{column}"])
    work.say(f"Picking back-half tips from {rack.name}, A{column}")
    await take_air_gap(work)


async def take_air_gap(work: Work) -> None:
    """A little air first, far above the racks. It stays above the liquid, and pushes the last drop out into the gel."""
    await work.p20m.move_to(work.places.air)
    await work.p20m.aspirate(AIR_GAP_GEL)


async def pick_single_tip_column(work: Work) -> None:
    """One tip with the back nozzle, from the front to the back of the column. No air gap: for loading buffer and ladders."""
    tips = work.tips
    if tips.singles_used >= len(SINGLE_TIP_ROWS):
        raise RuntimeError("No single-channel tips left in configured single lane.")
    well_name = f"{SINGLE_TIP_ROWS[tips.singles_used]}{tips.single_column}"
    work.say(f"Picking single-channel tip from rack 11, well {well_name}")
    await work.p20m.pick_up_tip(tips.single_rack[well_name])
    tips.singles_used += 1


# ---- into the gel

async def dispense_into_gel(work: Work, volume: float, lane: Place) -> None:
    """Slow plunger, so that the sample stays in its well."""
    await work.p20m.dispense(volume, lane, flow_rate=GEL_FLOW_RATE)


async def slow_lift(work: Work, lane: Place) -> None:
    """Straight up out of the gel, slowly."""
    await work.p20m.move_to(lane.higher(LIFT_MM), speed=LIFT_SPEED, force_direct=True)


async def load_gel(work: Work, volume: float, lane: Place) -> None:
    """The end of each loading: into the wells, slowly out again, tips away."""
    await work.p20m.move_to(lane)
    await dispense_into_gel(work, volume, lane)
    await slow_lift(work, lane)
    await work.p20m.drop_tip()


def lane_of(work: Work, number: int, lane: str) -> Place:
    """Strips 1 to 3 go to the left row of gel 1, 4 to 6 to its right row, 7 to 9 and 10 to 12 the same on gel 2."""
    row = (number - 1) // 3
    return work.places.gel(1 + row // 2, ("left", "right")[row % 2], lane)


def lanes_of_split_strip(work: Work, number: int) -> tuple[Place, Place]:
    return lane_of(work, number, "lane3_front"), lane_of(work, number, "lane3_back")


# ---- samples without loading buffer

async def load_single_strip(work: Work, number: int) -> None:
    """All 8 samples of a strip into one lane."""
    choices, strip = work.choices, work.places.strip(number)
    await pick_full_column_tip(work)
    await work.p20m.aspirate(choices.sample_volume, strip)
    await load_gel(work, choices.sample_volume + AIR_GAP_GEL, lane_of(work, number, f"lane{(number - 1) % 3 + 1}"))


async def load_split_strip(work: Work, number: int) -> None:
    """The front half of a strip into one lane, then the back half into the wells between. Both take their tips from the same column."""
    choices, strip = work.choices, work.places.strip(number)
    rack, column = work.tips.next_column()
    front_lane, back_lane = lanes_of_split_strip(work, number)

    await pick_front_half_tip(work, rack, column)
    work.say(f"Split strip {number}: front half using {rack.name}, column {column}")
    await work.p20m.aspirate(choices.sample_volume, strip.front_half())
    await load_gel(work, choices.sample_volume + AIR_GAP_GEL, front_lane)

    await pick_back_half_tip(work, rack, column)
    work.say(f"Split strip {number}: back half using {rack.name}, column {column}")
    await work.p20m.aspirate(choices.sample_volume, strip.back_half())
    await load_gel(work, choices.sample_volume + AIR_GAP_GEL, back_lane)

    work.tips.columns_used += 1


# ---- loading buffer

async def fill_lb_strip(work: Work) -> None:
    """One tip carries loading buffer from its Eppendorf tube into the 8 wells of a strip, so that later all 8 tips can take it at once."""
    needed = work.choices.lb_total_per_well
    most_at_once = TIP_HOLDS - LB_EXTRA_VOLUME
    tube, lb_strip = work.places["eppendorf_LB"], work.places["PCR_strip_LB"]

    await pick_single_tip_column(work)
    work.say(f"Filling LB strip: {needed:.2f} µL per well for {work.choices.num_PCR_strips} strips.")
    for number in range(8):
        remaining = needed
        while remaining > 0:
            volume = min(remaining, most_at_once)
            await work.p20m.aspirate(volume + LB_EXTRA_VOLUME, tube)
            await work.p20m.dispense(volume, lb_strip.well(number))
            remaining -= volume
    await work.p20m.drop_tip()


async def mix_with_lb_and_load(work: Work, lb_wells: Place, samples: Place, lane: Place) -> None:
    """What a whole strip and half a strip have in common: loading buffer into the samples, mix, and with the same tips into the gel."""
    choices, p20m = work.choices, work.p20m
    await p20m.aspirate(choices.lb_volume + LB_EXTRA_VOLUME, lb_wells)

    mix_height = samples.higher(MIX_HEIGHT)
    await p20m.dispense(choices.lb_volume, mix_height)
    mix_volume = choices.sample_volume * 0.6
    for _ in range(MIX_CYCLES):
        await p20m.aspirate(mix_volume, mix_height)
        await p20m.dispense(mix_volume, mix_height)

    await p20m.move_to(samples, force_direct=True)          # straight down to the bottom, still in the tube
    await p20m.aspirate(choices.sample_volume, samples)
    await load_gel(work, choices.sample_volume + AIR_GAP_GEL, lane)


async def process_single_strip_with_lb(work: Work, number: int) -> None:
    """A whole strip: mix with loading buffer, then all 8 samples into one lane."""
    await pick_full_column_tip(work)
    await mix_with_lb_and_load(work, work.places["PCR_strip_LB"], work.places.strip(number),
                               lane_of(work, number, f"lane{(number - 1) % 3 + 1}"))


async def process_split_strip_with_lb(work: Work, number: int) -> None:
    """The third strip of a row: the same, but the front half first and then the back half."""
    lb_strip, strip = work.places["PCR_strip_LB"], work.places.strip(number)
    rack, column = work.tips.next_column()
    front_lane, back_lane = lanes_of_split_strip(work, number)

    await pick_front_half_tip(work, rack, column)
    work.say(f"LB: split strip {number} front half using {rack.name}, column {column}")
    await mix_with_lb_and_load(work, lb_strip.front_half(), strip.front_half(), front_lane)

    await pick_back_half_tip(work, rack, column)
    work.say(f"LB: split strip {number} back half using {rack.name}, column {column}")
    await mix_with_lb_and_load(work, lb_strip.back_half(), strip.back_half(), back_lane)

    work.tips.columns_used += 1


# ---- ladders

async def load_ladder_from(work: Work, tube: Place, lane: Place) -> None:
    """One ladder with one tip from its Eppendorf tube into its well in the gel. As much as of a sample, without air gap."""
    await pick_single_tip_column(work)
    await work.p20m.aspirate(work.choices.sample_volume, tube)
    await load_gel(work, work.choices.sample_volume, lane)


async def load_ladders_if_requested(work: Work) -> None:
    """At each side of each gel one ladder at most."""
    for gel, tail in ((1, ""), (2, "_gel2")):
        wanted = {(ladder, side): getattr(work.choices, f"ladder_{ladder}_{side}{tail}") for ladder in (1, 2) for side in ("left", "right")}
        for side in ("left", "right"):
            if wanted[1, side] and wanted[2, side]:
                raise RuntimeError(f"Both Ladder 1 and Ladder 2 selected for {side.upper()} lane on gel {gel}. Please select only one.")
        for side in ("left", "right"):
            for ladder in (1, 2):
                if getattr(work.choices, f"use_ladder_{ladder}") and wanted[ladder, side]:
                    work.say(f"Loading Ladder {ladder} into {side.upper()} ladder lane on gel {gel}...")
                    await load_ladder_from(work, work.places[f"eppendorf_ladder_{ladder}"], work.places.gel(gel, side, "ladder"))
                    break
