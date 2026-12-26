"""The collision check alone, without our lab: known shapes with known answers, in small PyLabRobot trees."""

import math

import pytest
from pylabrobot.resources import Coordinate, Resource, cor_96_wellplate_360uL_Fb
from pylabrobot.resources.manipulator import LinkBody
from pylabrobot.resources.resource_holder import ResourceHolder

from src.plr_collisions import Allowed, Box, Checker, Move, solid_boxes
from src.plr_collisions.boxes import gaps
from src.plr_collisions.check import _Way as way_of


def room(**things) -> Resource:
    """`name=((x, y, z), (width, depth, height))`, or with a third part: the turn in degrees about its corner."""
    tree = Resource("room", 4000, 4000, 2000)
    tree.location = Coordinate.zero()
    for name, (corner, size, *turn) in things.items():
        thing = Resource(name, *size)
        thing.rotate(z=turn[0] if turn else 0)
        tree.assign_child_resource(thing, Coordinate(*corner))
    return tree


def gap(a: Box, b: Box) -> float:
    [found] = gaps(a.x, a.y, a.z, a.turn, a.size, b)
    [back] = gaps(b.x, b.y, b.z, b.turn, b.size, a)
    assert found == pytest.approx(back), "the gap is the same from both sides"
    return found


# ---- two boxes

CUBE = Box("cube", 0, 0, 0, (100, 100, 100))


@pytest.mark.parametrize("other, expected", [
    (Box("beside", 130, 0, 0, (100, 100, 100)), 30),
    (Box("above", 0, 0, 107, (100, 100, 100)), 7),
    (Box("over the corner", 103, 104, 0, (100, 100, 100)), 5),              # 3 and 4 mm: 5 along the diagonal
    (Box("beside and above", 103, 0, 104, (100, 100, 100)), 5),
    (Box("touching", 100, 0, 0, (100, 100, 100)), 0),
    (Box("overlapping", 90, 0, 0, (100, 100, 100)), -10),
    (Box("completely inside", 0, 0, 0, (10, 10, 10)), -55),                 # so far it must go until it is out
    (Box("turned, its corner points here", 125, 0, 0, (100, 100, 100), 45), 75 - 50 * math.sqrt(2)),
    (Box("turned, corner inside", 115, 0, 0, (100, 100, 100), 45), 65 - 50 * math.sqrt(2)),
])
def test_the_gap_between_two_boxes(other, expected):
    assert gap(CUBE, other) == pytest.approx(expected)


def test_a_turned_box_is_not_the_upright_box_around_it():
    """The upright box around a thin bar at 45 degrees would cover the cube; the bar itself passes 41 mm beside it."""
    bar = Box("bar", 100, 100, 0, (400, 20, 100), 135)
    assert gap(CUBE, bar) == pytest.approx(100 * math.sqrt(2) - 50 * math.sqrt(2) - 10)
    assert gap(CUBE, Box("around", 100, 100, 0, (297, 297, 100))) < 0


# ---- what is solid

def test_things_inside_a_solid_are_left_out_and_what_sticks_out_counts():
    tree = room(machine=((0, 0, 0), (500, 500, 500)), mark=((900, 0, 0), (100, 100, 0)))
    machine, mark = tree.children
    machine.assign_child_resource(Resource("inside", 100, 100, 100), Coordinate(10, 10, 10))
    machine.assign_child_resource(Resource("half outside", 100, 100, 100), Coordinate(450, 10, 10))
    mark.assign_child_resource(Resource("on the mark", 50, 50, 50), Coordinate(0, 0, 0))
    assert {box.name for box in solid_boxes(tree)} == {"machine", "half outside", "on the mark"}
    assert {box.name for box in solid_boxes(tree, {id(machine)})} == {"on the mark"}


def test_a_plate_is_one_solid_and_a_holder_is_open_from_above():
    tree = room()
    holder = ResourceHolder("holder", 140, 100, 60, child_location=Coordinate(5, 5, 20))
    tree.assign_child_resource(holder, Coordinate(100, 100, 0))
    assert [box.top for box in solid_boxes(tree)] == [60]
    holder.assign_child_resource(cor_96_wellplate_360uL_Fb("P1"))
    boxes = {box.name: box for box in solid_boxes(tree)}
    assert set(boxes) == {"holder", "P1"} and (boxes["holder"].bottom, boxes["holder"].top) == (0, 20)
    assert boxes["P1"].bottom == 20


def test_a_turned_thing_in_the_tree_is_a_turned_box():
    [box] = solid_boxes(room(bar=((100, 100, 0), (200, 20, 10), 90)))
    assert (box.x, box.y, box.z, box.turn) == pytest.approx((90, 200, 5, 90))
    tree = room(ramp=((0, 0, 0), (100, 10, 10)))
    tree.children[0].rotate(y=45)               # tilted: the upright box around it
    [box] = solid_boxes(tree)
    assert box.size == pytest.approx((110 / math.sqrt(2), 10, 110 / math.sqrt(2)))


# ---- a movement

