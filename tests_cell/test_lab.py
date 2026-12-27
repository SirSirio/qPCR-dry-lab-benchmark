"""Moving plates with fakes instead of machines: the order of the acts, waiting, and mistakes in an experiment."""

import asyncio
import gc
import json
import random

import pytest

from src.cell.control.journal import PlateList, read_journal
from src.cell.control.lab import NoSuchMachine
from src.cell.control.places import INNER_PLACES, PlaceError, start_places
from src.cell.world.model import inner_places
from tests_cell.fake_cell import ROOMS, fake_lab, kinds, soon


# ---- one plate

async def test_from_the_incubator_to_the_centrifuge(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "incubator"})
    await soon(lab.move("P1", "centrifuge.bucket2"))
    assert lab.where("P1") == "centrifuge.bucket2" == lab.truth.open_bucket
    assert kinds(lab) == [
        ("appeared", "incubator.slot1"),
        ("planned", "incubator.slot1", "incubator"), ("placed", "incubator"),
        ("planned", "incubator", "arm"), ("in_hand",),
        ("planned", "arm", "turn.middle"), ("placed", "turn.middle"),
        ("planned", "turn.middle", "arm"), ("in_hand",),
        ("planned", "arm", "centrifuge.bucket2"), ("placed", "centrifuge.bucket2")]
    await soon(lab.move("P1", "incubator"))
    assert lab.where("P1") == "incubator.slot1"
    assert kinds(lab)[-2:] == [("planned", "incubator", "incubator.slot1"), ("placed", "incubator.slot1")]


async def test_no_turning_place_if_the_same_sides_fit(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "incubator", "P2": "tecan"})
    await soon(lab.move("P1", "cold"))
    await soon(lab.move("P2", "centrifuge.bucket1"))
    await soon(lab.move("P2", "centrifuge.bucket2"))        # the second bucket comes to the door when the plate is out
    assert (lab.where("P1"), lab.where("P2")) == ("cold.slot1", "centrifuge.bucket2")
    assert not [line for line in lab.lines if "turn" in json.dumps(line)]


async def test_another_turning_place_if_the_best_one_is_full(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "incubator", "P2": "turn.middle"})
    await soon(lab.move("P1", "tecan"))
    assert ("placed", "turn.right") in kinds(lab, "P1")


async def test_the_waste_bin_takes_many_and_gives_none_back(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "tecan", "P2": "sealer"})
    await soon(lab.together(lab.move("P1", "waste"), lab.move("P2", "waste")))
    assert (lab.where("P1"), lab.where("P2")) == ("gone", "gone")
    await soon(lab.move("P1", "waste"))
    with pytest.raises(PlaceError, match="P1 cannot be moved: it is in the waste bin"):
        await soon(lab.move("P1", "tecan"))


async def test_already_there_moves_nothing(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "incubator.slot7", "P2": "robot.in"}, room="f")
    for plate, place in [("P1", "incubator"), ("P1", "incubator.slot7"), ("P2", "robot.in"), ("P2", "robot.out")]:
        await soon(lab.move(plate, place))
    assert lab.truth.calls == [] and lab.where("P1") == "incubator.slot7" and lab.where("P2") == "robot.in"


@pytest.mark.parametrize("room", "gf")
@pytest.mark.parametrize("start, way", [
    ("tecan", ["rescue", "incubator"]), ("rescue", ["incubator"]), ("incubator", ["rescue", "tecan"]),
    ("incubator", ["rescue", "cold"]), ("rescue", ["tecan"]), ("turn.left", ["rescue", "tecan", "rescue", "waste"])])
async def test_the_rescue_place_does_not_turn_a_plate(tmp_path, room, start, way):
    """The arm reaches it from one side only, so it must take the plate there as it has put it down. The fake arm checks it."""
    lab = await fake_lab(tmp_path, {"P1": start}, room=room)
    for place in way:
        await soon(lab.move("P1", place))
    assert lab.truth.place["P1"].split(".")[0] == {"waste": "gone"}.get(way[-1], way[-1])


