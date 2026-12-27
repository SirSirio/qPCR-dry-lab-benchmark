"""The room files: every place, how the arm gets there, and the arm's own arithmetic."""

import json
import math

import pytest

from src.cell.rooms import export
from src.cell.rooms.room import (CARRIAGE_START, GRIP_ABOVE_SEAT, IN_FRONT, Room, driver_joints, forward, inverse,
                                 way_in)

PLACES = {      # name in code -> station in the layout of room G
    "incubator": "Cytomat warm, above", "cold": "Cytomat cold, below",
    "centrifuge.bucket1": "MicroSpin", "centrifuge.bucket2": "MicroSpin",
    "robot.in": "pipetting robot, spot A", "robot.out": "pipetting robot, spot B",
    "camera_reader": "Cytation 5", "tecan": "Tecan reader", "sealer": "Sealer a4S", "capper": "IntelliXcap 96",
    "freezer": "Freezer STX44-DF", "stacker": "BenchCel nest", "waste": "waste bin", "rescue": "rescue place, front",
    "turn.left": "turning place, left", "turn.middle": "turning place, middle", "turn.right": "turning place, right",
}


@pytest.fixture(params=["g", "f"])
def room(request) -> Room:
    return Room.load(request.param)


def every_way(room: Room):
    for place in room.places():
        spot = room.spot(place)
        for grip, ways in spot.grips.items():
            for way in ways:
                yield spot, grip, way


def apart(a: float, b: float) -> float:
    """Degrees between two directions."""
    return abs((a - b + 180) % 360 - 180)


def test_every_place_of_the_table_exists(room):
    assert sorted(room.places()) == sorted(PLACES)
    for place in PLACES:
        assert room.spot(place).name == room.canonical(place)


def test_an_unknown_place_lists_the_known_ones(room):
    for ask in (room.spot, room.canonical):
        with pytest.raises(KeyError) as caught:
            ask("oven")
        assert "oven" in str(caught.value)
        assert "centrifuge.bucket1" in str(caught.value) and "turn.middle" in str(caught.value)


def test_a_version_that_does_not_exist_is_refused():
    with pytest.raises(ValueError, match="f, g"):
        Room.load("x")


def test_room_f_has_one_nest_at_the_pipetting_robot():
    f, g = Room.load("f"), Room.load("g")
    assert f.canonical("robot.out") == f.canonical("robot.in") == "robot.in"
    assert f.spot("robot.out") == f.spot("robot.in")
    assert g.canonical("robot.out") == "robot.out"
    assert g.spot("robot.out").seat != g.spot("robot.in").seat


def test_the_buckets_share_a_spot_but_are_two_places(room):
    one, two = room.spot("centrifuge.bucket1"), room.spot("centrifuge.bucket2")
    assert (one.x, one.y, one.seat, one.grips) == (two.x, two.y, two.seat, two.grips)
    assert room.canonical("centrifuge.bucket2") == "centrifuge.bucket2"


def test_which_sides_the_arm_may_grip(room):
    both = {"rescue", "waste", "turn.left", "turn.middle", "turn.right"}
    long = {"incubator", "cold", "freezer", "camera_reader", "stacker"}
    for place in PLACES:
        if room.version == "f" and place == "camera_reader":
            expected = set()        # there only the pipetting robot's own gripper gets to it
        else:
            expected = {"long", "short"} if place in both else {"long"} if place in long else {"short"}
        assert set(room.spot(place).grips) == expected, place
        assert all(room.spot(place).grips.values()), f"{place} has a grip without a way"


def test_turning_places(room):
    assert [spot.name for spot in room.turning_places()] == ["turn.left", "turn.middle", "turn.right"]


def test_every_way_leads_from_the_fold_pose_to_in_front_of_the_spot(room):
    assert room.fold == (-36, 186, 0)
    count = 0
    for spot, grip, way in every_way(room):
        count += 1
        assert way.joints[0] == room.fold
        assert -1000 <= way.rail <= 1000
        height = spot.seat + GRIP_ABOVE_SEAT
        x, y, z, direction = forward(*driver_joints(way.rail, height, *way.joints[-1]))
        assert math.dist((x, y), (spot.x - IN_FRONT * way.inward[0], spot.y - IN_FRONT * way.inward[1])) < 1, spot.name
        assert z == pytest.approx(height)
        assert apart(direction, math.degrees(math.atan2(way.inward[1], way.inward[0]))) < 0.01
    assert count > 60


def test_the_last_stretch_is_straight_and_ends_at_the_spot(room):
    for spot, grip, way in every_way(room):
        stretch = way_in(spot, way, steps=5)
        assert len(stretch) == 6
        for k, joints in enumerate(stretch):
            x, y, _, direction = forward(*driver_joints(way.rail, 500, *joints))
            off = IN_FRONT * (5 - k) / 5
            assert (x, y) == pytest.approx((spot.x - off * way.inward[0], spot.y - off * way.inward[1]), abs=0.001)
            assert direction == pytest.approx(way.joints[-1][2])
        assert stretch[0] == pytest.approx(way.joints[-1], abs=0.01)    # goes on where the way ended, same elbow side
        for before, after in zip(stretch, stretch[1:]):                 # and never flips
            assert max(abs(a - b) for a, b in zip(before, after)) < 60


def test_inverse_undoes_forward_on_both_elbow_sides(room):
    for spot, grip, way in every_way(room):
        joints = driver_joints(way.rail, 700, *way.joints[-1])
        place = forward(*joints)
        answers = inverse(*place, rail=way.rail)
        assert any(answer == pytest.approx(joints, abs=1e-6) for answer in answers)
        for answer in answers:
            assert forward(*answer) == pytest.approx(place, abs=1e-6)


def test_inverse_gives_both_elbow_sides_or_nothing():
    answers = inverse(1452 + 162 + 450, 1100, 700, 0, rail=0)
    assert [elbow < 180 for _, _, _, elbow, _ in answers] == [True, False]
    assert inverse(1452 + 162 + 700, 1100, 700, 0, rail=0) == []        # further than both links are long


def test_forward_with_numbers_worked_out_by_hand():
    # all straight along the room: rail + shoulder start + both links + tool, and the height of pf400.md
    assert forward(-1000, 0, 0, 0, 0) == pytest.approx((452 + 302 + 289 + 162, 1100, 152.52, 0))
    # upper arm towards the back wall, forearm along the room, gripper towards the front wall
    assert forward(0, 100, 90, 270, -90) == pytest.approx((CARRIAGE_START + 289, 1100 + 302 - 162, 252.52, 270))


@pytest.mark.parametrize("version", ["g", "f"])
def test_the_room_files_are_fresh(version):
    """After a change of the layout somebody has to run `python -m src.cell.rooms.export`."""
    assert json.loads((export.HERE / f"{version}.json").read_text(encoding="utf-8")) == export.build(version)
