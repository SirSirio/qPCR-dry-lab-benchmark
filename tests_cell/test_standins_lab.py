"""The stand-ins as machines of `Lab`: who waits for whom, room F, and errors. With fakes."""

import asyncio
import json

import pytest

from src.cell.control.lab import NoSuchMachine
from src.cell.control.places import PlaceError
from src.cell.control.standins import StandInError, WrongPlace
from tests_cell.conftest import ROOT
from tests_cell.fake_cell import fake_lab, kinds, soon
from tests_cell.fake_standins import lab_with_standins

NAMES = {"camera_reader", "tecan", "sealer", "capper", "freezer", "stacker", "robot"}


async def test_they_are_attributes_and_the_page_knows_their_names(tmp_path, monkeypatch):
    lab = await lab_with_standins(monkeypatch, tmp_path, {"P1": "tecan"})
    state = await lab.state()
    places = json.loads((ROOT / "src/cell/screen/page/live_places.json").read_text(encoding="utf-8"))
    for name in NAMES:
        assert getattr(lab, name) is lab.machines[name]
        assert state["machines"][name] == {"state": "ready", "stand_in": True, "last_messages": []}
        for room in ("room g", "room f"):
            assert any(place.split(".")[0] == name for place in {**places["both rooms"], **places[room]})
    without = await fake_lab(tmp_path, {}, seed=1)
    for name in NAMES:
        with pytest.raises(NoSuchMachine, match=name):
            getattr(without, name)


async def test_a_machine_at_work_keeps_the_arm_away(tmp_path, monkeypatch):
    lab = await lab_with_standins(monkeypatch, tmp_path, {"P1": "camera_reader", "P2": "sealer"})

    async def later(plate, to):
        while lab.camera_reader.state()["state"] == "ready":
            await asyncio.sleep(0)
        await lab.move(plate, to)
    await soon(lab.together(lab.camera_reader.picture("P1"), later("P1", "rescue"), later("P2", "camera_reader")))
    assert kinds(lab, "P1") == [("appeared", "camera_reader"),
                                ("planned", "camera_reader", "camera_reader.inside"), ("placed", "camera_reader.inside"),
                                ("planned", "camera_reader.inside", "camera_reader"), ("placed", "camera_reader"),
                                ("planned", "camera_reader", "arm"), ("in_hand",),
                                ("planned", "arm", "rescue"), ("placed", "rescue")]
    assert lab.where("P2") == "camera_reader"


async def test_a_plate_elsewhere_gets_a_clear_error_and_nothing_moves(tmp_path, monkeypatch):
    lab = await lab_with_standins(monkeypatch, tmp_path, {"P1": "tecan"})
    with pytest.raises(WrongPlace, match="^plate P1 must be at camera_reader, but it is at tecan$") as error:
        await soon(lab.camera_reader.picture("P1"))
    assert isinstance(error.value, PlaceError)
    with pytest.raises(PlaceError, match="there is no plate 'P7'"):
        await soon(lab.camera_reader.picture("P7"))
    assert lab.truth.calls == [] and lab.alarms == [] and lab.locks._holders == {}


async def test_a_new_plate_waits_until_the_one_before_is_gone(tmp_path, monkeypatch):
    lab = await lab_with_standins(monkeypatch, tmp_path, {})

    async def bring(to):
        await lab.move(await lab.stacker.next(), to)
    await soon(lab.together(bring("sealer"), bring("capper"), bring("tecan")))
    assert {lab.where(f"N{k}") for k in (1, 2, 3)} == {"sealer", "capper", "tecan"}
    await soon(lab.stacker.next())
    with pytest.raises(PlaceError, match="N4 is at stacker. Nobody else is at work"):
        await soon(lab.stacker.next())


