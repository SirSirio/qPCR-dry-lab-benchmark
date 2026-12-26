"""The 3D model of the freezer STX44-DF: files, sizes, motions and the places for the plates. No Blender, no browser, no internet."""

import json
import math
import pathlib

import pytest
from pylabrobot.resources import Resource
from pylabrobot.resources.corning import cor_96_wellplate_2mL_Vb, cor_96_wellplate_360uL_Fb

from src.plr_models.common.check import advice, check_files, read_glb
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


def play(freezer, steps, watch=None):
    """Carry out a transport as a clock would: every move in ten small steps."""
    for step in steps:
        if step.part == "plate":
            freezer.pass_plate(step)
            continue
        part = freezer.parts[step.part]
        start = part.value
        for i in range(1, 11):
            part.set_value(start + (step.value - start) * i / 10)
            if watch:
                watch(step)


def test_files_and_spec_agree():
    """Also shoots the probes: window, cover, base, seat, rails, pads, guides, lowest and highest clip."""
    assert check_files(FOLDER) == []
    assert advice(FOLDER) == []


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


def test_widths_and_places_at_the_station_are_drawn_as_the_spec_says(freezer):
    """The probes hit one side only; here the hits are compared with the whole widths."""
    spec = values(freezer.spec)
    hits = {(probe["from"][0], str(probe["towards"])): probe["hit"] for probe in json.loads((FOLDER / "measured.json").read_text(encoding="utf-8"))["probes"]
            if probe["glb"] == "body.glb" and probe["from"][2] in (990, 992, 996)}
    assert 2 * (hits[330, "-x"][0] - 245) == pytest.approx(spec["outer width of the guides"], abs=1)
    assert 2 * (hits[245, "x"][0] - 245) == pytest.approx(spec["inner width between the pads"], abs=1)
    first, second = spec["side guides from the middle of the plate"]
    assert hits[290, "y"][1] - 541 == pytest.approx(second - 5.5, abs=1)                # the guides are 11 wide
    assert hits[290, "-y"][1] - 541 == pytest.approx(first + 5.5, abs=1)


def test_the_glass_door_opens_to_the_front_too(freezer):
    before = middle(freezer.glass_door)
    freezer.glass_door.open_to(0.5)
    assert middle(freezer.glass_door)[1] < before[1] - 80
    freezer.glass_door.open_to(1)
    assert middle(freezer.glass_door)[1] < -50


def test_the_doors_open_as_far_as_published(freezer):
    assert freezer.door.end >= 170                                                      # manual 7.2: almost 180 degrees
    freezer.glass_door.open_to(1)
    assert freezer.glass_door.get_absolute_location("l", "f", "b").x > 400              # the stackers can come out


@pytest.mark.parametrize("cassette, position, slot", [(1, 1, 1), (1, 22, 22), (2, 1, 23), (2, 22, 44)])
def test_slots_as_the_liconic_driver_counts_them(freezer, cassette, position, slot):
    assert freezer.slot(cassette, position) is freezer.slots[slot]
    assert freezer.cassette_and_position(slot) == (cassette, position)


@pytest.mark.parametrize("wrong", [(0, 1), (3, 1), (1, 0), (2, 23)])
def test_places_that_do_not_exist(freezer, wrong):
    with pytest.raises(ValueError):
        freezer.slot(*wrong)


@pytest.mark.parametrize("slot", [1, 22, 23, 44])
def test_a_plate_is_stored_and_fetched(freezer, slot):
    plate = cor_96_wellplate_360uL_Fb("p")
    freezer.transfer.assign_child_resource(plate)
    seen = [middle(plate)]

    def no_jump(step):
        x, y, z = middle(plate)
        assert math.dist((x, y, z), seen[-1]) < 90              # ten steps of the longest way, 490 mm, are 49 each; a turn is wider
        seen.append((x, y, z))

    play(freezer, freezer.store(slot), no_jump)
    assert freezer.slots[slot].resource is plate and freezer.transfer.resource is None
    assert middle(plate) == pytest.approx(middle(freezer.slots[slot]), abs=0.01)
    assert freezer.gate.value == 0 and freezer.shovel.value == 0
    play(freezer, freezer.fetch(slot), no_jump)
    assert freezer.transfer.resource is plate
    assert middle(plate) == pytest.approx((245, 541, 1000), abs=0.01)


