"""The arm's mock and the hidden world: what the jaws take, hold and lose."""

from src.cell.rooms.room import GRIP_ABOVE_SEAT, driver_joints, way_in
from tests_cell.arm_lab import FOLD, FOLDED, ROOM, Axis, lab  # noqa: F401  `lab` is a fixture


async def test_a_plate_goes_from_place_to_place(lab):
    gripper, world = lab.device.gripper, lab.world
    await world.put("P1", "turn.middle")
    await lab.setup()

    await lab.stand_at("turn.middle", "short")
    await gripper.close()
    assert (await lab.ask("wherej"))[4] == 127.8 and not await gripper.sense_fully_closed()
    assert await world.at("arm") == "P1"
    await lab.stand_at("tecan", "short")
    await gripper.open()
    assert await world.at("tecan") == "P1" and lab.log("release")[-1]["result"] == "placed"

    await lab.stand_at("turn.middle", "long")
    await world.put("P2", "turn.middle")
    await gripper.move_to_jaw_position(85.5, force_sensing=False)       # a single-axis move does the same
    assert (await lab.ask("wherej"))[4] == 85.5 and await world.at("arm") == "P2"
    await gripper.move_to_jaw_position(91.5, force_sensing=False)       # 6 mm more
    assert await world.at("turn.middle") == "P2" and await world.at("arm") is None

async def test_jaws_that_close_on_nothing_say_so_without_an_error(lab):
    await lab.setup()
    await lab.stand_at("tecan", "short")
    await lab.device.gripper.close()
    assert await lab.device.gripper.sense_fully_closed()
    assert (await lab.ask("wherej"))[4] == 69.5

async def test_jaws_that_do_not_go_round_the_plate_do_not_take_it(lab):
    """Too narrow from the start, or not closed far enough."""
    await lab.world.put("P1", "tecan")
    await lab.setup()
    await lab.device.gripper.move_to_jaw_position(120)
    await lab.stand_at("tecan", "short")
    await lab.device.gripper.close()
    assert await lab.world.at("tecan") == "P1" and lab.log("missed")
    await lab.device.gripper.open()
    await lab.device.gripper.move_to_jaw_position(130)
    assert await lab.world.at("tecan") == "P1"

async def test_homing_drops_the_plate(lab):
    await lab.world.put("P1", "turn.middle")
    await lab.setup()
    await lab.stand_at("turn.middle", "long")
    await lab.device.gripper.close()
    await lab.device.arm.move_to_joint_state({Axis.BASE: 600})
    await lab.device.driver.home()
    assert await lab.world.where("P1") == "floor" and (await lab.world.journal())[-1]["result"] == "fell"
    assert (await lab.ask("wherej"))[4] == 133

async def test_the_straight_way_in_and_out_can_go_in_one_call_each(lab):
    """The driver waits at least 0.1 real seconds in every call, so the arm control needs few calls.

    Only the straight part: from the fold pose the driver may choose the other turn of the wrist.
    """
    await lab.world.put("P1", "tecan")
    await lab.setup()
    arm, spot = lab.device.arm, ROOM.spot("tecan")
    way = spot.grips["short"][0]
    height = spot.seat + GRIP_ABOVE_SEAT
    await arm.move_to_joint_state(FOLDED)
    await arm.move_to_joint_state({Axis.RAIL: way.rail, Axis.BASE: driver_joints(way.rail, height, *FOLD)[1]})
    for joints in way.joints[1:]:
        _, _, shoulder, elbow, wrist = driver_joints(way.rail, height, *joints)
        await arm.move_to_joint_state({Axis.SHOULDER: shoulder, Axis.ELBOW: elbow, Axis.WRIST: wrist + 360})
    before = len(lab.log("move"))
    poses = [lab.pose(driver_joints(way.rail, height, *joints)) for joints in way_in(spot, way)]
    await arm.move_through_cartesian_poses(poses[1:])
    moves = lab.log("move")[before:]
    assert len(moves) == 5 and not lab.log("unsafe-move")
    assert all(one["end"] == next_one["start"] for one, next_one in zip(moves, moves[1:]))      # no pause in between
    await lab.device.gripper.close()
    assert await lab.world.at("arm") == "P1"
    await arm.move_through_cartesian_poses(poses[-2::-1])       # out again, with the settings that the first call left
    assert (await lab.ask("Profile 1")) == [1, 100, 0, 100, 100, 0.1, 0.1, 10, 0]
