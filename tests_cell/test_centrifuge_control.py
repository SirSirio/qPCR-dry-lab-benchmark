"""The control class for the centrifuge: against the mock, and against a machine that stops answering."""

import asyncio
import types

import pytest
from pylabrobot.legacy.centrifuge.highres.microspin_backend import MicroSpinError

from src.cell.clock.client import Clock
from src.cell.control.centrifuge import CentrifugeControl
from src.cell.control.limits import TooSlow

LIMIT = 15      # real seconds; only a mistake ever needs this long


@pytest.fixture
async def bench(start_module):
    """A running clock at speed 200, and `control(**settings)` for the real mock."""
    _, clock_port = start_module("src.cell.clock.server", "--speed", "200")
    _, world_port = start_module("src.cell.world.server", secret={"token": "secret", "room": "g"})
    _, port = start_module("src.cell.mocks.microspin",
                           secret={"clock_port": clock_port, "world_port": world_port, "token": "secret"})
    clock = await Clock.connect(clock_port, "test")
    await clock.resume()
    control = CentrifugeControl(f"127.0.0.1:{port}", clock)
    yield types.SimpleNamespace(clock=clock, control=control)
    await asyncio.wait_for(control.stop(), LIMIT)
    await clock.close()


@pytest.fixture
async def silent():
    """A machine that says ACK! to everything and never finishes. Gives its address and what it heard."""
    heard, connections = [], []

    async def serve(reader, writer):
        connections.append(writer)
        while line := await reader.readline():
            heard.append(line.decode().strip())
            if heard[-1] == "hss":
                writer.write(b"ACK! hss 1\r\nhomed\r\nOK! hss 1\r\n")
            else:
                writer.write(f"ACK! {heard[-1]} 2\r\n".encode())
        writer.close()

    server = await asyncio.start_server(serve, "127.0.0.1", 0)
    yield types.SimpleNamespace(address=f"127.0.0.1:{server.sockets[0].getsockname()[1]}", heard=heard)
    server.close()
    for writer in connections:
        writer.close()


async def test_a_whole_round_and_what_the_program_knows(bench):
    cf = bench.control
    assert cf.state() == {"state": "not connected", "door": "closed", "last_messages": []}
    await cf.start()
    assert cf.state()["state"] == "ready" and "> home" in cf.state()["last_messages"]
    await cf.present(2)
    assert (cf.state()["state"], cf.state()["door"]) == ("bucket 2 at the door", "open")

    spin = asyncio.create_task(cf.spin(g=300, duration=30))
    while "spin" not in cf.state()["last_messages"][-1]:
        await asyncio.sleep(0.005)
    assert (cf.state()["state"], cf.state()["door"]) == ("spinning at 300 g for 30 s", "closed")
    await asyncio.wait_for(spin, LIMIT)
    known = cf.state()
    assert (known["state"], known["door"]) == ("ready", "closed")
    assert "> spin 300 50 50 30" in known["last_messages"], "50 % speed-up and brake"
    assert known["last_messages"][-1].startswith("< OK! spin 300 50 50 30 ")


async def test_mistakes_of_ours_and_refusals_of_the_machine(bench):
    cf = bench.control
    await cf.start()
    await cf.present(1)
    before = cf.state()
    for wrong in (cf.present(3), cf.spin(g=5000, duration=10), cf.spin(g=300, duration=0)):
        with pytest.raises(ValueError):
            await wrong
    assert cf.state() == before, "nothing was sent"
    await cf.driver.backend.abort()
    with pytest.raises(MicroSpinError):
        await cf.present(2)
    assert (cf.state()["state"], cf.state()["door"]) == ("failed: turning bucket 2 to the door", "closed")


async def test_start_homes_only_if_needed(bench):
    await bench.control.start()
    begin = await bench.clock.now()
    await bench.control.stop()
    await bench.control.start()
    assert await bench.clock.now() - begin < 15
    assert bench.control.state()["last_messages"].count("> home") == 1
    assert bench.control.state()["state"] == "ready"


async def test_without_an_answer_it_gives_up_and_sends_nothing_again(bench, silent):
    another = asyncio.create_task(bench.clock.work(24 * 3600))      # a machine that works, so lab time runs fast
    cf = CentrifugeControl(silent.address, bench.clock, limits={"open": 50, "spin": 20})
    await cf.start()
    begin = await bench.clock.now()
    with pytest.raises(TooSlow, match="bucket 1 .* 50 lab seconds"):
        await cf.present(1)
    assert 50 <= await bench.clock.now() - begin < 150
    assert silent.heard == ["hss", "open 1"]
    assert cf.state()["state"].startswith("failed") and cf.state()["door"] == "closed"
    await asyncio.wait_for(cf.stop(), LIMIT)

    cf = CentrifugeControl(silent.address, bench.clock, limits={"spin": 20})
    await cf.start()
    with pytest.raises(TooSlow, match="120 lab seconds"):       # the hold time comes on top
        await cf.spin(g=300, duration=100)
    await asyncio.wait_for(cf.stop(), LIMIT)
    another.cancel()


async def test_the_real_seconds_of_the_driver_never_decide(bench, monkeypatch):
    """At speed 1, or with a pause over night, the driver's own limits (30 s to some minutes) would end a
    healthy command. Look at the limits it really uses while it waits for a line."""
    used, readline = [], bench.control.driver.backend.io.readline

    async def noting(timeout=None):
        used.append(timeout)
        return await readline(timeout=timeout)

    monkeypatch.setattr(bench.control.driver.backend.io, "readline", noting)
    await bench.control.start()
    await bench.control.present(1)
    await bench.control.spin(g=100, duration=1)
    assert len(used) > 8 and min(used) >= 24 * 3600


async def test_a_wrong_name_of_a_limit_is_a_mistake(bench):
    with pytest.raises(ValueError, match="opne"):
        CentrifugeControl("127.0.0.1:1", bench.clock, limits={"opne": 5})