async def test_the_journal_tells_by_which_sides_the_arm_held_a_plate(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "incubator"})
    await soon(lab.move("P1", "rescue"))
    assert PlateList(read_journal(lab.path)).grip("P1") == "long"
    lab.record("P1", "rescue", by="a person")
    assert PlateList(read_journal(lab.path)).grip("P1") is None


# ---- mistakes in an experiment: a clear answer, and nothing has moved

@pytest.mark.parametrize("plate, place, words", [
    ("P1", "tekan", ["P1", "'tekan'", "tecan", "centrifuge.bucket1", "turn.left"]),
    ("P1", "arm", ["P1", "'arm'", "Known places"]),
    ("P9", "tecan", ["'P9'", "P1, P2, P3"]),
    ("P1", "sealer", ["P1 cannot go to sealer", "P2 is at sealer", "lab.together"]),
    ("P1", "incubator.slot9", ["P1", "say 'incubator'"]),
    ("P1", "tecan.inside", ["'tecan.inside'", "Known places"]),
    ("P3", "tecan", ["P3", "freezer.slot3", "hand it out first"]),
])
async def test_a_mistake(tmp_path, plate, place, words):
    lab = await fake_lab(tmp_path, {"P1": "incubator", "P2": "sealer", "P3": "freezer.slot3"})
    with pytest.raises(PlaceError) as mistake:
        await soon(lab.move(plate, place))
    assert all(word in str(mistake.value) for word in words), str(mistake.value)
    assert lab.truth.calls == [] and lab.alarms == []


async def test_a_plate_that_is_on_its_way(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "incubator"})
    with pytest.raises(PlaceError, match="P1 cannot go to sealer: it is on its way already, incubator to tecan"):
        await soon(lab.together(lab.move("P1", "tecan"), lab.move("P1", "sealer")))
    assert lab.where("P1") == "tecan", "the move that had begun is finished"


async def test_a_place_that_the_arm_cannot_reach(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "incubator"}, room="f")
    with pytest.raises(PlaceError, match="the arm cannot reach camera_reader in room f"):
        await soon(lab.move("P1", "camera_reader"))


async def test_a_machine_that_is_not_connected(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "tecan"}, without=["centrifuge", "cold"])
    for act in (lambda: lab.move("P1", "cold"), lambda: lab.move("P1", "centrifuge.bucket1"),
                lambda: lab.centrifuge.spin(300, 60)):
        with pytest.raises(NoSuchMachine, match="cold|centrifuge"):
            await soon(act())
    assert lab.truth.calls == []


async def test_a_full_incubator(tmp_path):
    lab = await fake_lab(tmp_path, {**{f"P{k}": "incubator" for k in range(1, 33)}, "new": "tecan"})
    with pytest.raises(PlaceError, match="new cannot go to incubator: .*no free slot"):
        await soon(lab.move("new", "incubator"))
    assert lab.truth.calls == []


def test_where_the_plates_start():
    plates = {"A": "incubator", "B": "cold", "C": "incubator.slot1", "D": "incubator", "E": "robot.out"}
    assert start_places(ROOMS["f"], plates) == {
        "A": "incubator.slot2", "B": "cold.slot1", "C": "incubator.slot1", "D": "incubator.slot3", "E": "robot.in"}
    for wrong, words in [({"A": "tecan", "B": "tecan"}, "B cannot start at tecan: A is there"),
                         ({"A": "tekan"}, "Known places"), ({"A": "incubator.slot33"}, "incubator.slot1 to incubator.slot32"),
                         ({"A": "turn.lefft"}, "Known places"), ({"A": "incubator.inside"}, "no place 'incubator.inside'"),
                         ({"A": "robot.deck9"}, "no place 'robot.deck9'.*robot.deck1 to robot.deck5"),
                         ({"A": "tecan.slot3"}, "no place 'tecan.slot3'.*tecan.inside")]:
        with pytest.raises(PlaceError, match=words):
            start_places(ROOMS["g"], wrong)


def test_both_sides_know_the_same_places_inside_machines():
    """The shovels are left out: a plate is there only for a moment."""
    assert set(INNER_PLACES) == {place for place in inner_places() if not place.endswith(".shovel")}


# ---- several plates

async def there_and_back(lab, plate, place, rounds):
    for _ in range(rounds):
        await lab.move(plate, place)
        await lab.move(plate, "incubator")


