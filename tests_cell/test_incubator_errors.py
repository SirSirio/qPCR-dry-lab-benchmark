"""IncubatorControl after an error of the machine: nothing moves until a person has read and cleared it."""

import asyncio

import pytest
from pylabrobot.legacy.storage.cytomat.errors import CytomatBusyError, CytomatNoMtpLoadedOnHandlerShovelError

from cytomat_bench import Line, bench
from src.cell.control.incubator import ErrorNotCleared, IncubatorControl

WORDS = "MTP not loaded on handler shovel"          # the driver's text for error 02
FIRST = f"error while fetching LOST: {WORDS}"
BELIEVED = {1: "P1", 5: "LOST"}                     # but slot 5 is empty


async def after_the_first_error(lab) -> IncubatorControl:
    control = IncubatorControl("incubator", lab.address, lab.clock)
    await control.start(BELIEVED)
    with pytest.raises(CytomatNoMtpLoadedOnHandlerShovelError):
        await control.fetch("LOST")
    assert control.state()["state"] == FIRST
    return control


def sent(tmp_path) -> str:
    """All orders that the machine got; questions are not in its log."""
    return "".join(path.read_text() for path in tmp_path.glob("*cytomat.log"))


async def test_an_old_error_is_not_blamed_on_the_next_plate(start_module, tmp_path):
    async with bench(start_module, plates={"P1": "incubator.slot1"}) as lab:
        control = await after_the_first_error(lab)
        with pytest.raises(ErrorNotCleared, match=f"02: {WORDS}"):
            await control.fetch("P1")
        assert await lab.world.where("P1") == "incubator.slot1" and control.slot_of("P1") == 1
        await lab.world.put("NEW", "incubator")
        with pytest.raises(ErrorNotCleared, match="clear_error"):
            await control.store("NEW")
        assert await lab.world.where("NEW") == "incubator" and control.slot_of("NEW") is None
        assert control.state()["state"] == FIRST
        assert "mv:st 0001" not in sent(tmp_path) and "mv:ts" not in sent(tmp_path)

        assert await control.read_error() == f"02: {WORDS}"
        await control.clear_error()
        assert await control.read_error() is None
        assert control.state()["state"] == "error cleared"
        await control.store("NEW")
        await control.fetch("P1")
        assert await lab.world.where("NEW") == "incubator.slot2" and await lab.world.where("P1") == "incubator"
        assert control.slots() == {"NEW": 2, "LOST": 5} and control.state()["state"] == "ready"
        await control.stop()


async def test_start_keeps_the_line_so_that_the_error_can_be_cleared(start_module, tmp_path):
    async with bench(start_module, plates={"P1": "incubator.slot1"}) as lab:
        first = await after_the_first_error(lab)
        with pytest.raises(ErrorNotCleared, match=f"02: {WORDS}.*clear_error"):
            await first.start(BELIEVED)
        assert first.state()["state"] == FIRST, "the same object still knows which plate it was"
        await first.stop()

        second = IncubatorControl("incubator", lab.address, lab.clock)
        with pytest.raises(RuntimeError, match="not connected"):
            await second.read_error()
        with pytest.raises(ErrorNotCleared):
            await second.start(BELIEVED)
        assert WORDS in second.state()["state"]
        assert await second.read_error() == f"02: {WORDS}", "nothing was cleared by itself"
        assert "rs:be" not in sent(tmp_path)
        await second.clear_error()
        with pytest.raises(RuntimeError, match="start"):        # it does not know yet if the machine is initialised
            await second.fetch("P1")
        await second.start(BELIEVED)
        await second.fetch("P1")
        assert await lab.world.where("P1") == "incubator"
        await second.stop()
        assert sent(tmp_path).count('"ll:in"') == sent(tmp_path).count('"rs:be"') == 1


async def test_a_busy_machine_gets_no_order_and_start_waits_for_it(start_module, tmp_path):
    async with bench(start_module, plates={"P1": "incubator.slot1"}) as lab:
        control = IncubatorControl("incubator", lab.address, lab.clock)
        await control.start(BELIEVED)
        await lab.clock.set_speed(20)
        other = await Line.open(lab.port)
        assert await other.ask("mv:st 0005") == "ok 01"         # it will end with error 02
        with pytest.raises(CytomatBusyError, match="busy"):
            await control.fetch("P1")
        with pytest.raises(ErrorNotCleared, match="02"):
            await control.start(BELIEVED)
        assert '"end"' in sent(tmp_path).splitlines()[-1]
        assert "mv:st 0001" not in sent(tmp_path)
        other.writer.close()
        await control.stop()


async def test_the_first_error_stays_when_the_line_dies_after_it(start_module):
    async with bench(start_module) as lab:
        control = await after_the_first_error(lab)
        lab.process.kill()
        lab.process.wait()
        with pytest.raises(Exception) as second:
            await control.fetch("P1")
        assert WORDS not in str(second.value)
        assert control.state()["state"] == FIRST
        await control.stop()


async def test_a_dead_line_is_noticed_by_the_climate_too(start_module):
    async with bench(start_module) as lab:
        control = IncubatorControl("incubator", lab.address, lab.clock)
        await control.start({})
        lab.process.kill()
        lab.process.wait()
        with pytest.raises(Exception):
            await control.climate()
        assert control.state()["state"].startswith("error while reading the climate: ")
        await control.stop()


@pytest.mark.parametrize("cancelled", [False, True])
async def test_stop_in_the_middle_of_a_fetch(start_module, cancelled):
    """Who waits for the fetch hears why it ended. Only somebody who was cancelled gets a cancellation."""
    async with bench(start_module, plates={"P1": "incubator.slot1"}) as lab:
        control = IncubatorControl("incubator", lab.address, lab.clock)
        await control.start({1: "P1"})
        await lab.clock.pause()
        fetch = asyncio.create_task(control.fetch("P1"))
        while not any("mv:st" in line for line in control.state()["last_messages"]):
            await asyncio.sleep(0.005)
        if cancelled:
            fetch.cancel()
        await control.stop()
        with pytest.raises(asyncio.CancelledError if cancelled else ConnectionError) as error:
            await asyncio.wait_for(asyncio.shield(fetch), 10)
        assert cancelled or "stopped while fetching P1" in str(error.value)
        assert control.state()["state"] == "not connected"
