"""The short list of contacts that are meant (`ArmWatch._meant`), one by one: the same thing 2 mm nearer than it should be is a collision.

So nobody can make an exception too wide without a test that fails. The plate in the jaws, which PyLabRobot forgets, is here too.
"""

import math

import pytest
from pylabrobot.brooks.precise_flex import PreciseFlexAxis as Axis
from pylabrobot.resources import Coordinate, Resource

from src.cell.control.arm import CollisionAhead
from src.cell.control.names import readable
from src.cell.rooms.room import GRIP_ABOVE_SEAT, Room, driver_joints
from tests_cell.simulated_bench import simulated        # noqa: F401 (a fixture)


def push(thing: Resource, x=0.0, y=0.0, z=0.0) -> None:
    thing.location += Coordinate(x, y, z)


PIN = "tecan: pin beside the plate, tray out"         # 4.1 mm above the seat of the plate; the pads pass 4.35 mm above it on their way in


async def test_a_pin_that_is_2_mm_too_high_for_the_fingers(simulated):
    async def experiment(lab, tree):
        push(tree.unseen.get_resource(PIN), z=4.35 + 2)
        with pytest.raises(CollisionAhead, match=r"finger would hit the Tecan reader \(pin beside the plate"):
            await lab.arm.pick("P1", lab.room.spot("tecan"), "short")
    await simulated("g", {"P1": "tecan"}, experiment)


async def test_a_pin_that_is_a_little_too_high_is_told(simulated):
    """The fingers would still pass, but only 0.5 mm above it. That is no longer what was meant."""
    async def experiment(lab, tree):
        push(tree.unseen.get_resource(PIN), z=4.35 - 0.5)
        await lab.arm.pick("P1", lab.room.spot("tecan"), "short")
        assert {(found["kind"], found["thing"]) for found in lab.arm.watch.reported} == {
            ("very close", "the Tecan reader (pin beside the plate, tray out)")}
    await simulated("g", {"P1": "tecan"}, experiment)


async def test_a_plate_that_stands_beside_its_place(simulated):
    async def experiment(lab, tree):
        push(tree.tree.get_resource("P1"), x=3 + 2)
        with pytest.raises(CollisionAhead, match="finger would hit plate P1"):
            await lab.arm.pick("P1", lab.room.spot("tecan"), "short")
        assert lab.arm.watch.reported[-1]["depth"] == pytest.approx(2, abs=0.6)
    await simulated("g", {"P1": "tecan"}, experiment)


async def test_a_plate_that_stands_crooked_in_the_bucket_of_the_centrifuge(simulated):
    """The machine itself is only a picture for the check, but not the plates in it."""
    async def experiment(lab, tree):
        await lab.machines["centrifuge"].present(1)
        push(tree.tree.get_resource("P1"), x=3 + 2)
        with pytest.raises(CollisionAhead, match="finger would hit plate P1"):
            await lab.arm.pick("P1", lab.room.spot("centrifuge.bucket1"), "short")
    await simulated("g", {"P1": "centrifuge.bucket1"}, experiment)


async def test_a_reader_that_stands_2_mm_in_the_place(simulated):
    async def experiment(lab, tree):
        push(tree.unseen.get_resource("camera_reader: carrier, wall behind the plate"), y=-1.6 - 2)
        await lab.arm.pick("P1", lab.room.spot("turn.middle"), "long")
        with pytest.raises(CollisionAhead, match="plate P1 would hit the picture reader"):
            await lab.arm.place("P1", lab.room.spot("camera_reader"), "long")
    await simulated("g", {"P1": "turn.middle"}, experiment)


@pytest.mark.parametrize("part, by, hit", [
    ("roof of the chamber", (0, 40, -45), "finger would hit the centrifuge"), ("housing right of the opening 2", (30, 0, 0), "would hit the centrifuge")])
