"""The machines of the lab that is simulated inside PyLabRobot: their times, their limits and the door."""

import asyncio

import pytest

from src.cell.control.arm import EmptyGrip
from src.cell.control.simulated import RAIL_LIMITS, Z_LIMITS
from src.cell.mocks import pf400
from tests_cell.simulated_bench import simulated        # noqa: F401 (a fixture)


async def test_behind_the_shut_door_the_arm_finds_nothing(simulated):
    async def experiment(lab, tree):
        bucket = lab.room.spot("centrifuge.bucket1")
        watch, lab.arm.watch = lab.arm.watch, None      # it would stop the arm in front of the door: see test_collisions_lab.py
        with pytest.raises(EmptyGrip):
            await lab.arm.pick("P1", bucket, "short")
        lab.arm.watch = watch
        assert tree.where("P1") == "centrifuge.bucket1"
        await lab.move("P1", "sealer")
    await simulated("g", {"P1": "centrifuge.bucket1"}, experiment)


async def test_work_takes_the_same_lab_time_as_with_the_mocks(simulated):
    async def experiment(lab, tree):
        async def seconds(call):
            start = await lab.clock.now()
            await call
            return await lab.clock.now() - start
        centrifuge = lab.machines["centrifuge"]
        assert centrifuge.state()["door"] == "closed" and await lab.incubator.read_error() is None
        await lab.incubator.clear_error()
        assert await seconds(lab.incubator.fetch("P1")) == pytest.approx(12, abs=1)       # published: cytomat.md
        assert await seconds(centrifuge.present(1)) == pytest.approx(4, abs=1)
        # 300 g are 1495 rpm; 32.5 rpm/s up and 16.25 down at 50 %; half a second for the door
        assert await seconds(centrifuge.spin(300, 60)) == pytest.approx(0.5 + 46 + 60 + 92, abs=1.5)
        for wrong in ((99999, 60), (0, 60), (300, 0)):
            with pytest.raises(ValueError, match="must be"):
                await centrifuge.spin(*wrong)
        await centrifuge.present(2)
        with pytest.raises(ValueError):
            await centrifuge.spin(99999, 60)
        assert (tree.at_door, centrifuge.state()["door"]) == ("centrifuge.bucket2", "open"), "refused numbers move nothing"

        moving = asyncio.create_task(lab.move("P2", "sealer"))
        seen = []
        while not moving.done():
            seen.append((await lab.arm.joints())["rail"])
            await asyncio.sleep(0.002)
        await moving
        ends = {round(way.rail) for place in ("tecan", "sealer") for ways in lab.room.spot(place).grips.values() for way in ways}
        assert {round(rail) for rail in seen} - ends - {0}, "the page sees the arm also in the middle of a move"
    await simulated("g", {"P1": "incubator", "P2": "tecan"}, experiment)


def test_the_simulated_arm_has_the_limits_of_the_mock():
    assert (pf400.LOWEST[pf400.RAIL], pf400.HIGHEST[pf400.RAIL]) == tuple(RAIL_LIMITS)
    assert (pf400.LOWEST[pf400.Z], pf400.HIGHEST[pf400.Z]) == tuple(Z_LIMITS)