async def test_freezer_and_robot_wait_until_their_place_is_empty(tmp_path, monkeypatch):
    plates = {"P1": "freezer", "P2": "freezer.slot1", "P3": "robot.out", "P4": "robot.deck1"}
    lab = await lab_with_standins(monkeypatch, tmp_path, plates)
    for call, words in ((lab.freezer.fetch, "P1 is at freezer"), (lab.robot.put_out, "P3 is at robot.out")):
        with pytest.raises(PlaceError, match=words):
            await soon(call({"P1": "P2", "P3": "P4"}[words[:2]]))
    await soon(lab.together(lab.freezer.fetch("P2"), lab.robot.put_out("P4"), lab.move("P1", "tecan"), lab.move("P3", "sealer")))
    assert [lab.where(plate) for plate in plates] == ["tecan", "freezer", "sealer", "robot.out"]


async def test_the_steps_of_pipette_cannot_wait_for_the_lab(tmp_path, monkeypatch):
    """The robot is busy until its steps end, so they would wait for themselves."""
    lab = await lab_with_standins(monkeypatch, tmp_path, {"P1": "robot.in", "P2": "tecan"})
    for call in (lambda: lab.move("P2", "robot.in"), lambda: lab.move("P2", "sealer"), lambda: lab.sleep(60),
                 lambda: lab.robot.take_in("P1"), lambda: asyncio.gather(lab.robot.take_in("P1"))):
        async def steps(robot):
            await call()
        with pytest.raises(PlaceError, match="busy with the steps of `pipette`"):
            await soon(lab.robot.pipette(steps))
    assert (lab.where("P1"), lab.where("P2")) == ("robot.in", "tecan") and lab.truth.calls == []
    await soon(lab.move("P2", "sealer"))


# ---- errors

@pytest.mark.parametrize("answer", ["nothing there", "the command failed"])
async def test_a_failed_call_leaves_two_possible_places(tmp_path, monkeypatch, answer):
    lab = await lab_with_standins(monkeypatch, tmp_path, {"P1": "freezer", "P2": "sealer"})
    lab.truth.fail_at["freezer.carry"] = answer
    with pytest.raises(StandInError, match=f'freezer, storing P1, answered "{answer}"'):
        await soon(lab.freezer.store("P1"))
    assert lab.where("P1") == "uncertain: freezer or freezer.slot1"
    assert len(lab.alarms) == 1 and "P1" in lab.alarms[0] and answer in lab.alarms[0]
    for act in (lambda: lab.move("P2", "freezer"), lambda: lab.freezer.store("P1")):
        with pytest.raises(PlaceError, match="freezer is blocked, P1 may be there"):
            await soon(act())


async def test_a_new_plate_that_did_not_come(tmp_path, monkeypatch):
    lab = await lab_with_standins(monkeypatch, tmp_path, {})
    lab.truth.fail_at["stacker.carry"] = "crash"
    with pytest.raises(StandInError, match="crash"):
        await soon(lab.stacker.next())
    assert lab.where("N1") == "uncertain: stacker.stack1 or stacker"


async def test_a_picture_that_has_begun_is_finished_when_another_plate_fails(tmp_path, monkeypatch):
    lab = await lab_with_standins(monkeypatch, tmp_path, {"P1": "camera_reader"})

    async def fails():
        while lab.where("P1") == "camera_reader":
            await asyncio.sleep(0)
        raise KeyError("a mistake in the experiment")
    with pytest.raises(KeyError):
        await soon(lab.together(lab.camera_reader.picture("P1"), fails()))
    assert lab.where("P1") == "camera_reader" == lab.truth.place["P1"] and lab.alarms == []


# ---- room F: the robot's own gripper serves the camera reader

