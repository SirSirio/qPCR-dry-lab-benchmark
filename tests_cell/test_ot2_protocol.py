"""The protocol in PyLabRobot does the same as the original: step by step against what Opentrons' own simulator wrote down (ot2_protocol/original).

No test needs the package `opentrons`. How the files were made: ot2_protocol/record_original.py; a second proof: ot2_protocol/replay_ours.py.
"""

import copy
import pathlib

import pytest
from pylabrobot.opentrons import OT2_8ChannelPipette
from pylabrobot.resources import set_tip_tracking, set_volume_tracking
from pylabrobot.resources.opentrons import OTDeck

from src.ot2.protocol import Choices, main
from src.ot2.protocol.places import Places
from src.ot2.protocol.plain_deck import fill, plain_deck
from src.ot2.protocol.recorder import recorded_ot2
from tests_cell.ot2_protocol.cases import CASES
from tests_cell.ot2_protocol.steps import differences, read

ORIGINAL = pathlib.Path(__file__).with_name("ot2_protocol") / "original"


@pytest.fixture(autouse=True)
def tracking():
    set_volume_tracking(True)
    yield
    set_volume_tracking(False)
    set_tip_tracking(False)


@pytest.fixture
def quick(monkeypatch):
    """Without PyLabRobot's look at everything that stands around a tip: it computes 0.3 s for each pick up and changes no step."""
    monkeypatch.setattr(OT2_8ChannelPipette, "_check_tip_pickup", lambda *_: None)


async def ours(deck=None, **choices):
    """(steps, why it stopped or None, the deck after the run, what was said)"""
    chosen, deck, error, said = Choices(**choices), deck or plain_deck(), None, []
    fill(Places(deck), chosen)
    robot, recorder = await recorded_ot2(deck)
    try:
        await main(robot, deck, chosen, say=said.append)
    except RuntimeError as stop:
        error = str(stop)
    return recorder.steps, error, deck, said


# ---- the same as the original

@pytest.mark.parametrize("name", CASES)
async def test_same_steps_as_the_original(name, quick):
    original, head = read(ORIGINAL / f"{name}.txt")
    assert head["choices"] == CASES[name]
    steps, error, *_ = await ours(**CASES[name])
    assert differences(original, steps) == []
    assert bool(error) == bool(head["stops_with"]), (error, head["stops_with"])
    assert any("the run will stop" in warning for warning in Choices(**CASES[name]).warnings()) == bool(error)


async def test_the_pick_ups_pass_pylabrobots_own_checks():
    """All kinds: 8 tips, the front half, the back half, and single tips from a column that is not full."""
    _, error, *_ = await ours(num_PCR_strips=3, single_lane_remaining_tips=6)
    assert error is None


@pytest.mark.parametrize("step, value, change", [("move", 1, 0.06), ("move", 2, -0.06), ("move", 3, 0.06), ("move", 4, 1), ("aspirate", 1, 0.001),
                                                 ("dispense", 2, 0.1), ("trash", 1, 0.06), ("pick_up", 2, 9)])
def test_the_comparison_sees_a_small_change(step, value, change):
    original, _ = read(ORIGINAL / "3-strips-with-buffer.txt")
    changed = copy.deepcopy(original)
    last = [one for one in changed if one[0] == step][-1]
    last[value] += change
    assert len(differences(original, changed)) == 1


def test_the_comparison_sees_a_step_that_is_missing_or_twice():
    original, _ = read(ORIGINAL / "3-strips-with-buffer.txt")
    for changed in (original[:-1], original[:50] + original[49:], original[:50] + original[51:]):
        assert differences(original, changed)


# ---- what is in the wells and the tips afterwards

