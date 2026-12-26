"""The MicroSpin's mock as a real process, with PyLabRobot's unmodified driver: its answers and its times."""

import asyncio
import math

import pytest
from pylabrobot.legacy.centrifuge.highres.microspin_backend import MicroSpinError

from src.cell.mocks.microspin import rpm_for
from tests_cell.microspin_bench import DAY, LIMIT, bench, homed, until      # noqa: F401 (bench and homed are fixtures)

# From the settings file: 300 g are 1495 rpm; 65 rpm/s up and 32.5 rpm/s down, both at 50 %.
SPEED_UP_300_G, BRAKE_300_G = 46.0, 92.0


# --- answers that take no time -------------------------------------------------------------------

async def test_a_paused_clock_and_a_machine_without_a_home_position(bench):
    cf = await bench.driver()
    assert await asyncio.wait_for(cf.backend.is_homed(), LIMIT) is False
    assert "Spindle Position" in await asyncio.wait_for(cf.backend.request_status(), LIMIT)
    assert "mock" in (await asyncio.wait_for(cf.backend.request_version(), LIMIT))["Version"]
    for command in (cf.go_to_bucket1(), cf.spin(g=300, duration=300)):
        with pytest.raises(MicroSpinError, match="-12: device is not homed"):
            await asyncio.wait_for(command, LIMIT)


async def test_wrong_commands_are_refused_and_nothing_moves(homed):
    for command in ("spin 300 50 50", "spin 4000 50 50 10", "spin 300 0 50 10", "spin 300 50 101 10", "spin 300 50 50 0",
                    "spin a b c d", "open 3", "open", "errors abc", "fly"):
        with pytest.raises(MicroSpinError) as error:
            await homed.cf.backend.send_command(command)
        newest = error.value.args[0].strip().splitlines()[-1]
        assert "-12: " in newest or "SIM-UNVERIFIED: " in newest, command
    assert "crash" not in str(error.value), "all errors so far are in the last answer"
    assert not homed.log("speeding up") and not homed.log("turning")


# --- times ---------------------------------------------------------------------------------------

async def test_home_and_open_take_their_lab_time_and_the_buckets_are_half_a_turn_apart(homed):
    assert homed.log("homed")[0] - homed.log("homing")[0] == pytest.approx(15)
    positions = []
    for present in (homed.cf.go_to_bucket1, homed.cf.go_to_bucket2, homed.cf.go_to_bucket1):
        await present()
        positions.append(int((await homed.cf.backend.request_status())["Spindle Position"]))
    for begin, end in zip(homed.log("turning"), homed.log("door open")):
        assert end - begin == pytest.approx(4, abs=0.01)
    assert abs(positions[0] - positions[1]) == 4096 and positions[0] == positions[2]


async def test_a_300_s_spin_holds_300_s(homed):
    begin = await homed.clock.now()
    await homed.cf.spin(g=300, duration=300)
    took = await homed.clock.now() - begin
    up, hold, brake, stop = (homed.log(event)[0] for event in ("speeding up", "at speed", "braking", "stopped"))
    assert brake - hold == pytest.approx(300, rel=0.02)
    assert hold - up == pytest.approx(SPEED_UP_300_G, rel=0.01) and stop - brake == pytest.approx(BRAKE_300_G, rel=0.01)
    assert stop - up <= took < (stop - up) * 1.1, "OK! comes when the rotor has stopped, and soon"


async def test_a_pause_and_another_speed_do_not_change_the_spin(homed):
    spin = asyncio.create_task(homed.cf.spin(g=60, duration=100, acceleration=1, deceleration=1))
    await until(homed, "at speed")
    await homed.clock.pause()
    await asyncio.wait({spin}, timeout=0.3)
    await homed.clock.set_speed(100)
    await homed.clock.resume()
    await asyncio.wait_for(spin, LIMIT)
    assert homed.log("braking")[0] - homed.log("at speed")[0] == pytest.approx(100, rel=0.02)


async def test_after_ack_nobody_can_jump_over_the_work(homed):
    """A program that hears ACK! may fall asleep at once. The mock must take part by then."""
    reader, writer = await asyncio.open_connection("127.0.0.1", homed.port)
    writer.write(b"open 1\r\n")
    assert (await reader.readline()).startswith(b"ACK! open 1 ")
    assert await asyncio.wait_for(homed.clock.sleep_until(DAY), LIMIT) >= DAY
    assert (await reader.readline()).startswith(b"OK! open 1 ")
    assert homed.log("door open")[0] < 1000
    assert await asyncio.wait_for(homed.clock.sleep_until(2 * DAY), LIMIT), "an idle machine does not hold the clock"
    writer.close()


def test_the_formula_of_the_maker():
    assert math.isclose(rpm_for(3000), 4729, abs_tol=1) and math.isclose(rpm_for(300), 1495, abs_tol=1)
