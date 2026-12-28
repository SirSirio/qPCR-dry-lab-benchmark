"""The protocol in PyLabRobot does the same as the original: step by step against what Opentrons' own simulator wrote down (ot2_protocol/original).

No test needs the package `opentrons`. How the files were made: ot2_protocol/record_original.py; a second proof: ot2_protocol/replay_ours.py.
"""

import asyncio
import copy
import pathlib
import re

import pytest
from pylabrobot.opentrons import OT2_8ChannelPipette
from pylabrobot.resources import Resource, set_tip_tracking, set_volume_tracking
from pylabrobot.resources.opentrons import OTDeck

from src.ot2.protocol import Choices, NotReady, main
from src.ot2.protocol.__main__ import read_choices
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
    """Without PyLabRobot's looks at everything that stands around a tip: they compute long and change no step."""
    monkeypatch.setattr(OT2_8ChannelPipette, "_check_tip_pickup", lambda *_: None)
    monkeypatch.setattr(OT2_8ChannelPipette, "_check_empty_nozzles", lambda *_: None)


async def ours(deck=None, **choices):
    """(steps with the comments, why it stopped or None, the deck after the run, the warnings)"""
    chosen, deck, error, warnings = Choices(**choices), deck or plain_deck(), None, []
    fill(Places(deck), chosen)
    robot, recorder = await recorded_ot2(deck)

    def say(text):
        (warnings if text.startswith("⚠") else recorder.steps).append(text if text.startswith("⚠") else ["say", text])
    try:
        await main(robot, deck, chosen, say=say)
    except RuntimeError as stop:
        error = str(stop)
    return recorder.steps, error, deck, warnings


# ---- the same as the original

@pytest.mark.parametrize("name", CASES)
async def test_same_steps_as_the_original(name, quick):
    original, head = read(ORIGINAL / f"{name}.txt")
    assert head["choices"] == CASES[name]
    steps, error, *_ = await ours(**CASES[name])
    assert differences(original, steps) == []
    assert bool(error) == bool(head["stops_with"]), (error, head["stops_with"])
    assert any("the run will stop" in warning for warning in Choices(**CASES[name]).warnings()) == bool(error)


async def test_pylabrobots_own_checks_pass():
    """All kinds: 8 tips, the front half, the back half, and single tips from a column that is not full."""
    _, error, *_ = await ours(num_PCR_strips=3, single_lane_remaining_tips=6)
    assert error is None


@pytest.mark.parametrize("step, value, change", [("move", 1, 0.002), ("move", 2, -0.002), ("move", 3, 0.002), ("move", 4, 1), ("aspirate", 1, 0.001),
                                                 ("dispense", 2, 0.1), ("trash", 1, 0.002), ("pick_up", 2, 9), ("say", 1, "!")])
def test_the_comparison_sees_a_small_change(step, value, change):
    original, _ = read(ORIGINAL / "3-strips-with-buffer.txt")
    changed = copy.deepcopy(original)
    last = [one for one in changed if one[0] == step][-1]
    last[value] += change
    assert len(differences(original, changed)) == 1


def test_the_comparison_sees_a_step_that_is_missing_or_twice():
    original, _ = read(ORIGINAL / "3-strips-with-buffer.txt")
    for changed in (original[:-1], original[:60] + original[59:], original[:60] + original[61:]):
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
    *_, warnings = await ours(num_PCR_strips=13, Loading_Buffer=False)
    assert "only 12 have a place" in warnings[0]
    assert Choices(num_PCR_strips=7).warnings() == []
    assert ["gel 2" in warning for warning in Choices().warnings()] == [True]


@pytest.mark.parametrize("strips, volume, well", [(5, 17.9, 6), (6, 14.9, 7), (7, 12.8, 2), (11, 8.1, 8), (17, 5.0, None), (18, 5.0, 2)])
def test_the_well_at_which_the_tip_is_too_full(strips, volume, well):
    """The traces of loading buffer add up from well to well. The first four were found by a critic: no warning came."""
    choices = Choices(num_PCR_strips=strips, sample_volume=volume)
    assert choices.lb_stops_at() == well
    assert any(f"at well {well} of 8" in warning for warning in choices.warnings()) == bool(well)