@pytest.mark.parametrize("room", "gf")
@pytest.mark.parametrize("part", range(5))
async def test_two_plates_that_want_each_others_place(tmp_path, room, part):
    """50 random starts, 25 in each room. One plate is in the centrifuge, the other one waits for this place."""
    for seed in range(part * 5, part * 5 + 5):
        chance = random.Random(seed)
        place = chance.choice(["centrifuge.bucket1", "centrifuge.bucket2"])
        lab = await fake_lab(tmp_path, {"P1": place, "P2": "incubator"}, room=room, seed=seed)

        async def back_and_again():
            await lab.move("P1", "incubator")
            await there_and_back(lab, "P1", place, 1)
        jobs = [back_and_again(), there_and_back(lab, "P2", place, 2)]
        chance.shuffle(jobs)
        await soon(lab.together(*jobs))
        assert set(lab.truth.place.values()) == {"incubator.slot1", "incubator.slot2"}
        assert lab.truth.place == {"P1": lab.where("P1"), "P2": lab.where("P2")}
        assert lab.locks._holders == {} and lab.locks._waiting == [] and lab.locks.running == 1


@pytest.mark.parametrize("seed", range(6))
async def test_four_plates_and_few_places(tmp_path, seed):
    lab = await fake_lab(tmp_path, {f"P{k}": "incubator" for k in range(1, 5)}, room="gf"[seed % 2], seed=seed)
    chance = random.Random(seed)

    async def wander(plate):
        for _ in range(3):
            await there_and_back(lab, plate, chance.choice(["centrifuge.bucket1", "centrifuge.bucket2", "tecan"]), 1)
            if chance.random() < 0.5:
                await lab.centrifuge.spin(g=300, duration=60)
    await soon(lab.together(*(wander(f"P{k}") for k in range(1, 5))))
    assert lab.truth.place == {f"P{k}": f"incubator.slot{k}" for k in range(1, 5)}


async def test_the_hint_about_together_comes_only_without_it(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "incubator", "P2": "sealer", "P3": "tecan"})
    with pytest.raises(PlaceError, match="cannot go to centrifuge.bucket1: .* is at centrifuge.bucket1. Nobody else") as error:
        await soon(lab.together(lab.move("P1", "centrifuge.bucket1"), lab.move("P2", "centrifuge.bucket1")))
    assert "lab.together" not in str(error.value)
    with pytest.raises(PlaceError, match="need `lab.together`"):
        await soon(lab.move("P3", "centrifuge.bucket1"))


async def test_two_plates_that_can_never_swap(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "tecan", "P2": "sealer", "P3": "incubator"})
    seen = []

    async def go(plate, place):
        try:
            await lab.move(plate, place)
        except PlaceError as error:
            seen.append(str(error))
    await soon(lab.together(go("P1", "sealer"), go("P2", "tecan"), go("P3", "cold")))
    assert len(seen) == 2 and all("P1" in text and "P2" in text and "Everybody waits" in text for text in seen)
    assert "P1 cannot go to sealer: P2 is at sealer" in seen[0]
    assert (lab.where("P1"), lab.where("P2"), lab.where("P3")) == ("tecan", "sealer", "cold.slot1")


async def test_waiting_for_a_plate_that_leaves_in_eight_hours(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "tecan", "P2": "sealer"})

    async def leaves_later():
        await lab.sleep_until(8 * 3600)
        await lab.move("P1", "rescue")
        await lab.sleep_until(16 * 3600)
    await soon(lab.together(leaves_later(), lab.move("P2", "tecan")))
    [arrived] = [line["t"] for line in lab.lines if line.get("at") == "tecan" and line["plate"] == "P2" and line["kind"] == "placed"]
    assert 8 * 3600 < arrived < 8.1 * 3600


async def test_the_clock_does_not_run_away_from_a_plate_that_may_go_now(tmp_path):
    """Here the place gets free and its task sleeps in the same moment."""
    lab = await fake_lab(tmp_path, {"P1": "tecan", "P2": "sealer"})

    async def taken_away_by_hand():
        await lab.sleep_until(8 * 3600)
        lab.truth.place["P1"] = "rescue"
        lab.record("P1", "rescue", by="a person")
        await lab.sleep_until(16 * 3600)
    await soon(lab.together(taken_away_by_hand(), lab.move("P2", "tecan")))
    assert 8 * 3600 < next(line["t"] for line in lab.lines if line["kind"] == "in_hand") < 8.1 * 3600


