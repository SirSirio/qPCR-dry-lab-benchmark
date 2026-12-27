"""The 3D model of the IntelliXcap 96 and of the LVL rack: files, sizes, motions, and caps that change hands.

No Blender, no browser, no internet.
"""

import pytest
from pylabrobot.resources import Resource
from pylabrobot.resources.corning import cor_96_wellplate_360uL_Fb

from src.plr_models.common.check import check_files, read_glb
from src.plr_models.common.parts import values
from src.plr_models.intellixcap96.resource import FOLDER, IntelliXcap96, lvl_mx500_rack


@pytest.fixture
def machine():
    return IntelliXcap96("m")


@pytest.fixture
def loaded(machine):
    """Tray in, door shut, a full rack on the tray, the head down on the caps."""
    machine.rack_place.assign_child_resource(lvl_mx500_rack("r"))
    machine.lower_head()
    return machine


def middle(resource, z="b"):
    p = resource.get_absolute_location("c", "c", z)
    return p.x, p.y, p.z


def test_files_and_spec_agree():
    assert check_files(FOLDER) == []


def test_the_outer_size_is_the_published_one(machine):
    assert (machine.get_size_x(), machine.get_size_y(), machine.get_size_z()) == (256, 464, 340)
    assert read_glb(FOLDER / "body.glb")["size"] == pytest.approx([256, 464, 340], abs=1)


def test_only_moving_parts_and_the_rack_place_hang_in_the_machine(machine):
    assert {c.name for c in machine.children} == {f"m_{n}" for n in ("door", "tray", "head", "lamp", "screen")}
    assert [c.name for c in machine.tray.children] == ["m_rack"]
    assert [c.name for c in machine.head.children] == ["m_drivers"]


def test_labware_files_have_the_sizes_of_the_drawings(machine):
    for item in machine.spec["labware"]:
        found = read_glb(FOLDER / item["glb"])
        assert found["size"] == pytest.approx(item["size"], abs=0.4), item["name"]
        assert found["min"] == pytest.approx([0, 0, 0], abs=0.4), item["name"]


def test_the_rack_is_handed_over_at_the_published_place(machine):
    """Seat 31.5 mm high, the tray reaches 121 mm in front of the body, its middle 68.5 mm."""
    machine.tray.open_to(1)
    assert middle(machine.rack_place) == pytest.approx((128, -68.5, 31.5), abs=0.01)
    assert machine.tray.get_absolute_location().y == pytest.approx(-values(machine.spec)["stage reach in front of the body"], abs=0.01)


def test_a_rack_travels_with_the_tray(machine):
    plate = cor_96_wellplate_360uL_Fb("p")
    machine.rack_place.assign_child_resource(plate)
    for part in (0, 0.5, 1):
        machine.tray.open_to(part)
        assert middle(plate) == pytest.approx((128, 114 - 182.5 * part, 31.5), abs=0.01)


def test_the_door_goes_up_and_swings_forward_on_the_way(machine):
    closed = machine.door.get_absolute_location()
    places = []
    for step in range(21):
        machine.door.open_to(step / 20)
        places.append(machine.door.get_absolute_location() - closed)
    assert places[0].y == pytest.approx(0) and places[-1].z == pytest.approx(84.3)
    assert min(p.y for p in places) == pytest.approx(-18.5, abs=0.5)        # furthest out in the middle
    assert places[-1].y == pytest.approx(-5, abs=0.5)
    assert all(a.z < b.z for a, b in zip(places, places[1:]))
    assert all(p.x == pytest.approx(0) for p in places)


def test_the_open_door_leaves_room_for_the_rack(machine):
    machine.door.open_to(1)
    rack = lvl_mx500_rack("r")
    machine.rack_place.assign_child_resource(rack)
    top = middle(rack.cap_on("A1"), "t")[2]
    assert top == pytest.approx(31.5 + 28.6, abs=0.05)
    assert machine.door.get_absolute_location().z > top + 30