async def test_every_sample_comes_to_its_wells_and_nothing_else_is_filled(quick):
    *_, deck, _ = await ours(num_PCR_strips=4, ladder_1_right_gel2=False)
    places = Places(deck)
    filled = {name: [round(well.tracker.volume, 2) for well in place.wells] for name, place in places.all.items()
              if name.startswith("gel") and any(well.tracker.volume for well in place.wells)}
    sample, ladder = 5.01, 5.0              # the trace of loading buffer that stays in the tip goes along
    assert filled == {"gel1_left_ladder": [ladder], "gel1_right_ladder": [ladder], "gel2_left_ladder": [ladder], "gel1_left_lane1": [sample] * 8,
                      "gel1_left_lane2": [sample] * 8, "gel1_left_lane3_front": [sample] * 4, "gel1_left_lane3_back": [sample] * 4,
                      "gel1_right_lane1": [sample] * 8}
    left = [round(well.tracker.volume, 2) for well in places["PCR_strip_LB"].wells]
    assert left == [2.0] * 8                # the 2 µL that the original gives more than it needs


async def test_no_tip_is_used_twice_and_only_the_right_ones_are_gone(quick):
    steps, _, deck, _ = await ours(num_PCR_strips=12, single_lane_remaining_tips=6)
    places = Places(deck)
    assert not any(spot.has_tip() for spot in places.tips_main.get_all_items())
    assert [spot.has_tip() for spot in places.tips_aux["A12:H12"]] == [True] + [False] * 7          # 2 were gone, 5 are taken
    assert all(spot.has_tip() for spot in places.tips_aux["A1:H11"])
    taken = [tuple(step[1:]) for step in steps if step[0] == "pick_up"]
    assert len(set(taken)) == len(taken) == 5 + 8 + 2 * 4


async def test_the_slow_lift_follows_the_slow_dispense_at_once(quick):
    steps, *_ = await ours(num_PCR_strips=3)
    slow = [number for number, step in enumerate(steps) if step[0] == "dispense" and step[2] == 1.0]
    assert len(slow) == 4 + 4                                                                       # 4 ladders, 2 strips, 2 halves
    for number in slow:
        (_, x, y, z, *_), (what, *lift) = steps[number - 1], steps[number + 1]
        assert (what, lift) == ("move", [x, y, pytest.approx(z + 10), 5, "direct"])


# ---- the choices

def test_the_choices_have_the_defaults_of_the_original():
    assert Choices() == Choices(6, True, 5.0, True, True, True, False, False, False, True, True, False, False, 12, 8)


@pytest.mark.parametrize("name, value", [("num_PCR_strips", 0), ("num_PCR_strips", 19), ("sample_volume", 0.9), ("sample_volume", 20.1),
                                         ("single_lane_column", 0), ("single_lane_column", 13), ("single_lane_remaining_tips", -1),
                                         ("single_lane_remaining_tips", 9), ("sample_volume", float("nan"))])
def test_a_choice_outside_the_limits_is_refused(name, value):
    with pytest.raises(ValueError, match=name):
        Choices(**{name: value})


@pytest.mark.parametrize("name, value", [("num_PCR_strips", 2.5), ("num_PCR_strips", True), ("Loading_Buffer", 1), ("sample_volume", "5")])
def test_a_choice_of_the_wrong_kind_is_refused(name, value):
    with pytest.raises(TypeError, match=name):
        Choices(**{name: value})


async def test_what_will_surprise_is_said_before_the_first_step(quick):
    *_, said = await ours(num_PCR_strips=13, Loading_Buffer=False)
    assert "only 12 have a place" in said[0]
    assert Choices(num_PCR_strips=7).warnings() == []
    assert ["gel 2" in warning for warning in Choices().warnings()] == [True]


# ---- the deck

def test_the_plain_deck_has_the_wells_at_the_calibrated_points():
    for name, offset in Places(plain_deck()).offsets().items():
        assert abs(offset.x) + abs(offset.y) + abs(offset.z) < 1e-6, name


async def test_it_runs_on_the_printed_parts():
    """With the real shapes PyLabRobot's checks of each pick up must pass, too."""
    parts = pytest.importorskip("src.plr_models.gel_parts")
    deck = OTDeck()
    steps, error, *_ = await ours(deck=parts.build_deck(deck) or deck, num_PCR_strips=3)
    assert error is None
    assert differences(read(ORIGINAL / "3-strips-with-buffer.txt")[0], steps) == []
