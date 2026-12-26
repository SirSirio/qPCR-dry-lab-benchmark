"""IncubatorControl and the clock: how long a move takes, a pause in the middle, and our own time limit."""

import asyncio
import time
import types

import pylabrobot.legacy.storage.cytomat.cytomat as driver_module
import pytest

from cytomat_bench import IN_SLOTS, SLOTS, assert_agree, bench
from src.cell.clock.client import Clock
from src.cell.control.incubator import IncubatorControl
from src.cell.control.limits import TooSlow


async def test_a_move_costs_the_program_only_a_little_more_than_12_seconds(start_module):
    async with bench(start_module, plates=IN_SLOTS) as lab:
        control = IncubatorControl("incubator", lab.address, lab.clock)
        await control.start(SLOTS)
        await lab.clock.set_speed(10)
        for move in (control.fetch, control.store):
            begin = await lab.clock.now()
            await move("P1")
            assert 12 <= await lab.clock.now() - begin < 16, "the driver asks every 0.1 real seconds"
        await control.stop()


async def test_a_question_during_a_move_waits_for_the_line(start_module):
    async with bench(start_module, plates=IN_SLOTS) as lab:
        control = IncubatorControl("incubator", lab.address, lab.clock)
        await control.start(SLOTS)
        _, climate = await asyncio.gather(control.fetch("P1"), control.climate())
        assert climate["temperature"] == 37
        await control.stop()


@pytest.fixture
def impatient_driver(monkeypatch):
    """The driver's own clock runs 1000 times too fast: its limit of 60 real seconds is over after 0.06 s."""
    begin = time.time()
    monkeypatch.setattr(driver_module, "time", types.SimpleNamespace(time=lambda: begin + 1000 * (time.time() - begin)))


async def test_a_long_pause_does_not_break_a_healthy_move(start_module, impatient_driver):
    async with bench(start_module, plates=IN_SLOTS) as lab:
        control = IncubatorControl("incubator", lab.address, lab.clock)
        await lab.clock.pause()
        for work in (lambda: control.start(SLOTS), lambda: control.fetch("P3"), lambda: control.store("P3")):
            task = asyncio.create_task(work())
            await asyncio.wait({task}, timeout=0.5)     # by the driver's clock more than 8 minutes
            assert not task.done()
            await lab.clock.resume()
            await task
            await lab.clock.pause()
            if control.slots():
                await assert_agree(lab, control)
        with pytest.raises(TimeoutError, match="did not complete task in time"):    # what the driver alone does
            await control.incubator.fetch_plate_to_loading_tray("P3")
        await control.stop()


async def test_our_own_limit_is_in_lab_time(start_module, monkeypatch):
    """A machine that stays busy for ever: the program hears it after the limit, not after 60 real seconds."""
    monkeypatch.setattr("src.cell.control.incubator.LIMIT", 100)        # half a real second

    async def serve(reader, writer):
        try:
            while True:
                line = await reader.readuntil(b"\r")
                writer.write(b"bs 01\r" if line == b"ch:bs\r" else b"ok 01\r")
        except (asyncio.IncompleteReadError, OSError):
            writer.close()

    server = await asyncio.start_server(serve, "127.0.0.1", 0)
    clock = await Clock.connect(start_module("src.cell.clock.server", "--speed", "200")[1], "test")
    await clock.resume()
    other_machine = asyncio.create_task(clock.work(100_000))      # while a machine works, lab time runs at the chosen speed
    control = IncubatorControl("incubator", f"socket://127.0.0.1:{server.sockets[0].getsockname()[1]}", clock)
    with pytest.raises(TooSlow, match="incubator"):
        await control.start({})
    assert "took longer" in control.state()["state"]
    other_machine.cancel()
    await clock.close()
    server.close()
