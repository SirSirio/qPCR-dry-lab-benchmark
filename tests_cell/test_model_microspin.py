"""The 3D model of the MicroSpin: files, sizes, motions and the places for the plates. No Blender, no browser, no internet.

The numbers that an arm depends on stand here a second time, written by hand: a changed spec.json must not pass unseen.
"""

import json
import math
import shutil

import pytest
from pylabrobot.resources import Resource
from pylabrobot.resources.corning import cor_96_wellplate_360uL_Fb

from src.plr_models.common.check import advice, check_files, read_glb
from src.plr_models.common.parts import values
from src.plr_models.microspin.resource import FOLDER, MicroSpin, MicroSpinModel

CENTRE = (200, 200)
SEAT = 252                      # mm, underside of a plate
FRONT_PLACE = (200, 130, SEAT)
BACK_PLACE = (200, 270, SEAT)


@pytest.fixture
def machine():
    return MicroSpinModel("m")


@pytest.fixture
def spec(machine):
    return values(machine.spec)


def middle(resource):
    p = resource.get_absolute_location("c", "c", "b")
    return p.x, p.y, p.z


def direction(part, x, y):
    """Where a point of a turned part went, as an angle from the front, to the right positive. x, y in the machine, part at rest."""
    corner = part._home
    m, at = part.get_absolute_rotation().get_rotation_matrix(), part.get_absolute_location()
    a, b = x - corner.x, y - corner.y
    now = (at.x + m[0][0] * a + m[0][1] * b - CENTRE[0], at.y + m[1][0] * a + m[1][1] * b - CENTRE[1])
    return math.degrees(math.atan2(now[0], -now[1]))


# ---------------------------------------------------------------- files, sizes, sources
def test_files_and_spec_agree():
    assert check_files(FOLDER) == []


def test_every_number_says_how_sure_it_is_and_where_it_comes_from(machine):
    assert advice(FOLDER) == []
    pictures = machine.spec["pictures"]
    for feature in machine.spec["features"]:
        source = feature["source"]
        named = any(f"picture {k}" in source or f"video {k}" in source for k in pictures)
        assert named or "http" in source or feature["label"] == "estimate", feature["what"]


def test_the_outer_size_is_the_published_one(machine):
    assert (machine.get_size_x(), machine.get_size_y(), machine.get_size_z()) == (406, 406, 381)
    body = read_glb(FOLDER / "body.glb")
    assert body["size"][0] == pytest.approx(406, abs=1) and body["size"][2] == pytest.approx(381, abs=1)


def test_every_glb_is_one_part_with_its_name():
    for name in ("body", "door", "rotor", "bucket_1", "bucket_2"):
        assert name in read_glb(FOLDER / f"{name}.glb")["nodes"]


def test_the_edges_an_arm_can_touch(spec):
    """The shapes themselves are compared with these numbers by check_files, through the probes."""
    assert spec["opening bottom"] == pytest.approx(256, abs=2)
    assert spec["lip top"] == pytest.approx(260, abs=1.5)
    assert spec["opening half width"] == pytest.approx(87, abs=1)
    assert spec["chamber opening half width"] == pytest.approx(83.5, abs=1.5)
    assert spec["notch back from axis"] == pytest.approx(22, abs=2)
    assert spec["height"] - spec["plate seat below cover top"] == spec["plate seat height"] == SEAT


@pytest.mark.parametrize("what, value", [("opening bottom", 300), ("opening half width", 60), ("lip top", 263.6), ("plate seat height", 250),
                                         ("notch back from axis", 44.5), ("rotor hub radius", 25)])
