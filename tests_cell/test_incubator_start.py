"""IncubatorControl: what it checks before it lets the machine move."""

import pytest
from pylabrobot.resources import ResourceNotFoundError

from cytomat_bench import IN_SLOTS, SLOTS, bench
from src.cell.control.incubator import IncubatorControl, ShovelNotEmpty


async def test_mistakes_are_named_before_anything_moves(start_module):
    async with bench(start_module, plates=IN_SLOTS) as lab:
        control = IncubatorControl("incubator", lab.address, lab.clock)
        with pytest.raises(RuntimeError, match="start"):
            await control.fetch("P1")
        with pytest.raises(ValueError, match="slot 33"):
            await control.start({33: "P1"})
        with pytest.raises(ValueError, match="P1"):
            await control.start({1: "P1", 2: "P1"})
        await control.start(SLOTS)
        with pytest.raises(ResourceNotFoundError, match="P9"):
            await control.fetch("P9")
        with pytest.raises(ValueError, match="P1 .*slot 1"):
            await control.store("P1")
        assert all(act["act"] == "put" for act in await lab.world.journal())
        await control.stop()


async def test_a_second_start_does_not_initialise_again(start_module, tmp_path):
    async with bench(start_module, plates=IN_SLOTS) as lab:
        first = IncubatorControl("incubator", lab.address, lab.clock)
        await first.start(SLOTS)
        await first.fetch("P2")
        await first.start({1: "P1", 17: "P3", 32: "P4"})        # the same object again
        await first.stop()
        second = IncubatorControl("incubator", lab.address, lab.clock)
        await second.start({1: "P1", 17: "P3", 32: "P4"})       # a new program
        await second.store("P2")
        assert await lab.world.where("P2") == "incubator.slot2"
        await second.stop()
        log = "".join(path.read_text() for path in tmp_path.glob("*cytomat.log"))
        assert log.count('"ll:in"') == log.count('"ll:vi"') == 1


async def test_never_initialised_with_a_plate_on_the_shovel(start_module):
    async with bench(start_module, plates={"P1": "incubator.shovel"}) as lab:
        control = IncubatorControl("incubator", lab.address, lab.clock)
        with pytest.raises(ShovelNotEmpty, match="incubator"):
            await control.start({})
        assert await lab.world.where("P1") == "incubator.shovel"
        assert not any("ll:in" in line for line in control.state()["last_messages"])
