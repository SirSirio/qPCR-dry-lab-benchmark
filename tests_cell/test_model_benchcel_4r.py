"""The 3D model of the BenchCel 4R: files, sizes, motions, reach and the plates in the racks. No Blender, no browser, no internet."""

import math

import pytest
from pylabrobot.agilent.benchcel import BenchCel4R as Driver
from pylabrobot.agilent.benchcel.labware import calculate_robot_gripper_offset
from pylabrobot.resources import Coordinate, Plate, Resource, ResourceHolder
from pylabrobot.resources.corning import cor_96_wellplate_360uL_Fb

from src.plr_models.benchcel_4r.resource import FOLDER, BenchCel4R, BenchCel4RModel, RackStack
from src.plr_models.common.check import advice, check_files, read_glb

PIVOT = (432, 61.5, 293.5)


@pytest.fixture
def machine():
    return BenchCel4RModel("b")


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
        assert middle(machine.gripper_place) == pytest.approx(middle(machine.stacks[number])[:0] + (machine.stack_x(number), 61.5, 584.8), abs=0.2)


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
    assert z == pytest.approx(PIVOT[2] + 224.1 * math.cos(angle) - 20.3 - 8, abs=0.15)              # hangs under the joint
    assert middle(plate) == pytest.approx((x, y, z), abs=0.05)
    turned = plate.get_absolute_rotation()
    assert [v % 360 for v in (turned.x, turned.y, turned.z)] == pytest.approx([0, 0, 0], abs=1e-6)


@pytest.mark.parametrize("theta", [-90, -10, 0, 45, 115])
def test_the_fingers_stay_on_both_sides_of_the_plate(machine, theta):
    machine.set_axes(theta=theta, x=33, z=44)
    front, back = machine.fingers
    x, _, z = middle(machine.gripper_place)

    def gap():
        return back.get_absolute_location().y - front.get_absolute_location(y="b").y

    assert gap() == pytest.approx(88, abs=0.05) and machine.pin_gap == 88        # open = -1, as the maker says
    machine.hold()
    assert machine.axes["gripper"] == pytest.approx(6.5) and gap() == pytest.approx(80.5, abs=0.05)
    machine.hold(stack=True)
    assert machine.axes["gripper"] == pytest.approx(7.0)
    for finger in (front, back):
        assert middle(finger)[0] == pytest.approx(x, abs=0.1)
        assert finger.get_absolute_rotation().y % 360 == pytest.approx(0, abs=1e-6)
        assert finger.get_absolute_location("l", "f", "b").z == pytest.approx(z + 8 - 3.7, abs=0.3)


def test_front_and_back_are_not_mixed_up(machine):
    """The body of a finger is on the side of its arm, the pins point to the plate."""
    front, back = machine.fingers
    assert middle(front)[1] < 61.5 - 40 and middle(back)[1] > 61.5 + 40


def test_the_plate_travels_with_every_axis(machine):
    plate = simple_plate("p")
    machine.gripper_place.assign_child_resource(plate)
    start = middle(plate)
    machine.set_axes(x=-100, z=50)
    assert middle(plate) == pytest.approx((start[0] - 100, start[1], start[2] + 50), abs=0.01)


def test_grip_height_is_the_one_of_the_driver(machine):
    assert calculate_robot_gripper_offset(14.2) == 8
    assert machine.fingers[0].get_absolute_location("c", "c", "b").z + 3.7 - middle(machine.gripper_place)[2] == pytest.approx(8, abs=0.3)


@pytest.mark.parametrize("x, seat", [(-140, 200), (-142, 200), (-60, 268), (-150, 300), (1004, 200), (900, 340), (-100, 420)])
def test_a_place_beside_the_machine_is_reached_exactly(machine, x, seat):
    machine.set_axes(**machine.axes_for_place(x, seat))
    assert middle(machine.gripper_place) == pytest.approx((x, 61.5, seat), abs=0.05)
    assert (machine.arms.value > 0) == (x < 432)
    assert machine.head.value >= 0                                          # the maker: more than -1.5
    assert round(machine.arms.value, 1) == machine.arms.value               # PyLabRobot's viewer rounds to 0.1


def test_a_place_too_far_or_too_low_is_refused(machine):
    level = machine.plate_height - 224.1
    reach = 432 - 360.9 - 224.1
    machine.axes_for_place(reach + 0.3, level)
    for x, seat in ((reach - 1, level), (-140, 160), (0, 900)):
        with pytest.raises(ValueError):
            machine.axes_for_place(x, seat)


def test_plates_come_out_of_a_rack_from_below(machine):
    stack = machine.stacks[2]
    plates = [simple_plate(f"p{i}") for i in range(3)]
    for plate in plates:
        stack.assign_child_resource(plate)
    assert stack.lowest is plates[2]
    assert [middle(p)[2] for p in plates] == pytest.approx([584.8 + 28, 584.8 + 14, 584.8])
    assert middle(plates[0])[:2] == pytest.approx((machine.stack_x(2), 61.5))
    with pytest.raises(ValueError):
        stack.unassign_child_resource(plates[0])
    machine.gripper_place.assign_child_resource(plates[2])
    assert [middle(p)[2] for p in plates[:2]] == pytest.approx([584.8 + 14, 584.8])


