"""What is compared with what, and what is said about it: things that move together, what a hand carries, exceptions, four kinds of findings."""

import pytest
from pylabrobot.resources import Coordinate, Resource
from pylabrobot.resources.end_effector import MechanicalGripper
from pylabrobot.resources.manipulator import LinkBody

from src.plr_collisions import Allowed, Checker, Move


def room(**things) -> Resource:
    """`name=((x, y, z), (width, depth, height))`"""
    tree = Resource("room", 4000, 4000, 2000)
    tree.location = Coordinate.zero()
    for name, (corner, size) in things.items():
        tree.assign_child_resource(Resource(name, *size), Coordinate(*corner))
    return tree


def slide(tree, shift, allowed=(), **how):
    return Checker(tree, **how).check([Move(tree.get_resource("cart"), shift=shift)], allowed)


# ---- four kinds

def test_touching_is_said_as_it_is():
    def beside(gap):
        tree = room(cart=((0, 0, 0), (100, 100, 100)), shelf=((500, 100 + gap, 0), (100, 100, 100)))
        [found] = slide(tree, (1000, 0, 0))
        return found.kind, str(found)
    assert beside(0.4) == ("very close", "cart comes very close to shelf: 0.4 mm, at x 500, y 100, height 50 mm")
    for gap in (0, -0.4):
        kind, text = beside(gap)
        assert kind == "touches" and text.startswith("cart would touch shelf at x ")
    assert beside(-0.6)[0] == "collision"


def test_who_stands_in_something_may_leave_but_not_go_deeper():
    tree = room(cart=((0, 0, 0), (100, 100, 100)), wall=((-80, 0, 0), (100, 100, 100)))     # 20 mm inside
    [out] = slide(tree, (500, 0, 0))
    assert out.kind == "stands in" and str(out).startswith("cart stands in wall already, at x ")
    [deeper] = slide(tree, (-30, 0, 0))
    assert deeper.kind == "collision" and deeper.stop == 0 and "would go deeper into wall" in str(deeper)
    # first a little out, then through another thing: that one is a collision
    tree.assign_child_resource(Resource("post", 10, 100, 100), Coordinate(300, 0, 0))
    assert [(found.kind, found.thing) for found in slide(tree, (500, 0, 0))] == [("collision", "post"), ("stands in", "wall")]


# ---- exceptions

def test_an_exception_says_how_near():
    def over_the_tray(gap, *allowed):
        tree = room(cart=((-200, 0, 100 + gap), (100, 100, 100)), tray=((0, 0, 0), (300, 100, 100)))
        return [found.kind for found in slide(tree, (250, 0, 0), allowed)]
    three = Allowed("tray", nearest=3, why="the fingers pass 3.5 mm above it")
    assert over_the_tray(3.5) == ["very close"] and over_the_tray(3.5, three) == []
    assert over_the_tray(2, three) == ["very close"] and over_the_tray(0, three) == ["touches"] and over_the_tray(-2, three) == ["collision"]
    touch = Allowed("tray", why="it stands on it")
    assert over_the_tray(0, touch) == [] and over_the_tray(-0.4, touch) == ["touches"] and over_the_tray(-2, touch) == ["collision"]


def test_an_exception_takes_the_thing_itself_and_refuses_a_wrong_name():
    tree = room(cart=((0, 0, 98), (100, 100, 100)), seat=((0, 0, 0), (300, 100, 100)))
    assert slide(tree, (100, 0, 0), [Allowed(tree.get_resource("seat"), enter=True, why="an opening")]) == []
    with pytest.raises(ValueError, match="there is no 'saet'"):
        slide(tree, (100, 0, 0), [Allowed("saet", enter=True, why="a typing mistake")])


# ---- things that move at the same time

def two_carts():
    return room(left=((0, 0, 0), (100, 100, 100)), right=((1000, 0, 0), (100, 100, 100)))


def test_two_that_move_towards_each_other_meet_in_the_middle():
    tree = two_carts()
    left, right = tree.children
    [found] = Checker(tree).check([Move(left, shift=(500, 0, 0)), Move(right, shift=(-500, 0, 0))])
    assert (found.kind, found.part, found.thing) == ("collision", "left", "right")
    assert found.when == pytest.approx(0.9, abs=0.01) and found.at[0] == pytest.approx(550, abs=2)
    assert 1000 * found.stop <= 900 - 5


