"""The 3D models of the Cytomat incubators: files, sizes, motions, and the places for the plates. No Blender, no browser, no internet."""

import math

import pytest
from pylabrobot.legacy.storage.cytomat.racks import cytomat_c2_tower_shaker_23mm_16
from pylabrobot.resources import Plate

from src.plr_models.common.check import check_files, read_glb
from src.plr_models.common.parts import values
from src.plr_models.cytomat.resource import FOLDER, CytomatC425, CytomatC450, Thermostat

STATION = (252.5, 616, 214)         # Thermo drawing 50160113-A


@pytest.fixture(params=[CytomatC450, CytomatC425])
def machine(request):
    return request.param("m")


def middle(resource):
    p = resource.get_absolute_location("c", "c", "b")
    return p.x, p.y, p.z


def new_plate(name="p", height=14.0):
    return Plate(name, 127.76, 85.48, height, ordered_items={})


def play(machine, steps, watch=None):
    """Do all steps, every move in ten small parts, and call `watch` after each."""
    for step in steps:
        if step.part == "plate":
            machine.pass_plate(step)
        else:
            part = machine.parts[step.part]
            start = part.value
            for i in range(1, 11):
                part.set_value(start + (step.value - start) * i / 10)
                if watch:
                    watch()


@pytest.mark.parametrize("folder", [FOLDER, FOLDER / "c425", FOLDER / "thermostat"])
def test_files_and_spec_agree(folder):
    assert check_files(folder) == []


def test_the_published_sizes(machine):
    assert (machine.get_size_x(), machine.get_size_y(), machine.get_size_z()) == (572, 511, 905)
    body = read_glb(machine.mesh["path"])
    assert body["size"][0] == pytest.approx(572, abs=2.1)       # the flat heads of the side screws add 1 mm at each side
    assert body["size"][2] == pytest.approx(905, abs=1)
    assert body["max"][1] == pytest.approx(687, abs=1)          # 511 + 176: the station behind the rear wall
    t = Thermostat("t")
    assert (t.get_size_x(), t.get_size_y(), t.get_size_z()) == (200, 430.4, 581.3)


def test_the_station_stands_where_the_drawing_says(machine):
    assert middle(machine.station) == pytest.approx(STATION, abs=0.01)
    plate = new_plate()
    machine.station.assign_child_resource(plate)
    assert middle(plate) == pytest.approx(STATION, abs=0.01)
    assert plate.get_absolute_size_y() == pytest.approx(127.76, abs=0.01)      # the long side points away from the machine


def test_the_warm_one_has_the_slots_of_pylabrobots_rack():
    machine, rack = CytomatC450("m"), cytomat_c2_tower_shaker_23mm_16("rack")
    assert machine.levels == len(rack.sites) == 16
    for tower in (1, 2):
        for level in range(1, 16):
            step = middle(machine.slot(tower, level + 1))[2] - middle(machine.slot(tower, level))[2]
            assert step == pytest.approx(rack.sites[level].location.z - rack.sites[level - 1].location.z) == pytest.approx(23)
    assert machine.nests["slot_17"] is machine.slot(2, 1)
    assert middle(machine.slot(1, 1))[0] < middle(machine.slot(2, 1))[0]


def test_the_cold_one_has_plain_stackers_and_no_shaker():
    machine = CytomatC425("m")
    assert machine.levels == 21 and not machine.towers
    assert middle(machine.slot(2, 21))[2] - middle(machine.slot(2, 1))[2] == pytest.approx(20 * 23)


def test_slots_that_do_not_exist_are_refused(machine):
    for tower, level in ((0, 1), (3, 1), (1, 0), (1, machine.levels + 1)):
        with pytest.raises(ValueError):
            machine.slot(tower, level)