async def test_the_centrifuge_is_open_only_where_it_is_open(simulated, part, by, hit):
    """Its cover and its sides are no part of the exception for the lip."""
    async def experiment(lab, tree):
        await lab.machines["centrifuge"].present(1)
        push(tree.unseen.get_resource(f"centrifuge: {part}"), *by)
        with pytest.raises(CollisionAhead, match=hit):
            await lab.arm.pick("P1", lab.room.spot("centrifuge.bucket1"), "short")
    await simulated("g", {"P1": "centrifuge.bucket1"}, experiment)


async def test_all_exceptions_are_for_the_hand_and_for_the_place(simulated):
    async def experiment(lab, tree):
        watch, arm = lab.arm.watch, lab.arm.device.arm
        rest_of_the_arm = {arm.link_1.name, arm.link_2.name, arm.resource.name, "arm", "arm_z_column", "arm_base_plate"}
        await lab.machines["centrifuge"].present(1)

        def joints(way_joints, spot, rail):
            rail, z, shoulder, elbow, wrist = driver_joints(rail, spot.seat + GRIP_ABOVE_SEAT, *way_joints)
            return {Axis.RAIL: rail, Axis.BASE: z, Axis.SHOULDER: shoulder, Axis.ELBOW: elbow, Axis.WRIST: wrist, Axis.GRIPPER: 91}
        for place in ("tecan", "camera_reader", "turn.middle", "centrifuge.bucket1"):
            spot = lab.room.spot(place)
            way = next(iter(spot.grips.values()))[0]
            front, fold = joints(way.joints[-1], spot, way.rail), joints(way.joints[0], spot, way.rail)
            near, swing = watch._meant(front, front), watch._meant(front, fold)
            assert near, place
            for rule in near + swing:
                assert rule.why and rule.parts is not None and not rule.parts & rest_of_the_arm, (place, rule)
                assert not rule.enter, (place, rule)
            assert {rule.name for rule in near} & {"P1", "P2"} or place != "tecan"
            for rule in swing:              # on the way there only the shelf below may be near, not the plate and not the machine
                assert not rule.enter and rule.why == "the plate is put on it", (place, rule)
    await simulated("g", {"P1": "tecan", "P2": "turn.middle"}, experiment)


# ---- the plate in the jaws

async def test_the_fingers_pass_above_the_corners_of_the_sealers_adapter(simulated):
    """They are 13 mm high. The bar of a finger is above them, and its pads are between them. Nothing may go into them."""
    async def experiment(lab, tree):
        await lab.arm.pick("P1", lab.room.spot("sealer"), "short")
        await lab.arm.place("P1", lab.room.spot("sealer"), "short")
        assert lab.arm.watch.reported == []
        corner = "sealer: corner of adapter B, short side 3"            # one of the two under the bar
        push(tree.unseen.get_resource(corner), z=3.6 + 2)
        with pytest.raises(CollisionAhead, match=r"finger would hit the sealer \(corner of adapter B"):
            await lab.arm.pick("P1", lab.room.spot("sealer"), "short")
    await simulated("g", {"P1": "sealer"}, experiment)


async def test_a_corner_of_the_adapter_that_stands_wrong_for_the_plate(simulated):
    async def experiment(lab, tree):
        await lab.arm.pick("P1", lab.room.spot("sealer"), "short")
        push(tree.unseen.get_resource("sealer: corner of adapter B, short side"), x=-3)
        with pytest.raises(CollisionAhead, match="plate P1 would hit the sealer"):
            await lab.arm.place("P1", lab.room.spot("sealer"), "short")
    await simulated("g", {"P1": "sealer"}, experiment)


async def test_a_thing_that_only_the_plate_reaches(simulated):
    """The plate stands out 47 mm beyond the fingers. A cable hangs there."""
    spot = Room.load("g").spot("camera_reader")
    cable = {"cable": (spot.x - 2, spot.y + 45, spot.seat + 2, 4, 4, 60)}

    async def experiment(lab, tree):
        await lab.arm.pick("P1", lab.room.spot("turn.middle"), "long")
        with pytest.raises(CollisionAhead, match="plate P1 would hit cable"):
            await lab.arm.place("P1", lab.room.spot("camera_reader"), "long")
        assert tree.where("P1") == "arm"
    await simulated("g", {"P1": "turn.middle"}, experiment, obstacles=cable)