def test_the_choices_on_the_command_line():
    assert read_choices(["num_PCR_strips=3", "Loading_Buffer=no", "sample_volume=2.5"]) == Choices(3, False, 2.5)
    for word, says in (("strips=3", "no choice 'strips'"), ("num_PCR_strips=many", "a number"), ("Loading_Buffer=3", "yes or no")):
        with pytest.raises(ValueError, match=says):
            read_choices([word])


# ---- a set-up that is not right: one plain sentence, and the robot has not moved

async def not_ready(change=None, choices=Choices(), other_deck=None, **pipette) -> str:
    deck = plain_deck()
    fill(Places(deck), choices)
    if change:
        change(deck)
    robot, recorder = await recorded_ot2(deck, **pipette)
    with pytest.raises(NotReady) as stop:
        await main(robot, other_deck or deck, choices, say=lambda text: None)
    assert recorder.steps == []
    return str(stop.value)


def without(*names):
    return lambda deck: [deck.get_resource(name).unassign() for name in names]


async def test_the_pipette_must_be_the_right_one_on_the_left():
    assert "must" not in await not_ready(mount="right")
    assert "The robot has p20_multi_gen2 on the right." in await not_ready(mount="right")
    assert "The robot has p20_single_gen2 on the left." in await not_ready(pipette="p20_single_gen2")


async def test_a_robot_that_is_not_set_up():
    deck = plain_deck()
    robot, _ = await recorded_ot2(deck)
    await robot.stop()
    with pytest.raises(NotReady, match="Call `await robot.setup\\(\\)` first"):
        await main(robot, deck, say=lambda text: None)


async def test_the_deck_must_be_the_one_of_the_robot():
    other = plain_deck()
    fill(Places(other), Choices())
    assert "`deck` is not the deck of the robot" in await not_ready(other_deck=other)


async def test_the_racks_must_be_there():
    text = await not_ready(without("tips_main", "tips_aux"))
    assert "no tip rack in slot 10" in text and "no tip rack in slot 11" in text


async def test_a_second_run_with_the_same_racks():
    _, _, deck, _ = await ours(num_PCR_strips=2)
    choices = Choices(num_PCR_strips=2)
    robot, recorder = await recorded_ot2(deck)
    with pytest.raises(NotReady) as stop:
        await main(robot, deck, choices, say=lambda text: None)
    assert "Tips are missing in column 1, 2." in str(stop.value) and "no tip is left at H12, G12, F12, E12, D12" in str(stop.value)
    assert recorder.steps == []


async def test_what_the_choices_need_and_the_deck_does_not_have():
    text = await not_ready(without("PCR_strip_3", "gel2_right_ladder"))
    assert "the choices need it: gel2_right_ladder, PCR_strip_3." in text
    assert "switch its ladders off: ladder_1_right_gel2." in text


async def test_what_the_choices_do_not_need_may_be_missing(quick):
    """6 strips on one gel: the normal day."""
    deck = plain_deck()
    without(*(name for name in Places(deck).all if name.startswith("gel2") or re.fullmatch(r"PCR_strip_([7-9]|1[012])", name)), "eppendorf_ladder_2")(deck)
    steps, error, *_ = await ours(deck, ladder_1_left_gel2=False, ladder_1_right_gel2=False)
    assert error is None and steps[-1] == ["say", "✅ LB mixing + gel loading completed."]


async def test_liquid_that_is_missing_or_does_not_fit():
    def change(deck):
        places = Places(deck)
        places.strip(2).wells[3].tracker.set_volume(3.9)                    # 4 is enough: 1 µL of loading buffer comes to it
        places["eppendorf_LB"].wells[0].tracker.set_volume(64)
        places.gel(1, "left", "lane1").wells[0].tracker.set_volume(20.5)
    text = await not_ready(change)
    assert "PCR_strip_2: the run takes 4.00 µL in each well, and 3.90 µL are there." in text
    assert "eppendorf_LB: the run takes 64.56 µL, and 64.00 µL are there." in text
    assert "gel1_left_lane1: the run gives 5.01 µL in each well, and there is room for 4.50 µL." in text
    assert text.count("\n") == 3


