"""The 3D model of the MicroSpin: files, sizes, motions and the places for the plates. No Blender, no browser, no internet."""

import math

import pytest
from pylabrobot.resources.corning import cor_96_wellplate_360uL_Fb

from src.plr_models.common.check import check_files, read_glb
from src.plr_models.common.parts import values
from src.plr_models.microspin.resource import FOLDER, MicroSpin

CENTRE = (200, 200)


@pytest.fixture
def machine():
    return MicroSpin("m")


def middle(resource):
    p = resource.get_absolute_location("c", "c", "b")
    return p.x, p.y, p.z


def test_files_and_spec_agree():
    assert check_files(FOLDER) == []


def test_the_outer_size_is_the_published_one(machine):
    assert (machine.get_size_x(), machine.get_size_y(), machine.get_size_z()) == (406, 406, 381)
    body = read_glb(FOLDER / "body.glb")
    assert body["size"][0] == pytest.approx(406, abs=1) and body["size"][2] == pytest.approx(381, abs=1)


def test_every_glb_is_one_part_with_its_name():
    for name in ("body", "door", "rotor", "bucket_1", "bucket_2"):
        assert name in read_glb(FOLDER / f"{name}.glb")["nodes"]


def test_door_and_rotor_turn_about_the_middle_of_the_machine(machine):
    for part in (machine.door, machine.rotor):
        pivot = part._home + part.pivot
        assert (pivot.x, pivot.y) == CENTRE


def test_the_door_opens_to_the_left_and_leaves_the_opening_free(machine):
    """The corner of the door front that is closest to the opening stands far outside it when the door is open."""
    assert middle(machine.door)[1] < CENTRE[1] - 50             # closed: at the front
    machine.door.open_to(0.3)
    assert middle(machine.door)[0] < CENTRE[0] - 30             # on its way: to the left, seen from the front
    machine.door.open_to(1)
    spec = values(machine.spec)
    right_edge = spec["door front half angle"] - machine.door.value
    opening_edge = -math.degrees(math.asin(spec["opening half width"] / spec["door front radius"]))
    assert right_edge < opening_edge - 30


def test_the_door_stops_where_it_stops(machine):
    with pytest.raises(ValueError):
        machine.door.turn_to(136)


@pytest.mark.parametrize("number", [1, 2])
def test_both_buckets_come_to_the_same_hand_over_place(machine, number):
    machine.show_bucket(number)
    assert middle(machine.plate_places[number]) == pytest.approx((200, 130, 250.5), abs=0.01)
    assert middle(machine.plate_places[3 - number]) == pytest.approx((200, 270, 250.5), abs=0.01)


def test_a_plate_goes_with_its_bucket(machine):
    plate = cor_96_wellplate_360uL_Fb("p")
    machine.plate_places[1].assign_child_resource(plate)
    assert middle(plate) == pytest.approx((200, 130, 250.5), abs=0.01)
    assert plate.get_absolute_size_x() == pytest.approx(127.76, abs=0.1)        # the long side looks to the front
    machine.show_bucket(2)
    assert middle(plate) == pytest.approx((200, 270, 250.5), abs=0.01)


@pytest.mark.parametrize("turn", [0, 77, 180])
def test_a_spinning_bucket_swings_out_close_to_the_published_radius(machine, turn):
    machine.rotor.turn_to(turn)
    machine.swing_buckets(90)
    spec = values(machine.spec)
    radius = spec["bucket pin from axis"] + spec["bucket pin height"] - spec["plate seat height"]
    assert 0 < spec["radius R of the maker"] - radius < 5
    for place in machine.plate_places.values():
        x, y, z = middle(place)
        assert math.hypot(x - CENTRE[0], y - CENTRE[1]) == pytest.approx(radius, abs=0.01)
        assert z == pytest.approx(spec["bucket pin height"], abs=0.01)


def test_the_highest_plate_fits_in(machine):
    spec = values(machine.spec)
    top = spec["plate seat height"] + spec["largest plate height"]
    assert top < spec["chamber top"] - 11
    inner_end = spec["bucket pin from axis"] + spec["bucket pin height"] - top      # of the plate, when it is swung out
    assert inner_end > 25                                                           # clear of the rotor hub


def test_show_bucket_refuses_a_third_bucket(machine):
    with pytest.raises(ValueError):
        machine.show_bucket(3)


def test_swing_follows_the_force():
    assert MicroSpin.swing_at(0) == 0 and MicroSpin.swing_at(60) > 89
