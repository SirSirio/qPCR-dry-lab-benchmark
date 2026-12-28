"""The 3D model of the Opentrons OT-2: files, sizes, places on the deck, motions, tips. No Blender, no browser, no internet.

The numbers that the lab depends on stand here a second time, written by hand: a changed spec.json must not pass unseen.
"""

import json
import math

import pytest
from pylabrobot.resources import Resource
from pylabrobot.resources.opentrons import OTDeck, opentrons_96_filtertiprack_20ul

from src.plr_models.common.check import advice, check_files, read_glb
from src.plr_models.common.parts import values
from src.plr_models.opentrons_ot2 import OT2Model
from src.plr_models.opentrons_ot2.resource import FOLDER

DECK_IN_MACHINE = (0, 4.8, 63)
SLOT_1 = (115.65, 68.03)


@pytest.fixture
def robot():
    return OT2Model(OTDeck())


def place(resource, robot):
    """Middle of the underside of a resource, on the deck."""
    here, zero = resource.get_absolute_location("c", "c", "b"), robot.deck.get_absolute_location()
    return here.x - zero.x, here.y - zero.y, here.z - zero.z


# ---------------------------------------------------------------- files, sizes, sources
def test_files_and_spec_agree():
    assert check_files(FOLDER) == []


def test_every_number_says_how_sure_it_is_and_where_it_comes_from(robot):
    assert advice(FOLDER) == []
    letters = [f"[{letter}]" for letter in robot.spec["pictures"]]
    for feature in robot.spec["features"]:
        source = feature["source"]
        assert "http" in source or "picture F" in source or any(letter in source for letter in letters), feature["what"]


def test_the_files_of_the_pipettes_have_the_size_in_the_spec(robot):
    for data in robot.spec["pipettes"].values():
        for what, file in (("body", data["glb"]), ("ejector", data["ejector"]), ("plunger", data["plunger"])):
            low, high = data["boxes"][what]
            assert read_glb(FOLDER / file)["size"] == pytest.approx([h - l for l, h in zip(low, high)], abs=0.5)


def test_the_outer_size(robot):
    assert (robot.get_size_x(), robot.get_size_y(), robot.get_size_z()) == (624.3, 570, 660)


# ---------------------------------------------------------------- the deck
def test_the_deck_is_pylabrobots_deck_at_its_true_place(robot):
    corner = robot.deck.get_absolute_location()
    assert (corner.x, corner.y, corner.z) == pytest.approx(DECK_IN_MACHINE)
    numbers = values(robot.spec)
    for slot in range(12):
        column, row = slot % 3, slot // 3
        want = [SLOT_1[0] + column * numbers["slot pitch"][0], SLOT_1[1] + row * numbers["slot pitch"][1]]
        assert numbers["slot 1 corner on the deck"] == list(SLOT_1)
        have = robot.deck.slot_locations[slot]
        assert (have.x, have.y) == pytest.approx(want, abs=0.1)


# ---------------------------------------------------------------- gantry
@pytest.mark.parametrize("mount, high", [("left", 176.02), ("right", 192.44)])
def test_at_home_the_nozzles_are_where_the_manual_says(robot, mount, high):
    x = 115.65 + 418 - (34 if mount == "left" else 0)
    for channel in range(8):
        want = (x, 68.03 + 353 + 31.5 - 9 * channel, high)
        assert place(robot.shaft(mount, channel), robot) == pytest.approx(want, abs=0.01)


@pytest.mark.parametrize("mount", ["left", "right"])
@pytest.mark.parametrize("x, y, z", [(200, 150, 100), (300.5, 400, 60), (131, 103, 45)])
def test_the_back_nozzle_goes_where_it_is_told(robot, mount, x, y, z):
    robot.set_gantry(x, y, mount=mount)
    robot.set_mount_z(mount, z)
    assert place(robot.shaft(mount, 0), robot) == pytest.approx((x, y, z), abs=0.01)
    assert place(robot.shaft(mount, 7), robot) == pytest.approx((x, y - 63, z), abs=0.01)
    here = robot.nozzle(mount)
    assert (here.x, here.y, here.z) == pytest.approx((x, y, z), abs=0.01)


def test_only_one_mount_goes_down(robot):
    robot.set_mount_z("left", 40)
    assert place(robot.shaft("right", 0), robot)[2] == pytest.approx(192.44)


@pytest.mark.parametrize("mount", ["left", "right"])
def test_all_columns_of_all_slots_are_in_reach(robot, mount):
    for slot in range(11):
        corner = robot.deck.slot_locations[slot]
        for column in (0, 11):
            robot.set_gantry(corner.x + 14.38 + 9 * column, corner.y + 74.24, mount=mount)


def box(resource):
    low, high = resource.get_absolute_location("l", "f", "b"), resource.get_absolute_location("r", "b", "t")
    pairs = [sorted(pair) for pair in ((low.x, high.x), (low.y, high.y), (low.z, high.z))]     # a turned pipette has its left on the right
    return pairs


def apart(one, two):
    """The largest gap between two boxes along x, y or z; below 0 they overlap."""
    return max(max(a[0] - b[1], b[0] - a[1]) for a, b in zip(box(one), box(two)))