def test_the_door_swings_out_to_the_right_and_the_hose_follows(machine):
    closed = middle(machine.door)
    for percent in range(0, 101, 10):
        machine.door.open_to(percent / 100)
        px, py, _ = machine.door.motion["pivot"]
        turned = machine.door._home + machine.door.pivot
        assert (turned.x, turned.y) == pytest.approx((px, py))
        # the lower end of the hose stays inside the elbow on the door
        hose = machine.parts["door_hose"]
        low, top = hose.get_absolute_location("c", "c", "b"), hose.get_absolute_location("c", "c", "t")
        assert (top.x, top.y, top.z) == pytest.approx((477, 115, 862), abs=0.01)
        a, dx, dy = math.radians(machine.door.value), 477 - px, 38 - py
        elbow = (px + dx * math.cos(a) - dy * math.sin(a), py + dx * math.sin(a) + dy * math.cos(a), 672)
        way, want = (low.x - top.x, low.y - top.y, low.z - top.z), tuple(e - t for e, t in zip(elbow, (top.x, top.y, top.z)))
        assert math.dist(way, want) < 16                        # the elbow is 53 mm long and hides that much
        assert sum(a * b for a, b in zip(way, want)) / math.hypot(*way) / math.hypot(*want) == pytest.approx(1, abs=1e-5)
    assert middle(machine.door)[1] < closed[1] - 150 and middle(machine.door)[0] > closed[0] + 150


def test_open_the_gate_leaves_the_published_height_free(machine):
    lower = machine.gate.get_absolute_location().z
    machine.gate.open_to(1)
    assert machine.gate.get_absolute_location().z - lower == pytest.approx(133)
    assert machine.gate.get_absolute_location().z >= STATION[2] + 83.4      # 83.5 above the station


def test_a_plate_goes_with_shovel_arm_lift_and_handler(machine):
    plate = new_plate()
    machine.shovel_plate.assign_child_resource(plate)
    machine.arm.turn_to(0)
    machine.shovel.slide_to(machine.shovel.end)
    assert middle(plate) == pytest.approx(STATION, abs=0.01)
    machine.lift.slide_to(300)
    assert middle(plate) == pytest.approx((252.5, 616, 300), abs=0.01)
    machine.arm.turn_to(180)
    machine.handler.slide_to(119)
    assert middle(plate) == pytest.approx((119, 204, 300), abs=0.01)


@pytest.mark.parametrize("tower, level", [(1, 1), (2, 1), (1, 16), (2, 16)])
def test_fetch_and_store_never_let_the_plate_jump(machine, tower, level):
    plate = new_plate()
    slot = machine.slot(tower, level)
    slot.assign_child_resource(plate)
    seen = [middle(plate)]
    turns = [plate.get_absolute_rotation().z]

    def watch():
        now = middle(plate)
        assert max(abs(a - b) for a, b in zip(now, seen[-1])) < 60
        seen.append(now)
        turns.append(plate.get_absolute_rotation().z)
        if machine.shovel_plate.resource is plate and now[1] > 400:
            assert machine.gate.fraction == 1       # never through a closed gate
        if 1 < machine.arm.value < 179 and machine.arm.value != 90:
            assert machine.handler.value == machine.handler.end
    play(machine, machine.fetch(tower, level), watch)
    assert machine.station.resource is plate and middle(plate) == pytest.approx(STATION, abs=0.01)
    assert machine.gate.value == 0 and machine.shovel.value == 0
    play(machine, machine.store(tower, level), watch)
    assert slot.resource is plate and middle(plate) == pytest.approx(seen[0], abs=0.01)
    assert (turns[-1] - turns[0]) % 360 == pytest.approx(0, abs=0.01)


def test_a_transport_takes_about_the_published_time(machine):
    """Thermo: mean access time 12 s."""
    assert 9 < sum(step.seconds for step in machine.fetch(1, 8)) < 17


def test_the_towers_shake_on_a_circle_of_3_mm_and_take_their_plates_along():
    machine = CytomatC450("m")
    plate = new_plate()
    machine.slot(1, 5).assign_child_resource(plate)
    x, y, z = middle(plate)
    for angle, dx, dy in ((0, 1.5, 0), (90, 0, 1.5), (180, -1.5, 0), (720 + 270, 0, -1.5)):
        machine.towers[1].turn_to(angle)
        assert middle(plate) == pytest.approx((x + dx, y + dy, z), abs=1e-6)
    machine.towers[1].stop()
    assert middle(plate) == pytest.approx((x, y, z), abs=1e-6)
    assert values(machine.spec)["tower orbit diameter"] == 2 * machine.towers[1].radius


def test_two_incubators_live_in_one_tree():
    warm, cold = CytomatC450("warm"), CytomatC425("cold")
    names = [r.name for m in (warm, cold) for r in [m, *m.get_all_children()]]
    assert len(names) == len(set(names))
