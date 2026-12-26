"""For the tests of the incubator: clock, world and the incubator's mock, each in its own process."""

import asyncio
import contextlib
import warnings

from pylabrobot.legacy.storage import Incubator
from pylabrobot.legacy.storage.cytomat.cytomat import CytomatBackend
from pylabrobot.legacy.storage.cytomat.racks import cytomat_c2_tower_shaker_23mm_16
from pylabrobot.resources import Coordinate

from src.cell.clock.client import Clock
from src.cell.control.plr import install_serial_seam
from src.cell.world.client import WorldClient


@contextlib.asynccontextmanager
async def bench(start_module, name: str = "incubator", plates: dict | None = None, speed: float = 200):
    """A running lab with one incubator: an object with .clock, .world, .process, .port and .address."""
    _, clock_port = start_module("src.cell.clock.server", "--speed", str(speed))
    _, world_port = start_module("src.cell.world.server", secret={"token": "secret", "room": "g"})
    process, port = start_module("src.cell.mocks.cytomat", "--name", name,
                                 secret={"clock_port": clock_port, "world_port": world_port, "token": "secret"})
    clock = await Clock.connect(clock_port, "test")
    world = await WorldClient.connect(world_port, "secret")
    for plate, place in (plates or {}).items():
        await world.put(plate, place)
    await clock.resume()
    here = Bench()
    here.clock, here.world, here.process, here.port = clock, world, process, port
    here.address = f"socket://127.0.0.1:{port}"
    try:
        yield here
    finally:
        await world.close()
        await clock.close()


class Bench:
    pass


@contextlib.asynccontextmanager
async def driver(address, setup=True):
    """PyLabRobot's own incubator, with two towers of 16."""
    install_serial_seam()
    racks = [cytomat_c2_tower_shaker_23mm_16(f"tower{k}") for k in (1, 2)]
    incubator = Incubator(CytomatBackend("C2C_450_LIN", address), "machine", 572, 511, 905, racks, Coordinate(0, 0, 0))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if setup:
            await incubator.setup()
        else:
            await incubator.backend.connect()
            await incubator.backend.set_racks(racks)
    try:
        yield incubator
    finally:
        await incubator.backend.stop()


class Line:
    """The bare line: what PyLabRobot would send and read, without PyLabRobot."""

    @classmethod
    async def open(cls, port):
        line = cls()
        line.reader, line.writer = await asyncio.open_connection("127.0.0.1", port)
        return line

    async def ask(self, text):
        self.writer.write(text.encode() + b"\r")
        return (await asyncio.wait_for(self.reader.readuntil(b"\r"), 2)).decode().rstrip("\r")

    async def until_done(self):
        while int((status := await self.ask("ch:bs"))[3:], 16) & 1:
            await asyncio.sleep(0.005)
        return status

    async def do(self, text):
        assert await self.ask(text) == "ok 01"
        return await self.until_done()


SLOTS = {1: "P1", 16: "P2", 17: "P3", 32: "P4"}
IN_SLOTS = {plate: f"incubator.slot{slot}" for slot, plate in SLOTS.items()}


async def assert_agree(lab, control):
    """PyLabRobot's list of plates and the hidden world tell the same."""
    truth = {plate: entry["place"] for plate, entry in (await lab.world.plates()).items()}
    assert {f"incubator.slot{slot}": plate for plate, slot in control.slots().items()} == {
        place: plate for plate, place in truth.items() if ".slot" in place}
    on_tray = control.incubator.loading_tray.resource
    assert (on_tray.name if on_tray else None) == next((p for p, place in truth.items() if place == "incubator"), None)
