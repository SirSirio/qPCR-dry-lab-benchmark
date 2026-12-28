"""The 3D model of the Opentrons OT-2: files, sizes, places on the deck, motions, tips. No Blender, no browser, no internet.

The numbers that the lab depends on stand here a second time, written by hand: a changed spec.json must not pass unseen.
"""

import itertools
import json
import math

import pytest
from pylabrobot.resources import Resource
from pylabrobot.resources.opentrons import OTDeck, opentrons_96_filtertiprack_20ul

from src.plr_models.common.check import advice, check_files, read_glb
from src.plr_models.common.parts import NOTHING, values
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
        assert "http" in source or "picture F" in source or any(letter in source for letter in letters) or source.startswith("worked out"), feature["what"]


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


def test_the_grey_sheets_of_the_viewer_do_not_lie_on_the_drawn_slots(robot):
    for slot in robot.deck.children:
        assert slot.mesh["path"] == str(NOTHING), slot.name


# ---------------------------------------------------------------- the whole robot at home: where every part stands, in the machine
# Low and high corner in mm: left/right, front/back, bottom/top. Written by hand from the sizes: nozzles of the left mount at x 499.65 and of the
# right one at 533.65, middle of the rows at y 425.83, ends of the nozzles at z 239.02 and 255.44; cover 126 wide around x 516.65.
AT_HOME = {
    "door": ((52.4, 571.9), (-8.5, 11.8), (64, 364.3)),
    "beam": ((21, 600.9), (426.3, 540.3), (497, 616)),
    "cable": ((21, 32), (240, 348), (493.2, 537.2)),
    "cable_middle": ((21, 32), (344, 430), (536.4, 537.2)),
    "carriage": ((451.9, 581.4), (380.3, 490.8), (314, 647)),
    "mount_left": ((456.8, 483.4), (402.9, 467.2), (331, 571.3)),
    "mount_right": ((549.9, 576.5), (402.9, 467.2), (331, 571.3)),
    "lights": ((28, 596.3), (14.6, 506.5), (467.7, 623.6)),
    "deck_light": ((5, 619.3), (8.8, 561), (63.4, 63.4)),
    "beam_light": ((44.4, 581.2), (472, 472), (499, 574.4)),
    "cover_light": ((457.9, 575.4), (380.2, 380.2), (420, 646)),
    "button_light": ((15, 35), (3, 3.4), (573, 593)),
    "left_pipette": ((483.2, 516.2), (382.2, 469.5), (239, 577.3)),
    "left_pipette_ejector": ((493.4, 512.3), (385.9, 465.8), (251.6, 264.2)),
    "left_pipette_plunger": ((495.4, 508.4), (390.8, 460.8), (297, 374)),
    "right_pipette": ((517.1, 550.1), (382.2, 469.5), (255.4, 577.3)),
    "right_pipette_ejector": ((521, 539.9), (385.9, 465.8), (266.9, 279.5)),
    "right_pipette_plunger": ((524.9, 537.9), (390.8, 460.8), (312.3, 389.3)),
}
FILES = {"left_pipette": "p20_multi_gen2.glb", "right_pipette": "p300_multi_gen2.glb", "left_pipette_ejector": "p20_multi_gen2_ejector.glb",
         "right_pipette_ejector": "p300_multi_gen2_ejector.glb", "left_pipette_plunger": "p20_multi_gen2_plunger.glb",
         "right_pipette_plunger": "p300_multi_gen2_plunger.glb", "lights": "lights.glb", "button_light": "button_light.glb", "deck_light": "deck_light.glb",
         "beam_light": "beam_light.glb", "cover_light": "cover_light.glb"}


def drawn(robot, name):
    """The box around the drawn shape of a part, in the machine: from the GLB itself, not from the size in spec.json."""
    part = robot.get_resource(f"ot2_{name}")
    shape = read_glb(FOLDER / FILES.get(name, f"{name}.glb"))
    turn, at = part.get_absolute_rotation().get_rotation_matrix(), part.get_absolute_location()
    corners = [[shape[side][i] for i, side in enumerate(sides)] for sides in itertools.product(("min", "max"), repeat=3)]
    placed = [[base + sum(turn[row][i] * corner[i] for i in range(3)) for row, base in enumerate((at.x, at.y, at.z))] for corner in corners]
    return [(min(p[i] for p in placed), max(p[i] for p in placed)) for i in range(3)]


@pytest.mark.parametrize("name", AT_HOME)
def test_at_home_every_part_is_drawn_at_its_place(robot, name):
    for found, wanted in zip(drawn(robot, name), AT_HOME[name]):
        assert found == pytest.approx(wanted, abs=0.4), name


def test_every_part_is_in_that_table(robot):
    parts = {*robot.parts, *(f"{mount}_pipette{what}" for mount in ("left", "right") for what in ("", "_ejector", "_plunger"))}
    assert parts == set(AT_HOME)


def test_the_assembled_robot_fits_together(robot):
    deck_z = robot.deck.get_absolute_location().z
    assert drawn(robot, "carriage")[2][0] - deck_z == pytest.approx(251, abs=1)
    for mount, low in (("left", 12), ("right", 10.9)):
        housing, ejector, nozzle = drawn(robot, f"{mount}_pipette"), drawn(robot, f"{mount}_pipette_ejector"), robot.shaft(mount, 0).get_absolute_location("c", "c", "b")
        assert housing[2][0] == pytest.approx(nozzle.z, abs=0.1), "the ends of the nozzles are the lowest of the pipette"
        assert ejector[2][0] - nozzle.z == pytest.approx(low + 0.6, abs=0.1), "the ejector rests just inside of the housing"
        for axis, middle in ((0, nozzle.x), (1, nozzle.y - 31.5)):
            assert housing[axis][0] < ejector[axis][0] < ejector[axis][1] < housing[axis][1]
            assert abs(sum(housing[1]) / 2 - (nozzle.y - 31.5)) < 0.1 and abs(sum(housing[0]) / 2 - nozzle.x) < 0.5