def slide(tree, shift, allowed=(), **how):
    """Move the thing `cart` in a straight line."""
    cart = tree.get_resource("cart")
    return Checker(tree, **how).check([Move(cart, shift=shift)], allowed)


def test_a_fast_movement_cannot_jump_through_a_thin_wall():
    tree = room(cart=((0, 0, 0), (100, 100, 100)), wall=((1500, 0, 0), (1, 100, 100)))
    [found] = slide(tree, (3000, 0, 0))
    assert (found.kind, found.part, found.thing) == ("collision", "cart", "wall")
    assert found.when == pytest.approx(1400 / 3000, abs=0.001)
    assert found.at == pytest.approx((1500, 50, 50), abs=2)
    assert 3000 * found.stop <= 1400 - 5, "it can stop before the contact"
    assert tree.get_resource("cart").location == Coordinate.zero(), "nothing was moved"


@pytest.mark.parametrize("width", [2, 12])
def test_a_thin_thing_does_not_pass_a_thin_wall_either(width):
    tree = room(cart=((0, 0, 0), (width, 100, 100)), wall=((1500.3, 0, 0), (0.5, 100, 100)))
    assert [found.kind for found in slide(tree, (3000, 0, 0))] == ["collision"]


def test_touching_and_a_near_miss():
    def beside(gap, **how):
        tree = room(cart=((0, 0, 0), (100, 100, 100)), shelf=((500, 100 + gap, 0), (100, 100, 100)))
        return slide(tree, (1000, 0, 0), **how)
    assert beside(6) == []
    [close] = beside(3)
    assert (close.kind, close.gap, close.depth) == ("very close", pytest.approx(3), 0)
    assert "comes very close to shelf: 3 mm" in str(close)
    [touching] = beside(0)
    assert (touching.kind, touching.gap) == ("very close", pytest.approx(0))
    [collision] = beside(-3)
    assert (collision.kind, collision.depth) == ("collision", pytest.approx(3))
    assert beside(3, margin=2) == []


def test_every_pair_is_reported_once_and_the_first_contact_comes_first():
    tree = room(cart=((0, 0, 0), (100, 100, 100)), second=((900, 0, 0), (50, 100, 100)), first=((400, 90, 0), (50, 100, 100)))
    findings = slide(tree, (2000, 0, 0))
    assert [(found.thing, found.kind) for found in findings] == [("first", "collision"), ("second", "collision")]
    assert [found.depth for found in findings] == pytest.approx([10, 75], abs=1)     # 75: the way out, half of both widths


def test_what_hangs_on_a_moving_thing_moves_too_and_does_not_collide_with_it():
    tree = room(cart=((0, 0, 0), (100, 100, 100)), beam=((500, 0, 150), (20, 100, 20)))
    tree.get_resource("cart").assign_child_resource(Resource("load", 80, 80, 80), Coordinate(10, 10, 95))
    [found] = slide(tree, (1000, 0, 0))
    assert (found.part, found.thing) == ("load", "beam")


def test_meant_contact_is_not_reported_but_going_deeper_is():
    def cart_on(depth, *allowed):
        tree = room(cart=((0, 0, 100 - depth), (100, 100, 100)), seat=((0, 0, 0), (300, 100, 100)))
        return [found.kind for found in slide(tree, (100, 0, 0), allowed)]
    touch, enter = Allowed("seat", why="it stands there"), Allowed("seat", enter=True, why="an opening")
    assert cart_on(0) == ["very close"] and cart_on(0, touch) == []
    assert cart_on(2, touch) == ["collision"] and cart_on(2, enter) == []
    assert cart_on(2, Allowed("seat", {"another part"}, enter=True, why="not for the cart")) == ["collision"]


def test_the_walls_of_the_room():
    tree = room(cart=((100, 100, 50), (100, 100, 100)))
    assert slide(tree, (-150, 0, 0)) == []
    [found] = slide(tree, (-150, 0, 0), walls=True)
    assert (found.kind, found.thing) == ("collision", "wall at x 0") and found.when == pytest.approx(100 / 150, abs=0.01)
    assert found.at[0] == pytest.approx(0, abs=2)


# ---- joints: a two-part arm, 300 mm from joint to joint

def arm(**things):
    tree = room(**things)
    upper, fore = (LinkBody(name, 340, 40, 40, Coordinate(20, 20, 0), Coordinate(320, 20, 0)) for name in ("upper", "fore"))
    tree.assign_child_resource(upper, Coordinate(980, 980, 500))
    upper.assign_child_resource(fore, Coordinate(300, 0, 45))
    return tree, upper, fore


def test_a_turning_arm_is_followed_along_its_arc():
    """The upper arm turns by 90 degrees. A post stands on the arc of its end, but far from the straight line to the target."""
    c = 1000 + 300 * math.cos(math.radians(45))
    tree, upper, fore = arm(post=((c - 5, c - 5, 0), (10, 10, 1000)))
    findings = Checker(tree).check([Move(upper, turn=90)])
    assert {(found.part, found.thing) for found in findings} == {("upper", "post"), ("fore", "post")}
    [hit] = [found for found in findings if found.part == "upper"]
    # the arm is 20 mm wide to each side, the post 7 mm: it touches a little before 45 degrees
    assert 90 * hit.when == pytest.approx(45 - math.degrees(27 / 300), abs=1)
    assert Checker(tree).check([Move(upper, turn=20)]) == []


