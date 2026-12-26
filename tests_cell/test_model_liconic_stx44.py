"""The 3D model of the freezer STX44-DF: files, sizes, motions and the places for the plates. No Blender, no browser, no internet."""

import json
import math
import pathlib

import pytest
from pylabrobot.resources.corning import cor_96_wellplate_360uL_Fb

from src.plr_models.common.check import check_files, read_glb
from src.plr_models.common.parts import values
from src.plr_models.liconic_stx44.resource import FOLDER, LiconicSTX44

ROOM = pathlib.Path(__file__).resolve().parents[1] / "src" / "cell" / "rooms" / "g.json"
AXIS = (245, 351)


@pytest.fixture
def freezer():
    return LiconicSTX44("f")


def middle(resource):
    p = resource.get_absolute_location("c", "c", "b")
    return p.x, p.y, p.z


def test_files_and_spec_agree():
    assert check_files(FOLDER) == []


def test_the_outer_size_is_the_published_one(freezer):
    assert (freezer.get_size_x(), freezer.get_size_y(), freezer.get_size_z()) == (485, 541, 1203 + 20)
    body, door = read_glb(FOLDER / "body.glb"), read_glb(FOLDER / "door.glb")
    assert body["size"][0] == pytest.approx(485, abs=2)                 # 1 mm for the flat screw heads on each side
    assert body["max"][2] == pytest.approx(1223, abs=1)
    assert door["size"][0] == pytest.approx(485, abs=0.5)
    assert freezer.door.get_absolute_location().y == pytest.approx(0, abs=0.5)      # its handle is the front end


def test_every_glb_is_one_part_with_its_name():
    for name in ("body", "door", "glass_door", "gate", "lift", "turntable", "shovel", "crank"):
        assert name in read_glb(FOLDER / f"{name}.glb")["nodes"]


def test_only_moving_parts_and_plate_places_are_in_the_tree(freezer):
    assert set(freezer.moving_parts()) == set(freezer.parts)
    assert len(freezer.get_all_children()) == len(freezer.parts) + 44 + 2


def test_the_hand_over_place_is_the_published_one_and_fits_the_room(freezer):
    assert middle(freezer.transfer) == pytest.approx((485 - 240, 541, 1000), abs=0.01)
    room = json.loads(ROOM.read_text(encoding="utf-8"))
    spot, base = room["spots"]["freezer"], room["boxes"]["freezer_base"]
    x, y, z = middle(freezer.transfer)
    assert (base[0] + x, base[1] + y, base[2] + z) == pytest.approx((spot["x"], spot["y"], spot["seat"]), abs=1)


def test_the_gate_goes_down_and_leaves_the_window_free(freezer):
    spec = values(freezer.spec)
    low, high = spec["window"][2:]
    top = freezer.gate.get_absolute_location().z + freezer.gate.get_size_z()
    assert freezer.gate.get_absolute_location().z < low and top > high                  # closed: covers the window
    freezer.gate.open_to(1)
    top = freezer.gate.get_absolute_location().z + freezer.gate.get_size_z()
    assert top < low
    assert freezer.gate.get_absolute_location().z > spec["gate cover"][2]               # still behind its cover


def test_the_door_opens_to_the_front_and_hangs_on_the_right(freezer):
    assert middle(freezer.door)[0] < 300
    freezer.door.turn_to(90)
    assert middle(freezer.door)[1] < -100 and middle(freezer.door)[0] > 400
    with pytest.raises(ValueError):
        freezer.door.turn_to(180)


@pytest.mark.parametrize("slot", [1, 11, 22, 23, 44])
def test_the_shovel_reaches_every_slot(freezer, slot):
    """With the handler turned, lifted and pushed out, the plate place on the shovel lies on the slot."""
    freezer.face(freezer.stacker_of(slot))
    freezer.push_shovel(1)
    x, y, z = middle(freezer.slots[slot])
    for above in (False, True):
        freezer.lift_to_slot(slot, above)
        a, b, c = middle(freezer.on_shovel)
        assert (a, b) == pytest.approx((x, y), abs=0.05)
        assert (c > z) == above and abs(c - z) == pytest.approx(2.4, abs=0.01)


def test_the_shovel_reaches_the_transfer_station(freezer):
    freezer.face("gate")
    freezer.push_shovel(1)
    freezer.lift_to_transfer(above=False)
    assert middle(freezer.on_shovel) == pytest.approx((245, 541, 997), abs=0.01)
    freezer.lift_to_transfer(above=True)
    assert middle(freezer.on_shovel) == pytest.approx((245, 541, 1009), abs=0.01)


def test_a_plate_travels_with_the_handler(freezer):
    plate = cor_96_wellplate_360uL_Fb("p")
    freezer.face("gate")
    freezer.push_shovel(1)
    freezer.lift_to_transfer(above=True)
    freezer.on_shovel.assign_child_resource(plate)
    assert middle(plate) == pytest.approx((245, 541, 1009), abs=0.01)
    freezer.push_shovel(0)
    freezer.face("right")
    freezer.lift_to_slot(30, above=True)
    freezer.push_shovel(1)
    x, y, z = middle(freezer.slots[30])
    assert middle(plate) == pytest.approx((x, y, z + 2.4), abs=0.05)
    freezer.slots[30].assign_child_resource(plate)
    assert middle(plate) == pytest.approx((x, y, z), abs=0.01)


def test_the_slots_have_the_published_number_and_pitch(freezer):
    assert len(freezer.slots) == 44
    for first in (1, 23):
        heights = [middle(freezer.slots[first + i])[2] for i in range(22)]
        assert [b - a for a, b in zip(heights, heights[1:])] == pytest.approx([23] * 21)
    assert middle(freezer.slots[1])[0] < AXIS[0] < middle(freezer.slots[23])[0]         # 1 to 22 stand on the left
    with pytest.raises(ValueError):
        freezer.stacker_of(45)


@pytest.mark.parametrize("part", [0, 0.1, 0.25, 0.5, 0.75, 0.9, 1])
def test_the_crank_pin_stays_with_the_shovel(freezer, part):
    """At every point of the way the pin of the crank stands over the middle of the slider bar."""
    spec = values(freezer.spec)
    freezer.push_shovel(part)
    angle = math.radians(spec["crank start angle"] + freezer.crank.value)
    pin_ahead = spec["crank axis before the turning axis"] + spec["crank arm"] * math.sin(angle)
    bar_ahead = spec["plate path radius"] - spec["shovel stroke"] - 78 + freezer.shovel.value
    assert pin_ahead == pytest.approx(bar_ahead, abs=0.5)
    pin_left = spec["crank axis beside the middle"] - spec["crank arm"] * math.cos(angle)
    assert spec["slider side reach"][0] < pin_left < spec["slider side reach"][1]


def test_a_turning_plate_passes_the_stackers_and_the_window(freezer):
    """The corner of a plate on the drawn-in shovel stays inside the open ends of the stackers, and fits through the back wall."""
    spec = values(freezer.spec)
    ahead = spec["plate path radius"] - spec["shovel stroke"] + 127.76 / 2
    corner = math.hypot(ahead, 85.48 / 2)
    assert corner < math.hypot(spec["stacker open end from axis"], spec["stacker inner width"] / 2)
    to_wall = spec["chamber"][3] - AXIS[1]
    assert AXIS[0] + math.sqrt(corner ** 2 - to_wall ** 2) < spec["window"][1] + 6


def test_wrong_names_are_refused(freezer):
    with pytest.raises(ValueError):
        freezer.face("front")
