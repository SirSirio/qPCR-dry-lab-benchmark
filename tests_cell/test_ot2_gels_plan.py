"""The plan of a gel run: which sample goes where, how much of everything, which tips, and what is refused. By rules and hand written expectations."""

import hashlib
import itertools
import json
import pathlib
import random

import pytest

from src.ot2.gels.plan import Choices, LINES, make_plan, read_choices
from src.ot2.gels.tips import ROWS, NextTips, NoTips, Tips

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
    assert {(one["gel"], one["line"]): one["ladder"] for one in found.to_json()["ladders"] if one["at"] == "end"} == {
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
    assert found.to_json()["volumes"] == {"buffer_per_tube": 2, "mixture": 12, "left_in_tube": 6, "to_load": 6, "ladder": 6, "ladder_start": 6}
    assert (found.in_buffer_strip, found.buffer_portions, found.buffer_needed) == (14, [14], 8 * 14 + 200)
    assert found.to_mix == pytest.approx(7.2)


def test_the_buffer_is_for_what_is_in_the_tube_and_not_for_what_is_loaded():
    for in_tube in (5, 10, 25, 50):
        found = plan(in_tube=in_tube, to_load=5)
        assert found.buffer_per_tube * 6 == pytest.approx(found.mixture)               # 6 times concentrated, so one sixth of all


def test_how_much_goes_up_and_down():
    """60 % of the mixture. Very little: enough for the pipette, but never all of it, or the tip draws air. At most what the tip holds."""
    assert [round(plan(in_tube=volume, to_load=1, strips=2).to_mix, 2) for volume in (1, 1.2, 1.5, 5, 25, 95)] == [0.96, 1, 1.08, 3.6, 18, 18]


def test_buffer_that_is_in_the_samples_already():
    found = plan(buffer="in_samples")
    assert not any(step.kind == "buffer" for step in found.steps)
    assert (found.buffer_per_tube, found.mixture) == (0, 10)
    assert not any("uffer" in thing["what"] for thing in found.to_json()["deck"])


@pytest.mark.parametrize("strips", range(2, 13))
def test_every_portion_of_buffer_fits_into_the_tip(strips):
    """The original stopped half way here: a trace stayed in the tip each time, and the next filling did not fit."""
    in_tube = 1.0
    while (found := plan(strips=strips, in_tube=in_tube, to_load=1)).ready:
        assert max(found.buffer_portions) <= 18 and min(found.buffer_portions) >= 1
        assert sum(found.buffer_portions) == pytest.approx(strips * in_tube / 5 + max(2, strips / 4))
        assert found.in_buffer_strip <= 200 and found.buffer_needed <= 1400 and found.buffer_per_tube + 1 <= 20
        in_tube += 0.7
    assert in_tube > 50


# ---- what is refused, and what is only said

@pytest.mark.parametrize("choices, field, says", [
    (dict(strips=1), "strips", "2 to 12"), (dict(strips=13), "strips", "2 to 12"), (dict(strips=2.5), "strips", "2 to 12"),
    (dict(in_tube=0), "in_tube", "at least 1"), (dict(in_tube=-3), "in_tube", "at least 1"), (dict(in_tube=float("nan")), "in_tube", "at least 1"),
    (dict(in_tube=96), "in_tube", "at most 95"), (dict(in_tube=70, strips=12), "in_tube", "at most 61"),
    (dict(to_load=0.5), "to_load", "at least 1"), (dict(to_load=12.1), "to_load", "Load 12 µL or less"),
    (dict(to_load=10.5, buffer="in_samples"), "to_load", "Load 10 µL or less"), (dict(to_load=19.5, in_tube=50), "to_load", "19 µL or less"),
    (dict(buffer="maybe"), "buffer", "Choose"), (dict(ladders={"1-1": "ladder_3"}), "ladders", "ladder 1, ladder 2 or none"),
    (dict(ladders_start={"1-1": "both"}), "ladders_start", "ladder 1, ladder 2, or none")])
def test_what_stops(choices, field, says):
    found = plan(**choices)
    assert not found.ready and not found.to_json()["ready"]
    assert says in texts(found, "stop")[field] and len(texts(found, "stop")) == 1
    json.dumps(found.to_json(), allow_nan=False)


@pytest.mark.parametrize("choices, field, says", [
    (dict(in_tube=31), "in_tube", "do not mix well"), (dict(to_load=11.5, in_tube=20), "to_load", "holds about 11"), (dict(in_tube=4, to_load=3), "in_tube", "only 0.8 µL of buffer"),
    (dict(to_load=12), "to_load", "Nothing would stay"), (dict(to_load=11.5, in_tube=10), "to_load", "holds about 11")])
def test_what_is_only_a_warning(choices, field, says):
    found = plan(**choices)
    assert found.ready and any(one.field == field and says in one.text and one.level == "warning" for one in found.messages)


def test_the_normal_choices_have_nothing_to_say():
    assert plan().messages == [] and plan().ready


def test_the_limits_themselves_are_allowed():
    for choices in (dict(strips=2), dict(strips=12), dict(in_tube=95), dict(to_load=19, in_tube=50), dict(to_load=11, in_tube=20), dict(in_tube=5, to_load=5)):
        assert plan(**choices).ready, choices
    assert plan(to_load=11, in_tube=20).messages == [] and plan(in_tube=30).messages == [] and plan(in_tube=95, buffer="in_samples").messages == []


def test_mixing_is_good_as_long_as_a_stroke_moves_half_of_it():
    assert all(plan(in_tube=volume).to_mix >= plan(in_tube=volume).mixture / 2 for volume in range(2, 31))
    assert plan(in_tube=31).to_mix < plan(in_tube=31).mixture / 2


# ---- tips

def test_which_tips_the_normal_run_takes():
    tips = plan().to_json()["tips"]
    assert tips["10"]["now"] == [f"{row}{column}" for column in (1, 2) for row in ROWS] + [f"{row}{column}" for column in (3, 4) for row in "EFGHABCD"] + [
        f"{row}{column}" for column in (5, 6) for row in ROWS]
    assert (tips["11"]["used"], tips["11"]["now"]) == ([], ["H12", "G12", "F12"])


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
    assert {"choices", "wells", "ladders", "steps", "volumes", "tips", "deck", "seconds", "messages", "ready"} <= set(told)
    assert {"gel", "line", "well", "sample", "strip", "order"} <= set(told["wells"][0])
    assert {"n", "text", "kind", "strip", "half", "wells", "tips", "seconds"} <= set(told["steps"][0])
    assert {step["kind"] for step in told["steps"]} == {"buffer", "ladder", "strip", "half"}
    assert told["steps"][0]["tips"] == [["11", "H12"]]


def test_an_empty_well_knows_which_sample_belongs_there():
    wells = plan(strips=3).to_json()["wells"]
    assert [well["number"] for well in wells] == list(range(1, 49))
    assert [well["number"] for well in wells if not well["sample"]] == [18, 20, 22, 24, 26, 28, 30, 32, *range(33, 49)]
    tubes = {well["sample"]: well["tube"] for well in wells if well["sample"]}
    assert (tubes[1], tubes[15], tubes[2], tubes[17], tubes[23], tubes[25], tubes[31]) == (1, 8, 1, 1, 4, 5, 8)
    assert all(well["tube"] is None for well in wells if not well["sample"])


def test_the_places_of_the_strips():
    strips = plan(strips=7).to_json()["strips"]
    assert len(strips) == 12 and [one["there"] for one in strips] == [True] * 7 + [False] * 5
    assert strips[2] == {"strip": 3, "there": True, "gel": 1, "slot": 7, "rack": 2, "side": "left", "numbers": [17, 19, 21, 23, 25, 27, 29, 31], "empty": []}
    assert strips[11] == {"strip": 12, "there": False, "gel": 2, "slot": 8, "rack": 3, "side": "right", "numbers": [82, 84, 86, 88, 90, 92, 94, 96], "empty": []}
    assert len(plan(strips=2).to_json()["strips"]) == 6


def test_a_ladder_that_is_chosen_where_no_sample_is():
    found = plan(strips=2, ladders={"1-1": "none", "1-2": "ladder_2"}).to_json()["ladders"]
    assert found[:2] == [{"gel": 1, "line": 1, "at": "end", "ladder": None, "choice": "none", "possible": True},
                         {"gel": 1, "line": 2, "at": "end", "ladder": None, "choice": "ladder_2", "possible": False}]


# ---- a ladder at the left end, in the place of a sample

FOUR = ("1-1", "1-2", "2-1", "2-2")


def starts(*ladders) -> dict[str, str]:
    return dict(zip(FOUR, ladders))


def test_without_ladders_at_the_left_every_step_is_as_it_was_before_they_could_be_chosen():
    """ot2_gels_steps_before.json: kind, text, tips, wells and seconds of each step, as a hash, written down with the plan of 53f4b3b."""
    used = Tips({10: {"E1", "F1", "G1", "H1", "A2", "B2", "C2", "D2"}, 11: {"H12", "G12"}})
    before, count = json.loads(pathlib.Path(__file__).with_name("ot2_gels_steps_before.json").read_text(encoding="utf-8")), 0
    for strips, buffer in itertools.product(range(2, 13), ("mix", "in_samples")):
        for ladders in (Choices().ladders, {}, {"1-1": "ladder_2", "1-2": "ladder_1", "2-2": "ladder_2"}):
            for tips in (Tips(), used):
                steps = [[s.kind, s.text, s.tips, s.slot, s.wells, round(s.seconds, 3)] for s in plan(tips, strips=strips, buffer=buffer, ladders=ladders).steps]
                assert hashlib.sha256(json.dumps(steps).encode()).hexdigest()[:16] == before[f"{strips} {buffer} {len(ladders)} {len(tips.gone(10))}"]
                count += 1
    assert count == len(before) == 132


@pytest.mark.parametrize("strips", [2, 3, 6, 7, 8, 9, 12])
def test_every_combination_of_ladders_at_the_left(strips):
    """3 x 3 x 3 x 3 of them. Each ladder takes one sample away, but only where a strip stands."""
    for ladders in itertools.product(("none", "ladder_1", "ladder_2"), repeat=4):
        told = plan(strips=strips, ladders_start=starts(*ladders)).to_json()
        assert told["ready"]
        stands = {"1-1": True, "1-2": strips >= 3, "2-1": strips >= 7, "2-2": strips >= 9}
        real = {place: ladder for place, ladder in starts(*ladders).items() if stands[place] and ladder != "none"}
        first = {f"{well['gel']}-{well['line']}": well for well in told["wells"] if well["well"] == 1}
        assert {place: well["ladder"] for place, well in first.items() if well["ladder"]} == real
        for well in told["wells"]:
            place = f"{well['gel']}-{well['line']}"
            if well["well"] == 1 and place in real:
                assert (well["sample"], well["strip"], well["tube"]) == (None, None, None) and well["order"]
            else:
                assert well["ladder"] is None and well["sample"] in (None, well["number"])
        samples = 8 * strips - len(real)
        assert sum(well["sample"] is not None for well in told["wells"]) == samples and told["title"].startswith(f"{samples} samples on ")
        assert [number for strip in told["strips"] for number in strip["empty"]] == [{"1-1": 1, "1-2": 25, "2-1": 49, "2-2": 73}[place] for place in FOUR if place in real]
        assert {f"{one['gel']}-{one['line']}": one["ladder"] for one in told["ladders"] if one["at"] == "start" and one["ladder"]} == real
        assert [one["possible"] for one in told["ladders"] if one["at"] == "start"] == list(stands.values())[:len(told["ladders"]) // 2]
        assert told["tips"]["10"]["needed"] == strips


@pytest.mark.parametrize("buffer", ["mix", "in_samples"])
def test_two_new_racks_are_enough_for_every_run(buffer):
    """The tips for mixing come from slot 11, or 12 strips with a ladder at the left would need 13 columns of slot 10."""
    most = 0
    for strips, *ladders in itertools.product(range(2, 13), *[("none", "ladder_1")] * 4):
        found = plan(strips=strips, buffer=buffer, ladders_start=starts(*ladders))
        assert found.ready and found.messages == []
        most = max(most, sum(len(step.tips) for step in found.steps if step.slot == 11))
    assert most == (1 + 4 + 2 * 8 + 2 * 4 if buffer == "mix" else 4 + 4)


def test_the_steps_for_a_ladder_at_the_left():
    """Buffer for the samples, then the ladder without buffer into the empty tube, then all into the gel together."""
    steps = [(s.kind, s.at, s.strip, s.half, s.slot, s.tips, s.wells) for s in plan(strips=3, ladders={}, ladders_start=starts("ladder_2", "ladder_1")).steps]
    assert steps[1:4] == [("mix", None, 1, None, 11, ["B1", "C1", "D1", "E1", "F1", "G1", "H1"], []), ("ladder", "start", 1, None, 11, ["A1"], []),
                          ("strip", None, 1, None, 10, ["A1", "B1", "C1", "D1", "E1", "F1", "G1", "H1"], [15, 13, 11, 9, 7, 5, 3, 1])]
    assert steps[6:] == [("mix", None, 3, "back", 11, ["F2", "G2", "H2"], []), ("ladder", "start", 3, "back", 11, ["E2"], []),
                         ("half", None, 3, "back", 10, ["A3", "B3", "C3", "D3"], [7, 5, 3, 1])]
    without = [(s.kind, s.at, s.slot, s.tips) for s in plan(strips=2, buffer="in_samples", ladders={}, ladders_start=starts("ladder_2")).steps]
    assert without[:2] == [("ladder", "start", 11, ["H12"]), ("strip", None, 10, ["A1", "B1", "C1", "D1", "E1", "F1", "G1", "H1"])]


def test_how_much_of_a_ladder_must_be_there():
    both = plan(ladders={"1-1": "ladder_1", "1-2": "ladder_2"}, ladders_start=starts("ladder_2", "ladder_2"), to_load=9)
    assert (both.ladder_needed("ladder_1"), both.ladder_needed("ladder_2")) == (6 + 30, 6 + 2 * (9 + 2) + 30)
    assert {one["id"]: one["amount"] for one in both.to_json()["deck"]}["ladder_2"] == "60 µL or more"
    assert plan(ladders_start=starts("ladder_1"), in_tube=30, to_load=19).start_ladder_portions == [10.5, 10.5]


def test_the_empty_tube_stands_in_the_list_for_the_deck():
    notes = {one["id"]: one["note"] for one in plan(strips=9, ladders_start=starts("ladder_1", "none", "none", "ladder_1")).to_json()["deck"]}
    assert "Tube 1 stands there empty" in notes["strips_1"] and "Tube 73 stands there empty" in notes["strips_9"] and "empty" not in notes["strips_3"]


def test_ready_means_that_every_tip_is_there():
    """Random racks: what is ready takes only tips that are there, each once; what is not ready names the rack."""
    chance, ready = random.Random(1), 0
    for _ in range(400):
        gone, taking = {10: set(), 11: set()}, NextTips(Tips())
        for slot, times in ((10, chance.randint(0, 10)), (11, chance.randint(0, 24))):
            for _ in range(times):
                take = chance.choice([taking.strip, taking.half_strip] + [taking.single] * 3 * (slot == 11))
                try:
                    gone[slot] |= set(take() if take == taking.single else take(slot))
                except NoTips:
                    break
        tips = Tips(gone)
        found = plan(tips, strips=chance.randint(2, 12), buffer=chance.choice(["mix", "in_samples"]),
                     ladders_start=starts(*(chance.choice(["none", "ladder_1"]) for _ in FOUR)))
        taken = [(step.slot, name) for step in found.steps for name in step.tips]
        assert len(set(taken)) == len(taken)
        if found.ready:
            ready += 1
            assert all(tips.is_there(slot, name) for slot, name in taken)
        else:
            assert {message.slot for message in found.messages if message.level == "stop"} <= {10, 11}
    assert 50 < ready < 380


def test_tips_that_do_not_stand_side_by_side():
    """24 single tips are left in slot 11, two in each column: enough of them, but not for mixing with 7."""
    tips = Tips({11: {f"{row}{column}" for row in "CDEFGH" for column in range(1, 13)}})
    assert plan(tips, ladders_start=starts("ladder_1"), buffer="in_samples").ready
    [message] = [one for one in plan(tips, ladders_start=starts("ladder_1")).messages if one.level == "stop"]
    assert message.slot == 11 and "the 24 tips that are left in slot 11 do not stand so" in message.text


def test_how_many_tips_are_needed_and_free():
    tips = Tips()
    tips.used(10, "A1", "E2", "F2", "G2", "H2")         # column 1 has a front half left, column 2 a back half
    tips.used(11, "H12")
    told = plan(tips).to_json()["tips"]
    assert {name: told["10"][name] for name in ("needed", "free", "unit")} == {"needed": 6, "free": 11, "unit": "columns"}
    assert {name: told["11"][name] for name in ("needed", "free", "unit")} == {"needed": 3, "free": 95, "unit": "tips"}
    assert plan(tips, strips=2).to_json()["tips"]["10"]["free"] == 10                                  # two whole strips cannot use the halves


@pytest.mark.parametrize("strips", range(2, 13))
def test_needed_and_free_say_the_same_as_ready(strips):
    """For any rack: complete columns, columns with only a front half or a back half, and empty ones."""
    for complete in range(0, 13):
        for begun in range(0, 13 - complete):
            gone = {f"{row}{column}" for column in range(complete + 1, 13) for row in ROWS}
            gone -= {f"{row}{column}" for column in range(complete + 1, complete + begun + 1) for row in ("ABCD" if column % 2 else "EFGH")}
            told = plan(Tips({10: gone}), strips=strips).to_json()
            assert told["ready"] == (told["tips"]["10"]["free"] >= told["tips"]["10"]["needed"] == strips), (complete, begun)


def test_a_message_about_tips_names_the_slot():
    tips = Tips({11: {f"{row}{column}" for row in ROWS for column in range(1, 13)}})
    [message] = plan(tips).to_json()["messages"]
    assert (message["slot"], message["field"], message["level"]) == (11, "tips", "stop")
    assert plan(to_load=50).to_json()["messages"][0]["slot"] is None


def test_two_empty_racks_are_said_at_once():
    every = {f"{row}{column}" for row in ROWS for column in range(1, 13)}
    messages = plan(Tips({10: every - {"A1"}, 11: every - {"A1", "B1"}})).to_json()["messages"]
    assert [(message["slot"], message["text"].split(" Put")[0]) for message in messages] == [
        (10, "This run needs 6 full columns of tips, and the rack in slot 10 has 0 left."),
        (11, "This run needs 3 single tips, and the rack in slot 11 has 2 left.")]


def test_what_to_put_on_the_deck():
    told = plan(strips=9, ladders={"1-1": "ladder_1", "2-1": "ladder_2"}).to_json()["deck"]
    assert [(one["id"], one["kind"], one["slot"], one["what"], one["amount"]) for one in told] == [
        ("tips_10", "tips", 10, "Tips for the strips", "9 columns"), ("tips_11", "tips", 11, "Single tips", "3 tips"),
        ("strips_1", "strips", 7, "Samples 1 to 16", "strips 1 and 2"), ("strips_3", "strips", 7, "Samples 17 to 32", "strips 3 and 4"),
        ("strips_5", "strips", 7, "Samples 33 to 48", "strips 5 and 6"), ("strips_7", "strips", 8, "Samples 49 to 64", "strips 7 and 8"),
        ("strips_9", "strips", 8, "Samples 65 to 79, odd numbers only", "strip 9"),
        ("buffer_strip", "buffer_strip", 7, "Buffer strip", "8 empty tubes"), ("buffer", "buffer", 7, "Loading buffer (6x)", "370 µL or more"),
        ("ladder_1", "ladder", 7, "Ladder 1", "40 µL or more"), ("ladder_2", "ladder", 7, "Ladder 2", "40 µL or more"),
        ("gel_1", "gel", 1, "Gel 1", "wells empty"), ("gel_2", "gel", 2, "Gel 2", "wells empty")]
    notes = {one["id"]: one["note"] for one in told}
    assert notes["strips_1"] == "10 µL in each tube" and notes["strips_9"] == "10 µL in each tube. The rack says 17 to 32"
    assert notes["buffer"] == "In the back hole. About 200 µL stay in the tube"
    alone = plan(strips=2, buffer="in_samples", ladders={}).to_json()["deck"]
    assert [one["id"] for one in alone] == ["tips_10", "strips_1", "gel_1"]


@pytest.mark.parametrize("choices", EVERY)
def test_as_much_is_put_on_the_deck_as_the_run_needs(choices):
    found = make_plan(choices, Tips())
    amounts = {one["id"]: one["amount"] for one in found.to_json()["deck"]}
    if choices.buffer == "mix":
        assert found.buffer_needed <= int(amounts["buffer"].split()[0]) < found.buffer_needed + 10
    assert found.ladder_needed("ladder_1") <= int(amounts["ladder_1"].split()[0]) < found.ladder_needed("ladder_1") + 10


def test_the_steps_in_short_and_why():
    steps = plan().to_json()["steps"]
    assert [step["short"] for step in steps] == [
        "Loading buffer into the buffer strip", "Ladder 1 into gel 1, line 1", "Ladder 1 into gel 1, line 2", "Strip 1 into gel 1, line 1", "Strip 2 into gel 1, line 1",
        "Strip 3, front half, into gel 1, line 1", "Strip 4, front half, into gel 1, line 1", "Strip 3, back half, into gel 1, line 2",
        "Strip 4, back half, into gel 1, line 2", "Strip 5 into gel 1, line 2", "Strip 6 into gel 1, line 2"]
    assert "every second well" in steps[3]["why"] and steps[4]["why"] == "This strip fills the gaps." and "ends the line" in steps[5]["why"]
    assert steps[6]["why"] == steps[8]["why"] == "This half fills the gaps." and "begins the next line" in steps[7]["why"]


def test_when_each_step_starts():
    told = plan().to_json()
    assert told["steps"][0]["starts"] == 10.6
    for step, following in zip(told["steps"], told["steps"][1:]):
        assert following["starts"] == pytest.approx(step["starts"] + step["seconds"], abs=0.2)
    assert told["steps"][-1]["starts"] + told["steps"][-1]["seconds"] == pytest.approx(told["seconds"], abs=0.7)


def test_title_and_limits():
    assert (plan(strips=2).to_json()["title"], plan(strips=8).to_json()["title"]) == ("16 samples on one gel", "64 samples on two gels")
    assert plan().to_json()["limits"] == {"strips": [2, 12], "in_tube": [1, 95], "to_load": [1, 19]}
    for choices in (dict(strips=12), dict(strips=12, buffer="in_samples"), dict(strips=2)):
        most = plan(**choices).to_json()["limits"]["in_tube"][1]
        assert plan(**choices, in_tube=most).ready and not plan(**choices, in_tube=most + 1).ready


@pytest.mark.parametrize("strips", [0, 1, 13, 1000])
def test_the_page_can_draw_something_also_for_nonsense(strips):
    told = plan(strips=strips).to_json()
    assert (told["title"], told["steps"], told["deck"], told["ready"]) == ("", [], [], False)
    assert len(told["wells"]) in (48, 96) and not any(one["possible"] for one in told["ladders"])


def test_choices_from_the_texts_of_a_page():
    assert read_choices({}) == Choices()
    found = read_choices({"strips": "8", "in_tube": "7,5", "to_load": "6.5", "buffer": "in_samples", "ladder_1_2": "none"})
    assert found == Choices(8, 7.5, 6.5, "in_samples", {"1-1": "ladder_1", "1-2": "none", "2-1": "ladder_1", "2-2": "ladder_1"})
    for words, field in (({"strips": "many"}, "strips"), ({"strips": "2.5"}, "strips"), ({"in_tube": ""}, "in_tube"), ({"to_load": "inf"}, "to_load")):
        assert list(texts(make_plan(read_choices(words), Tips()), "stop")) == [field]
    assert read_choices({"ladders": "ladder_2,none"}).ladders == {"1-1": "ladder_2", "1-2": "none", "2-1": "ladder_1", "2-2": "ladder_1"}
    assert read_choices({"ladders": "none,none,ladder_1,ladder_2"}).ladders == {"1-1": "none", "1-2": "none", "2-1": "ladder_1", "2-2": "ladder_2"}
    assert list(texts(make_plan(read_choices({"ladders": "none,x"}), Tips()), "stop")) == ["ladders"]
    assert read_choices({"strips": "3"}).ladders_start == dict.fromkeys(FOUR, "none")
    assert read_choices({"ladders_start": "none,ladder_2,none,none"}).ladders_start == starts("none", "ladder_2", "none", "none")
    assert read_choices({"ladder_start_2_1": "ladder_1"}).ladders_start == starts("none", "none", "ladder_1", "none")
    assert list(texts(make_plan(read_choices({"ladders_start": "x"}), Tips()), "stop")) == ["ladders_start"]
    with pytest.raises(ValueError, match="no choice stripes"):
        read_choices({"stripes": "3"})
