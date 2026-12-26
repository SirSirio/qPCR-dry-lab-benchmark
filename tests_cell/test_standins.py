"""What the stand-ins refuse, what they answer, and who waits for whom. With the real clock, world and process."""

import asyncio
import json

import pytest

from src.cell.control import standins as control
from src.cell.control.standins import StandInError, WrongPlace
from src.cell.net import JsonClient
from src.cell.world.model import inner_places
from tests_cell.conftest import ROOT
from tests_cell.standins_bench import LIMIT, TIMES, standins_bench


async def test_a_plate_that_is_somewhere_else_is_refused_before_anything_moves(start_module, tmp_path):
    plates = {"P1": "rescue", "P2": "robot.deck2", "P3": "robot.deck4"}
    async with standins_bench(start_module, tmp_path, "g", plates) as bench:
        s = bench.lab
        before = await bench.world.journal()
        for call, place in ((s.camera_reader.picture, "camera_reader"), (s.tecan.measure, "tecan"), (s.sealer.seal, "sealer"),
                            (s.capper.open, "capper"), (s.capper.close, "capper"), (s.freezer.store, "freezer"),
                            (s.freezer.fetch, "slot of the freezer"), (s.robot.take_in, "robot.in"),
                            (s.robot.put_out, "robot's deck")):
            with pytest.raises(WrongPlace, match=rf"P1.*{place}.*rescue"):
                await call("P1")
        with pytest.raises(WrongPlace, match="no plate.*robot.in"):
            await s.robot.take_in()
        with pytest.raises(WrongPlace, match="P2, P3"):         # two on the deck: which one?
            await s.robot.put_out()
        assert await bench.world.journal() == before
        assert s.robot.state()["last_messages"] == []


async def test_what_the_machine_answers_is_told_word_for_word(start_module, tmp_path):
    async with standins_bench(start_module, tmp_path, "g", {"P1": "tecan", "P3": "freezer", "P4": "freezer.slot1"}) as bench:
        lab = bench.lab
        await lab.freezer.store("P3")               # slot 1 is full
        assert lab.where("P3") == "freezer.slot2"
        await bench.world.transfer("test", "tecan", "rescue")       # the program does not know this
        with pytest.raises(StandInError, match='tecan, measuring P1, answered "nothing there"'):
            await lab.tecan.measure("P1")
        assert lab.tecan.state()["state"] == "failed: measuring P1"
        assert lab.where("P1") == "uncertain: tecan or tecan.inside"

        await bench.world.put("SECRET", "stacker")
        with pytest.raises(StandInError, match='stacker, bringing N1, answered "crash"') as error:
            await lab.stacker.next()
        assert "SECRET" not in str(error.value) + str(await lab.state())


async def test_an_answer_does_not_tell_where_an_unknown_plate_is(start_module, tmp_path):
    async with standins_bench(start_module, tmp_path, "g", {}) as bench:
        await bench.world.put("N1", "turn.left")
        with pytest.raises(StandInError) as error:
            await bench.lab.stacker.next()
        assert "turn.left" not in str(error.value) + str(await bench.lab.state())
        assert await bench.lab.stacker.next() == "N2"


async def test_names_of_new_plates_are_never_used_twice(start_module, tmp_path):
    async with standins_bench(start_module, tmp_path, "g", {"N1": "rescue", "N3": "turn.left"}) as bench:
        names = []
        for _ in range(3):
            names.append(await bench.do(bench.lab.stacker.next()))
            await bench.move(names[-1], "waste")
        assert names == ["N2", "N4", "N5"]


async def test_two_machines_at_once_and_one_machine_twice(start_module, tmp_path):
    async with standins_bench(start_module, tmp_path, "g", {"P1": "camera_reader", "P2": "tecan", "P3": "sealer"}) as bench:
        s = bench.lab
        await s.together(s.camera_reader.picture("P1"), s.tecan.measure("P2"), s.sealer.seal("P3"), s.sealer.seal("P3"))
        camera, tecan, sealer = [[t for t, _, _ in await bench.acts(name)] for name in ("camera_reader", "tecan", "sealer")]
        every = camera + tecan + sealer
        assert max(every) - min(every) == pytest.approx(TIMES["camera_reader"]["picture"], rel=0.02)
        assert camera[0] < tecan[0] < tecan[1] < camera[1]
        first_in, first_out, second_in, second_out = sealer
        assert first_out <= second_in, "the second call waits"
        assert min(first_out - first_in, second_out - second_in) >= TIMES["sealer"]["seal"]


async def test_the_process_says_stand_in_in_every_answer(start_module, tmp_path):
    async with standins_bench(start_module, tmp_path, "g", {"P1": "tecan", "P2": "rescue"}) as bench:
        connection = await JsonClient.connect(bench.port)
        carry = {"op": "carry", "machine": "tecan", "src": "tecan", "dst": "tecan.inside", "seconds": 5}
        questions = {"done": carry, "nothing there": {**carry, "src": "sealer"}, "crash": {**carry, "src": "rescue"}}
        answers = [await asyncio.wait_for(connection.call(**question), LIMIT) for question in questions.values()]
        assert [answer["result"] for answer in answers] == list(questions)
        for mistake in ({**carry, "src": "the moon"}, {"op": "dance", "machine": "tecan"}):
            answers.append(await asyncio.wait_for(connection.call(**mistake), LIMIT))
            assert answers[-1]["result"] == "the command failed"
        assert all(answer["stand_in"] is True for answer in answers)
        await connection.close()


def test_the_control_side_and_the_world_count_the_same_inner_places():
    places = inner_places()
    assert control.FREEZER_SLOTS == [place for place in places if place.startswith("freezer.slot")]
    assert control.DECK == [place for place in places if place.startswith("robot.deck")]


def test_every_time_has_a_value_and_says_where_it_comes_from():
    table = json.loads((ROOT / "src/cell/control/standins.json").read_text(encoding="utf-8"))
    table.pop("note")
    assert set(table) == set(TIMES)
    for jobs in table.values():
        for entry in jobs.values():
            assert set(entry) == {"value", "label"} and entry["value"] > 0
            assert entry["label"].startswith(("published: ", "estimate: "))