def test_two_that_move_side_by_side_do_not_meet():
    """Each goes where the other has been. Only the same moment counts."""
    tree = two_carts()
    left, right = tree.children
    assert Checker(tree).check([Move(left, shift=(1500, 0, 0)), Move(right, shift=(1500, 0, 0))]) == []


# ---- what a hand carries, against the arm itself

def arm_with_a_plate(plate_length=130):
    """A column, a link of 200 mm that turns beside it, and a gripper with a plate at its end."""
    tree = room()
    foot = Resource("foot", 400, 400, 10)
    tree.assign_child_resource(foot, Coordinate(1000, 1000, 0))
    column = Resource("column", 100, 100, 800)
    foot.assign_child_resource(column, Coordinate(0, 0, 10))
    link = LinkBody("link", 240, 40, 40, Coordinate(20, 20, 0), Coordinate(220, 20, 0))
    column.assign_child_resource(link, Coordinate(20, 30, 400))
    finger = [Resource(f"finger_{side}", 60, 8, 30) for side in ("left", "right")]
    gripper = MechanicalGripper("gripper", Coordinate(20, 40, 50), Coordinate(100, 0, -40), Resource("body", 60, 80, 45),
                                Coordinate.zero(), finger, Coordinate(80, 0, -10), (50, 120))
    link.assign_child_resource(gripper, Coordinate(200, -20, -55))
    gripper.jaw_width = 85
    if plate_length:
        gripper.assign_child_resource(Resource("plate", plate_length, 85, 14), Coordinate(120 - 65, 40 - 42.5, -5))
    return tree, foot, link, gripper


def test_the_plate_in_the_hand_is_looked_at_against_the_arms_own_column():
    """The hand folds back over the arm. Its fingers end before the column, but the plate stands out further."""
    tree, foot, link, gripper = arm_with_a_plate()
    found = Checker(tree, foot).check([Move(gripper, turn=180)])
    assert ("collision", "plate", "column") in [(one.kind, one.part, one.thing) for one in found], found
    assert {one.part for one in found} == {"plate"}, "the arm's own parts are the business of its driver"
    tree, foot, link, gripper = arm_with_a_plate(plate_length=0)
    assert Checker(tree, foot).check([Move(gripper, turn=180)]) == []


def test_the_plate_in_the_hand_and_an_arm_part_that_moves_too():
    """The link turns away under the plate that the gripper brings back: both move, and they meet on the way."""
    tree, foot, link, gripper = arm_with_a_plate()
    link.assign_child_resource(Resource("motor", 60, 60, 80), Coordinate(60, 70, -80))       # stands beside the link, as high as the plate
    found = Checker(tree, foot).check([Move(link, turn=20), Move(gripper, turn=150)])
    assert ("plate", "motor") in {(one.part, one.thing) for one in found if one.kind == "collision"}, found


def test_the_plate_in_the_hand_is_not_looked_at_against_the_hand():
    tree, foot, link, gripper = arm_with_a_plate()
    assert Checker(tree, foot).check([Move(gripper, turn=30)]) == []
    assert Checker(tree, foot).check([Move(foot, shift=(500, 0, 0))]) == [], "they travel together"


def test_the_hand_may_be_named_if_it_is_no_gripper_of_pylabrobot():
    tree = room()
    post, hand = Resource("post", 50, 50, 500), Resource("hand", 60, 60, 20)
    tree.assign_child_resource(post, Coordinate(1000, 1000, 0))
    post.assign_child_resource(hand, Coordinate(200, 0, 300))
    hand.assign_child_resource(Resource("load", 60, 60, 60), Coordinate(-30, 0, -60))
    moves = [Move(hand, shift=(-130, 0, 0))]
    assert Checker(tree, post).check(moves) == []
    assert [(found.part, found.thing) for found in Checker(tree, post, hand=hand).check(moves)] == [("load", "post")]


# ---- the picture

def test_the_picture_shows_the_whole_link():
    tree = room(post=((1190, 1200, 0), (10, 10, 500)))
    link = LinkBody("link", 340, 40, 40, Coordinate(20, 20, 0), Coordinate(320, 20, 0))
    tree.assign_child_resource(link, Coordinate(980, 980, 100))
    [found] = Checker(tree).check([Move(link, turn=90)])
    part, thing = found.boxes
    assert part.size == (340, 40, 40) and all(type(number) is float for number in (*part.size, part.x, *found.at))
