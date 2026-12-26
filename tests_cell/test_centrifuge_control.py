"""The control class for the centrifuge: against the mock, and against a machine that stops answering."""

import asyncio
import types

import pytest
from pylabrobot.legacy.centrifuge.highres.microspin_backend import MicroSpinError

from src.cell.clock.client import Clock
from src.cell.control.centrifuge import DOOR_CLOSED, DOOR_OPEN, CentrifugeControl
from src.cell.mocks import microspin
from src.cell.control.limits import TooSlow

LIMIT = 15      # real seconds; only a mistake ever needs this long


@pytest.fixture
async def bench(start_module):
    """A running clock at speed 200, the address of the real mock, and a control for it."""
    _, clock_port = start_module("src.cell.clock.server", "--speed", "200")
    _, world_port = start_module("src.cell.world.server", secret={"token": "secret", "room": "g"})
    _, port = start_module("src.cell.mocks.microspin",
                           secret={"clock_port": clock_port, "world_port": world_port, "token": "secret"})
    clock = await Clock.connect(clock_port, "test")
    await clock.resume()
    address = f"127.0.0.1:{port}"
    control = CentrifugeControl(address, clock)
    yield types.SimpleNamespace(clock=clock, control=control, address=address)
    await asyncio.wait_for(control.stop(), LIMIT)
    await clock.close()


@pytest.fixture
async def silent():
    """A machine that says ACK! to everything and finishes only questions. Gives its address, what it heard, and
    `answers`, which a test can change."""
    heard, connections = [], []
    answers = {"hss": "homed", "status": "Spindle Position: 1958\r\nDoor Position: -258"}

    async def serve(reader, writer):
        connections.append(writer)
        while line := await reader.readline():
            heard.append(line.decode().strip())
            if words := answers.get(heard[-1]):
                writer.write(f"ACK! {heard[-1]} 1\r\n{words}\r\nOK! {heard[-1]} 1\r\n".encode())
            else:
                writer.write(f"ACK! {heard[-1]} 2\r\n".encode())
        writer.close()

    server = await asyncio.start_server(serve, "127.0.0.1", 0)
    yield types.SimpleNamespace(address=f"127.0.0.1:{server.sockets[0].getsockname()[1]}", heard=heard, answers=answers)
    server.close()
    for writer in connections:
        writer.close()


async def test_a_whole_round_and_what_the_program_knows(bench):
    cf = bench.control
    assert cf.state() == {"state": "not connected", "door": "not known", "last_messages": []}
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
    with pytest.raises(MicroSpinError) as error:
        await cf.present(2)
    assert (cf.state()["state"], cf.state()["door"]) == (f"failed: turning bucket 2 to the door: {error.value}", "not known")


async def test_start_homes_only_if_needed(bench):
    await bench.control.start()
    assert bench.control.state()["last_messages"].count("> home") == 1
    begin = await bench.clock.now()
    await bench.control.stop()
    await bench.control.start()
    assert await bench.clock.now() - begin < 15
    messages = bench.control.state()["last_messages"]
    assert messages[0].startswith("< OK! home") and "> home" not in messages, "all that was said since the first homing"
    assert bench.control.state()["state"] == "ready"


async def test_a_new_program_finds_the_door_open(bench):
    await bench.control.start()
    assert bench.control.state()["door"] == "closed"
    await bench.control.present(1)
    await bench.control.stop()
    assert (bench.control.state()["state"], bench.control.state()["door"]) == ("not connected", "not known")
    new = CentrifugeControl(bench.address, bench.clock)
    await new.start()
    assert (new.state()["state"], new.state()["door"]) == ("ready", "open")
    await asyncio.wait_for(new.stop(), LIMIT)


async def test_a_new_program_waits_until_the_rotor_stands_still(bench):
    old = bench.control
    await old.start()
    begin = await bench.clock.now()
    spin = asyncio.create_task(old.spin(g=300, duration=300))
    while "< ACK! spin" not in old.state()["last_messages"][-1]:
        await asyncio.sleep(0.005)
    spin.cancel()
    await asyncio.wait({spin})
    assert old.state()["door"] == "not known"
    await old.stop()                                # the connection is cut, the rotor goes on

    new = CentrifugeControl(bench.address, bench.clock)
    start = asyncio.create_task(new.start())
    while "< ACK! status" not in "".join(new.state()["last_messages"]):
        await asyncio.sleep(0.005)
    assert (new.state()["state"], new.state()["door"]) == ("waiting until the rotor stands still", "not known")
    await asyncio.wait_for(start, LIMIT)
    assert await bench.clock.now() - begin > 300
    assert (new.state()["state"], new.state()["door"]) == ("ready", "closed")
    assert "> home" not in new.state()["last_messages"]
    await asyncio.wait_for(new.present(2), LIMIT)   # refused if the rotor still turned
    await asyncio.wait_for(new.stop(), LIMIT)


@pytest.mark.parametrize("report, door", [("Door Position: -240", "closed"), ("Door Position: 19300", "open"),
                                          ("Door Position: 9000", "not known"), ("Door Position: ?", "not known"),
                                          ("Spindle Position: 1958", "not known")])
async def test_a_door_that_is_neither_open_nor_closed_is_not_known(bench, silent, report, door):
    silent.answers["status"] = report
    cf = CentrifugeControl(silent.address, bench.clock)
    await cf.start()
    assert cf.state()["door"] == door
    await asyncio.wait_for(cf.stop(), LIMIT)


def test_the_mock_has_the_same_door_positions():
    assert (DOOR_CLOSED, DOOR_OPEN) == (microspin.DOOR_SHUT, microspin.DOOR_OPEN)


async def test_without_an_answer_it_gives_up_and_sends_nothing_again(bench, silent):
    another = asyncio.create_task(bench.clock.work(24 * 3600))      # a machine that works, so lab time runs fast
    cf = CentrifugeControl(silent.address, bench.clock, limits={"open": 50, "spin": 20})
    await cf.start()
    begin = await bench.clock.now()
    with pytest.raises(TooSlow, match="bucket 1 .* 50 lab seconds"):
        await cf.present(1)
    assert 50 <= await bench.clock.now() - begin < 150
    assert silent.heard == ["status", "hss", "open 1"]
    assert cf.state()["state"].startswith("failed") and cf.state()["door"] == "not known"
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
