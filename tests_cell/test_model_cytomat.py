"""The 3D models of the Cytomat incubators: files, sizes, motions, and the places for the plates. No Blender, no browser, no internet.

That no part cuts another is looked for by src/plr_models/cytomat/motion_check.py, which needs Blender. The numbers behind it are tested here
for every slot of both machines.
"""

import asyncio
import math
import warnings

import pytest
from pylabrobot.legacy.storage.cytomat.cytomat import CytomatBackend
from pylabrobot.legacy.storage.cytomat.racks import cytomat_c10_rack_23mm_21, cytomat_c2_tower_shaker_23mm_16
from pylabrobot.resources import Plate

from src.plr_models.common.check import advice, check_files, read_glb
from src.plr_models.common.parts import values
from src.plr_models.cytomat.resource import FOLDER, CytomatC425, CytomatC450, Thermostat

STATION = (252.5, 616, 214)         # Thermo drawing 50160113-A
RIM = 217                           # top of the corners of the station, same drawing
HIGHEST = 18                        # mm, the highest plate for a pitch of 23, Thermo brochure FL81014


@pytest.fixture(params=[CytomatC450, CytomatC425])
def machine(request):
    return request.param("m")


def middle(resource):
    p = resource.get_absolute_location("c", "c", "b")
    return p.x, p.y, p.z


def new_plate(name="p", height=14.0):
    return Plate(name, 127.76, 85.48, height, ordered_items={})


def film(way, step=0.1):
    """Show the whole transport in small steps of time."""
    for i in range(int(way.seconds / step) + 1):
        way.show(i * step)
        yield i * step
    way.show(way.seconds)
    yield way.seconds


@pytest.mark.parametrize("folder", [FOLDER, FOLDER / "c425", FOLDER / "thermostat"])
def test_files_and_spec_agree(folder):
    assert check_files(folder) == []


@pytest.mark.parametrize("folder", [FOLDER, FOLDER / "c425"])
def test_every_number_can_be_judged(folder):
    assert advice(folder) == []


def test_there_is_room_for_more_triangles():
    parts = [read_glb(f)["triangles"] for f in FOLDER.glob("*.glb")]
    assert sum(parts) < 48_000


def test_the_published_sizes(machine):
    assert (machine.get_size_x(), machine.get_size_y(), machine.get_size_z()) == (572, 511, 905)
    body = read_glb(machine.mesh["path"])
    assert body["size"][0] == pytest.approx(572, abs=2)         # the flat heads of the side screws add up to 1 mm at each side
    assert body["size"][2] == pytest.approx(905, abs=1)
    assert body["max"][1] == pytest.approx(687, abs=1)          # 511 + 176: the station behind the rear wall
    t = Thermostat("t")
    assert (t.get_size_x(), t.get_size_y(), t.get_size_z()) == (200, 430.4, 581.3)


# ------------------------------------------------------------------------------------------------ station
def test_the_station_stands_where_the_drawing_says(machine):
    assert middle(machine.station) == pytest.approx(STATION, abs=0.01)
    plate = new_plate()
    machine.station.assign_child_resource(plate)
    assert middle(plate) == pytest.approx(STATION, abs=0.01)
    assert plate.get_absolute_size_y() == pytest.approx(127.76, abs=0.01)      # the long side points away from the machine


def test_the_solid_boxes_leave_the_plate_free(machine):
    x, y, z = STATION
    plate = (x - 85.48 / 2, y - 127.76 / 2, z, x + 85.48 / 2, y + 127.76 / 2, z + 80)
    touching = []
    for solid in machine.spec["solid"]:
        x0, y0, z0, x1, y1, z1 = solid["box"]
        assert x0 < x1 and y0 < y1 and z0 < z1
        if all(a < d - 1e-6 and c < b - 1e-6 for a, b, c, d in zip(plate[:3], plate[3:], (x0, y0, z0), (x1, y1, z1))):
            touching.append(solid["what"])
    assert all(what.startswith("corner of the station") for what in touching)       # these are L-shaped, the plate lies inside the L
    corners = [s["box"] for s in machine.spec["solid"] if s["what"].startswith("corner")]
    assert len(corners) == 4 and all(box[5] == RIM for box in corners)


def test_the_open_gate_leaves_the_published_height_free(machine):
    lower = machine.gate.get_absolute_location().z
    machine.gate.open_to(1)
    assert machine.gate.get_absolute_location().z - lower == pytest.approx(133)
    assert machine.gate.get_absolute_location().z >= STATION[2] + 83.4      # 83.5 above the station