def moment(lab, *wanted) -> int:
    """The number of the first line of the journal with this plate, kind and place."""
    return next(line["n"] for line in lab.lines
                if wanted == (line["plate"], line["kind"], line.get("at") or line.get("from")))


async def test_places_get_free_as_soon_as_the_plate_has_left_them(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "incubator", "P2": "incubator"})
    await soon(lab.together(lab.move("P1", "tecan"), lab.move("P2", "sealer")))
    assert moment(lab, "P1", "in_hand", "incubator") < moment(lab, "P2", "placed", "incubator") < moment(lab, "P1", "placed", "tecan")


async def test_the_turning_place_too(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "incubator", "P2": "cold", "P3": "turn.left", "P4": "turn.right"})
    await soon(lab.together(lab.move("P1", "tecan"), lab.move("P2", "sealer")))
    assert moment(lab, "P1", "in_hand", "turn.middle") < moment(lab, "P2", "planned", "cold.slot1") < moment(lab, "P1", "placed", "tecan")


async def test_the_door_too(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "centrifuge.bucket1", "P2": "tecan"})
    turns_of_the_door = {}
    lab.changed.append(lambda line: turns_of_the_door.setdefault(line.get("at"), lab.truth.calls.count("centrifuge.present")))
    await soon(lab.together(lab.move("P1", "sealer"), lab.move("P2", "centrifuge.bucket2")))
    assert turns_of_the_door["sealer"] == 2, "bucket 2 comes to the door while the arm still carries P1 to the sealer"


async def test_the_arm_serves_others_while_the_incubator_works(tmp_path):
    """The incubator needs 12 s. Meanwhile the arm begins with P2, although P1 asked first."""
    lab = await fake_lab(tmp_path, {"P1": "incubator", "P2": "sealer"})
    lab.truth.random.randrange = lambda *_: 5
    await soon(lab.together(lab.move("P1", "tecan"), lab.move("P2", "capper")))
    first = next(line for line in lab.lines if line["kind"] == "in_hand")
    assert first["plate"] == "P2"


async def test_the_plate_with_the_least_time_left_gets_the_arm(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "incubator", "P2": "incubator", "P3": "sealer"})
    await soon(lab.move("P1", "tecan"))
    lab.truth.clock.t += 600
    await soon(lab.move("P2", "rescue"))
    lab.truth.calls.clear()
    # P3 asks for the arm first and gets it. P2 asks before P1, but P1 is out for a longer time.
    await soon(lab.together(lab.move("P3", "capper"), lab.move("P2", "turn.right"), lab.move("P1", "robot.in")))
    order = [line["plate"] for line in lab.lines if line["kind"] == "in_hand"]
    assert list(dict.fromkeys(order[-3:])) == ["P3", "P1", "P2"]


# ---- the centrifuge

async def test_spinning_waits_for_a_plate_on_its_way(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "tecan", "P2": "sealer"})

    async def spin_soon():
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        await lab.centrifuge.spin(g=300, duration=300)
    await soon(lab.together(lab.move("P1", "centrifuge.bucket1"), spin_soon()))
    spins = [line for line in lab.lines if line["kind"] in ("spin", "spun")]
    assert [line["plates"] for line in spins] == [{"centrifuge.bucket1": "P1"}] * 2
    assert spins[0]["g"] == 300 and spins[0]["duration"] == 300
    assert (await lab.state())["machines"]["centrifuge"]["door"] == "closed"


async def test_nobody_opens_the_door_during_a_spin(tmp_path):
    """The fakes would notice: two orders at once, or a door that shuts on the arm."""
    for seed in range(5):
        lab = await fake_lab(tmp_path, {"P1": "centrifuge.bucket1", "P2": "tecan"}, seed=seed)
        await soon(lab.together(lab.centrifuge.spin(300, 60), lab.move("P1", "sealer"),
                                lab.move("P2", "centrifuge.bucket2"), lab.centrifuge.spin(500, 60)))
        assert lab.truth.calls.count("centrifuge.spin") == 2


