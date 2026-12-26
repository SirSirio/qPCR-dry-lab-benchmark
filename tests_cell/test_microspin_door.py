"""The MicroSpin's mock: its door, the plates in its buckets, and abort. With PyLabRobot's unmodified driver."""

import asyncio

import pytest
from pylabrobot.legacy.centrifuge.highres.microspin_backend import MicroSpinAbortedError, MicroSpinError

from src.cell.mocks.microspin import DOOR_OPEN, DOOR_SHUT
from src.cell.rooms.room import GRIP_ABOVE_SEAT, Room
from tests_cell.microspin_bench import DAY, bench, homed, until     # noqa: F401 (bench and homed are fixtures)


# --- the door, the buckets, and the plates in the world -------------------------------------------

def gripper(place="centrifuge.bucket1"):
    """Where the arm closes its jaws at the hand-over point: x, y, z, yaw."""
    spot = Room.load("g").spot(place)
    way = next(iter(spot.grips.values()))[0]
    return spot.x, spot.y, spot.seat + GRIP_ABOVE_SEAT, way.joints[-1][2]


async def test_the_plate_is_in_the_bucket_that_was_open(homed):
    world, spot = homed.world, gripper()
    await world.put("P1", "centrifuge.bucket1")
    assert await world.grip(*spot) is None, "after home the door is shut"
    await homed.cf.go_to_bucket1()
    assert await world.grip(*spot) == "P1"
    await homed.cf.go_to_bucket2()
    assert await world.release(*spot) == "placed"
    assert await world.at("centrifuge.bucket2") == "P1" and await world.at("centrifuge.bucket1") is None
    await homed.cf.spin(g=100, duration=1)
    assert await world.grip(*spot) is None, "after a spin the door stays shut"


async def test_the_door_stays_shut_during_a_spin_for_a_second_client(homed):
    await homed.world.put("P1", "centrifuge.bucket1")
    await homed.cf.go_to_bucket1()
    second = await homed.driver()
    spin = asyncio.create_task(homed.cf.spin(g=100, duration=100))
    await until(homed, "at speed")
    for command in (second.go_to_bucket1(), second.backend.home(), second.spin(g=100, duration=1)):
        with pytest.raises(MicroSpinError, match="SIM-UNVERIFIED"):
            await command
    assert await homed.world.grip(*gripper()) is None
    assert await second.backend.is_homed(), "this question does not wait"
    assert not homed.log("braking"), "the spin was not disturbed"
    status = await second.backend.request_status()
    assert homed.log("stopped"), "this question waits for the rotor"
    assert int(status["Door Position"]) < 0
    await spin
    assert [line["plates"] for line in homed.log() if line["event"] == "speeding up"] == [["P1", None]]


# --- abort ---------------------------------------------------------------------------------------

async def test_abort_lets_the_rotor_run_down(homed):
    second = await homed.driver()
    spin = asyncio.create_task(homed.cf.spin(g=300, duration=300))
    await until(homed, "at speed")
    await second.backend.abort()
    assert not homed.log("stopped"), "abort answers at once"
    with pytest.raises(MicroSpinAbortedError):
        await spin
    asleep, stood_still = asyncio.create_task(homed.clock.sleep_until(DAY)), []
    asleep.add_done_callback(lambda _: stood_still.append(bool(homed.log("stopped"))))
    with pytest.raises(MicroSpinAbortedError):
        await homed.cf.go_to_bucket1()
    await second.backend.clear_button_abort()
    with pytest.raises(MicroSpinError, match="SIM-UNVERIFIED"):
        await second.go_to_bucket1()
    await second.backend.request_status()
    # Once the rotor stands still the clock may jump, and that can happen before we look here.
    assert stood_still in ([], [True]), "the clock does not jump over a rotor that runs down"
    asleep.cancel()
    assert homed.log("stopped")[0] - homed.log("aborted")[0] == pytest.approx(1495 / 32.5, rel=0.02)
    await second.go_to_bucket1()        # an abort does not lose the home position


async def test_an_aborted_home_is_no_home(bench):
    await bench.clock.resume()
    first, second = await bench.driver(), await bench.driver()
    home = asyncio.create_task(first.backend.home())
    await until(bench, "homing")
    await second.backend.reset()
    with pytest.raises(MicroSpinAbortedError):
        await home
    assert not await second.backend.is_homed()


async def test_an_abort_while_the_door_closes_leaves_it_between_open_and_shut(homed):
    """The world and `status` must tell the same: nobody can reach in, and the door is not open."""
    await homed.cf.go_to_bucket1()
    await homed.world.put("P1", "centrifuge.bucket1")
    second = await homed.driver()
    await homed.clock.pause()
    turning = asyncio.create_task(homed.cf.go_to_bucket2())
    await until_turning_again(homed)
    await second.backend.abort()
    with pytest.raises(MicroSpinAbortedError):
        await turning
    await homed.clock.resume()
    assert await homed.world.grip(*gripper()) is None
    position = int((await second.backend.request_status())["Door Position"])
    assert DOOR_SHUT + 1000 < position < DOOR_OPEN - 1000
    await second.backend.clear_button_abort()
    await second.go_to_bucket1()
    assert homed.log("door shut"), "the next motion first closes it"
    assert await homed.world.grip(*gripper()) == "P1"


async def until_turning_again(bench):
    while len(bench.log("turning")) < 2:
        await asyncio.sleep(0.005)