def test_nested_plates_stand_closer(machine):
    stack = machine.stacks[1]
    for i in range(3):
        stack.assign_child_resource(Plate(f"n{i}", 127.76, 85.48, 14.35, ordered_items={}, stacking_z_height=13.0))
    assert [round(middle(p)[2] - 584.8, 2) for p in stack.children] == [26, 13, 0]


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
    assert shelf_left.get_absolute_location(z="t").z == pytest.approx(584.8 - 6.5, abs=0.05)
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


# ------------------------------------------------------------------------------------------------ whole ways of a plate
def fill(machine, number, count, height=14.0):
    plates = [simple_plate(f"s{number}_{i}", height) for i in range(count)]
    for plate in plates:
        machine.stacks[number].assign_child_resource(plate)
    return plates


def test_a_plate_goes_from_a_stack_to_a_place_and_back(machine):
    room = Resource("room", 3000, 3000, 3000)
    room.assign_child_resource(machine, location=Coordinate(1000, 1000, 700))
    nest = ResourceHolder("nest", 127.76, 85.48, 0)
    room.assign_child_resource(nest, location=Coordinate(1000 - 140 - 63.88, 1000 + 61.5 - 42.74, 700 + 200))
    plates = fill(machine, 1, 3)
    before = {plate.name: middle(plate) for plate in plates}
    seconds = sum(machine.play(machine.downstack(1) + machine.place(-140, 200, nest)))
    assert nest.resource is plates[2] and machine.gripper_place.resource is None
    assert 4 < seconds < 12                                                 # the maker says about 8
    assert [middle(p)[2] for p in plates[:2]] == pytest.approx([700 + 578.3 + 14, 700 + 578.3])          # on the shelves now
    for _ in machine.play(machine.pick(-140, 200, nest)):
        pass
    for _ in machine.play(machine.upstack(1)):
        pass
    assert nest.resource is None and machine.stacks[1].lowest is plates[2]
    assert {plate.name: middle(plate) for plate in plates} == {name: pytest.approx(place, abs=0.05) for name, place in before.items()}
    assert all(clamp.value == 0 for clamp in machine.clamps[1]) and all(shelf.value == 0 for shelf in machine.shelves[1])


def test_no_plate_ever_jumps(machine):
    """In every small move each plate goes less than a few millimetres; the stack comes down with the robot."""
    plates = fill(machine, 2, 4)
    last, longest, lowest_lift = {p.name: middle(p) for p in plates}, 0, 0
    steps = machine.downstack(2)
    for _ in machine.play(steps, every=0.01):
        now = {p.name: middle(p) for p in plates}
        longest = max(longest, *(math.dist(last[name], now[name]) for name in now))
        if machine.gripper_place.resource is None:
            lowest_lift = min(lowest_lift, machine.stacks[2].value)
        last = now
    assert longest < 1.5
    assert lowest_lift == pytest.approx(-6.5 - 14)
    for _ in machine.play(machine.upstack(2), every=0.01):
        now = {p.name: middle(p) for p in plates}
        assert max(math.dist(last[name], now[name]) for name in now) < 1.5
        last = now


def test_the_robot_carries_the_whole_stack(machine):
    """While stack and head move together, the fingers stay at the same height of the lowest plate."""
    plates = fill(machine, 3, 2)
    carried = [s for s in machine.downstack(3) if "stack_3" in (s.part, *dict(s.together))]
    assert [round({s.part: s.value, **dict(s.together)}["stack_3"], 1) for s in carried] == [-6.5, 4.5, 0, -20.5]
    grips = set()
    for step in machine.downstack(3):
        for _ in machine.play([step]):
            if step in carried[1:3]:
                grips.add(round(middle(machine.gripper_place)[2] - middle(plates[1])[2], 2))
    assert grips == {-5.5}                                                  # the first, low grip


def test_the_second_plate_comes_from_the_shelves(machine):
    fill(machine, 1, 3)
    for _ in machine.play(machine.downstack(1)):
        pass
    machine.gripper_place.resource.unassign()
    first = machine.downstack(1)
    assert "stack_1" not in dict(first[2].together) and machine.stacks[1].value == pytest.approx(-6.5)
    for _ in range(2):
        for _ in machine.play(machine.downstack(1)):
            pass
        machine.gripper_place.resource.unassign()
    assert machine.stacks[1].lowest is None
    with pytest.raises(ValueError, match="empty"):
        machine.downstack(1)
    machine.gripper_place.assign_child_resource(simple_plate("new"))
    for _ in machine.play(machine.upstack(1)):
        pass
    assert middle(machine.stacks[1].lowest)[2] == pytest.approx(584.8)


def test_planning_moves_nothing(machine):
    fill(machine, 1, 2)
    before = {name: part.value for name, part in machine.parts.items() if hasattr(part, "value")}
    machine.downstack(1)
    machine.pick(-100, 280, ResourceHolder("n", 127.76, 85.48, 0))
    assert before == {name: part.value for name, part in machine.parts.items() if hasattr(part, "value")}


