"""The arm control: its start, the moments the caller hears of, and what it refuses to begin."""

import asyncio

import pytest
from pylabrobot.brooks.precise_flex import PreciseFlexAxis as Axis

from src.cell.control.arm import ArmControl, NotReady
from src.cell.rooms.room import GRIP_ABOVE_SEAT
from tests_cell.arm_bench import bench, on_the_way  # noqa: F401  `bench` is a fixture


async def test_start_homes_and_folds_once(bench):
    await bench.arm.start()
    assert bench.is_folded() and len(bench.log("home")) == 1 and bench.arm.state()["state"] == "ready"
    [first] = bench.log("move")
    assert (first["target"]["z"], first["target"]["rail"]) == (first["begin"]["z"], first["begin"]["rail"])
    await bench.arm.stop()
    bench.arm = bench.new_arm()
    await bench.arm.start()
    assert len(bench.log("home")) == 1 and len(bench.log("move")) == 1, "an arm that is homed is left alone"


async def test_the_caller_hears_of_the_grip_and_the_release_at_the_right_moment(bench):
    arm, world, spot = bench.arm, bench.world, bench.room.spot("turn.middle")
    heard = []

    def note(what):
        async def hook():
            heard.append((what, await world.where("P1"), len(bench.log("move"))))
        return hook

    await world.put("P1", "turn.middle")
    await arm.start()
    await arm.pick("P1", spot, "long", on_grip=note("in_hand"))
    taken = len(bench.log("move"))
    await arm.place("P1", spot, "long", on_release=note("placed"))
    [grip, release] = heard
    assert grip[:2] == ("in_hand", "arm") and release[:2] == ("placed", "turn.middle")
    assert grip[2] < taken < release[2] < len(bench.log("move")), "before the arm goes up, and before it goes out"

    seat = round(500 + GRIP_ABOVE_SEAT - 152.52, 3)
    moves = [move["target"] for move in bench.log("move")]
    heights = [move["z"] for move in moves]
    heights = heights[heights.index(seat):]             # from the first drive on
    up, down = heights.index(seat + 10), len(heights) - heights[::-1].index(seat + 10)
    assert set(heights[:up]) == {seat} and set(heights[up:down]) == {seat + 10} and set(heights[down:]) == {seat}
    assert {move["rail"] for move in moves} == {0}, "the way without any rail travel"


async def test_mistakes_are_found_before_the_arm_moves(bench):
    arm, room = bench.arm, bench.room
    assert arm.grips(room.spot("turn.left")) == {"long", "short"} and arm.grips(room.spot("tecan")) == {"short"}
    await arm.start()
    before = len(bench.log("move"))
    with pytest.raises(ValueError, match="long.*tecan"):
        await arm.pick("P1", room.spot("tecan"), "long")
    arm.speed_percent = 0
    with pytest.raises(ValueError, match="speed"):
        await arm.pick("P1", room.spot("tecan"), "short")
    arm.speed_percent = 50
    with pytest.raises(NotReady, match="hold nothing"):
        await arm.place("P1", room.spot("tecan"), "short")
    assert len(bench.log("move")) == before and arm.state()["state"] == "ready"
    with pytest.raises(ValueError, match="mvoe"):
        ArmControl("127.0.0.1:1", bench.clock, room, limits={"mvoe": 5})


async def test_an_arm_that_is_not_folded_does_not_start_a_trip(bench):
    arm = bench.arm
    await arm.start()
    await arm.device.arm.move_to_joint_state({Axis.SHOULDER: 0})
    before = len(bench.log("move"))
    with pytest.raises(NotReady, match="shoulder is at 0, not -36"):
        await arm.pick("P1", bench.room.spot("tecan"), "short")
    assert len(bench.log("move")) == before
    await arm.fold()
    assert bench.is_folded()


async def test_a_new_start_with_a_plate_in_the_hand(bench):
    arm, world, room = bench.arm, bench.world, bench.room
    await world.put("P1", "turn.middle")
    await arm.start()
    await arm.pick("P1", room.spot("turn.middle"), "long")
    await arm.stop()
    bench.arm = arm = bench.new_arm()
    await arm.start()
    assert await world.where("P1") == "arm"
    with pytest.raises(NotReady, match="may hold a plate"):
        await arm.pick("P2", room.spot("turn.right"), "long")
    await arm.place("P1", room.spot("turn.middle"), "long")
    assert await world.where("P1") == "turn.middle"


async def test_never_home_if_there_may_be_a_plate(bench, monkeypatch):
    async def signs():
        return 85.5, False
    monkeypatch.setattr(bench.arm, "_signs", signs)
    with pytest.raises(NotReady, match="may be a plate"):
        await bench.arm.start()
    assert not bench.log("home", "move", "release")


async def test_a_second_trip_at_the_same_time_is_refused(bench):
    arm, world, room = bench.arm, bench.world, bench.room
    await world.put("P1", "turn.middle")
    await arm.start()
    first = asyncio.create_task(arm.pick("P1", room.spot("turn.middle"), "long"))
    await on_the_way(bench, 2)
    before = arm.state()["state"]
    with pytest.raises(NotReady, match="busy: taking P1"):
        await arm.pick("P2", room.spot("turn.right"), "long")
    assert arm.state()["state"] == before == "taking P1 from turn.middle"
    await first
    assert await world.where("P1") == "arm" and bench.is_folded() and arm.state()["state"] == "ready"
    assert not bench.log("unsafe-move")