# ---- what others see

async def test_the_journal_file(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "incubator", "Wasser, kalt °C": "tecan"})
    await soon(lab.move("P1", "sealer"))
    lines = read_journal(lab.path)
    assert lines == lab.lines or lines[2:] == lab.lines[-len(lines) + 2:]
    assert [line["n"] for line in lines] == list(range(1, len(lines) + 1))
    assert all(set(line) >= {"n", "t", "kind", "plate"} for line in lines)
    again = PlateList(lines)
    assert {plate: again.where(plate) for plate in again.names()} == lab.truth.place
    with open(lab.path, "a", encoding="utf-8") as file:
        file.write('{"n": 99, "t": 1')              # killed in the middle of a line
    assert read_journal(lab.path) == lines


async def test_minutes_outside(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "incubator", "P2": "tecan"})
    clock = lab.truth.clock
    assert lab.minutes_outside("P1") == 0 == lab.longest_outside("P1")
    await soon(lab.move("P1", "sealer"))
    left = next(line["t"] for line in lab.lines if line.get("at") == "incubator")
    clock.t = left + 1200
    assert lab.minutes_outside("P1") == 20 and lab.minutes_outside("P2") == clock.t / 60
    await soon(lab.move("P1", "incubator"))
    assert lab.minutes_outside("P1") == 0 and 20 < lab.longest_outside("P1") < 22
    clock.t += 9999
    assert lab.longest_outside("P1") < 22


async def test_what_the_page_gets(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "incubator", "P2": "tecan"})
    seen = []

    def look(line):
        if line["kind"] == "in_hand":
            seen.append(asyncio.ensure_future(lab.state()))
    lab.changed.append(look)
    lab.changed.append(lambda line: 1 / 0)          # a mistake in the page does not disturb the move
    await soon(lab.move("P1", "sealer"))
    state = await seen[0]
    assert set(state) == {"time", "speed", "rate", "paused", "arm", "plates", "machines", "step", "room", "alarms"}
    assert state["arm"] == {"rail": 1.0, "z": 2.0, "shoulder": 3.0, "elbow": 4.0, "wrist": 5.0,
                            "jaws": {"width": 60.0, "holds": "P1"}}
    assert state["plates"]["P1"].keys() == {"place", "certain", "minutes_outside"}
    assert state["plates"]["P2"]["place"] == "tecan" and state["plates"]["P2"]["certain"] is True
    assert state["step"] == "P1: incubator to sealer" and state["room"] == "g" and state["alarms"] == []
    assert state["machines"]["arm"] == {"state": "ready", "stand_in": False, "last_messages": ["> hello"]}
    assert set(state["machines"]) == {"arm", "incubator", "cold", "centrifuge"}
    json.dumps(state)
    assert (await lab.state())["step"] == ""


# ---- waiting, and things side by side

async def test_sleeping_for_some_time(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "tecan"})
    await soon(lab.move("P1", "sealer"))
    before = lab.truth.clock.t
    await soon(lab.sleep(10 * 60))
    assert lab.truth.clock.t == before + 600


@pytest.mark.parametrize("how", ["sleep", "sleep_until"])
async def test_sleeping_in_a_task_that_the_lab_does_not_know(tmp_path, how):
    """The task that has begun is awake and waits for the others, so the clock could never jump."""
    lab = await fake_lab(tmp_path, {"P1": "tecan"})
    words = "Use `lab.together.* not `asyncio.gather`"

    async def child_with_gather():
        await asyncio.gather(getattr(lab, how)(3600))
    with pytest.raises(PlaceError, match=words):
        await soon(lab.together(child_with_gather()))
    await lab.clock.join()                  # this task has started the lab, and now takes part as in a real run
    with pytest.raises(PlaceError, match=words):
        await soon(getattr(lab, how)(3600))     # `soon` starts a task, like `gather`
    await lab.clock.leave()
    await soon(lab.together(getattr(lab, how)(3600), getattr(lab, how)(7200)))
    assert lab.truth.clock.t >= 7200


