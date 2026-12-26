"""The arm's mock: setup, and moves in lab time."""

import asyncio

import pytest

from src.cell.rooms.room import Room, driver_joints, way_in
from tests_cell.arm_lab import FOLD, FOLDED, Axis, lab  # noqa: F401  `lab` is a fixture


async def test_setup_finds_the_rail_and_the_arm_goes_where_it_is_sent(lab):
    await lab.setup()
    rail, arm = lab.device.rail, lab.device.arm
    assert rail.configuration.soft_limit_range == (-1000, 1000) and rail.configuration.max_speed == 750 * 1.5
    assert arm.configuration.soft_limits[Axis.BASE] == (1.5, 1161.5)
    assert lab.device.driver.configuration.arm.kinematics.gripper_z_offset == -51.25
    assert await lab.device.driver.request_system_state() == 21

    await arm.move_to_joint_state(FOLDED)
    goal = {Axis.RAIL: 640.5, Axis.BASE: 400}
    await arm.move_to_joint_state(goal)
    assert await arm.request_joint_state() == pytest.approx({Axis.GRIPPER: 133, **FOLDED, **goal})
    assert not lab.log("unsafe-move")

    move = lab.log("move")[-1]
    assert move["target"]["rail"] == 640.5 and move["target"]["z"] == 400 and move["begin"]["rail"] == 0
    assert move["end"] - move["start"] == pytest.approx(640.5 / 750 + 750 / 1000, abs=0.002)      # its speed, and 1000 mm/s2

async def test_the_rail_alone_moves_after_its_answer(lab):
    await lab.setup()
    await lab.device.arm.move_to_joint_state(FOLDED)
    await lab.device.rail.move_rail(-300)
    assert (await lab.device.arm.request_joint_state())[Axis.RAIL] == -300

async def test_on_the_way_the_arm_says_where_it_is_and_nobody_jumps_over_the_move(lab):
    await lab.setup(speed=50)
    await lab.clock.set_speed(1)
    await lab.device.driver.send_command("moveJ 1 301.11 0 180 180 133 1000 ")
    await lab.clock.set_speed(20)
    sleeper = asyncio.create_task(lab.clock.sleep_until(1000))      # everybody else sleeps: a jump would end the move
    while (await lab.ask("wherej"))[5] < 100:
        assert await lab.ask("state") == [3]
    await lab.clock.pause()
    here = await lab.ask("wherej")
    assert 100 < here[5] < 1000 and here[:5] == [301.11, 0, 180, 180, 133]
    assert await lab.ask("wherej") == here and await lab.ask("state") == [3]
    assert await lab.ask("destJ") == [301.11, 0, 180, 180, 133, 1000]
    await lab.clock.resume()
    assert (await lab.device.arm.request_joint_state())[Axis.RAIL] == 1000
    await sleeper
    [move] = lab.log("move")
    assert move["end"] - move["start"] == pytest.approx(1000 / 375 + 375 / 1000, abs=0.002)     # half the speed

async def test_halt_stops_the_arm_on_the_way(lab):
    await lab.setup()
    await lab.clock.set_speed(20)
    await lab.device.driver.send_command("moveJ 1 301.11 0 180 180 133 1000 ")
    while (await lab.ask("wherej"))[5] < 100:
        pass
    await lab.device.arm.halt()
    here = (await lab.device.arm.request_joint_state())[Axis.RAIL]
    assert 100 < here < 1000
    assert lab.log("halt")[0]["at"]["rail"] == pytest.approx(here, abs=0.001)
    await lab.device.arm.move_to_joint_state({Axis.RAIL: 0})        # it goes on from there
    assert lab.log("move")[-1]["begin"]["rail"] == pytest.approx(here, abs=0.001)

async def test_unsafe_moves_are_in_the_private_log(lab):
    await lab.setup()
    move = lab.device.arm.move_to_joint_state
    await move({**FOLDED, Axis.SHOULDER: FOLD[0] + 2.9, Axis.WRIST: FOLDED[Axis.WRIST] - 2.9})
    await move({Axis.RAIL: 100, Axis.BASE: 400})            # 2.9 degrees off is still folded
    await move({Axis.SHOULDER: 0, Axis.WRIST: 174})
    await move({Axis.BASE: 410})                            # up to 10 mm may be done anywhere
    assert lab.log("unsafe-move") == []

    await move({Axis.BASE: 399})
    await move({Axis.RAIL: 99})
    await move({**FOLDED, Axis.RAIL: 50})                   # folds and drives at the same time
    z, rail, both = lab.log("unsafe-move")
    assert "z moves 11.0 mm" in z["reason"] and "shoulder is 36.0 degrees off" in z["reason"]
    assert "rail moves 1.0 mm" in rail["reason"] and "rail moves 49.0 mm" in both["reason"]
    assert (z["begin"]["z"], z["target"]["z"], z["limits"]) == (410, 399, {"degrees_off": 3, "free_z_mm": 10})
    assert z["fold"] == {"shoulder": -36, "elbow": 186, "direction": 0}


def test_only_at_the_centrifuge_the_arm_may_go_down_behind_an_edge():
    """30 mm up and down there, because the plate goes in above the lower edge of the opening. Everywhere else 10 mm."""
    from src.cell.mocks.pf400 import unsafe
    room = Room.load("g")
    for place, free in (("centrifuge.bucket1", 30), ("centrifuge.bucket2", 30), ("turn.middle", 10), ("tecan", 10)):
        spot = room.spot(place)
        way = next(iter(spot.grips.values()))[0]
        at_place, in_front = way_in(spot, way)[-1], way.joints[-1]
        for joints, allowed in ((at_place, free), (in_front, 10)):
            def pose(up):
                rail, z, shoulder, elbow, wrist = driver_joints(way.rail, spot.seat + 20 + up, *joints)
                return z, shoulder, elbow, wrist, 100, rail
            assert unsafe(pose(0), pose(allowed)) is None and unsafe(pose(allowed), pose(0)) is None, place
            assert "z moves" in unsafe(pose(0), pose(allowed + 1)), place
