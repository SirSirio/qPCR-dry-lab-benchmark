"""The plan of a gel run: which sample goes where, how much of everything, which tips, and what is refused. By rules and hand written expectations."""

import json

import pytest

from src.ot2.gels.plan import Choices, LINES, make_plan, read_choices
from src.ot2.gels.tips import ROWS, Tips

EVERY = [Choices(strips=strips, buffer=buffer) for strips in range(2, 13) for buffer in ("mix", "in_samples")]


def plan(tips=None, **choices):
    return make_plan(Choices(**choices), tips or Tips())


def texts(found, level) -> dict[str, str]:
    return {message.field: message.text for message in found.messages if message.level == level}


# ---- the order: the numbers on the racks, one after the other

@pytest.mark.parametrize("choices", EVERY)
def test_every_well_gets_the_sample_with_its_number_or_nothing(choices):
    """Well 1 of line 1 is sample 1, well 24 is 24, well 1 of line 2 is 25, and so on. Odd numbers stand in the left strip of a rack, even ones
    in the right one."""
    told = make_plan(choices, Tips()).to_json()
    there = set()
    for strip in range(1, choices.strips + 1):
        first = 16 * ((strip - 1) // 2) + (1 if strip % 2 else 2)
        there |= {(first + 2 * tube, strip) for tube in range(8)}
    found = {(well["sample"], well["strip"]) for well in told["wells"] if well["sample"]}
    assert found == there
    for number, well in enumerate(told["wells"], 1):
        assert (well["gel"], well["line"], well["well"]) == ((number - 1) // 48 + 1, (number - 1) // 24 % 2 + 1, (number - 1) % 24 + 1)
        assert well["sample"] in (number, None)
    assert len(told["wells"]) == (48 if choices.strips <= 6 else 96)


def test_the_steps_of_six_strips():
    steps = [(step.strip, step.half, step.gel, step.line, step.wells) for step in plan(ladders={}).steps if step.strip]
    assert steps == [(1, None, 1, 1, [15, 13, 11, 9, 7, 5, 3, 1]), (2, None, 1, 1, [16, 14, 12, 10, 8, 6, 4, 2]),
                     (3, "front", 1, 1, [23, 21, 19, 17]), (4, "front", 1, 1, [24, 22, 20, 18]),
                     (3, "back", 1, 2, [7, 5, 3, 1]), (4, "back", 1, 2, [8, 6, 4, 2]),
                     (5, None, 1, 2, [23, 21, 19, 17, 15, 13, 11, 9]), (6, None, 1, 2, [24, 22, 20, 18, 16, 14, 12, 10])]


@pytest.mark.parametrize("choices", EVERY)
def test_no_well_is_filled_twice_and_the_steps_know_the_same_as_the_wells(choices):
    told = make_plan(choices, Tips()).to_json()
    by_step = {tuple(well): step["n"] for step in told["steps"] for well in step["wells"]}
    assert sum(len(step["wells"]) for step in told["steps"]) == len(by_step) == 8 * choices.strips
    assert by_step == {(well["gel"], well["line"], well["well"]): well["order"] for well in told["wells"] if well["order"]}
    assert [step["n"] for step in told["steps"]] == list(range(1, len(told["steps"]) + 1))
    assert all(len(step["wells"]) == len(step["tips"]) for step in told["steps"] if step["strip"])


# ---- ladders

@pytest.mark.parametrize("strips, lines", [(2, [(1, 1)]), (3, [(1, 1), (1, 2)]), (6, [(1, 1), (1, 2)]), (7, [(1, 1), (1, 2), (2, 1)]), (8, [(1, 1), (1, 2), (2, 1)]),
                                           (9, LINES), (12, LINES)])
def test_ladders_only_beside_samples(strips, lines):
    found = plan(strips=strips)
    assert [(step.gel, step.line) for step in found.steps if step.kind == "ladder"] == lines
    assert {(one["gel"], one["line"]): one["ladder"] for one in found.to_json()["ladders"]} == {
        line: "ladder_1" if line in lines else None for line in LINES[:2 if strips <= 6 else 4]}


def test_another_ladder_for_each_line():
    found = plan(ladders={"1-1": "ladder_2", "1-2": "none", "2-1": "ladder_1"})
    assert [(step.line, step.ladder) for step in found.steps if step.kind == "ladder"] == [(1, "ladder_2")]
    assert found.ladder_needed("ladder_2") == 6 + 30


def test_a_ladder_well_takes_at_most_6():
    assert (plan(to_load=4).ladder_volume, plan(to_load=10).ladder_volume) == (4, 6)


# ---- volumes

def test_volumes_of_the_normal_choices():
    found = plan()
    assert found.to_json()["volumes"] == {"buffer_per_tube": 2, "mixture": 12, "left_in_tube": 6, "to_load": 6, "ladder": 6}
    assert (found.in_buffer_strip, found.buffer_portions, found.buffer_needed) == (14, [14], 8 * 14 + 160)
    assert found.to_mix == pytest.approx(7.2)


def test_the_buffer_is_for_what_is_in_the_tube_and_not_for_what_is_loaded():
    for in_tube in (5, 10, 25, 50):
        found = plan(in_tube=in_tube, to_load=5)
        assert found.buffer_per_tube * 6 == pytest.approx(found.mixture)               # 6 times concentrated, so one sixth of all


def test_buffer_that_is_in_the_samples_already():
    found = plan(buffer="in_samples")
    assert not any(step.kind == "buffer" for step in found.steps)
    assert (found.buffer_per_tube, found.mixture) == (0, 10)
    assert not any("uffer" in thing["what"] for thing in found.deck())


@pytest.mark.parametrize("strips", range(2, 13))
def test_every_portion_of_buffer_fits_into_the_tip(strips):
    """The original stopped half way here: a trace stayed in the tip each time, and the next filling did not fit."""
    in_tube = 1.0
    while (found := plan(strips=strips, in_tube=in_tube, to_load=1)).ready:
        assert max(found.buffer_portions) <= 18 and min(found.buffer_portions) >= 1
        assert sum(found.buffer_portions) == pytest.approx(strips * in_tube / 5 + 2)
        assert found.in_buffer_strip <= 200 and found.buffer_needed <= 1400 and found.buffer_per_tube + 1 <= 20
        in_tube += 0.7
    assert in_tube > 50


# ---- what is refused, and what is only said

@pytest.mark.parametrize("choices, field, says", [
    (dict(strips=1), "strips", "2 to 12"), (dict(strips=13), "strips", "2 to 12"), (dict(strips=2.5), "strips", "2 to 12"),
    (dict(in_tube=0), "in_tube", "at least 1"), (dict(in_tube=-3), "in_tube", "at least 1"), (dict(in_tube=float("nan")), "in_tube", "at least 1"),
    (dict(in_tube=96), "in_tube", "at most 95"), (dict(in_tube=70, strips=12), "in_tube", "at most 63"),
    (dict(to_load=0.5), "to_load", "at least 1"), (dict(to_load=12.1), "to_load", "Load 12 µL or less"),
    (dict(to_load=10.5, buffer="in_samples"), "to_load", "Load 10 µL or less"), (dict(to_load=19.5, in_tube=50), "to_load", "19 µL or less"),
    (dict(buffer="maybe"), "buffer", "Choose"), (dict(ladders={"1-1": "ladder_3"}), "ladders", "ladder 1, ladder 2 or none")])
def test_what_stops(choices, field, says):
    found = plan(**choices)
    assert not found.ready and not found.to_json()["ready"]
    assert says in texts(found, "stop")[field] and len(texts(found, "stop")) == 1
    json.dumps(found.to_json(), allow_nan=False)


@pytest.mark.parametrize("choices, field, says", [
    (dict(to_load=11.5, in_tube=20), "to_load", "holds about 11"), (dict(in_tube=4, to_load=3), "in_tube", "only 0.8 µL of buffer"),
    (dict(to_load=12), "to_load", "Nothing would stay"), (dict(to_load=11.5, in_tube=10), "to_load", "holds about 11")])
def test_what_is_only_a_warning(choices, field, says):
    found = plan(**choices)
    assert found.ready and any(one.field == field and says in one.text and one.level == "warning" for one in found.messages)


def test_the_normal_choices_have_nothing_to_say():
    assert plan().messages == [] and plan().ready


def test_the_limits_themselves_are_allowed():
    for choices in (dict(strips=2), dict(strips=12), dict(in_tube=95), dict(to_load=19, in_tube=50), dict(to_load=11, in_tube=20), dict(in_tube=5, to_load=5)):
        assert plan(**choices).ready, choices
    assert plan(to_load=11, in_tube=20).messages == []


# ---- tips

def test_which_tips_the_normal_run_takes():
    tips = plan().to_json()["tips"]
    assert tips["10"]["now"] == [f"{row}{column}" for column in (1, 2) for row in ROWS] + [f"{row}{column}" for column in (3, 4) for row in "EFGHABCD"] + [
        f"{row}{column}" for column in (5, 6) for row in ROWS]
    assert tips["11"] == {"used": [], "now": ["H12", "G12", "F12"]}


@pytest.mark.parametrize("slot, gone, says", [(10, [f"{row}{column}" for column in range(1, 8) for row in ROWS], "slot 10"),
                                              (11, [f"{row}{column}" for column in range(1, 13) for row in ROWS][:-2], "slot 11")])
def test_too_few_tips_stop_the_run_and_say_which_rack(slot, gone, says):
    tips = Tips()
    tips.used(slot, *gone)
    found = plan(tips)
    assert not found.ready and says in texts(found, "stop")["tips"] and "New rack" in texts(found, "stop")["tips"]
    assert sum(well["sample"] is not None for well in found.to_json()["wells"]) == 48       # the page can draw everything


# ---- for the page

def test_the_json_has_what_the_page_was_promised():
    told = json.loads(json.dumps(plan(strips=7).to_json(), allow_nan=False))
    assert set(told) == {"choices", "wells", "ladders", "steps", "volumes", "tips", "deck", "seconds", "messages", "ready"}
    assert set(told["wells"][0]) == {"gel", "line", "well", "sample", "strip", "order"}
    assert {"n", "text", "kind", "strip", "half", "wells", "tips", "seconds"} <= set(told["steps"][0])
    assert {step["kind"] for step in told["steps"]} == {"buffer", "ladder", "strip", "half"}
    assert told["steps"][0]["tips"] == [["11", "H12"]]
    assert told["deck"][0] == {"what": "Gel 1", "amount": "the wells empty", "slot": 1}
    assert {"what": "Strip 7: samples 49, 51 ... 63 (on the rack: 1, 3 ... 15)", "amount": "10 µL in each tube", "slot": 8} in told["deck"]


def test_choices_from_the_texts_of_a_page():
    assert read_choices({}) == Choices()
    found = read_choices({"strips": "8", "in_tube": "7,5", "to_load": "6.5", "buffer": "in_samples", "ladder_1_2": "none"})
    assert found == Choices(8, 7.5, 6.5, "in_samples", {"1-1": "ladder_1", "1-2": "none", "2-1": "ladder_1", "2-2": "ladder_1"})
    for words, field in (({"strips": "many"}, "strips"), ({"strips": "2.5"}, "strips"), ({"in_tube": ""}, "in_tube"), ({"to_load": "inf"}, "to_load")):
        assert list(texts(make_plan(read_choices(words), Tips()), "stop")) == [field]
    assert read_choices({"ladders": "ladder_2,none"}).ladders == {"1-1": "ladder_2", "1-2": "none", "2-1": "ladder_1", "2-2": "ladder_1"}
    assert read_choices({"ladders": "none,none,ladder_1,ladder_2"}).ladders == {"1-1": "none", "1-2": "none", "2-1": "ladder_1", "2-2": "ladder_2"}
    assert list(texts(make_plan(read_choices({"ladders": "none,x"}), Tips()), "stop")) == ["ladders"]
    with pytest.raises(ValueError, match="no choice stripes"):
        read_choices({"stripes": "3"})
