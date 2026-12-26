"""The MicroSpin's mock on a bench of its own: shared by test_microspin.py and test_microspin_door.py."""

import asyncio
import json
import types

import pytest
from pylabrobot.legacy.centrifuge import MicroSpin

from src.cell.clock.client import Clock
from src.cell.world.client import WorldClient

LIMIT = 15      # real seconds; only a mistake ever needs this long
DAY = 24 * 3600


@pytest.fixture
async def bench(start_module, tmp_path):
    """The clock at speed 200 (paused), the world of room G, the mock, and `driver()` for one more connection."""
    _, clock_port = start_module("src.cell.clock.server", "--speed", "200")
    _, world_port = start_module("src.cell.world.server", secret={"token": "secret", "room": "g"})
    _, port = start_module("src.cell.mocks.microspin",
                           secret={"clock_port": clock_port, "world_port": world_port, "token": "secret"})
    drivers = []

    async def driver():
        drivers.append(MicroSpin("centrifuge", host="127.0.0.1", port=port))
        await drivers[-1].setup()
        return drivers[-1]

    def log(event=None):
        """The mock's private log, or only the lab times of one event."""
        text = next(tmp_path.glob("*microspin.log")).read_text()
        lines = [json.loads(line) for line in text.split("\n")[:-1] if line.startswith("{")]   # not a traceback
        return lines if event is None else [line["t"] for line in lines if line["event"] == event]

    clock = await Clock.connect(clock_port, "test")
    world = await WorldClient.connect(world_port, "secret")
    yield types.SimpleNamespace(clock=clock, world=world, driver=driver, log=log, port=port)
    for one in drivers:
        await asyncio.wait_for(one.stop(), LIMIT)
    await clock.close()
    await world.close()


@pytest.fixture
async def homed(bench):
    """The same, running, with one driver that has homed the machine."""
    await bench.clock.resume()
    bench.cf = await bench.driver()
    await bench.cf.backend.home()
    return bench


async def until(bench, event):
    """Wait until the mock has written this event."""
    async def look():
        while not bench.log(event):
            await asyncio.sleep(0.005)
    await asyncio.wait_for(look(), LIMIT)