def test_the_door_turns_about_the_line_of_its_hinges(robot):
    pivot = robot.door._home + robot.door.pivot
    assert (pivot.y, pivot.z) == pytest.approx((-5.2, 361), abs=0.2)
    robot.set_door(1)                                           # folded up: from the hinge line to above the window, in front of it
    _, (front, back), (low, high) = drawn(robot, "door")
    assert (front, back) == pytest.approx((-22.2, -1.9), abs=0.4) and (low, high) == pytest.approx((357.7, 658), abs=0.4)


def test_with_the_gantry_in_front_and_down(robot):
    robot.set_gantry(300, 150)
    robot.set_mount_z("left", 46.02)                            # 130 lower than at home
    moved = {"beam": (0, -302.53, 0), "carriage": (-199.65, -302.53, 0), "mount_left": (-199.65, -302.53, -130), "left_pipette": (-199.65, -302.53, -130),
             "left_pipette_ejector": (-199.65, -302.53, -130), "mount_right": (-199.65, -302.53, 0), "right_pipette": (-199.65, -302.53, 0),
             "beam_light": (0, -302.53, 0), "cover_light": (-199.65, -302.53, 0), "cable": (0, -302.53 / 2, 0), "cable_middle": (0, -302.53 * 0.7323, 0),
             "lights": (0, 0, 0), "door": (0, 0, 0)}
    for name, way in moved.items():
        for found, wanted, step in zip(drawn(robot, name), AT_HOME[name], way):
            assert found == pytest.approx([w + step for w in wanted], abs=0.5), name


def test_the_flat_cable_has_no_gap_from_the_bend_to_the_beam(robot):
    for y in (99.6, 160, 250, 333, 452):
        robot.set_gantry(300, y)
        bend, middle, beam = (drawn(robot, name)[1] for name in ("cable", "cable_middle", "beam"))
        assert bend[0] < middle[0] <= bend[1] and middle[1] >= beam[0], y
        assert max(bend[1], middle[1]) < beam[1], "its ends stay hidden beside the beam"


# ---------------------------------------------------------------- numbers the lab moves with
def test_speeds_and_places_of_the_motors(robot):
    known = robot.numbers
    assert known["speeds"] == {"x": 600, "y": 400, "z": 125, "plunger": 40}
    assert known["accelerations"] == {"x": 3000, "y": 2000, "z": 1500, "plunger": 200}
    assert known["homing speed"] == {"x": 80, "y": 80}
    assert known["plunger positions of the P20"] == {"top": 19.5, "bottom": -8.5, "blow out": -13, "drop tip": -31.6}
    assert known["plunger positions of the P300"] == {"top": 19.5, "bottom": -14.5, "blow out": -19, "drop tip": -33.4}
    assert robot.reach("left") == {"x": pytest.approx((81.65, 499.65)), "y": pytest.approx((99.53, 452.53)), "z": (23.5, 176.02)}
    assert robot.reach("right") == {"x": pytest.approx((115.65, 533.65)), "y": pytest.approx((99.53, 452.53)), "z": (39.92, 192.44)}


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
    with pytest.raises(ValueError, match="left pipette cannot go to x = 600 mm; it reaches from 81.65 to 499.65 mm"):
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


def test_a_height_over_the_top_is_the_top(robot):
    """A program for the real robot may ask for a travel height or a home height that is some mm higher than the maker's drawing."""
    for z in (177, 192, 250):
        robot.set_mount_z("left", 60)
        robot.set_mount_z("left", z)
        assert place(robot.shaft("left", 0), robot)[2] == pytest.approx(176.02)
    for z in (23, -5, math.nan):
        with pytest.raises(ValueError, match="cannot go to z"):
            robot.set_mount_z("left", z)
    assert place(robot.shaft("left", 0), robot)[2] == pytest.approx(176.02)


def test_home_brings_everything_back(robot):
    before = {name: drawn(robot, name) for name in AT_HOME}
    robot.set_gantry(200, 150)
    for mount, z in (("left", 50), ("right", 90)):
        robot.set_mount_z(mount, z)
        robot.set_plunger(mount, 1)
        robot.set_ejector(mount, 1)
    robot.home()
    assert place(robot.shaft("left", 0), robot) == pytest.approx((499.65, 452.53, 176.02), abs=0.01)
    for name in AT_HOME:
        assert drawn(robot, name) == [pytest.approx(pair, abs=0.01) for pair in before[name]], name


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
    """On: the strips and their shine stand where they are drawn. Off: they hide in the metal behind."""
    lamps = {"lights": (0, 0, 3.6), "deck_light": (0, 0, -1.5), "beam_light": (0, 1.2, 0), "cover_light": (0, 1, 0)}
    for on in (True, False, True):
        robot.set_lights(on)
        for name, hide in lamps.items():
            lamp = robot.parts[name]
            assert lamp.showing == ("white" if on else None)
            shown, zero = lamp.colours["white"].get_absolute_location(), lamp.get_absolute_location()
            assert (shown.x - zero.x, shown.y - zero.y, shown.z - zero.z) == pytest.approx((0, 0, 0) if on else hide), name
    assert robot.button_light.showing == "blue"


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