# ------------------------------------------------------------------------------------------------ slots
@pytest.mark.parametrize("kind, model, rack", [(CytomatC450, "C2C_450_LIN", cytomat_c2_tower_shaker_23mm_16),
                                               (CytomatC425, "C2C_425_LIN", cytomat_c10_rack_23mm_21)])
def test_slot_numbers_and_heights_are_those_of_pylabrobots_driver(kind, model, rack):
    machine, racks = kind("m"), [rack("tower1"), rack("tower2")]
    driver = CytomatBackend(model, "no port")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")             # a reminder to set the racks in the maker's software
        asyncio.run(driver.set_racks(racks))        # refuses racks that do not suit the machine
    assert machine.levels == racks[0].capacity
    for number in range(1, 2 * machine.levels + 1):
        tower, level = machine.tower_and_level(number)
        site = list(racks[tower - 1].sites.values())[level - 1]
        assert int(driver._site_to_firmware_string(site)) == number == machine.slot_number(tower, level)
        assert machine.nests[f"slot_{number}"] is machine.slot(tower, level)
        assert middle(machine.slot(tower, level))[2] - middle(machine.slot(tower, 1))[2] == pytest.approx(
            site.location.z - racks[0].sites[0].location.z)
        assert site.get_size_z() == HIGHEST
    assert middle(machine.slot(1, 1))[0] < middle(machine.slot(2, 1))[0]


def test_slots_that_do_not_exist_are_refused(machine):
    for tower, level in ((0, 1), (3, 1), (1, 0), (1, machine.levels + 1)):
        with pytest.raises(ValueError):
            machine.slot(tower, level)
    for number in (0, 2 * machine.levels + 1):
        with pytest.raises(ValueError):
            machine.tower_and_level(number)


def test_a_plate_that_is_too_high_for_a_slot_is_refused(machine):
    machine.slot(1, 1).assign_child_resource(new_plate("ok", HIGHEST))
    with pytest.raises(ValueError):
        machine.slot(1, 2).assign_child_resource(new_plate("deep well", 44))
    machine.station.assign_child_resource(new_plate("deep well", 44))


# ------------------------------------------------------------------------------------------------ transport
def shown_in_the_video(machine, way):
    """The order of a transport without the lift, as words."""
    words = {("gate", 133): "gate opens", ("gate", 0): "gate shuts", ("arm", 0): "arm to the station", ("arm", 180): "arm to the towers",
             ("shovel", 158): "shovel out", ("shovel", 0): "shovel in", ("handler", 252.5): "column to the gate"}
    return [words.get((s.part, round(s.value, 3)), "column to the tower" if s.part == "handler" else "plate changes" if s.part == "plate" else None)
            for s in way if s.part != "lift"]


def test_fetch_has_the_order_of_the_makers_video(machine):
    """Read from the video, not from the program: 17.9 to 27.95 s and, for the shovel, 34.1 to 38.2 s."""
    way = machine.fetch(1, 10)
    assert shown_in_the_video(machine, way) == [
        "column to the tower", "shovel out", "plate changes", "shovel in",
        "column to the gate", "gate opens", "arm to the station", "shovel out", "plate changes", "shovel in", "arm to the towers", "gate shuts"]
    down = next(s for s in way if s.part == "lift" and s.value == machine.TURN_HEIGHT)
    side = [s for s in way if s.part == "handler"][-1]
    gate = next(s for s in way if s.part == "gate")
    turn = next(s for s in way if s.part == "arm")
    assert down.start + down.seconds <= side.start + 1e-9                               # first down, then to the side
    assert side.start < gate.start < side.start + side.seconds                          # the gate opens while the column drives
    assert gate.start + gate.seconds <= turn.start + 1e-9                               # the arm waits for the open gate


def test_at_rest_the_arm_looks_to_the_towers_and_everything_is_shut(machine):
    def rest():
        return machine.arm.value, machine.handler.value, machine.shovel.value, machine.gate.value, machine.lift.value
    assert rest() == (180, 252.5, 0, 0, machine.TURN_HEIGHT)
    machine.slot(2, 3).assign_child_resource(new_plate())
    list(film(machine.fetch(2, 3)))
    assert rest() == (180, 252.5, 0, 0, machine.TURN_HEIGHT)
    list(film(machine.store(2, 4)))
    assert rest() == (180, 252.5, 0, 0, machine.TURN_HEIGHT)


