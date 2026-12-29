"""The collision check of the STARlet: quiet on the exercise as it should be, and loud on wrong versions of it. No browser, no internet.

It runs with what is there: with the true shapes of carriers, plates, tips and frame if their folders are there, else with PyLabRobot's boxes.
"""

import asyncio

import numpy as np
import pytest
from pylabrobot.hamilton.star import STARlet
from pylabrobot.resources import Coordinate, cor_96_wellplate_360uL_Fb, set_tip_tracking, set_volume_tracking
from pylabrobot.resources.hamilton import (Trough_CAR_5R60_A00, hamilton_1_trough_60mL_Vb, hamilton_96_tiprack_300uL_filter, hamilton_plate_carrier_L5_ac,
                                           hamilton_tip_carrier_L5)

from src.plr_models.hamilton_star import improve
from src.plr_models.hamilton_star.collisions import StarCollision, State, _looks, _Tip, vessels, watch
from src.plr_models.hamilton_star.motion import trip

UP = 334.7
ALL = range(8)


@pytest.fixture(autouse=True)
def tracking():
    set_volume_tracking(True)
    set_tip_tracking(True)
    yield
    set_volume_tracking(False)
    set_tip_tracking(False)


class Deck:
    """The deck of the exercise 04_trough.py."""

    def __init__(self, filled=20_000):
        self.star = star = improve(STARlet(simulation=True))
        if vessels is not None:
            vessels.dress(star)
        tip_carrier = hamilton_tip_carrier_L5(name="tip_carrier")
        tip_carrier[0] = self.tips = hamilton_96_tiprack_300uL_filter(name="tips")
        star.deck.assign_child_resource(tip_carrier, track=3)
        trough_carrier = Trough_CAR_5R60_A00(name="trough_carrier")
        trough_carrier[0] = self.buffer = hamilton_1_trough_60mL_Vb(name="buffer")
        star.deck.assign_child_resource(trough_carrier, track=10)
        plate_carrier = hamilton_plate_carrier_L5_ac(name="plate_carrier")
        plate_carrier[0] = self.plate = cor_96_wellplate_360uL_Fb(name="plate")
        star.deck.assign_child_resource(plate_carrier, track=15)
        self.buffer.tracker.set_volume(filled)

    @property
    def pipettes(self):
        return self.star.pipettes

    async def fill(self, columns, **more):
        for column in columns:
            await self.pipettes.aspirate([self.buffer] * 8, volumes=[100] * 8, lld_mode=self.star.LLDMode.CAPACITIVE)
            await self.pipettes.dispense(self.plate[f"A{column}:H{column}"], volumes=[100] * 8, **{"liquid_heights": [1] * 8, "immersion_depths": [0] * 8, **more})

    async def exercise(self, columns=(1, 12)):
        await self.pipettes.pick_up_tips(self.tips["A1:H1"])
        await self.fill(columns)
        await self.pipettes.discard_tips()

    def here(self):
        return State(self.pipettes.arm.resource.location.x + 223, tuple(self.pipettes._modelled_y(k) for k in ALL), tuple(self.pipettes._modelled_z(k) for k in ALL))


def run(job, filled=20_000, **how):
    async def whole():
        deck = Deck(filled)
        seen = watch(deck.star, **how)
        await deck.star.setup()
        try:
            await job(deck, seen)
        finally:
            await deck.star.stop()
        return seen
    return asyncio.run(whole())


# ---------------------------------------------------------------- the right one
@pytest.mark.parametrize("filled", (20_000, 1_700))
def test_nothing_is_said_about_the_right_exercise(filled):
    """Tips on, out of the trough (also when it is nearly empty), into the first and the last column, tips away."""
    async def job(deck, seen):
        await deck.exercise()
        assert seen.commands == 6
    assert [str(one) for one in run(job, filled).findings] == []


def test_tips_go_back_into_their_own_holes():
    async def job(deck, _):
        await deck.pipettes.pick_up_tips(deck.tips["A3:H3"])
        await deck.pipettes.drop_tips(deck.tips["A3:H3"])
        await deck.pipettes.pick_up_tips(deck.tips["A3:H3"])
    assert run(job).findings == []


def test_the_robot_does_the_same_with_and_without_it():
    def places(watched):
        async def whole():
            deck, seen = Deck(), []
            if watched:
                watch(deck.star)
            await deck.star.setup()
            for step in (deck.pipettes.pick_up_tips(deck.tips["A1:H1"]), deck.fill([1]), deck.pipettes.discard_tips()):
                await step
                seen.append(deck.here())
            await deck.star.stop()
            return seen
        return asyncio.run(whole())
    assert places(True) == places(False)