@pytest.mark.parametrize("buffer", [True, False])
async def test_exactly_enough_liquid_is_enough(buffer, quick):
    """What the check asks for is what the run takes: with 0.001 µL less PyLabRobot's own books would stop it."""
    choices, deck = Choices(num_PCR_strips=3, Loading_Buffer=buffer), plain_deck()
    places = Places(deck)
    for name, volume in {**{f"PCR_strip_{n}": 4 if buffer else 5 for n in (1, 2, 3)}, "eppendorf_LB": 8 * (5.03 + 0.01), "eppendorf_ladder_1": 20}.items():
        for well in places[name].wells:
            well.tracker.set_volume(volume)
    robot, _ = await recorded_ot2(deck)
    await main(robot, deck, choices, say=lambda text: None)
    assert places["eppendorf_ladder_1"].wells[0].tracker.volume == pytest.approx(0)
    assert places.strip(3).wells[0].tracker.volume == pytest.approx(0)


# ---- safe steps

async def test_empty_nozzles_do_not_go_down_onto_something():
    """A box in slot 4, in front of the strips: the front nozzles hang over it while the 4 back ones are in the front half of strip 3."""
    deck = plain_deck()
    deck.assign_child_at_slot(Resource("box", 120, 85, 45), 4)
    choices = Choices(num_PCR_strips=3, Loading_Buffer=False, use_ladder_1=False)
    fill(Places(deck), choices)
    robot, _ = await recorded_ot2(deck)
    with pytest.raises(ValueError, match="going to PCR_strip_3, front half: nozzle ., without a tip, would come down to 42.3 mm over box"):
        await main(robot, deck, choices, say=lambda text: None)


async def test_nothing_comes_between_the_way_and_the_stroke(quick):
    """Somebody presses "home" while the pipette is on its way into the gel: the robot does it only after the stroke."""
    deck, home, steps = plain_deck(), [], []
    choices = Choices(num_PCR_strips=1, Loading_Buffer=False, use_ladder_1=False)
    fill(Places(deck), choices)

    async def on_step(step):
        steps.append(step[0])
        if step[0] == "move" and step[3] == 16.4:
            home.append(asyncio.create_task(robot.home()))
            await asyncio.sleep(0.01)
    robot, _ = await recorded_ot2(deck, on_step)
    await main(robot, deck, choices, say=lambda text: None)
    await home[0]
    assert steps[steps.index("home", 1) - 1] == "dispense"


async def test_other_tasks_get_their_turn_during_a_run(quick):
    turns = 0

    async def other():
        nonlocal turns
        while True:
            turns += 1
            await asyncio.sleep(0)
    task = asyncio.create_task(other())
    await ours(num_PCR_strips=1)
    task.cancel()
    assert turns > 100


# ---- the deck

def test_the_plain_deck_has_the_wells_at_the_calibrated_points():
    offsets = Places(plain_deck()).offsets()
    assert len(offsets) == 12 + 4 + 2 * 2 * 5
    for name, offset in offsets.items():
        assert abs(offset.x) + abs(offset.y) + abs(offset.z) < 1e-6, name


@pytest.mark.parametrize("strips, gels", [(12, 2), (6, 1)])
async def test_it_runs_on_the_printed_parts(strips, gels):
    """With the real shapes, and with PyLabRobot's own checks."""
    parts = pytest.importorskip("src.plr_models.gel_parts")
    deck, second = OTDeck(), gels == 2
    parts.build_deck(deck, strips=strips, gels=gels)
    steps, error, *_ = await ours(deck, num_PCR_strips=strips, ladder_1_left_gel2=second, ladder_1_right_gel2=second)
    assert error is None
    if second:
        assert differences(read(ORIGINAL / "12-strips-with-buffer.txt")[0], steps) == []
