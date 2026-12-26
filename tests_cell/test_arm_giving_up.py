"""The arm control when somebody stops waiting: our own limit, or `stop` in the middle of a trip."""

import asyncio

import pytest
from pylabrobot.brooks.precise_flex.driver.errors import PreciseFlexError

from src.cell.control.arm import ArmControl, NotReady
from src.cell.control.limits import TooSlow
from tests_cell.arm_bench import LIMIT, bench, jaws_begin_to_close, on_the_way  # noqa: F401  `bench` is a fixture


@pytest.mark.parametrize("moment", ["on the way", "jaws"])
async def test_stop_in_the_middle_of_a_trip_in_a_pause(bench, moment):
    arm = bench.arm
    await bench.world.put("P1", "turn.middle")
    await arm.start()
    await bench.clock.set_speed(20)
    trip = asyncio.create_task(arm.pick("P1", bench.room.spot("turn.middle"), "long"))
    await (jaws_begin_to_close(arm) if moment == "jaws" else on_the_way(bench, 2))
    await bench.clock.pause()
    await asyncio.wait_for(arm.stop(), 4)
    with pytest.raises(asyncio.CancelledError):
        await trip
    assert arm.state()["state"] == "not connected"
    await bench.clock.resume()


async def test_our_own_limit_ends_the_waiting_and_nothing_is_sent_again(bench):
    arm = bench.arm = bench.new_arm(limits={"move": 0.2})
    with pytest.raises(TooSlow, match="the arm, folding, took longer than 0.2 lab seconds"):
        await arm.start()
    assert arm.state()["state"].startswith("failed: folding: the arm, folding, took longer") and arm.state()["last_messages"]
    sent = len(bench.log("move", "halt"))
    with pytest.raises(NotReady, match="new ArmControl"):
        await arm.pick("P1", bench.room.spot("tecan"), "short")
    assert (await arm.joints())["jaws"] == 133, "the last known values"
    assert len(bench.log("move", "halt")) == sent
    await asyncio.wait_for(arm.stop(), LIMIT)
    bench.arm = bench.new_arm()                 # the line is free again
    await bench.arm.start()


async def test_an_arm_that_never_answers(bench):
    heard = []

    async def serve(reader, writer):
        while line := await reader.readline():
            heard.append(line.decode().strip())
            if heard[-1] == "mode 0":
                writer.write(b"0\r\n")
        writer.close()

    server = await asyncio.start_server(serve, "127.0.0.1", 0)
    address = f"127.0.0.1:{server.sockets[0].getsockname()[1]}"
    for limit in (0.001, 0.5):              # it gives up before the first answer, or in the middle of the questions
        arm = ArmControl(address, bench.clock, bench.room, limits={"connect": limit})
        with pytest.raises(TooSlow, match="connecting"):
            await asyncio.wait_for(arm.start(), LIMIT)
        await asyncio.wait_for(arm.stop(), LIMIT)
    server.close()
    assert not any(word in line for line in heard for word in ("home", "move")), heard


async def test_a_line_that_closes_while_an_answer_is_awaited_is_out_of_order(bench):
    """The driver then raises its own error -1 ("Empty reply"), not one of the network."""
    async def serve(reader, writer):
        await reader.readline()
        writer.close()

    server = await asyncio.start_server(serve, "127.0.0.1", 0)
    arm = ArmControl(f"127.0.0.1:{server.sockets[0].getsockname()[1]}", bench.clock, bench.room)
    with pytest.raises(PreciseFlexError, match="Empty reply"):
        await arm.start()
    assert "Empty reply" in arm.state()["state"]
    with pytest.raises(NotReady, match="new ArmControl"):
        await arm.fold()
    await asyncio.wait_for(arm.stop(), LIMIT)
    server.close()