def test_a_thin_post_between_two_wide_steps_is_found():
    """At the end of a 2 m bar one wide step, 1 degree, is 35 mm. The post stands in the middle between two of them."""
    a = math.radians(4.5)
    tree = room(bar=((1000, 1000, 0), (2000, 4, 20)), post=((1000 + 1900 * math.cos(a), 1000 + 1900 * math.sin(a), 0), (2, 2, 100)))
    [found] = Checker(tree).check([Move(tree.get_resource("bar"), turn=10)])
    assert (found.kind, found.thing) == ("collision", "post") and 10 * found.when == pytest.approx(4.5, abs=0.2)


def test_two_joints_together_end_where_pylabrobot_puts_them():
    """The check has its own arithmetic. PyLabRobot's own `rotate` must bring every part to the same place."""
    tree, upper, fore = arm()
    hand = Resource("hand", 50, 80, 20)
    fore.assign_child_resource(hand, Coordinate(320, -20, -20))
    fore.rotate(z=30, pivot_coordinate=fore.proximal_joint)
    moves = [Move(upper, turn=70, shift=(100, 20, -30)), Move(fore, turn=-200), Move(hand, shift=(0, 7, 0))]
    tracks, before = way_of(moves).tracks([0, 1]), solid_boxes(tree)
    upper.rotate(z=70, pivot_coordinate=upper.proximal_joint)
    upper.location += Coordinate(100, 20, -30)
    fore.rotate(z=-200, pivot_coordinate=fore.proximal_joint)
    hand.location += Coordinate(0, 7, 0)
    after = solid_boxes(tree)
    assert {box.name for box in after} == {"upper", "fore", "hand"}
    for track, *boxes in zip(tracks, before, after, strict=True):
        for step, box in enumerate(boxes):
            mine = track[step]
            assert mine.name == box.name
            assert (mine.x, mine.y, mine.z, mine.turn % 360) == pytest.approx((box.x, box.y, box.z, box.turn % 360)), (box.name, step)


def test_a_folding_arm_and_a_box_that_only_the_fore_arm_reaches():
    tree, upper, fore = arm(box=((1290, 1150, 540), (60, 60, 60)))
    [found] = Checker(tree, names={"fore": "the forearm"}.get).check([Move(fore, turn=120)])
    assert str(found).startswith("the forearm would hit box at x 1") and " mm deep in this movement)" in str(found)


def test_moving_away_from_a_thing_that_is_near_is_allowed():
    tree = room(cart=((0, 0, 0), (100, 100, 100)), wall=((-101, 0, 0), (100, 100, 100)))
    assert [found.kind for found in slide(tree, (500, 0, 0))] == ["very close"]



def test_a_checker_that_is_used_again_sees_what_has_changed():
    tree = room(cart=((0, 0, 0), (100, 100, 100)), table=((400, 0, 0), (100, 100, 100)), post=((700, 0, 0), (100, 100, 100)))
    checker, [cart, table, post] = Checker(tree), tree.children

    def hits():
        return [found.thing for found in checker.check([Move(cart, shift=(1000, 0, 0))])]
    assert hits() == ["table", "post"]
    post.location = Coordinate(700, 500, 0)
    assert hits() == ["table"]
    post.unassign()
    table.assign_child_resource(post, Coordinate(300, 0, 0))        # it hangs on the table now, at its first place in the room
    assert hits() == ["table", "post"]
    table.location = Coordinate(400, 500, 0)                        # and goes away with it
    assert hits() == []


def test_a_link_with_a_narrow_round_end_is_not_a_full_box():
    """PyLabRobot says where the joints of a link are. Its ends are round about them: here with a radius of 50 and of 20 mm."""
    tree = room()
    link = LinkBody("link", 370, 100, 40, Coordinate(50, 50, 0), Coordinate(350, 50, 0))
    tree.assign_child_resource(link, Coordinate(1000, 1000, 500))
    parts = solid_boxes(tree)
    assert {box.name for box in parts} == {"link"} and len(parts) > 1

    def covered(x, y):
        point = Box("point", 1000 + x, 1050 + y, 520, (0.01, 0.01, 0.01))
        return min(gap(box, point) for box in parts) < 0
    # nothing of the real shape is missing ...
    for angle in range(0, 360, 5):
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        assert covered(50 + 49.9 * c, 49.9 * s) and covered(350 + 19.9 * c, 19.9 * s)
    assert covered(200, 34.9)
    # ... and the corner beside the narrow end is free
    assert not covered(345, 35) and not covered(300, 45)
    tree.assign_child_resource(Resource("post", 10, 10, 1000), Coordinate(1340, 1090, 0))
    assert Checker(tree).check([Move(link, turn=1)]) == []
    [found] = Checker(tree).check([Move(link, turn=20)])        # one finding, although the link has several boxes
    assert (found.part, found.thing) == ("link", "post")