async def test_to_the_camera_reader_and_away_in_room_f(tmp_path, monkeypatch):
    lab = await lab_with_standins(monkeypatch, tmp_path, {"P1": "incubator"}, room="f")
    begun = asyncio.ensure_future(soon(lab.move("P1", "camera_reader")))
    while not lab.truth.calls:
        await asyncio.sleep(0)
    assert {"incubator", "robot.in", "robot", "camera_reader"} <= set(lab.locks._holders), "all reserved at the start"
    await begun
    await soon(lab.move("P1", "tecan"))
    placed = [line["at"] for line in lab.lines if line["kind"] == "placed" and not line["at"].startswith("turn.")]
    assert placed == ["incubator", "robot.in", "camera_reader", "robot.in", "tecan"]
    planned = [step for step in kinds(lab, "P1") if step[0] == "planned"]
    assert ("planned", "robot.in", "camera_reader") in planned and ("planned", "camera_reader", "robot.in") in planned
    assert lab.locks._holders == {}


async def test_between_the_nest_and_the_camera_reader_the_arm_does_nothing(tmp_path, monkeypatch):
    lab = await lab_with_standins(monkeypatch, tmp_path, {"P1": "robot.in"}, room="f")
    await soon(lab.move("P1", "camera_reader"))
    await soon(lab.camera_reader.picture("P1"))
    await soon(lab.move("P1", "robot.out"))
    assert lab.where("P1") == "robot.in" and not [call for call in lab.truth.calls if call.startswith("arm")]


async def test_a_carry_that_fails_in_room_f(tmp_path, monkeypatch):
    lab = await lab_with_standins(monkeypatch, tmp_path, {"P1": "robot.in", "P2": "tecan"}, room="f")
    lab.truth.fail_at["robot.carry"] = "nothing there"
    with pytest.raises(StandInError, match="robot, carrying P1"):
        await soon(lab.move("P1", "camera_reader"))
    assert lab.where("P1") == "uncertain: robot.in or camera_reader" and len(lab.alarms) == 1
    await soon(lab.move("P2", "sealer"))            # the arm had nothing to do with it


async def through_robot_and_camera_reader(lab, plate):
    async def steps(robot):
        await asyncio.sleep(0)
    await lab.move(plate, "robot.in")
    await lab.robot.take_in(plate)
    await lab.robot.pipette(steps)
    await lab.robot.put_out(plate)
    await lab.move(plate, "camera_reader")
    await lab.camera_reader.picture(plate)
    await lab.move(plate, "incubator")


async def through_freezer_and_tecan(lab, plate):
    await lab.freezer.fetch(plate)
    await lab.move(plate, "tecan")
    await lab.tecan.measure(plate)
    await lab.move(plate, "incubator")


@pytest.mark.parametrize("room, first", [("g", ["P1", "P2", "P3"]), ("f", ["P1"])])
@pytest.mark.parametrize("seed", range(10))
async def test_many_plates_at_once(tmp_path, monkeypatch, room, first, seed):
    plates = {plate: "incubator" for plate in first} | {"P4": "freezer.slot1", "P5": "freezer.slot7"}
    lab = await lab_with_standins(monkeypatch, tmp_path, plates, room, seed)
    await soon(lab.together(*(through_robot_and_camera_reader(lab, plate) for plate in first),
                            through_freezer_and_tecan(lab, "P4"), through_freezer_and_tecan(lab, "P5")))
    assert {lab.where(plate).split(".")[0] for plate in plates} == {"incubator"}
    assert lab.truth.place == {plate: lab.where(plate) for plate in plates}
    assert lab.locks._holders == {} and lab.alarms == []


async def test_room_f_has_one_way_to_the_camera_reader_for_both_directions(tmp_path, monkeypatch):
    """P1 is photographed, P2 already waits in the nest: neither can go on. The run says so and does not stand still."""
    lab = await lab_with_standins(monkeypatch, tmp_path, {"P1": "camera_reader", "P2": "robot.in"}, room="f")
    with pytest.raises(PlaceError, match="P2 is at robot.in|P1 is at camera_reader"):
        await soon(lab.together(lab.move("P1", "incubator"), lab.move("P2", "camera_reader")))
    assert (lab.where("P1"), lab.where("P2")) == ("camera_reader", "robot.in") and lab.truth.calls == []
