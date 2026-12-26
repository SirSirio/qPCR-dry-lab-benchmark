"""The arm control when the jaws do not hold what they should: nothing, no longer, or unclear."""

import pytest

from src.cell.control.arm import EmptyGrip, UnclearGrip
from tests_cell.arm_bench import bench  # noqa: F401  a fixture


def jaws_say(monkeypatch, arm, width: float, shut: bool) -> None:
    """The next time the program looks at the jaws, they give these two signs."""
    async def signs():
        return width, shut
    monkeypatch.setattr(arm, "_signs", signs)


async def test_an_empty_place(bench):
    arm, spot = bench.arm, bench.room.spot("turn.middle")
    await arm.start()
    with pytest.raises(EmptyGrip, match="P1.*turn.middle") as empty:
        await arm.pick("P1", spot, "long", on_grip=_never)
    assert (empty.value.plate, empty.value.place) == ("P1", "turn.middle")
    assert bench.is_folded() and (await arm.joints())["jaws"] == 91.5 and arm.state()["state"] == "ready"
    assert not bench.log("unsafe-move")

    await bench.world.put("P1", "turn.middle")          # the arm is as good as before
    await arm.pick("P1", spot, "short")
    assert await bench.world.where("P1") == "arm"


async def test_a_plate_that_is_lost_on_the_way(bench, monkeypatch):
    arm, world, spot = bench.arm, bench.world, bench.room.spot("turn.middle")
    await world.put("P1", "turn.middle")
    await arm.start()
    await arm.pick("P1", spot, "long")
    go_in = arm.device.arm.move_through_cartesian_poses

    async def lose_it(poses):
        monkeypatch.undo()
        await arm.device.gripper.open()
        await arm.device.gripper.close()
        await go_in(poses)

    monkeypatch.setattr(arm.device.arm, "move_through_cartesian_poses", lose_it)
    with pytest.raises(EmptyGrip, match="lost on the way"):
        await arm.place("P1", spot, "long", on_release=_never)
    assert bench.is_folded() and await world.where("P1") == "floor"


@pytest.mark.parametrize("width, shut", [(100, False), (85.5, True), (127.8, False)])
async def test_two_signs_that_contradict_each_other(bench, monkeypatch, width, shut):
    arm = bench.arm
    await bench.world.put("P1", "turn.middle")
    await arm.start()
    shut_jaws = arm.device.gripper.close

    async def close():
        await shut_jaws()
        jaws_say(monkeypatch, arm, width, shut)

    monkeypatch.setattr(arm.device.gripper, "close", close)
    with pytest.raises(UnclearGrip, match="P1 at turn.middle"):
        await arm.pick("P1", bench.room.spot("turn.middle"), "long", on_grip=_never)
    assert arm.state()["state"].startswith("failed: taking P1")
    assert bench.last_position()["jaws"] < 80 and await bench.world.where("P1") == "arm", "nothing moved after the grip"


async def _never():
    raise AssertionError("this must not be called")
