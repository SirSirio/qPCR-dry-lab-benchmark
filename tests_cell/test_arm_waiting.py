"""The arm control and the driver's own limits in real seconds, and an arm that stops too early."""

import asyncio

import pytest

from src.cell.control.arm import NotArrived
from src.cell.control.arm_line import PatientSocket
from tests_cell.arm_bench import LIMIT, bench, on_the_way  # noqa: F401  `bench` is a fixture


async def test_a_pause_that_is_longer_than_the_patience_of_the_driver(bench, monkeypatch):
    """The driver's 60 real seconds for a move are 0.3 here, and the pause lasts several times that."""
    arm, spot = bench.arm, bench.room.spot("tecan")
    await bench.world.put("P1", "tecan")
    await arm.start()
    patience, given_up = arm.device.arm._wait_for_eom, []

    async def short_patience():
        try:
            await patience(timeout=0.3)
        except TimeoutError:
            given_up.append(1)
            raise

    monkeypatch.setattr(arm.device.arm, "_wait_for_eom", short_patience)
    await bench.clock.set_speed(20)
    trip = asyncio.create_task(arm.pick("P1", spot, "short"))
    await on_the_way(bench, 1)
    await bench.clock.pause()
    while len(given_up) < 3:
        assert not trip.done()
        await asyncio.sleep(0.01)
    await bench.clock.resume()
    await bench.clock.set_speed(200)
    await asyncio.wait_for(trip, LIMIT)
    assert await bench.world.where("P1") == "arm" and bench.is_folded()
    targets = [move["target"] for move in bench.log("move")]
    assert all(a != b for a, b in zip(targets, targets[1:])), "no move was sent twice"


async def test_the_real_seconds_of_the_driver_never_end_the_wait_for_an_answer(bench, monkeypatch):
    used, readline = [], PatientSocket.readline

    async def noting(self, timeout=None):
        used.append(self.patience if timeout is None else timeout)
        return await readline(self, timeout)

    monkeypatch.setattr(PatientSocket, "readline", noting)
    bench.arm = bench.new_arm()
    await bench.arm.start()
    assert len(used) > 20 and min(used) >= 24 * 3600


async def test_an_arm_that_stops_short_of_its_target(bench, monkeypatch):
    arm = bench.arm
    await arm.start()
    await bench.clock.set_speed(5)
    trip = asyncio.create_task(arm.pick("P1", bench.room.spot("tecan"), "short"))
    await on_the_way(bench, 1)
    await arm.device.arm.halt()
    with pytest.raises(NotArrived, match="taking P1 from tecan: .*rail is at"):
        await asyncio.wait_for(trip, LIMIT)
    assert len(bench.log("move")) == 1 and len(bench.log("halt")) == 1, "it was not sent on"