def test_a_wrong_number_does_not_pass(tmp_path, what, value):
    for file in FOLDER.glob("*.*"):
        shutil.copy(file, tmp_path)
    spec = json.loads((FOLDER / "spec.json").read_text(encoding="utf-8"))
    next(f for f in spec["features"] if f["what"] == what)["value"] = value
    (tmp_path / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
    assert any(repr(what) in text for text in check_files(tmp_path))


def test_solid_boxes_leave_the_plate_alone(machine):
    """The boxes for the collision check stand around the plate, not in it. 65 mm is the highest plate."""
    low, high = (200 - 63.88, 130 - 42.74, SEAT), (200 + 63.88, 130 + 42.74, SEAT + 65)
    for solid in machine.spec["solid"]:
        x0, y0, z0, x1, y1, z1 = solid["box"]
        assert x0 < x1 and y0 < y1 and z0 < z1
        apart = [a1 <= b0 + 1e-6 or b1 <= a0 + 1e-6 for a0, a1, b0, b1 in zip((x0, y0, z0), (x1, y1, z1), low, high)]
        assert any(apart), solid["what"]


# ---------------------------------------------------------------- motions
def test_door_and_rotor_turn_about_the_middle_of_the_machine(machine):
    for part in (machine.door, machine.rotor):
        pivot = part._home + part.pivot
        assert (pivot.x, pivot.y) == CENTRE


def test_the_door_opens_to_the_left_by_147_degrees(machine):
    for fraction, angle in ((0, 0), (0.5, -73.5), (1, -147)):
        machine.door.open_to(fraction)
        assert direction(machine.door, 200, 10) == pytest.approx(angle, abs=0.01)
    with pytest.raises(ValueError):
        machine.door.turn_to(149)


def test_the_open_door_leaves_the_opening_free(machine, spec):
    machine.door.open_to(1)
    right_edge = spec["door front half angle"] - machine.door.value
    opening_edge = -math.degrees(math.asin(spec["opening half width"] / spec["door front radius"]))
    assert right_edge < opening_edge - 30


def test_the_rotor_turns_counter_clockwise_seen_from_above(machine):
    machine.rotor.turn_to(90)
    x, y, _ = middle(machine.plate_places[1])
    assert (x, y) == pytest.approx((270, 200), abs=0.01)


@pytest.mark.parametrize("turn", [0, 77, 180])
def test_the_buckets_swing_out_and_the_plates_look_to_the_axis(machine, spec, turn):
    machine.rotor.turn_to(turn)
    machine.swing_buckets(90)
    radius = spec["bucket pin from axis"] + spec["bucket pin height"] - SEAT
    assert 0 < spec["radius R of the maker"] - radius < 5
    for place in machine.plate_places.values():
        x, y, z = middle(place)
        assert math.hypot(x - CENTRE[0], y - CENTRE[1]) == pytest.approx(radius, abs=0.01)
        assert z == pytest.approx(spec["bucket pin height"], abs=0.01)


@pytest.mark.parametrize("height", [14.35, 44.24, 65])
def test_a_plate_swings_past_the_hub_at_every_angle(spec, height):
    """The build script looks at the real shapes; this is the same as arithmetic."""
    up, inwards = SEAT + height - spec["bucket pin height"], 85.48 / 2
    for degrees in range(91):
        a = math.radians(degrees)
        for y, z in ((inwards, up), (inwards, SEAT - spec["bucket pin height"])):
            from_axis = spec["bucket pin from axis"] - (y * math.cos(a) + z * math.sin(a))
            level = spec["bucket pin height"] + z * math.cos(a) - y * math.sin(a)
            if spec["rotor beam bottom"] <= level <= spec["rotor beam top"]:
                assert from_axis > spec["rotor hub radius"] + 4


# ---------------------------------------------------------------- plates
@pytest.mark.parametrize("number", [1, 2])
def test_both_buckets_come_to_the_same_hand_over_place(machine, number):
    machine.show_bucket(number)
    assert middle(machine.plate_places[number]) == pytest.approx(FRONT_PLACE, abs=0.01)
    assert middle(machine.plate_places[3 - number]) == pytest.approx(BACK_PLACE, abs=0.01)


def test_a_plate_goes_with_its_bucket(machine):
    plate = cor_96_wellplate_360uL_Fb("p")
    machine.plate_places[1].assign_child_resource(plate)
    assert middle(plate) == pytest.approx(FRONT_PLACE, abs=0.01)
    assert plate.get_absolute_size_x() == pytest.approx(127.76, abs=0.1)        # the long side looks to the front
    machine.show_bucket(2)
    assert middle(plate) == pytest.approx(BACK_PLACE, abs=0.01)


def test_a_plate_higher_than_the_maker_allows_is_refused(machine):
    machine.plate_places[1].assign_child_resource(Resource("just right", 127.76, 85.48, 65))
    with pytest.raises(ValueError, match="65 mm at most"):
        machine.plate_places[2].assign_child_resource(Resource("too high", 127.76, 85.48, 90))


def test_the_machine_can_be_saved_and_copied_in_the_middle_of_a_spin(machine):
    machine.plate_places[2].assign_child_resource(cor_96_wellplate_360uL_Fb("p"))
    machine.rotor.turn_to(200)
    machine.swing_buckets(60)
    for other in (machine.copy(), Resource.deserialize(json.loads(json.dumps(machine.serialize())))):
        assert type(other) is MicroSpinModel
        assert (other.door.value, other.rotor.value, other.buckets[2].value) == pytest.approx((0, 200, 60))
        assert middle(other.plate_places[2].resource) == pytest.approx(middle(machine.plate_places[2].resource), abs=0.001)


def test_wrong_questions_get_an_error(machine):
    with pytest.raises(ValueError):
        machine.show_bucket(3)
    for g in (-5, math.nan, math.inf):
        with pytest.raises(ValueError):
            MicroSpinModel.swing_at(g)
    assert MicroSpinModel.swing_at(0) == 0 and MicroSpinModel.swing_at(60) > 89


def test_the_old_name_still_works():
    assert MicroSpin is MicroSpinModel