def test_a_rack_at_the_last_place_of_its_carrier():
    """The channels stand beside the parked gripper there. Real robots do that every day."""
    async def job(deck, _):
        carrier = deck.star.deck.get_resource("tip_carrier")
        carrier[4] = rack = hamilton_96_tiprack_300uL_filter(name="back_tips")
        await deck.pipettes.pick_up_tips(rack["A2:H2"])
        await deck.pipettes.discard_tips()
    assert run(job).findings == []


# ---------------------------------------------------------------- wrong ones
def test_a_plate_that_stands_too_high():
    seen = run(lambda deck, _: deck.exercise([1]), really={"plate": (0, 0, 10)})
    [one] = seen.findings
    assert one.level == "error" and one.kind == "collision" and one.depth == pytest.approx(9, abs=0.1)
    assert str(one).startswith("Step 3, dispense into plate A1 to H1: on the way down the tips of channels 0 to 7 would go 9.0 mm through the floor of plate A1 to H1, at x 433, y 14")


def test_a_trough_that_stands_one_track_beside():
    seen = run(lambda deck, _: deck.exercise([1]), really={"trough_carrier": (22.5, 0, 0)})
    assert any(one.level == "error" and "would miss buffer: beside it by 13" in str(one) and "aspirate from buffer" in one.step for one in seen.findings)


def test_something_that_stands_over_the_trough():
    """The channel may go into its own vessel, and not through another one on the way there: here the plate hangs over the trough."""
    async def job(deck, _):
        await deck.pipettes.pick_up_tips(deck.tips["A1:H1"])
        await deck.pipettes.aspirate([deck.buffer] * 8, volumes=[10] * 8, liquid_heights=[5] * 8, minimum_traverse_height_start=275)
    seen = run(job, really={"plate": (-165, 0, 60)})
    assert any("on the way down the tips of channels" in str(one) and one.thing == "plate" and one.level == "error" for one in seen.findings)


def test_a_tip_two_millimetres_too_deep():
    async def job(deck, _):
        await deck.pipettes.pick_up_tips(deck.tips["A1:H1"])
        await deck.fill([1], liquid_heights=[1 - 2] * 8, minimum_allowed_z_positions_during=[150] * 8)
    [one] = run(job).findings
    assert one.level == "error" and "would go 1.0 mm through the floor of plate A1 to H1" in str(one)         # 1 mm over the floor was right


def test_a_way_across_that_is_too_low():
    async def job(deck, _):
        await deck.pipettes.pick_up_tips(deck.tips["A1:H1"])
        await deck.pipettes.dispense([deck.buffer] * 8, volumes=[0] * 8, liquid_heights=[5] * 8, minimum_traverse_height_end=190)
        await deck.pipettes.dispense(deck.plate["A5:H5"], volumes=[0] * 8, liquid_heights=[3] * 8, minimum_traverse_height_start=190)
    seen = run(job)
    hit = {one.thing: str(one) for one in seen.findings if "on the way across" in str(one)}
    assert {"buffer", "plate"} <= set(hit) and all("Step 3" in text and "mm too low" in text for text in hit.values())
    assert all("the tips of channels 0 to 7 would hit" in hit[thing] for thing in ("buffer", "plate"))           # the own vessel is no excuse on the way across
    assert "39.0 mm too low" in hit["buffer"]                       # its rim stands at 229 mm; its walls are 1 mm thin, and the arm is quick


@pytest.mark.parametrize("apart, says", ((8, "channels 0 to 7 would stand 8.0 mm apart"), (8.98, None), (9, None), (-9, "would pass each other")))
def test_channels_nearer_than_nine_millimetres(apart, says):
    async def job(deck, seen):
        here = deck.here()
        ends = here._replace(y=tuple(350 - apart * k for k in ALL))
        found = seen.way(here._replace(y=tuple(350 - 26.7 * k for k in ALL)), ends, [None] * 8, "By hand")
        assert [says in str(one) for one in found] == [True] if says else found == []
    run(job)


@pytest.mark.parametrize("aside, level, says", ((2.4, "warning", "touch"), (4.5, "error", "into plate"), (1.0, None, "")))
def test_a_tip_beside_the_middle_of_its_well(aside, level, says):
    async def job(deck, _):
        await deck.pipettes.pick_up_tips(deck.tips["A1:H1"])
        await deck.pipettes.dispense(deck.plate["A1:H1"], volumes=[0] * 8, liquid_heights=[1] * 8, immersion_depths=[0] * 8, offsets=[Coordinate(aside, 0, 0)] * 8)
    if level == "warning" and vessels is None:
        pytest.skip("without src/plr_models/vessels the end of the tip counts, and not its side")
    seen = run(job)
    assert {one.level for one in seen.findings} == ({level} if level else set()) and all(says in str(one) for one in seen.findings)


