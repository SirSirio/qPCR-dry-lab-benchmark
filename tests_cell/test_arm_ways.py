"""All ways of both rooms, without any process: does the driver plan the straight part as we do?

`move_through_cartesian_poses` takes places, not joints, and works the joints out by itself. It could choose the
other side of the elbow, or turn the wrist by a whole turn. The trips in test_arm_room_*.py use only some of the ways.
"""

import types

import pytest

from src.cell.control.arm import NEAR, STRAIGHT_STEPS, ArmControl
from src.cell.rooms.room import VERSIONS, Room, forward, way_in


@pytest.fixture
def planner(monkeypatch):
    """An arm control without an arm. `plan(control, start, way, points)` gives the joints that would be sent."""
    async def plan(control, start, way, points):
        driver, sent = control.device.driver, []

        async def only_plan(build_targets, send):
            sent.extend(build_targets(start))

        async def only_call(limit, call, target):
            await call()

        monkeypatch.setattr(driver, "_configuration", types.SimpleNamespace(
            arm=types.SimpleNamespace(kinematics=driver._kinematics_params)))
        monkeypatch.setattr(driver.arm, "_guarded_move", only_plan)
        monkeypatch.setattr(control, "_drive", only_call)
        await control._straight(way, points, 500)
        return sent
    return plan


@pytest.mark.parametrize("version", VERSIONS)
async def test_the_driver_plans_the_straight_part_like_us(planner, version):
    room, count = Room.load(version), 0
    control = ArmControl("127.0.0.1:1", None, room)
    for name in room.places():
        spot = room.spot(name)
        for way in (way for ways in spot.grips.values() for way in ways):
            points = way_in(spot, way, STRAIGHT_STEPS)
            for route in (points, points[::-1]):            # in, and out again
                ours = [control._joints(way.rail, 500, point) for point in route]
                start = {**dict.fromkeys(NEAR, 0.0), **ours[0]}
                sent = await planner(control, start, way, route[1:])
                assert len(sent) == STRAIGHT_STEPS
                for planned, wanted in zip(sent, ours[1:]):
                    assert {axis: planned[axis] for axis in wanted} == pytest.approx(wanted, abs=0.01), (name, way.rail)
            count += 1
    assert count > 90


@pytest.mark.parametrize("version", VERSIONS)
def test_the_gripper_stays_on_the_straight_line(version):
    """All axes turn evenly from step to step, so the gripper is off the line in the middle of a step."""
    room, worst = Room.load(version), 0
    for name in room.places():
        spot = room.spot(name)
        for way in (way for ways in spot.grips.values() for way in ways):
            points = way_in(spot, way, STRAIGHT_STEPS)
            for a, b in zip(points, points[1:]):
                shoulder, elbow, direction = ((p + q) / 2 for p, q in zip(a, b))
                x, y, _, _ = forward(way.rail, 0, shoulder, elbow, direction - shoulder - elbow)
                worst = max(worst, abs((x - spot.x) * way.inward[1]) + abs((y - spot.y) * way.inward[0]))
    assert worst < 1, "mm; the world allows 2"