async def test_the_plate_and_the_arms_own_column(simulated):
    """PyLabRobot's own guard looks at the fingers and the forearm and finds 42 mm of air. The plate goes 38 mm into the column."""
    async def experiment(lab, tree):
        arm = lab.arm
        await lab.incubator.fetch("P1")
        await arm.pick("P1", lab.room.spot("incubator"), "long")
        here = dict(arm._known)
        into = {**here, Axis.SHOULDER: -22.6, Axis.ELBOW: 233.2, Axis.WRIST: -90.6}
        assert arm.device.arm._get_column_clearance(into)[1] > 40
        arm.device.arm._check_path_reachable(here, into)                # and it allows the whole way
        with pytest.raises(CollisionAhead, match="plate P1 would hit the arm's column"):
            await arm._move(into)
        assert tree.where("P1") == "arm"
        column, plate = (tree.tree.get_resource(name).get_absolute_location("c", "c", "c") for name in ("arm_z_column", "P1"))
        assert math.hypot(column.x - plate.x, column.y - plate.y) > 90
    await simulated("g", {"P1": "incubator"}, experiment)


# ---- the jaws

async def test_a_pen_between_the_finger_and_the_plate(simulated):
    async def experiment(lab, tree):
        plate = tree.tree.get_resource("P1")
        middle = plate.get_absolute_location("c", "c", "b")
        tree.tree.assign_child_resource(Resource("pen", 1.5, 8, 60), Coordinate(middle.x + 63.88 + 0.7, middle.y, middle.z + 6))
        with pytest.raises(CollisionAhead, match="finger would hit pen"):
            await lab.arm.pick("P1", lab.room.spot("tecan"), "short")
        assert tree.where("P1") == "tecan", "the jaws did not close"
    await simulated("g", {"P1": "tecan"}, experiment)


async def test_jaws_that_open_against_a_wall(simulated):
    async def experiment(lab, tree):
        await lab.arm._jaws(lab.arm.device.gripper.close, {})
        hand = tree.tree.get_resource("arm_gripper_finger_left").get_absolute_location("c", "c", "c")
        body = tree.tree.get_resource("arm_gripper").get_absolute_location("c", "c", "c")
        side = 1 if hand.y > body.y else -1
        tree.tree.assign_child_resource(Resource("wall beside it", 60, 10, 60), Coordinate(hand.x - 30, hand.y + side * 8 - (10 if side < 0 else 0), hand.z - 30))
        with pytest.raises(CollisionAhead, match="finger would hit wall beside it"):
            await lab.arm._open("short")
    await simulated("g", {"P1": "tecan"}, experiment)


# ---- when, and what to do

async def test_the_time_and_the_advice(simulated):
    async def experiment(lab, tree):
        arm = lab.arm
        start = await lab.clock.now()
        with pytest.raises(CollisionAhead, match="lab time") as stopped:
            await arm._move({**arm._known, Axis.RAIL: 1000})        # 2 m along the rail; the box stands in the second half
        found, end = arm.watch.reported[-1], await lab.clock.now()
        assert start + 1.5 < found["t"] and end < found["t"] + 0.5, "the time of the contact, not of the start"
        assert "Take crate away" in stopped.value.what_to_do and "start the run again" in stopped.value.what_to_do
    await simulated("g", {"P1": "tecan"}, experiment, obstacles={"crate": (2300, 1000, 900, 200, 200, 500)})


@pytest.mark.parametrize("version", "gf")
def test_every_thing_of_the_room_has_a_name_for_people(version):
    room = Room.load(version)
    for name in room.boxes:
        assert readable(name), name
    assert readable("tecan: open flap, tray out 2") == "the Tecan reader (open flap, tray out)"
    assert readable("rackB_shelf1000") == "the shelf at 1000 mm in rack B" and readable("forgotten box") is None
