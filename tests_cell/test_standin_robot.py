"""The pipetting robot's stand-in: real PyLabRobot calls, printed only, in lab time."""

import asyncio

import pytest

from src.cell.control.places import PlaceError
from src.cell.control.standins import WrongPlace
from tests_cell.standins_bench import LIMIT, TIMES, standins_bench

ROWS = "ABCDEFGH"


def fill(plate: str, columns: int):
    """Medium into the first columns of a plate, with new tips for each."""
    async def steps(robot):
        deck = robot.deck
        tips, trough, wells = deck.get_resource("tips1"), deck.get_resource("trough"), deck.get_resource(plate)
        for column in range(1, columns + 1):
            eight = [f"{row}{column}" for row in ROWS]
            await robot.pick_up_tips(tips[eight])
            await robot.aspirate([trough] * 8, vols=[100] * 8)
            await robot.dispense(wells[eight], vols=[100] * 8)
            await robot.discard_tips()
    return steps


async def test_pipetting_takes_the_published_time_and_prints_nothing(start_module, tmp_path, capsys):
    async with standins_bench(start_module, tmp_path, "f", {"P1": "robot.in"}) as bench:
        robot = bench.lab.robot
        await bench.do(robot.take_in("P1"))
        whole = TIMES["robot"]["pipette_96_wells"]
        for columns in (12, 3):
            begin = await bench.lab.clock.now()
            await bench.do(robot.pipette(fill("P1", columns)))
            assert await bench.lab.clock.now() - begin == pytest.approx(whole * columns / 12, rel=0.02)
        state = robot.state()
        assert (state["state"], state["stand_in"]) == ("ready", True)
        assert any("trash" in line for line in state["last_messages"]), "the robot's own printing"
        assert capsys.readouterr().out == ""


async def test_the_deck_shows_the_plates_that_are_there_now(start_module, tmp_path):
    async with standins_bench(start_module, tmp_path, "g", {"P1": "robot.deck2", "P2": "robot.in"}) as bench:
        robot, seen = bench.lab.robot, []

        async def look(lh):
            print("my own words")
            seen.append({name: lh.deck.has_resource(name) for name in ("P1", "P2", "tips5", "trough")})

        await bench.do(robot.pipette(look))
        await bench.do(robot.take_in())
        assert bench.lab.where("P2") == "robot.deck1"
        await bench.do(robot.put_out("P1"))
        await bench.do(robot.pipette(look))
        await bench.same_story()
        always = {"tips5": True, "trough": True}
        assert seen == [{"P1": True, "P2": False, **always}, {"P1": False, "P2": True, **always}]


async def test_an_own_print_is_not_swallowed(start_module, tmp_path, capsys):
    async with standins_bench(start_module, tmp_path, "g", {"P1": "robot.deck1"}) as bench:
        async def steps(lh):
            print("column 1")
            await fill("P1", 1)(lh)
        await bench.do(bench.lab.robot.pipette(steps))
        assert capsys.readouterr().out == "column 1\n"


async def test_a_mistake_in_the_steps_reaches_the_experiment(start_module, tmp_path):
    async with standins_bench(start_module, tmp_path, "g", {"P1": "robot.deck1", "P2": "robot.deck2"}) as bench:
        robot = bench.lab.robot

        async def moves_a_plate(lh):
            await lh.move_plate(lh.deck.get_resource("P1"), lh.deck.get_resource("plates")[4])

        async def calls_the_robot(lh):
            await robot.put_out("P1")

        with pytest.raises(NotImplementedError, match="put_out"):
            await asyncio.wait_for(robot.pipette(moves_a_plate), LIMIT)
        with pytest.raises(PlaceError, match="busy with the steps"):
            await asyncio.wait_for(robot.pipette(calls_the_robot), LIMIT)
        assert robot.state()["state"] == "failed: pipetting"
        with pytest.raises(Exception, match="P9"):
            await asyncio.wait_for(robot.pipette(fill("P9", 1)), LIMIT)
        await bench.do(robot.pipette(fill("P1", 1)))
        assert robot.state()["state"] == "ready"


async def test_a_full_deck(start_module, tmp_path):
    plates = {f"P{k}": f"robot.deck{k}" for k in range(1, 6)}
    async with standins_bench(start_module, tmp_path, "g", {**plates, "P6": "robot.in"}) as bench:
        with pytest.raises(WrongPlace, match="P6.*robot.*P1, P2, P3, P4, P5"):
            await bench.lab.robot.take_in()
