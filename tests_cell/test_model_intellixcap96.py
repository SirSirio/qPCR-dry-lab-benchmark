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
    for part, too_far in ((machine.door, 86), (machine.tray, 190), (machine.head, 54)):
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


def test_lamp_and_screen_show_one_picture_at_a_time(machine):
    for part, names in ((machine.lamp, ("green", "orange", "red")), (machine.screen, ("home", "scanning", "decapping", "recapping"))):
        assert set(part.colours) == set(names)
        for name in names:
            part.show(name)
            assert [n for n, p in part.colours.items() if tuple(p.location.vector()) == (0, 0, 0)] == [name]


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