def test_tips_that_are_missed():
    async def job(deck, _):
        await deck.pipettes.pick_up_tips(deck.tips["A1:H1"])
    seen = run(job, really={"tips": (3, 0, 0)})
    assert any("would miss the tip in tips A1 to H1 by 3.0 mm" in str(one) and one.level == "error" for one in seen.findings)


def test_a_second_tip_does_not_go_into_a_full_hole():
    async def job(deck, seen):
        await deck.pipettes.pick_up_tips(deck.tips["A1:H1"])
        tips = [_Tip(deck.pipettes.get_mounted_tip(k)) for k in ALL]
        spots = [spot.get_location_wrt(deck.star.deck, "c", "c") for spot in deck.tips["A2:H2"]]
        over = State(spots[0].x, tuple(spot.y for spot in spots), (UP,) * 8)
        found = seen.way(over, over._replace(z=(224.4,) * 8), tips, "By hand")
        assert any("into the tip in tips A2 to H2" in str(one) for one in found)
    run(job)


def test_nothing_thin_slips_through_between_two_looks():
    """The wall of a trough is 1 mm thin, and the arm goes 600 mm/s."""
    way = trip([(100, 0, 0), (0, 300, 334.7)], [(700, 0, 0), (0, 80, 120)])
    phase, x, y, z = _looks(way, True)
    assert max(np.abs(np.diff(x)).max(), np.abs(np.diff(y[:, 0])).max(), np.abs(np.diff(z[:, 0])).max()) < 1
    assert (x[0], x[-1], y[-1, 0], z[-1, 0]) == pytest.approx((100, 700, 80, 120)) and (phase == 0).sum() <= 1
    assert (z[phase == 1] == 334.7).all() and np.ptp(x[phase == 2]) == 0


def test_a_trough_that_runs_empty():
    """2 mL are enough for two columns. For the third the robot looks for liquid down to the floor, and its tips stand on it."""
    async def job(deck, seen):
        with pytest.raises(RuntimeError, match="found no liquid"):
            await deck.exercise([1, 2, 3, 4])
    seen = run(job, 2_000)
    assert seen.findings and all("aspirate from buffer" in one.step and int(one.step.split()[1].strip(",")) >= 6 and "of buffer" in str(one) for one in seen.findings)


# ---------------------------------------------------------------- the ends of the reach
@pytest.mark.parametrize("x, first, z, hits", ((500, 606, 150, {"the duct at the back", "the gripper"}), (500, 606, UP, set()), (95, 300, UP, set()), (800, 69, UP, set())))
def test_the_ends_of_the_reach(x, first, z, hits):
    """Low and far back a sleeve meets the ledge behind the deck, and the first module the parked gripper. High up everything is free."""
    async def job(deck, seen):
        found = seen.way(deck.here(), State(x, tuple(first - 9 * k for k in ALL), (z,) * 8), [None] * 8, "By hand")
        assert hits <= {one.thing for one in found} and bool(hits) == bool(found)
    run(job)


# ---------------------------------------------------------------- how it is told
def test_an_error_can_end_the_script():
    async def job(deck, seen):
        with pytest.raises(StarCollision, match="through the floor of plate A1"):
            await deck.exercise([1, 2])
        assert seen.commands == 3
    run(job, stop=True, really={"plate": (0, 0, 10)})


def test_a_finding_fits_the_page_of_src_plr_collisions():
    """Its text counts from the deck, its boxes from the corner of the room, where the page draws them."""
    from pylabrobot.visualizer3D import Facility
    told = []

    async def whole():
        deck = Deck()
        room = Facility(name="room", size_x=2000, size_y=1000, size_z=1000)
        room.assign_child_resource(deck.star, location=Coordinate(500, 100, 0))
        watch(deck.star, say=told.append, really={"plate": (0, 0, 10)}, name=lambda words: f"Line 7, {words}")
        await deck.star.setup()
        await deck.exercise([1])
        await deck.star.stop()
    asyncio.run(whole())
    [one] = told
    assert str(one).startswith("Line 7, dispense") and "x 433," in str(one)
    assert one.at[0] == pytest.approx(433.3 + 116.2 + 500, abs=0.1) and one.at[2] == pytest.approx(187.7 + 80.5, abs=1)
    for box in one.boxes:
        assert abs(box.x - one.at[0]) < 10 and all(side > 0 for side in box.size)