@pytest.mark.parametrize("wrong", [-5, "8", None, float("nan"), float("inf")])
async def test_a_time_that_is_none(tmp_path, wrong):
    lab = await fake_lab(tmp_path, {})
    for sleep in (lab.sleep, lab.sleep_until):
        with pytest.raises(ValueError, match=f"{sleep.__name__} needs a number of lab seconds, 0 or more, not {wrong!r}"):
            await soon(sleep(wrong))


async def test_together_needs_calls_that_have_not_begun(tmp_path, recwarn):
    lab = await fake_lab(tmp_path, {"P1": "tecan", "P2": "sealer"})

    def moves():
        return [lab.move("P1", "capper"), lab.move("P2", "rescue")]
    for wrong in ([None, None], [moves()], [*moves(), None], [(lab.move(plate, "waste") for plate in ("P1", "P2"))]):
        with pytest.raises(TypeError, match="together needs calls without `await`, and no list"):
            await soon(lab.together(*wrong))
    assert lab.truth.calls == [] and lab.locks.running == 1
    gc.collect()
    assert not [warning for warning in recwarn.list if "never awaited" in str(warning.message)], "Python must not say that an `await` is missing: here it is the other way round"


# ---- for the stand-ins

async def test_a_machine_keeps_the_arm_away_while_it_works(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "tecan", "P2": "sealer"})
    order = []

    async def measure():
        async with lab.hold("tecan"):
            order.append("begin")
            for _ in range(200):
                await asyncio.sleep(0)
            lab.record("P1", "tecan.inside", by="tecan", stand_in=True)
            for _ in range(200):
                await asyncio.sleep(0)
            lab.record("P1", "tecan", by="tecan", stand_in=True)
            order.append("end")
        await lab.move("P1", "rescue")

    async def comes_next():
        await asyncio.sleep(0)
        await lab.move("P2", "tecan")
        order.append("P2")
    lab.truth.place["P1"] = "tecan.inside"          # the fake truth has no tecan that moves it
    lab.changed.clear()
    lab.changed.append(lambda line: lab.truth.place.update({"P1": line["at"]}) if line.get("stand_in") else None)
    await soon(lab.together(measure(), comes_next()))
    assert order == ["begin", "end", "P2"]
    assert (lab.where("P1"), lab.where("P2")) == ("rescue", "tecan")


async def test_records_and_new_plates(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "tecan"})
    lab.truth.place.update({"N1": "stacker"})
    lab.new_plate("N1", "stacker")
    await soon(lab.move("N1", "sealer"))
    assert lab.where("N1") == "sealer"
    for wrong, words in [(lambda: lab.record("P1", "sealer"), "N1 is there"), (lambda: lab.new_plate("P1", "rescue"), "P1 already"),
                         (lambda: lab.record("P1", "tecan.insid"), "Known places"), (lambda: lab.record("P9", "tecan"), "'P9'")]:
        with pytest.raises(PlaceError, match=words):
            wrong()


async def test_side_by_side_gives_results_and_can_be_nested(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "tecan", "P2": "sealer"})

    async def number(k):
        await asyncio.sleep(0)
        return k
    assert await soon(lab.together(number(1), lab.together(number(2), number(3)), lab.move("P1", "capper"))) == [1, [2, 3], None]
    assert await soon(lab.together()) == [] and lab.locks.running == 1


async def test_a_spin_out_of_balance_is_a_remark_and_no_error(tmp_path):
    """One plate alone: a real centrifuge would shake. Two plates, or none, are fine."""
    lab = await fake_lab(tmp_path, {"P1": "incubator", "P2": "incubator"})
    heard = []
    lab.on_remark = heard.append
    await soon(lab.centrifuge.spin(300, 60))
    assert heard == []
    await soon(lab.move("P1", "centrifuge.bucket2"))
    await soon(lab.centrifuge.spin(300, 60))
    await soon(lab.centrifuge.spin(500, 60))
    assert len(heard) == 2 and lab.remarks == heard[:1] and "only P1 is in it" in heard[0] and "other bucket" in heard[0]
    await soon(lab.move("P2", "centrifuge.bucket1"))
    await soon(lab.centrifuge.spin(300, 60))
    assert len(heard) == 2 and lab.alarms == []
