"""The 3D model of the BenchCel 4R: files, sizes, motions, reach and the plates in the racks. No Blender, no browser, no internet."""

import math

import pytest
from pylabrobot.agilent.benchcel.labware import DEFAULT_MIN_ROBOT_GRIPPER_OFFSET
from pylabrobot.resources import Plate
from pylabrobot.resources.corning import cor_96_wellplate_360uL_Fb

from src.plr_models.benchcel_4r.resource import FOLDER, BenchCel4R
from src.plr_models.common.check import check_files, read_glb

PIVOT = (432, 61.5, 293.5)


@pytest.fixture
def machine():
    return BenchCel4R("b")


def middle(resource, z="b"):
    p = resource.get_absolute_location("c", "c", z)
    return p.x, p.y, p.z


def simple_plate(name, height=14.0):
    return Plate(name, 127.76, 85.48, height, ordered_items={})


def test_files_and_spec_agree():
    assert check_files(FOLDER) == []


def test_the_outer_size_is_the_published_one(machine):
    assert (machine.get_size_x(), machine.get_size_y(), machine.get_size_z()) == (864, 203, 1260)
    body, rack = read_glb(FOLDER / "body.glb"), read_glb(FOLDER / "rack.glb")
    assert body["max"][0] == pytest.approx(864, abs=1)
    assert body["max"][2] == pytest.approx(608, abs=1)                      # the published height without racks
    assert machine.racks[1].location.z + rack["size"][2] == pytest.approx(1260, abs=1)


def test_the_stacks_stand_at_the_places_the_makers_screen_shows(machine):
    """Stacker 3 of 6 stands at x = -107.95; so do the two inner ones of four, left and right of the middle."""
    assert machine.axes_for_stack(2)["x"] == pytest.approx(-107.95) and machine.axes_for_stack(3)["x"] == pytest.approx(107.95)
    for number in (1, 2, 3, 4):
        assert machine.axes_for_stack(number)["z"] == pytest.approx(95.4, abs=0.2)
        machine.go_to_stack(number)
        assert middle(machine.gripper_place) == pytest.approx(middle(machine.stacks[number])[:0] + (machine.stack_x(number), 61.5, 587.7), abs=0.2)


def test_racks_are_one_pitch_apart(machine):
    places = [machine.racks[n].location.x for n in (1, 2, 3, 4)]
    assert [b - a for a, b in zip(places, places[1:])] == pytest.approx([215.9] * 3, abs=0.05)


def test_the_limits_are_those_of_the_real_machine(machine):
    for axis, low, high in (("x", -360.9, 360.9), ("z", -1.5, 104), ("theta", -115, 115), ("gripper", -1.5, 11)):
        for value in (low, high):
            machine.set_axes(**{axis: value})
            assert machine.axes[axis] == pytest.approx(value)
        for value in (low - 0.5, high + 0.5):
            with pytest.raises(ValueError):
                machine.set_axes(**{axis: value})


def test_a_refused_move_leaves_everything_where_it_was(machine):
    machine.set_axes(x=50, z=20, theta=30)
    before = machine.axes
    with pytest.raises(ValueError):
        machine.set_axes(x=100, z=50, theta=120)
    assert machine.axes == pytest.approx(before)


@pytest.mark.parametrize("theta", [-115, -90, -37, 0, 1, 20, 90, 115])
def test_the_plate_goes_round_the_pivot_and_stays_level(machine, theta):
    plate = cor_96_wellplate_360uL_Fb("p")
    machine.gripper_place.assign_child_resource(plate)
    machine.set_axes(theta=theta)
    angle = math.radians(theta)
    x, y, z = middle(machine.gripper_place)
    assert (x, y) == pytest.approx((432 - 224.1 * math.sin(angle), 61.5), abs=0.01)                 # plus = to the left
    assert z == pytest.approx(PIVOT[2] + 224.1 * math.cos(angle) - 20.3 - 5, abs=0.15)              # hangs under the joint
    assert middle(plate) == pytest.approx((x, y, z), abs=0.05)
    turned = plate.get_absolute_rotation()
    assert [v % 360 for v in (turned.x, turned.y, turned.z)] == pytest.approx([0, 0, 0], abs=1e-6)


@pytest.mark.parametrize("theta", [-90, -10, 0, 45, 115])
def test_the_fingers_stay_on_both_sides_of_the_plate(machine, theta):
    machine.set_axes(theta=theta, x=33, z=44)
    machine.hold()
    front, back = machine.fingers
    x, _, z = middle(machine.gripper_place)
    for finger in (front, back):
        fx, _, _ = middle(finger)
        assert fx == pytest.approx(x, abs=0.1)
        assert finger.get_absolute_rotation().y % 360 == pytest.approx(0, abs=1e-6)
        assert finger.get_absolute_location("l", "f", "b").z == pytest.approx(z + 5 - 3.7, abs=0.3)
    gap = back.get_absolute_location().y - front.get_absolute_location(y="b").y
    assert gap == pytest.approx(85.48, abs=0.05)
    machine.open_gripper()
    assert back.get_absolute_location().y - front.get_absolute_location(y="b").y == pytest.approx(88, abs=0.05)