@pytest.mark.parametrize("seat", [180, 200, 280, 380, 420])
def test_the_arms_never_touch_the_stacker_heads_beside_a_stack(machine, seat):
    """Under the heads (lower edge 556) the upper end of the arms, 16.3 above the joint, stays lower while they swing or travel."""
    fill(machine, 1, 2)
    nest = ResourceHolder("nest", 127.76, 85.48, 0)
    down = machine.downstack(1)
    for _ in machine.play(down):
        pass
    for step in machine.place(-100, seat, nest):
        for _ in machine.play([step] if step.part != "plate" else []):
            top = 293.5 + machine.head.value + 224.1 * math.cos(math.radians(machine.arms.value)) + 16.3
            assert top < 556 or machine.arms.value == 0 and machine.head.value <= 10
    machine.gripper_place.resource.unassign()
    machine.gripper_place.assign_child_resource(simple_plate("other"))
    way = machine.upstack(3)
    for step in way:
        if step.part == "head" and machine.arms.value == 0 and machine.head.value == 10:
            break                                                           # it stands under stack 3 now
        lowest = middle(machine.gripper_place)[2]
        for _ in machine.play([step] if step.part != "plate" else []):
            top = 293.5 + machine.head.value + 224.1 * math.cos(math.radians(machine.arms.value)) + 16.3
            assert top < 556
            assert abs(machine.arms.value) <= 60 or middle(machine.gripper_place)[2] >= lowest - 1e-6      # never down onto the holder


def test_pass_plate_refuses_a_jump(machine):
    plate, = fill(machine, 1, 1)
    step = next(s for s in machine.downstack(1) if s.part == "plate")
    with pytest.raises(ValueError, match="jump"):
        machine.pass_plate(step)                                            # the robot is still in the middle
    assert machine.stacks[1].lowest is plate


def test_wrong_plates_are_refused(machine):
    turned = simple_plate("turned")
    turned.rotate(z=90)
    for place in (machine.stacks[2], machine.gripper_place):
        for wrong in (turned, Resource("box", 90, 90, 90)):
            with pytest.raises(ValueError, match="long side"):
                place.assign_child_resource(wrong)


def test_a_rack_on_the_shelves_stays(machine):
    fill(machine, 1, 2)
    for _ in machine.play(machine.downstack(1)):
        pass
    with pytest.raises(ValueError, match="shelves"):
        machine.take_rack(1)


# ------------------------------------------------------------------------------------------------ name, saving, shield
def test_the_name_is_not_the_one_of_the_driver():
    assert BenchCel4RModel.__name__ != Driver.__name__
    assert BenchCel4R is BenchCel4RModel                                    # the first name still works


def test_saved_and_loaded_it_is_the_same(machine):
    plates = fill(machine, 1, 3)
    for _ in machine.play(machine.downstack(1)):
        pass
    machine.set_axes(theta=33, x=12)
    again = Resource.deserialize(machine.serialize())
    assert type(again) is BenchCel4RModel and again.axes == pytest.approx(machine.axes)
    assert again.stacks[1].value == pytest.approx(-6.5) and [p.name for p in again.stacks[1].children] == [p.name for p in plates[:2]]
    for plate in plates:
        assert middle(again.get_resource(plate.name)) == pytest.approx(middle(plate), abs=0.01)
    again.set_axes(theta=-70)
    machine.set_axes(theta=-70)
    for name in ("b_finger_front", "b_finger_back", "b_in_gripper"):
        assert middle(again.get_resource(name)) == pytest.approx(middle(machine.get_resource(name)), abs=0.01)


def test_the_shield_can_be_left_out(machine):
    assert machine.has_resource("b_shield_left") and read_glb(FOLDER / "shield_left.glb")["size"][0] == pytest.approx(435.6, abs=1)
    bare = BenchCel4RModel("bare", shield=False)
    assert not any("shield" in r.name for r in bare.get_all_children())
    assert not any("shield" in r.name for r in Resource.deserialize(bare.serialize()).get_all_children())
    assert isinstance(bare.stacks[1], RackStack)


# ------------------------------------------------------------------------------------------------ the numbers behind the shapes
def test_important_numbers_are_measured_in_the_shapes():
    spec = machine_spec()
    assert len(spec["probes"]) >= 35 and advice(FOLDER) == []
    glbs = {probe["glb"] for probe in spec["probes"]}
    assert {"body.glb", "arms.glb", "finger_front.glb", "finger_back.glb", "shelf_left.glb", "clamp_right.glb", "rack.glb"} <= glbs


def test_every_source_can_be_found():
    for feature in machine_spec()["features"]:
        text = feature["source"]
        assert "http" in text or "pylabrobot" in text or feature["label"] == "estimate" or "rack seat" in text or "riser" in text, feature["what"]


def test_what_stands_around_the_hand_over_place():
    solid = {box["what"]: box["box"] for box in machine_spec()["solid"]}
    assert solid["safety shields"][1] == -16                                # an arm must stay in front of this
    for low_high in solid.values():
        assert all(a < b for a, b in zip(low_high[:3], low_high[3:]))


def machine_spec():
    return BenchCel4RModel("s").spec