@pytest.mark.parametrize("tower", [1, 2])
def test_every_slot_is_served_with_air_on_all_sides(machine, tower):
    """Fetch and store for each level with the highest plate, in steps of 0.1 s: heights and places against the numbers of spec.json."""
    spec = values(machine.spec)
    blade = spec["shovel blade thickness"]
    sill = 220                                      # below this lift the turning arm touches the sill of the gate (looked for in Blender)
    pitch = spec["tower pitch"]
    for level in range(1, machine.levels + 1):
        slot, plate = machine.slot(tower, level), new_plate(f"p{level}", HIGHEST)
        slot.assign_child_resource(plate)
        seat, last = middle(slot)[2], middle(plate)
        for way in (machine.fetch(tower, level), machine.store(tower, level)):
            for time in film(way):
                x, y, z = middle(plate)
                assert math.dist((x, y, z), last) < 45, f"level {level}: the plate jumps at {time:.1f} s"
                last = (x, y, z)
                carried = machine.shovel_plate.resource is plate
                top_of_blade = middle(machine.shovel_plate)[2]
                if machine.arm.value < 179.9:
                    assert machine.gate.fraction == 1 and machine.lift.value >= sill and machine.handler.value == machine.handler.end \
                        or machine.arm.value == 0
                if carried and y + 127.76 / 2 > 545 and machine.arm.value == 0 and machine.shovel.fraction < 1:
                    assert z >= RIM + 1.5                                   # over the corners of the station with air
                if machine.arm.value == 180 and machine.shovel.value > 0:   # in the tower
                    assert top_of_blade - blade - 0.05 >= seat - pitch + HIGHEST + 0.3          # over the plate below
                    if carried:
                        assert z + HIGHEST <= seat + pitch - 1.6 - 0.3                          # under the shelf above
            target = machine.station if slot.resource is None else slot
            assert target.resource is plate
        plate.unassign()


def test_a_transport_takes_about_the_published_time(machine):
    """Thermo: MEAN access time 12 s. Nothing is published about the longest; the top slot of the far tower takes longer."""
    times = [way(tower, level).seconds for way in (machine.fetch, machine.store) for tower in (1, 2) for level in range(1, machine.levels + 1)]
    assert 11 < sum(times) / len(times) < 13 and max(times) < 16


def test_a_plate_goes_with_shovel_arm_lift_and_handler(machine):
    plate = new_plate()
    machine.shovel_plate.assign_child_resource(plate)
    machine.arm.turn_to(0)
    machine.shovel.slide_to(machine.shovel.end)
    machine.lift.slide_to(214)
    assert middle(plate) == pytest.approx(STATION, abs=0.01)
    machine.lift.slide_to(300)
    machine.arm.turn_to(180)
    machine.handler.slide_to(119)
    assert middle(plate) == pytest.approx((119, 204, 300), abs=0.01)


def test_a_transport_begins_also_from_a_strange_position(machine):
    """Somebody moved single parts before. The transport first tidies up."""
    machine.gate.open_to(1)
    machine.lift.slide_to(230)
    machine.arm.turn_to(0)
    machine.shovel.slide_to(60)
    machine.slot(1, 2).assign_child_resource(new_plate())
    list(film(machine.fetch(1, 2)))
    assert machine.station.resource is not None and machine.gate.value == 0 and machine.arm.value == 180


# ------------------------------------------------------------------------------------------------ doors, shaking, saving
def test_the_door_swings_out_to_the_right_and_the_hose_follows(machine):
    closed = middle(machine.door)
    for percent in range(0, 101, 5):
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


def test_a_copy_and_a_loaded_machine_stand_like_the_first(machine):
    machine.slot(2, 7).assign_child_resource(new_plate())
    machine.door.open_to(0.4)
    machine.gate.open_to(1)
    machine.arm.turn_to(130)
    machine.lift.slide_to(301)
    if machine.towers:
        machine.towers[1].turn_to(100)
    for other in (machine.copy(), type(machine).deserialize(machine.serialize())):
        assert type(other) is type(machine)
        assert {n: p.value for n, p in other.parts.items() if hasattr(p, "value")} == pytest.approx(
            {n: p.value for n, p in machine.parts.items() if hasattr(p, "value")}, abs=0.01)      # PyLabRobot rounds saved places
        for name, part in machine.parts.items():
            assert middle(other.parts[name]) == pytest.approx(middle(part), abs=0.01)
        assert middle(other.slot(2, 7).resource) == pytest.approx(middle(machine.slot(2, 7).resource), abs=0.01)
        if other.towers:
            assert other.towers[1].shaking and not other.towers[2].shaking
            other.towers[1].stop()
            assert middle(other.towers[1])[0] == pytest.approx(middle(machine.towers[1])[0] - 1.5 * math.cos(math.radians(100)), abs=0.01)
        other.gate.open_to(0)
        assert machine.gate.value == machine.gate.end


def test_two_incubators_live_in_one_tree():
    warm, cold = CytomatC450("warm"), CytomatC425("cold")
    names = [r.name for m in (warm, cold) for r in [m, *m.get_all_children()]]
    assert len(names) == len(set(names))