def test_the_plate_travels_with_every_axis(machine):
    plate = simple_plate("p")
    machine.gripper_place.assign_child_resource(plate)
    start = middle(plate)
    machine.set_axes(x=-100, z=50)
    assert middle(plate) == pytest.approx((start[0] - 100, start[1], start[2] + 50), abs=0.01)


def test_grip_height_is_the_one_of_the_driver(machine):
    assert machine.grip_drop == DEFAULT_MIN_ROBOT_GRIPPER_OFFSET


@pytest.mark.parametrize("x, seat", [(-140, 200), (-60, 268), (-150, 300), (1004, 200), (900, 340)])
def test_a_place_beside_the_machine_is_reached_exactly(machine, x, seat):
    machine.set_axes(**machine.axes_for_place(x, seat))
    assert middle(machine.gripper_place) == pytest.approx((x, 61.5, seat), abs=0.05)
    assert (machine.arms.value > 0) == (x < 432)


def test_a_place_too_far_or_too_low_is_refused(machine):
    level = machine.plate_height - 224.1
    reach = 432 - 360.9 - 224.1
    machine.axes_for_place(reach + 0.1, level)
    for x, seat in ((reach - 1, level), (-140, 150), (0, 900)):
        with pytest.raises(ValueError):
            machine.axes_for_place(x, seat)


def test_plates_come_out_of_a_rack_from_below(machine):
    stack = machine.stacks[2]
    plates = [simple_plate(f"p{i}") for i in range(3)]
    for plate in plates:
        stack.assign_child_resource(plate)
    assert stack.lowest is plates[2]
    assert [middle(p)[2] for p in plates] == pytest.approx([587.7 + 28, 587.7 + 14, 587.7])
    assert middle(plates[0])[:2] == pytest.approx((machine.stack_x(2), 61.5))
    with pytest.raises(ValueError):
        stack.unassign_child_resource(plates[0])
    machine.gripper_place.assign_child_resource(plates[2])
    assert [middle(p)[2] for p in plates[:2]] == pytest.approx([587.7 + 14, 587.7])


def test_nested_plates_stand_closer(machine):
    stack = machine.stacks[1]
    for i in range(3):
        stack.assign_child_resource(Plate(f"n{i}", 127.76, 85.48, 14.35, ordered_items={}, stacking_z_height=13.0))
    assert [round(p.location.z, 2) for p in stack.children] == [26, 13, 0]


def test_a_rack_holds_the_published_47_plates(machine):
    stack = machine.stacks[4]
    for i in range(47):
        stack.assign_child_resource(simple_plate(f"p{i}"))
    with pytest.raises(ValueError, match="full"):
        stack.assign_child_resource(simple_plate("one more"))
    assert len(stack.children) == 47
    assert middle(stack.children[0], "t")[2] < 1260


def test_clamps_open_outwards_and_shelves_go_under_the_plate(machine):
    left, right = machine.clamps[1]
    closed = left.get_absolute_location("r").x, right.get_absolute_location().x
    assert closed[1] - closed[0] == pytest.approx(127.9, abs=0.2)           # a plate of 127.76 mm between the bars
    centre = machine.stack_x(1)
    shelf_left, shelf_right = machine.shelves[1]
    edge = 127.76 / 2
    assert shelf_left.get_absolute_location("r").x < centre - edge and shelf_right.get_absolute_location().x > centre + edge
    machine.extend_shelves(1)
    assert shelf_left.get_absolute_location("r").x > centre - edge and shelf_right.get_absolute_location().x < centre + edge
    assert shelf_left.get_absolute_location(z="t").z < 587.7
    machine.open_clamps(1)
    for clamp, sign in ((left, 1), (right, -1)):
        assert (clamp.get_absolute_rotation().y + 180) % 360 - 180 == pytest.approx(sign * 1.8)
        x, _, z = clamp.motion["pivot"]
        assert abs(clamp.pivot.z - clamp.get_size_z()) < 2                  # the hinge is at the upper end of the tab


def test_a_rack_goes_away_with_its_plates_and_comes_back(machine):
    plate = simple_plate("p")
    machine.stacks[3].assign_child_resource(plate)
    place = middle(plate)
    rack = machine.take_rack(3)
    assert rack.parent is None and plate.parent is machine.stacks[3]
    machine.put_rack(3)
    assert middle(plate) == pytest.approx(place)


def test_lamps(machine):
    machine.show(2, "blue")
    shown = machine.lamps[2].colours
    assert shown["blue"].location.z == 0 and shown["green"].location.z < 0
    machine.show(2, None)
    assert all(part.location.z < 0 for part in shown.values())


def test_there_is_no_fifth_stack(machine):
    with pytest.raises(ValueError):
        machine.go_to_stack(5)