def test_parts_stop_at_their_ends(machine):
    for part, too_far in ((machine.door, 86), (machine.tray, 269), (machine.head, 54), (machine.drivers, 6)):
        with pytest.raises(ValueError):
            part.slide_to(too_far)
        with pytest.raises(ValueError):
            part.slide_to(-1)


def test_tubes_and_caps_stand_on_the_grid_of_the_drawing():
    rack = lvl_mx500_rack("r")
    assert len(rack.capped()) == 96
    a1, h12 = middle(rack.get_tube("A1")), middle(rack.get_tube("H12"))
    assert (a1[0] - rack.get_size_x() / 2, a1[1] - rack.get_size_y() / 2) == pytest.approx((-49.5, 31.5), abs=0.01)
    assert (h12[0] - rack.get_size_x() / 2, h12[1] - rack.get_size_y() / 2) == pytest.approx((49.5, -31.5), abs=0.01)
    assert middle(rack.get_tube("C5"), "t")[2] == pytest.approx(26.8, abs=0.01)
    assert middle(rack.cap_on("C5"), "t")[2] == pytest.approx(28.6, abs=0.01)
    assert lvl_mx500_rack("open", capped=False).capped() == []


def test_caps_do_not_jump_when_they_change_hands(loaded):
    before = {p: middle(loaded.rack.cap_on(p)) for p in loaded.rack.positions()}
    loaded.turn_caps(30)
    loaded.take_caps()
    assert loaded.rack.capped() == [] and len(loaded.caps) == 96
    assert all(middle(c) == pytest.approx(before[p], abs=0.01) for p, c in loaded.caps.items())
    loaded.turn_caps(-200)
    assert middle(loaded.caps["H12"]) == pytest.approx(before["H12"], abs=0.01)
    loaded.give_caps()
    assert loaded.caps == {} and len(loaded.rack.capped()) == 96
    assert all(middle(loaded.rack.cap_on(p)) == pytest.approx(before[p], abs=0.01) for p in before)


def test_taken_caps_go_up_with_the_head_and_the_open_rack_goes_out(loaded):
    loaded.take_caps()
    low = middle(loaded.caps["D6"])
    loaded.head.move_to(0)
    loaded.tray.open_to(1)
    assert middle(loaded.caps["D6"]) == pytest.approx((low[0], low[1], low[2] + loaded.head_way_to(loaded.rack)), abs=0.01)
    assert middle(loaded.rack)[1] == pytest.approx(-68.5, abs=0.01)


def test_one_cap_can_stay_behind(loaded):
    loaded.take_caps(leave=["C5"])
    assert loaded.rack.capped() == ["C5"] and "C5" not in loaded.caps and len(loaded.caps) == 95
    loaded.give_caps(leave=["A1"])
    assert list(loaded.caps) == ["A1"] and loaded.rack.cap_on("A1") is None


def test_caps_change_hands_only_with_the_head_down_on_a_rack(machine):
    with pytest.raises(ValueError):
        machine.lower_head()
    machine.rack_place.assign_child_resource(lvl_mx500_rack("r"))
    with pytest.raises(ValueError):
        machine.take_caps()
    machine.lower_head()
    with pytest.raises(ValueError):
        machine.take_caps(leave=["Z9"])
    machine.take_caps()
    with pytest.raises(ValueError):
        machine.take_caps()


def test_the_head_does_not_come_down_on_a_plate(machine):
    machine.rack_place.assign_child_resource(cor_96_wellplate_360uL_Fb("p"))
    with pytest.raises(ValueError, match="screw caps"):
        machine.lower_head()
    assert machine.head.value == 0


def test_unscrewing_turns_the_caps_counter_clockwise_from_above(loaded):
    """A right-hand thread opens to the left. After a quarter turn the side that looked right looks to the back."""
    cap = loaded.rack.cap_on("A1")
    loaded.turn_caps(90)
    middle_of_cap, right_side = cap.get_absolute_location("c", "c"), cap.get_absolute_location("r", "c")
    assert (right_side - middle_of_cap).vector() == pytest.approx([0, cap.get_size_x() / 2, 0], abs=0.01)


