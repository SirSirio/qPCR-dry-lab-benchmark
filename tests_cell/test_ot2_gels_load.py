"""The run itself, against a robot on paper: does each sample really come into the well with its number?

The rule is worked out here a second time, from the numbers engraved on the racks and the places of the holes, and not from the plan or the table.
"""

import asyncio
import collections
import dataclasses
import itertools
import random

import pytest
from pylabrobot.opentrons import OT2_8ChannelPipette, OpentronsError
from pylabrobot.resources import set_tip_tracking, set_volume_tracking
from pylabrobot.resources.errors import NoTipError

from src.ot2.gels.in_lab import Gels
from src.ot2.gels.load import main, set_overlap_for_check, take_out_used_tips
from src.ot2.gels.plan import Choices, make_plan
from src.ot2.gels.setup_check import pick_up_problems
from src.ot2.gels.table import Table
from src.ot2.gels.tips import Tips
from src.ot2.lab import remember_places
from src.ot2.protocol.recorder import recorded_ot2
from src.ot2.protocol.setup_check import NotReady

# mm from the corner of slot 1: slot 7 is 181 further back, slot 8 also 132.5 to the right
SLOT_7, SLOT_8, SLOT_2 = (0, 181), (132.5, 181), 132.5
NEAR = 0.6                                              # mm: half the width of a gel well is 0.5 in x and 1.45 in y


def tube_at(x, y):
    """What the owner's racks say at this place: the number of a sample, or the name of a tube. Number 1 is at the front, odd ones left."""
    for (slot_x, slot_y), more in ((SLOT_7, 0), (SLOT_8, 48)):
        for rack in range(3):
            for right in (0, 1):
                for tube in range(8):
                    at = slot_x + 31.94 * rack + 6.46 + 9 * right, slot_y + 8.97 + 4.5 * right + 9 * tube
                    if abs(x - at[0]) < NEAR and abs(y - at[1]) < NEAR:
                        return more + 16 * rack + 1 + right + 2 * tube
    for tube in range(8):
        if abs(x - (3 * 31.94 + 6.46)) < NEAR and abs(y - (181 + 8.97 + 9 * tube)) < NEAR:
            return f"buffer strip {tube}"
    for name, tube_y in (("buffer tube", 70.72), ("ladder_1", 42.72), ("ladder_2", 14.72)):
        if abs(x - (3 * 31.94 + 20.95)) < NEAR and abs(y - 181 - tube_y) < 1.2:
            return name
    return None


def well_at(x, y):
    """(gel, line, number) of a well, 25 for the ladder. The first well of a line is 11.5 mm from the front, the others 4.5 mm apart."""
    for gel, slot_x in ((1, 0), (2, SLOT_2)):
        for line, line_x in ((1, 9.25), (2, 66.25)):
            if abs(x - slot_x - line_x) < 0.01:
                if abs(y - 118.5) < 0.01:
                    return gel, line, 25
                number = (y - 11.5) / 4.5 + 1
                assert abs(number - round(number)) < 0.002 and 1 <= round(number) <= 24, (x, y)
                return gel, line, round(number)
    return None