@pytest.mark.parametrize("slot", [1, 30])
def test_a_plate_does_not_jump_when_it_changes_its_carrier(freezer, slot):
    plate = cor_96_wellplate_360uL_Fb("p")
    freezer.transfer.assign_child_resource(plate)
    for steps in (freezer.store(slot), freezer.fetch(slot)):
        for step in steps:
            if step.part == "plate":
                before, turned = middle(plate), plate.get_absolute_rotation().z
                freezer.pass_plate(step)
                assert middle(plate) == pytest.approx(before, abs=0.35)                 # the crank goes 0.3 mm further than the stroke
                assert (plate.get_absolute_rotation().z - turned) % 360 == pytest.approx(0, abs=0.01)
            else:
                freezer.parts[step.part].set_value(step.value)


@pytest.mark.parametrize("slot", [5, 40])
def test_the_handler_goes_to_the_gate_only_at_its_height_and_with_the_gate_open(freezer, slot):
    low, high = freezer.height_at_transfer(False), freezer.height_at_transfer(True)

    def rules(step):
        if freezer.turntable.value > freezer.headings["right"] + 0.01:
            assert freezer.gate.value == freezer.gate.end and low <= freezer.lift.value <= high
        if step.part in ("turntable", "gate"):
            assert freezer.shovel.value == 0

    freezer.transfer.assign_child_resource(cor_96_wellplate_360uL_Fb("p"))
    play(freezer, freezer.store(slot), rules)
    play(freezer, freezer.fetch(slot), rules)


def test_one_access_takes_as_long_as_with_the_fast_handler(freezer):
    """Manual 3.6, page 27: "maximum ~12 seconds" for the ultra high speed handler. The film our times come from agrees with that."""
    times = [sum(step.seconds for step in freezer.store(slot)) for slot in freezer.slots]
    assert 9 < min(times) and max(times) < 14


def test_a_transport_starts_from_wherever_the_handler_was_left(freezer):
    freezer.transfer.assign_child_resource(cor_96_wellplate_360uL_Fb("p"))
    freezer.gate.open_to(1)
    freezer.lift_to_transfer(above=False)
    freezer.face("gate")
    play(freezer, freezer.store(3))
    assert freezer.slots[3].resource is not None


def test_a_plate_that_is_too_high_is_refused(freezer):
    """17 mm is the usable height of a level (manual 12.1); the crank arm passes just above."""
    with pytest.raises(ValueError):
        freezer.slots[1].assign_child_resource(cor_96_wellplate_2mL_Vb("deep"))


def test_nothing_solid_stands_where_the_plate_and_the_fingers_are(freezer):
    """A plate on the station is free, and so are fingers beside its long sides from 5 mm above its underside."""
    x, y, z = middle(freezer.transfer)
    spaces = {"plate": (x - 42.7, y - 63.8, z + 0.1, x + 42.7, y + 63.8, z + 17),
              "left fingers": (x - 75, y - 60, z + 5, x - 43, y + 60, z + 17), "right fingers": (x + 43, y - 60, z + 5, x + 75, y + 60, z + 17)}
    for name, space in spaces.items():
        for solid in freezer.spec["solid"]:
            box = solid["box"]
            inside = all(space[i] < box[i + 3] and box[i] < space[i + 3] for i in range(3))
            assert not inside, f"{solid['what']} stands in the space of the {name}"


def test_saved_and_loaded_with_a_plate_on_the_way(freezer):
    plate = cor_96_wellplate_360uL_Fb("p")
    freezer.on_shovel.assign_child_resource(plate)
    freezer.push_shovel(0.4)
    freezer.face("right")
    again = Resource.deserialize(freezer.serialize())
    assert again.crank.value == pytest.approx(freezer.crank.value) and again.shovel.value == pytest.approx(freezer.shovel.value)
    assert middle(again.on_shovel.resource) == pytest.approx(middle(plate), abs=0.01)
    again.push_shovel(1)
    assert again.shovel.value == again.shovel.end and freezer.shovel.value < 100