def test_the_tray_has_the_two_published_positions(machine):
    machine.tray.open_to(1)
    assert machine.tray.get_absolute_location().y == pytest.approx(-121)
    machine.tray.extend()
    assert machine.tray.get_absolute_location().y == pytest.approx(-207)
    sheet_end = machine.tray.get_absolute_location("l", "b", "b").y
    assert sheet_end > 20                                               # the black sheet still lies in the machine
    machine.tray.open_to(1)
    assert machine.tray.get_absolute_location().y == pytest.approx(-121)


def test_ways_and_times_are_the_measured_ones(machine):
    """Written down a second time on purpose: a slip in spec.json is noticed here."""
    found = {m["part"]: (m["from"], m["to"], m["seconds"]) for m in machine.spec["motions"]}
    assert found == {"door": (0, 84.3, 2.0), "tray": (0, 182.5, 0.75), "head": (0, 53, 6.7), "drivers": (0, 5.5, 2.0)}


def test_solid_boxes_are_the_shapes_of_the_model(machine):
    """The boxes for the collision check, against the numbers that probes compare with the GLB files."""
    v, out = values(machine.spec), machine.tray.end
    solid = {s["what"]: s["box"] for s in machine.spec["solid"]}
    x0, front = 128 - v["stage width"] / 2, v["tray centre at home y"] - v["tray depth"] / 2 - out
    long, deep = v["tray corner length"]
    top = v["tray corner top"]
    corners = [box for what, box in solid.items() if what.startswith("corner of the tray")]
    assert len(corners) == 4 and all(box[2] == v["stage height"] and box[5] == top for box in corners)
    assert solid["corner of the tray, front left"][:2] + solid["corner of the tray, front left"][3:5] == [x0, front, x0 + long, front + deep]
    assert solid["corner of the tray, back right"][:2] == [x0 + v["stage width"] - long, front + v["tray depth"] - deep]
    assert all(box[5] == v["tray side guide top"] for what, box in solid.items() if what.startswith("side guide"))
    assert solid["tray outside, below the rack"][5] == v["stage height"]
    machine.door.open_to(1)
    door = machine.door.get_absolute_location()
    assert solid["open door"][:3] == pytest.approx([door.x, door.y, door.z], abs=0.2)
    assert solid["housing left of the opening"][3] >= 18.8 and solid["housing right of the opening"][0] <= 237.2


def test_every_file_is_the_one_its_name_says(machine):
    for part in machine.spec["parts"]:
        for state, glb in part.get("colours", {None: part.get("glb")}).items():
            assert glb.removesuffix(".glb") in read_glb(FOLDER / glb)["nodes"]
            if part["name"] == "lamp":
                assert glb == f"lamp_{state}.glb" and all(m.startswith((f"slot_{state}", f"glow_{state}")) for m in read_glb(FOLDER / glb)["materials"])
            if part["name"] == "screen":
                assert glb == f"screen_{state}.glb"


def test_lamp_and_screen_show_one_picture_at_a_time(machine):
    for part in (machine.lamp, machine.screen):
        for name in part.colours:
            part.show(name)
            assert [n for n, p in part.colours.items() if tuple(p.location.vector()) == (0, 0, 0)] == [name]


def test_lamp_and_screen_never_contradict_each_other(loaded):
    colours = {"ready": "green", "scanning": "green", "decapping": "green", "recapping": "green", "standby": "orange", "error": "red", "recovery": "red"}
    for state, colour in colours.items():
        loaded.show_state(state)
        assert loaded.lamp.showing == colour and loaded.screen.showing == ("home" if state == "ready" else state)
    loaded.take_caps()
    loaded.show_state("ready")
    assert loaded.screen.showing == "home_caps"
    with pytest.raises(ValueError):
        loaded.show_state("asleep")