class Liquids:
    """Follows each of the 8 nozzles through the recorded steps: what is in its tip, in the tubes and in the wells. What is mixed stays mixed."""

    def __init__(self, choices):
        self.tubes = collections.defaultdict(dict)      # tube -> liquid -> µL
        for number in range(1, 8 * choices.strips + 1):
            strip = 2 * ((number - 1) // 16) + (1 if number % 2 else 2)
            assert strip <= 12
        for strip in range(1, choices.strips + 1):
            for tube in range(8):
                number = 16 * ((strip - 1) // 2) + (1 if strip % 2 else 2) + 2 * tube
                self.tubes[number] = {number: choices.in_tube}
        for number, place in ((1, "1-1"), (25, "1-2"), (49, "2-1"), (73, "2-2")):
            if number in self.tubes and choices.ladders_start.get(place, "none") != "none":
                self.tubes[number] = {}                 # the person leaves it empty
        self.tubes |= {"buffer tube": {"buffer": 1400.0}, "ladder_1": {"ladder_1": 500.0}, "ladder_2": {"ladder_2": 500.0}}
        self.wells = collections.defaultdict(dict)
        self.most_in_a_tip = 0.0
        self.air_into_gel = 0.0

    def follow(self, steps, tips_of_pick_ups):
        tips, at, picks = [], None, iter(tips_of_pick_ups)
        for what, *values in steps:
            if what == "pick_up":
                tips = [{} for _ in range(next(picks))]
            elif what in ("move", "trash"):
                at = values[:3]
            elif what == "drop":
                tips = []
            elif what == "aspirate":
                for k, tip in enumerate(tips):
                    tube = tube_at(at[0], at[1] - 9 * k) if at[2] < 40 else None
                    there = self.tubes[tube] if tube else {"air": 1e9}
                    assert at[2] > 40 or tube, f"nothing at {at}, nozzle {k + 1}"
                    move(there, tip, values[0])
                    self.most_in_a_tip = max(self.most_in_a_tip, sum(tip.values()))
            elif what == "dispense":
                for k, tip in enumerate(tips):
                    place = at[0], at[1] - 9 * k
                    well = well_at(*place) if place[1] < 130 else None
                    goal = self.wells[well] if well else self.tubes[tube_at(*place)]
                    out = min(values[0], sum(v for liquid, v in tip.items() if liquid != "air"))
                    if well:
                        self.air_into_gel += values[0] - out
                        assert values[1] == 1.0             # slowly
                    air = tip.pop("air", 0)
                    move(tip, goal, out)
                    tip["air"] = air


def move(source, goal, volume):
    whole = sum(source.values())
    assert volume <= whole + 1e-6, f"{volume} from {source}"
    for liquid in list(source):
        part = source[liquid] / whole * volume
        source[liquid] -= part
        goal[liquid] = goal.get(liquid, 0) + part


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


async def run(choices, tips=None, change=None, on_step=None):
    """(recorded steps, plan, tips after the run, deck, what was said)"""
    gels = Gels(tips)
    plan, deck, said = gels.plan(choices), gels.deck(choices), []
    if change:
        change(deck)
    robot, recorder = await recorded_ot2(deck, on_step)
    tips = gels.tips.copy()
    await main(robot, deck, plan, tips, said.append)
    return recorder.steps, plan, tips, deck, said


BOTH = {"1-1": "ladder_1", "1-2": "ladder_2", "2-1": "ladder_2", "2-2": "none"}
START = {"1-1": "ladder_2", "1-2": "ladder_1", "2-1": "ladder_1", "2-2": "ladder_2"}
ONE_START = {"1-1": "none", "1-2": "ladder_2"}


@pytest.mark.parametrize("choices", [Choices(strips=n) for n in range(2, 13)] + [
    Choices(strips=12, buffer="in_samples"), Choices(ladders=BOTH), Choices(strips=9, ladders=BOTH, in_tube=30, to_load=9.5), Choices(strips=12, in_tube=61, to_load=19),
    Choices(in_tube=5, to_load=6), Choices(strips=5, in_tube=2, to_load=1)] + [
    Choices(strips=n, ladders_start=START, buffer=buffer) for n in range(2, 13) for buffer in ("mix", "in_samples")] + [
    Choices(ladders=BOTH, ladders_start=ONE_START), Choices(ladders={}, ladders_start=START, in_tube=30, to_load=19)],
    ids=lambda c: f"{c.strips}-{c.buffer}-{c.in_tube:g}-{c.to_load:g}" + "-start" * any(ladder != "none" for ladder in c.ladders_start.values()))
async def test_every_sample_comes_into_the_well_with_its_number(choices, quick):
    steps, plan, *_ = await run(choices)
    liquids = Liquids(choices)
    liquids.follow(steps, [len(step.tips) for step in plan.steps])

    samples = {}
    for (gel, line, number), found in liquids.wells.items():
        found = {liquid: volume for liquid, volume in found.items() if volume > 1e-6}
        if number == 25:
            assert found == {choices.ladder(gel, line): pytest.approx(min(choices.to_load, 6))}
            continue
        sample = 48 * (gel - 1) + 24 * (line - 1) + number              # simply one after the other
        samples[sample] = found
        if number == 1 and (ladder := choices.ladders_start.get(f"{gel}-{line}", "none")) != "none":
            assert found == {ladder: pytest.approx(choices.to_load)}, "no buffer, and nothing of a sample"
            continue
        share = 1 / 6 if choices.buffer == "mix" else 0
        assert found == {sample: pytest.approx(choices.to_load * (1 - share)), **({"buffer": pytest.approx(choices.to_load * share)} if share else {})}
    assert sorted(samples) == sorted(16 * ((strip - 1) // 2) + (1 if strip % 2 else 2) + 2 * tube for strip in range(1, choices.strips + 1) for tube in range(8))
    lines = {(gel, line) for gel, line, _ in liquids.wells}
    assert {(gel, line) for gel, line, number in liquids.wells if number == 25} == {one for one in lines if choices.ladder(*one) != "none"}
    assert liquids.most_in_a_tip <= 20 + 1e-9 and liquids.air_into_gel == 0


async def test_the_tips_leave_the_gel_slowly(quick):
    steps, *_ = await run(Choices(strips=4))
    into = [number for number, step in enumerate(steps) if step[0] == "dispense" and step[2] == 1.0]
    assert len(into) == 2 + 2 + 4
    for number in into:
        (_, x, y, z, *_), lift = steps[number - 1], steps[number + 1]
        assert lift == ["move", x, y, pytest.approx(z + 10), 5, "direct"]


@pytest.mark.parametrize("buffer", ["mix", "in_samples"])
async def test_every_move_of_the_plunger_for_one_strip(buffer, quick):
    """1 µL of air far above, buffer, 5 times up and down in the samples, draw, slowly into the gel. The air stays in the tip."""
    steps, plan, *_ = await run(Choices(strips=2, buffer=buffer, ladders={}))
    begin = max(number for number, step in enumerate(steps) if step[0] == "pick_up")
    strip, at, done = steps[begin:], None, []
    for what, *values in strip:
        if what == "move":
            at = values[:3]
        elif what in ("aspirate", "dispense"):
            place = "air" if at[2] > 60 else tube_at(*at[:2]) if at[1] > 130 else well_at(*at[:2])
            done.append((what, round(values[0], 6), place))
    buffer_and_mixing = [("aspirate", 2, "buffer strip 7"), ("dispense", 2, 16)] + [("aspirate", 7.2, 16), ("dispense", 7.2, 16)] * 5
    assert done == [("aspirate", 1, "air")] + buffer_and_mixing * (buffer == "mix") + [("aspirate", 6, 16), ("dispense", 6, (1, 1, 16))]
    moves = [step for step in strip if step[0] == "move"]
    assert len(moves) == (5 if buffer == "mix" else 4) + 1      # air, buffer, samples, gel, slowly up, and empty up from the trash: mixing never leaves the tube


async def test_the_plunger_for_a_strip_with_a_ladder_at_the_left(quick):
    """7 tips mix, one tip brings the ladder into the empty tube, 8 fresh tips load all. No tip ever goes into the empty tube while it is empty."""
    steps, plan, *_ = await run(Choices(strips=2, ladders={}, ladders_start={"1-1": "ladder_2"}))
    at, number, done = None, -1, collections.defaultdict(list)
    for what, *values in steps:
        number += what == "pick_up"
        if what == "move":
            at = values[:3]
        elif what in ("aspirate", "dispense") and number in (1, 2, 3):
            tips = len(plan.steps[number].tips)
            places = ["air" if at[2] > 60 else tube_at(at[0], at[1] - 9 * k) if at[1] > 130 else well_at(at[0], at[1] - 9 * k) for k in range(tips)]
            done[number].append((what, round(values[0], 6), places[0], places[-1]))
    assert done[1] == [("aspirate", 1, "air", "air"), ("aspirate", 2, "buffer strip 7", "buffer strip 1"), ("dispense", 2, 15, 3)] + [
        ("aspirate", 7.2, 15, 3), ("dispense", 7.2, 15, 3)] * 5
    assert done[2] == [("aspirate", 8, "ladder_2", "ladder_2"), ("dispense", 8, 1, 1)]
    assert done[3] == [("aspirate", 1, "air", "air"), ("aspirate", 6, 15, 1), ("dispense", 6, (1, 1, 15), (1, 1, 1))]


async def test_the_air_can_be_given_after_the_sample_for_a_try(quick, monkeypatch):
    monkeypatch.setattr("src.ot2.gels.load.AIR_INTO_THE_GEL", 1.0)
    steps, *_ = await run(Choices(strips=2, ladders={}))
    assert [step[1] for step in steps if step[0] == "dispense" and step[2] == 1.0] == [7, 7]


async def test_over_the_tube_of_buffer_the_empty_nozzles_stay_above_the_other_tubes(quick):
    """Their rims are 47.35 mm high, and a nozzle ends 30.95 mm above the end of the tip."""
    steps, *_ = await run(Choices(ladders=BOTH))
    heights = {step[3] for step in steps if step[0] == "move" and tube_at(step[1], step[2]) == "buffer tube"}
    assert heights and min(heights) + 30.95 > 47.35 + 1


async def test_only_the_tips_that_the_plan_takes_are_used(quick):
    before = Tips({10: {"A1"}, 11: {"H12", "G12"}})
    steps, plan, tips, deck, _ = await run(Choices(strips=3), before)
    now = plan.to_json()["tips"]
    assert set(tips.gone(10)) == {"A1"} | set(now["10"]["now"]) and set(tips.gone(11)) == {"H12", "G12"} | set(now["11"]["now"])
    for slot in (10, 11):
        assert {spot.get_identifier() for spot in deck.slots[slot - 1].get_all_items() if not spot.has_tip()} == set(tips.gone(slot))
    assert "A2" in now["10"]["now"] and "F12" in now["11"]["now"]
    assert len([step for step in steps if step[0] == "pick_up"]) == len(plan.steps)


async def test_a_stopped_run_remembers_its_tips(quick, tmp_path):
    """The person presses Stop while the pipette goes to the third column."""
    file = tmp_path / "tips.json"
    gels, choices = Gels(Tips.load(file)), Choices(strips=4, buffer="in_samples", ladders={})
    picked = 0

    async def on_step(step):
        nonlocal picked
        picked += step[0] == "pick_up"
        if picked == 3:
            raise asyncio.CancelledError
    deck = gels.deck(choices)
    robot, _ = await recorded_ot2(deck, on_step)
    with pytest.raises(asyncio.CancelledError):
        await main(robot, deck, gels.plan(choices), gels.tips, say=lambda text: None)
    assert set(Tips.load(file).gone(10)) == {f"{row}{n}" for n in (1, 2) for row in "ABCDEFGH"} | {f"{row}3" for row in "EFGH"}
    after = Gels(Tips.load(file)).plan(choices).to_json()["tips"]["10"]["now"]
    assert after[:8] == [f"{row}4" for row in "ABCDEFGH"] and "A3" in after         # the back half of column 3 is still good


@pytest.mark.parametrize("refusal", [ValueError("something stands there"), RuntimeError("something hangs there"), NoTipError("nothing is there")])
async def test_tips_that_pylabrobot_refuses_are_not_counted(monkeypatch, quick, refusal):
    async def refuse(*_, **__):
        raise refusal
    monkeypatch.setattr(OT2_8ChannelPipette, "_pick_up_tips", refuse)
    gels = Gels()
    deck = gels.deck(Choices())
    robot, recorder = await recorded_ot2(deck)
    with pytest.raises(type(refusal), match="there"):
        await main(robot, deck, gels.plan(Choices()), gels.tips, say=lambda text: None)
    assert gels.tips.gone(11) == [] and [step[0] for step in recorder.steps] == ["home"]


async def test_tips_count_as_used_if_the_robot_itself_has_failed(monkeypatch, quick):
    """Then nobody knows whether they hang on the pipette."""
    async def fail(*_, **__):
        raise OpentronsError("the motor has stalled")
    monkeypatch.setattr(OT2_8ChannelPipette, "_pick_up_tips", fail)
    gels = Gels()
    deck = gels.deck(Choices())
    robot, _ = await recorded_ot2(deck)
    with pytest.raises(OpentronsError):
        await main(robot, deck, gels.plan(Choices()), gels.tips, say=lambda text: None)
    assert gels.tips.gone(11) == ["H12"]


async def test_a_plan_with_tips_that_another_run_has_used_since_does_not_begin(quick, tmp_path):
    choices, file = Choices(strips=2), tmp_path / "tips.json"
    first, second = Tips.load(file), Tips.load(file)
    old = make_plan(choices, second)
    for tips, plan in ((first, make_plan(choices, first)), (second, old)):
        deck = Gels().deck(choices)
        robot, recorder = await recorded_ot2(deck)
        if tips is second:
            with pytest.raises(NotReady, match="no tip at H12, G12, but the plan takes them. Another run may have used them"):
                await main(robot, deck, plan, tips, say=lambda text: None)
            assert recorder.steps == []
        else:
            await main(robot, deck, plan, tips, say=lambda text: None)


async def test_tips_that_a_stopped_run_has_left_on_the_pipette(quick):
    choices, gels = Choices(strips=2), Gels()
    deck, steps = gels.deck(choices), []

    async def on_step(step):
        steps.append(step)
        if len([one for one in steps if one[0] == "dispense" and one[2] == 1.0]) == 2 and "stopped" not in steps:
            steps.append("stopped")
            raise asyncio.CancelledError
    robot, _ = await recorded_ot2(deck, on_step)
    with pytest.raises(asyncio.CancelledError):
        await main(robot, deck, gels.plan(choices), gels.tips, say=lambda text: None)
    before, gone = len(steps), gels.tips.gone(11)
    with pytest.raises(NotReady, match="still on the pipette. Throw them away first") as stop:
        await main(robot, deck, gels.plan(choices), gels.tips, say=lambda text: None)
    assert len(steps) == before and gels.tips.gone(11) == gone
    await robot.home()                                      # as the sentence says
    await robot.left_pipette.discard_tips(allow_nonzero_volume=True)
    with pytest.raises(NotReady) as stop:
        await main(robot, deck, gels.plan(choices), gels.tips, say=lambda text: None)
    assert "Throw them away" not in str(stop.value) and "In strip 1 there must be at least 10 µL, and 6 µL are there." in str(stop.value)


async def test_a_memory_that_cannot_be_written_does_not_end_the_run(quick, tmp_path, monkeypatch):
    monkeypatch.setattr("src.ot2.gels.tips.PATIENCE", 0)
    gels, said = Gels(Tips.load(tmp_path / "tips.json")), []

    def replace(*_):
        raise PermissionError("in use")
    monkeypatch.setattr("os.replace", replace)
    choices = Choices(strips=2, buffer="in_samples", ladders={})
    deck = gels.deck(choices)
    robot, _ = await recorded_ot2(deck)
    await main(robot, deck, gels.plan(choices), gels.tips, said.append)
    assert said[-2] == "Done. The gels are loaded." and "These tips are used, too: slot 10: A1, A2, B1" in said[-1]


# ---- one rack, many runs, and PyLabRobot's own checks are on

def series_of_runs(columns=12):
    """Every way to use up a rack: (2, 2, 2, ...), (3, 9), (12,) ..."""
    yield ()
    for strips in range(2, columns + 1):
        for more in series_of_runs(columns - strips):
            yield strips, *more


class OneDeck:
    """Everything stands on it, and it is used by all runs, as in the laboratory. New racks only when they are asked for."""

    def __init__(self):
        everything = Choices(strips=12, ladders={"1-1": "ladder_1", "1-2": "ladder_2", "2-1": "ladder_1", "2-2": "ladder_2"})   # all stand there
        self.deck, self.tips = Gels().deck(everything), Tips()
        remember_places(self.deck)
        self.full = {spot: spot.tip for slot in (9, 10) for spot in self.deck.slots[slot].get_all_items()}

    def new_racks(self):
        for spot, tip in self.full.items():
            if not spot.tip:
                spot.assign_tip(tip)
            tip.fitting_depth = 8.25                        # as the drawn rack has it
        self.tips = Tips()


async def test_no_pick_up_is_refused_in_any_series_of_runs_from_one_rack():
    """The first version stopped in the middle of the third run of 4, 4, 4: PyLabRobot refused the front half of column 12."""
    one = OneDeck()
    robot, _ = await recorded_ot2(one.deck)
    table, seen = Table(one.deck), set()
    for series in series_of_runs():
        one.new_racks()
        for strips in series:
            plan = make_plan(Choices(strips=strips), one.tips)
            assert plan.ready
            if (state := (strips, tuple(one.tips.gone(10)))) not in seen:
                seen.add(state)
                take_out_used_tips(one.deck, one.tips)
                set_overlap_for_check(one.deck)
                assert pick_up_problems(robot, plan, table) == [], series
            for step in plan.steps:
                one.tips.used(step.slot, *step.tips)
    assert len(seen) > 50


async def test_no_single_tip_is_refused():
    """All 96 of slot 11, one after the other."""
    one, picks = OneDeck(), 0
    robot, _ = await recorded_ot2(one.deck)
    while (plan := make_plan(Choices(strips=2), one.tips)).ready:
        plan = dataclasses.replace(plan, steps=[step for step in plan.steps if step.slot == 11])
        take_out_used_tips(one.deck, one.tips)
        set_overlap_for_check(one.deck)
        assert pick_up_problems(robot, plan, Table(one.deck)) == []
        for step in plan.steps:
            one.tips.used(11, *step.tips)
            picks += 1
    assert picks == 96


async def test_no_pick_up_for_mixing_is_refused_in_slot_11():
    """7 tips, 3 tips and the one behind them, from each column of slot 11, one run after the other."""
    one, runs = OneDeck(), 0
    robot, _ = await recorded_ot2(one.deck)
    for strips in itertools.cycle((9, 3, 2, 12)):
        plan = make_plan(Choices(strips=strips, ladders_start=START), Tips({11: one.tips.gone(11)}))
        if not plan.ready:
            break
        plan = dataclasses.replace(plan, steps=[step for step in plan.steps if step.slot == 11])
        take_out_used_tips(one.deck, one.tips)
        set_overlap_for_check(one.deck)
        assert pick_up_problems(robot, plan, Table(one.deck)) == []
        for step in plan.steps:
            one.tips.used(11, *step.tips)
        runs += 1
    assert runs >= 4 and len(one.tips.gone(11)) > 60


async def test_what_pylabrobot_would_refuse_is_said_before_the_robot_moves(monkeypatch):
    monkeypatch.setattr("src.ot2.gels.load.set_overlap_for_check", lambda deck: None)
    gone = {f"{row}{column}" for row in "ABCDEFGH" for column in range(1, 9)}
    steps = []

    async def on_step(step):
        steps.append(step)
    with pytest.raises(NotReady, match=r"refuses the pick up of step 8, slot 10, E12 to H12: .*eppendorf_LB.*Put a new rack there"):
        await run(Choices(strips=4), Tips({10: gone}), on_step=on_step)
    assert steps == []


@pytest.mark.parametrize("seed", range(6))
async def test_random_runs_some_of_them_stopped_use_each_tip_once(seed):
    """The whole run each time, with everything that PyLabRobot checks. A new rack only when the plan asks for one."""
    set_volume_tracking(False)                              # the same tubes serve many runs here
    chance, one, taken, whole = random.Random(seed), OneDeck(), [], 0
    for _ in range(9):
        choices = Choices(strips=chance.randint(2, 7), buffer=chance.choice(["mix", "in_samples"]),
                          ladders={line: chance.choice(["none", "ladder_1", "ladder_2"]) for line in ("1-1", "1-2", "2-1", "2-2")},
                          ladders_start={line: chance.choice(["none", "none", "ladder_1", "ladder_2"]) for line in ("1-1", "1-2", "2-1", "2-2")})
        plan = make_plan(choices, one.tips)
        if not plan.ready:
            assert {message.field for message in plan.messages} == {"tips"}
            one.new_racks()
            taken, plan = [], make_plan(choices, one.tips)
        stop_at, picks = chance.choice([None, None, chance.randint(1, len(plan.steps))]), 0

        async def on_step(step):
            nonlocal picks
            if step[0] == "pick_up":
                picks += 1
                taken.extend((round(step[1], 1), round(step[2] - 9 * k, 1)) for k in range(len(plan.steps[picks - 1].tips)))
                if picks == stop_at:
                    raise asyncio.CancelledError
        robot, _ = await recorded_ot2(one.deck, on_step)
        try:
            await main(robot, one.deck, plan, one.tips, say=lambda text: None)
            whole += 1
        except asyncio.CancelledError:
            assert stop_at
        assert len(set(taken)) == len(taken) == len(one.tips.gone(10)) + len(one.tips.gone(11))
    assert whole >= 3


async def test_each_step_is_said(quick):
    *_, plan, _, _, said = await run(Choices(strips=2))
    assert said == [step.text for step in plan.steps] + ["Done. The gels are loaded."]


# ---- a set-up that is not right: the robot has not moved

def without(name):
    return lambda deck: deck.get_resource(name).unassign()


def less(name, volume):
    return lambda deck: deck.get_resource(name).tracker.set_volume(volume)


@pytest.mark.parametrize("change, says", [
    (without("PCR_strip_4"), "Not on the deck, but the plan needs it: PCR_strip_4."), (without("gel1_adapter"), "the plan needs it: gel1."),
    (without("eppendorf_LB"), "the plan needs it: eppendorf_LB."), (without("tiprack_20_main"), "no tip rack in slot 10"),
    (without("eppendorf_ladder_1"), "eppendorf_ladder_1"),
    (less("eppendorf_LB", 200), "In the tube of loading buffer there must be at least 312 µL, and 200 µL are there."),
    (less("eppendorf_ladder_1", 11), "In ladder 1 there must be at least 12 µL"),
    (lambda deck: deck.get_resource("PCR_strip_2").get_item("C1").tracker.set_volume(9), "In strip 2 there must be at least 10 µL, and 9 µL are there."),
    (lambda deck: deck.get_resource("gel1_right_lane1").get_item("H1").tracker.set_volume(5), "in the wells of line 2 of gel 1 already. Put a new gel there."),
    (lambda deck: deck.slots[9].get_item("B2").tracker.remove_tip(commit=True), "slot 10 has no tip at B2")])
async def test_what_is_missing_is_said_before_the_robot_moves(change, says):
    steps = []

    async def on_step(step):
        steps.append(step)
    with pytest.raises(NotReady) as stop:
        await run(Choices(), change=change, on_step=on_step)
    assert says in str(stop.value) and steps == []


async def test_the_tube_for_a_ladder_must_be_empty():
    def change(deck):
        deck.get_resource("PCR_strip_3").get_item("D1").tracker.set_volume(10)
    with pytest.raises(NotReady, match=r"The front tube for the ladder, 25 in strip 3, must be empty, and 10 µL are there\."):
        await run(Choices(strips=3, ladders_start=ONE_START), change=change)


async def test_a_plan_that_is_not_ready_does_not_begin():
    gels = Gels()
    deck = gels.deck(Choices())
    robot, recorder = await recorded_ot2(deck)
    with pytest.raises(NotReady, match="Load 12 µL or less"):
        await main(robot, deck, gels.plan(Choices(to_load=15)), gels.tips)
    with pytest.raises(NotReady, match="on the left mount"):
        other, recorder_2 = await recorded_ot2(deck, mount="right")
        await main(other, deck, gels.plan(Choices()), gels.tips)
    assert recorder.steps == recorder_2.steps == []
