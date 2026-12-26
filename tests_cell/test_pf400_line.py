"""The arm's mock on the line: settings, refusals, and one client at a time."""

import pytest

from tests_cell.arm_lab import Axis, lab  # noqa: F401  `lab` is a fixture


async def test_one_client_at_a_time(lab):
    await lab.setup()
    second = lab.new_device()
    with pytest.raises(ConnectionRefusedError):
        await second.setup(skip_vision_setup=True, with_light_greeting=False)
    await lab.device.driver.nop()                   # the first one did not notice
    await lab.device.stop()
    lab.device = second
    await lab.setup()                               # now the port is free

async def test_what_the_controller_refuses(lab):
    driver = lab.device.driver
    await driver.connect()
    codes = [(await lab.refusal(command)).replycode for command in ("attach 1", "home", "moveJ 1 300 0 180 180 70 0 ")]
    assert codes == [-1046, -1046, -1046]                   # no power
    await driver.power_on_robot()
    assert (await lab.refusal("home")).replycode == -1009   # not attached
    await driver.attach(1)
    assert (await lab.refusal("MoveOneAxis 1 200 1")).replycode == -1021        # not homed
    await driver.home()

    too_far = await lab.refusal("moveJ 1 300 0 180 180 70 1000.5 ")
    assert too_far.replycode == -1012 and too_far.message.startswith("*SIM-UNVERIFIED") and "rail" in too_far.message
    assert lab.log("refused")[-1]["command"] == "moveJ 1 300 0 180 180 70 1000.5" and not lab.log("move")
    for nonsense in ("dance 1", "moveJ 1 here", "moveJ 1 300 0", "Speed 1 2 3", "MoveOneAxis 7 0 1", "MoveRail 3 1"):
        assert "SIM-UNVERIFIED" in (await lab.refusal(nonsense)).message

async def test_settings_come_back_as_they_were_set(lab):
    await lab.setup(speed=60)
    arm = lab.device.arm
    await arm.set_monitor_speed(80)
    await arm.set_payload(50)
    await arm.set_profile_straight(1, True)
    assert (await arm.request_profile_speed(1), await arm.request_monitor_speed(), await arm.request_payload()) == (60, 80, 50)
    assert await arm.request_profile_straight(1) and await lab.device.driver.request_power_state() == 1
    async with arm.at_speed(10):
        await arm.move_to_joint_state({Axis.RAIL: 100})
    [move] = lab.log("move")
    assert move["end"] - move["start"] == pytest.approx(100 / 60 + 0.06, abs=0.002)     # 750 mm/s * 10 % * 80 %