def test_taking_tips_and_working_beside_the_trash_touches_nothing(robot):
    """The lowest work at each column of each slot with 20 uL tips: the housings stay beside or above the trash and over the rack."""
    rack = opentrons_96_filtertiprack_20ul("tips")
    robot.deck.assign_child_at_slot(rack, 10)
    nozzle_z = rack.get_size_z() - 8.25                          # the tips end level with the rack; Opentrons: 8.25 mm of the nozzle go in
    trash = robot.deck.get_resource("trash")
    skirt = values(robot.spec)["P20 housing bottom and seam"][0]
    assert nozzle_z + skirt > rack.get_size_z() - 1e-6
    for slot in range(11):
        corner = robot.deck.slot_locations[slot]
        for column in range(12):
            robot.set_gantry(corner.x + 14.38 + 9 * column, corner.y + 74.24)
            robot.set_mount_z("left", nozzle_z)
            for thing in (robot.pipette("left"), robot.pipette("right"), *robot.mounts.values()):
                assert apart(thing, trash) > 0, (slot + 1, column + 1, thing.name)


def test_a_place_out_of_reach_is_refused_in_plain_words(robot):
    with pytest.raises(ValueError, match="left pipette cannot go to x = 600 mm; it reaches from 87.15 to 499.65 mm"):
        robot.set_gantry(600, 200)
    with pytest.raises(ValueError, match="cannot go to y"):
        robot.set_gantry(200, 90)
    with pytest.raises(ValueError, match="cannot go to z = 10 mm; its nozzles go from 23.5 to 176.02"):
        robot.set_mount_z("left", 10)
    with pytest.raises(ValueError):
        robot.set_gantry(math.nan, 200)
    with pytest.raises(ValueError, match="left and a right mount"):
        robot.set_mount_z("middle", 100)
    with pytest.raises(ValueError, match="channels 0"):
        robot.shaft("left", 8)


def test_a_refused_place_moves_nothing(robot):
    robot.set_gantry(200, 200)
    with pytest.raises(ValueError):
        robot.set_gantry(300, 900)
    assert (robot.gantry.x, robot.gantry.y) == (200, 200)


def test_the_cable_goes_half_the_way(robot):
    before, beam = robot.cable.location.y, robot.beam.location.y
    robot.set_gantry(300, 200)
    assert before - robot.cable.location.y == pytest.approx((beam - robot.beam.location.y) / 2, abs=0.01)


def test_home(robot):
    robot.set_gantry(200, 150)
    robot.set_mount_z("left", 50)
    robot.set_plunger("left", 1)
    robot.home()
    assert place(robot.shaft("left", 0), robot) == pytest.approx((499.65, 452.53, 176.02), abs=0.01)
    assert robot.pipette("left").plunger.value == 0


# ---------------------------------------------------------------- pipettes and tips
def test_which_pipettes(robot):
    assert (robot.pipette("left").kind, robot.pipette("right").kind, robot.active) == ("p20_multi_gen2", "p300_multi_gen2", "left")
    single = OT2Model(OTDeck(), left=None, right="p20_multi_gen2", name="b")
    assert single.active == "right"
    with pytest.raises(ValueError, match="no pipette on the left mount"):
        single.shaft("left", 0)
    with pytest.raises(ValueError, match="there are p20_multi_gen2, p300_multi_gen2"):
        OT2Model(OTDeck(), left="p10")


@pytest.mark.parametrize("mount", ["left", "right"])
def test_a_tip_from_the_rack_hangs_on_the_shaft_and_travels(robot, mount):
    rack = opentrons_96_filtertiprack_20ul("tips")
    robot.deck.assign_child_at_slot(rack, 10)
    tip = rack.get_item("A1").get_tip()
    robot.set_gantry(200, 200, mount=mount)
    robot.set_mount_z(mount, 100)
    robot.shaft(mount, 0).mount_tip(tip)
    below = 100 - (tip.get_size_z() - tip.fitting_depth)
    assert place(tip, robot) == pytest.approx((200, 200, below), abs=0.05)
    robot.set_gantry(300, 300, mount=mount)
    assert place(tip, robot) == pytest.approx((300, 300, below), abs=0.05)
    assert robot.shaft(mount, 0).release_tip() is tip


def test_plunger_and_ejector(robot):
    pipette, spec = robot.pipette("left"), values(robot.spec)
    for part, call, travel in ((pipette.plunger, robot.set_plunger, spec["plunger travel"]), (pipette.ejector, robot.set_ejector, spec["ejector travel"])):
        before = part.get_absolute_location().z
        call("left", 0.5)
        assert before - part.get_absolute_location().z == pytest.approx(travel / 2)
        with pytest.raises(ValueError):
            call("left", 1.2)


# ---------------------------------------------------------------- door, lights, saving
def test_the_door_folds_up_in_front_of_the_window(robot):
    low = robot.door.get_absolute_location("l", "f", "b").z
    robot.set_door(0.5)                                         # it stands out to the front, not into the machine
    turned = robot.door.get_absolute_rotation().get_rotation_matrix()
    down = [-turned[i][2] for i in range(3)]
    assert down == pytest.approx([0, -1, 0], abs=1e-6)
    robot.set_door(0)
    assert robot.door.get_absolute_location("l", "f", "b").z == pytest.approx(low)


def test_lights(robot):
    robot.set_lights(True)
    assert robot.lights.showing == "white"
    robot.set_lights(False)
    assert robot.lights.showing is None


def test_the_robot_can_be_saved_and_copied(robot):
    rack = opentrons_96_filtertiprack_20ul("tips")
    robot.deck.assign_child_at_slot(rack, 10)
    robot.set_gantry(250, 250)
    robot.set_mount_z("left", 80)
    robot.set_door(1)
    for other in (robot.copy(), Resource.deserialize(json.loads(json.dumps(robot.serialize())))):
        assert type(other) is OT2Model
        assert (other.gantry.x, other.gantry.y, other.gantry.z) == pytest.approx((250, 250, 80))
        assert other.door.value == pytest.approx(180)
        assert other.deck.get_resource("tips").get_absolute_location().x == pytest.approx(rack.get_absolute_location().x)