def play(run, steps=60):
    for i in range(steps + 1):
        run.show(run.seconds * i / steps)


def test_a_whole_run_takes_the_caps_off_and_puts_them_on_again(machine):
    machine.door.open_to(1), machine.tray.open_to(1)
    machine.rack_place.assign_child_resource(lvl_mx500_rack("r"))
    before = {p: middle(machine.rack.cap_on(p)) for p in ("A1", "H12")}
    run = machine.decap()
    low, high = values(machine.spec)["time for decapping or recapping"]
    assert low <= run.seconds <= high                                   # the manual: 20 to 40 s
    play(run)
    assert len(machine.caps) == 96 and machine.rack.capped() == []
    assert (machine.tray.fraction, machine.door.fraction, machine.head.value, machine.drivers.value) == pytest.approx((1, 1, 0, 0))
    assert (machine.lamp.showing, machine.screen.showing) == ("green", "home_caps")
    assert middle(machine.caps["A1"])[2] == pytest.approx(values(machine.spec)["cap driver end z"] - machine.caps["A1"].get_size_z(), abs=0.01)
    run = machine.recap()
    assert low <= run.seconds <= high
    play(run)
    assert machine.caps == {} and all(middle(machine.rack.cap_on(p)) == pytest.approx(before[p], abs=0.01) for p in before)
    assert machine.screen.showing == "home"


def test_a_run_is_right_with_one_large_jump_too(machine):
    machine.door.open_to(1), machine.tray.open_to(1)
    machine.rack_place.assign_child_resource(lvl_mx500_rack("r"))
    run = machine.decap(leave=["C5"])
    run.show(run.seconds)
    assert machine.rack.capped() == ["C5"] and len(machine.caps) == 95
    assert middle(machine.caps["A1"])[2] == pytest.approx(100.03, abs=0.02)


def test_nothing_drives_against_the_door_during_a_run(machine):
    """The tray moves only under the open door, the head only behind the shut one, and the caps never jump."""
    machine.door.open_to(1), machine.tray.open_to(1)
    machine.rack_place.assign_child_resource(lvl_mx500_rack("r"))
    for run in (machine.decap, machine.recap):
        way = run()
        cap = machine.caps.get("D6") or machine.rack.cap_on("D6")
        steps, tray, door, at = 300, machine.tray.value, machine.door.fraction, None
        for i in range(steps + 1):
            way.show(way.seconds * i / steps)
            if machine.tray.value != tray:
                assert max(door, machine.door.fraction) == pytest.approx(1) and machine.head.value == 0
            if machine.head.value > 0:
                assert machine.door.value == 0 and machine.tray.value == 0
            now = cap.get_absolute_location("c", "c", "b")
            assert at is None or max(abs(a - b) for a, b in zip(now.vector(), at.vector())) < 30
            tray, door, at = machine.tray.value, machine.door.fraction, now


def test_a_run_needs_a_rack_and_the_right_caps(machine):
    with pytest.raises(ValueError):
        machine.decap()
    machine.rack_place.assign_child_resource(lvl_mx500_rack("r"))
    with pytest.raises(ValueError):
        machine.recap()
    with pytest.raises(ValueError):
        machine.decap(leave=["Z9"])


def test_a_saved_machine_comes_back_with_its_caps(loaded):
    loaded.take_caps(leave=["B2"])
    loaded.turn_caps(40)
    again = Resource.deserialize(loaded.serialize())
    assert isinstance(again, IntelliXcap96) and again.head.value == pytest.approx(loaded.head.value)
    assert len(again.caps) == 95 and again.rack.capped() == ["B2"]
    assert middle(again.caps["H12"]) == pytest.approx(middle(loaded.caps["H12"]), abs=0.01)
    assert again.rack.get_tube("A1").mesh and again.caps["A1"].mesh and again.rack.mesh
    assert again.rack.get_tube("A1").max_volume == 500
    again.door.open_to(0.5)
    assert again.door.value == pytest.approx(84.3 / 2)
