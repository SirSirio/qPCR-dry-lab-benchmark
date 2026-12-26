"""The 3D model of the a4S sealer: files, sizes, motions and the place for the plate. No Blender, no browser, no internet."""

import pytest
from pylabrobot.resources import Plate
from pylabrobot.resources.corning import cor_96_wellplate_360uL_Fb

from src.plr_models.a4s_sealer.resource import FOLDER, A4SSealer
from src.plr_models.common.check import check_files, read_glb
from src.plr_models.common.parts import values

IN, OUT = (118.5, 138, 78.3), (118.5, -94, 78.3)        # middle of the underside of the plate


@pytest.fixture
def sealer():
    return A4SSealer("s")


@pytest.fixture
def size(sealer):
    return values(sealer.spec)


def middle(resource):
    p = resource.get_absolute_location("c", "c", "b")
    return pytest.approx((p.x, p.y, p.z), abs=0.05)


def corner(resource):
    p = resource.get_absolute_location()
    return p.x, p.y, p.z


def tip_of_the_door(sealer):
    """The upper front corner of the door, wherever it is now."""
    at, turned = corner(sealer.door), sealer.door.get_absolute_rotation().get_rotation_matrix()
    height = read_glb(FOLDER / "door.glb")["max"][2]
    return tuple(at[i] + turned[i][2] * height for i in range(3))


def test_files_and_spec_agree():
    assert check_files(FOLDER) == []


def test_the_outer_size_is_the_published_one(sealer):
    """230 x 507 x 276 without the roll; the knob of the inspection door belongs to the 230."""
    assert (sealer.get_size_x(), sealer.get_size_y(), sealer.get_size_z()) == (230, 507, 276)
    body, hatch = read_glb(FOLDER / "body.glb"), sealer.parts["hatch"]
    left = corner(hatch)[0]
    assert body["max"][0] - left == pytest.approx(230, abs=1)
    assert body["size"][1:] == pytest.approx([507, 276], abs=1)


@pytest.mark.parametrize("part", ["body", "door", "tray", "heater", "film_roll", "film", "hatch"])
def test_every_glb_is_one_part_with_its_name(part):
    assert part in read_glb(FOLDER / f"{part}.glb")["nodes"]


def test_the_owner_sees_only_real_parts(sealer):
    assert set(sealer.parts) == {"door", "tray", "heater", "film_roll", "film", "hatch", "status", "seal_button"}
    assert set(sealer.nests) == {"plate"}


def test_the_plate_travels_with_the_tray(sealer):
    plate = cor_96_wellplate_360uL_Fb("p")
    sealer.plate_place.assign_child_resource(plate)
    assert middle(plate) == IN
    sealer.tray.open_to(1)
    assert middle(plate) == OUT
    assert (plate.get_absolute_size_x(), plate.get_absolute_size_y()) == pytest.approx((85.48, 127.76), abs=0.1)     # long side to the back
    sealer.tray.slide_to(116)
    assert middle(plate) == (118.5, 22, 78.3)


def test_the_tray_opens_the_door_and_the_springs_shut_it(sealer):
    assert sealer.door.value == 0
    before = 0
    for out in range(0, 233, 4):
        sealer.tray.slide_to(out)
        assert before - 1e-6 <= sealer.door.value <= sealer.door.end      # it only ever opens further
        before = sealer.door.value
        if out <= 40:
            assert sealer.door.value == 0
    assert sealer.door.value == pytest.approx(79.5, abs=0.5)
    assert tip_of_the_door(sealer)[1:] == pytest.approx((-88, 53), abs=3)  # seen in three photos
    sealer.tray.open_to(0)
    assert sealer.door.value == 0


def test_the_door_turns_about_its_hinge(sealer, size):
    pivot = sealer.door._home + sealer.door.pivot
    assert [pivot.y, pivot.z] == size["door hinge"]


def test_the_door_is_below_the_tray_when_it_is_open(sealer, size):
    sealer.tray.open_to(1)
    assert tip_of_the_door(sealer)[2] < size["carrier bottom"]


def test_the_block_comes_down_on_the_plate_and_not_further(sealer, size):
    rest = corner(sealer.heater)[2]
    for height in (34, 44.24, 53):
        sealer.press_on(height)
        under = size["heater bottom"] - (rest - corner(sealer.heater)[2])
        assert under == pytest.approx(size["seat height"] + height, abs=0.5)
    for height in (20, 60):
        with pytest.raises(ValueError):
            sealer.press_on(height)


def test_the_highest_plate_passes_under_the_block_and_through_the_door(size):
    top = size["seat height"] + size["highest plate"]
    assert top < size["cup bottom"] < size["heater bottom"] and top < size["opening top"]


@pytest.mark.parametrize("roll, diameter, centre", [("full", 250, (472.7, 268.3)), ("half", 189, (472.7, 268.3)), ("small", 128, (428.7, 202.7))])
def test_every_roll_turns_about_its_axle(roll, diameter, centre):
    sealer = A4SSealer("s", roll=roll)
    glb = read_glb(sealer.film_roll.mesh["path"])
    assert glb["size"][1:] == pytest.approx([diameter, diameter], abs=1)
    assert [sealer.film_roll.get_size_y(), sealer.film_roll.get_size_z()] == pytest.approx(glb["size"][1:], abs=1)
    for turned in (0, 90, 217):
        sealer.film_roll.turn_to(turned)
        p = sealer.film_roll.get_absolute_location("c", "c", "c")
        assert (p.x, p.y, p.z) == pytest.approx((118.5, *centre), abs=0.1)
    size = values(sealer.spec)
    limit = size["largest roll diameter"] if centre[1] > 250 else size["largest roll on lower support"]
    assert diameter <= limit
    assert centre[1] - diameter / 2 > size["roll slot sill"]


def test_one_seal_turns_the_roll_a_little_and_a_small_roll_more(sealer):
    small = A4SSealer("t", roll="small")
    for one in (sealer, small):
        one.feed_film()
    assert sealer.film_roll.value == pytest.approx(55.9, abs=0.1)
    assert small.film_roll.value > sealer.film_roll.value


def test_an_unknown_roll_is_refused():
    with pytest.raises(ValueError):
        A4SSealer("s", roll="empty")


def test_the_screen_shows_one_field_at_a_time_and_hides_the_others_in_the_front(sealer):
    for lamp, colours in ((sealer.status, ("heating", "ready", "cooling")), (sealer.seal_button, ("ready", "busy"))):
        for colour in colours:
            lamp.show(colour)
            in_front = [name for name, part in lamp.colours.items() if part.location.y == 0]
            assert in_front == [colour]


def test_the_solids_around_the_plate_leave_room_for_it(sealer, size):
    """The list for the collision check: nothing in it may stand where the plate stands."""
    x, y, z = OUT
    low, high = (x - 42.74, y - 63.88, z), (x + 42.74, y + 63.88, z + size["highest plate"])
    boxes = sealer.spec["solid"]
    assert len([b for b in boxes if b["what"].startswith("lug")]) == 8
    for one in boxes:
        box = one["box"]
        assert any(box[i + 3] <= low[i] + 1e-6 or box[i] >= high[i] - 1e-6 for i in range(3)), one["what"]


def test_a_plate_above_the_limit_of_the_maker_is_refused(sealer):
    with pytest.raises(ValueError):
        sealer.plate_place.assign_child_resource(Plate("high", 127.76, 85.48, 60, ordered_items={}))


def test_a_copy_has_the_same_roll_the_same_positions_and_the_plate():
    one = A4SSealer("s", roll="small")
    one.plate_place.assign_child_resource(cor_96_wellplate_360uL_Fb("p"))
    one.tray.open_to(1)
    one.status.show("cooling")
    two = one.copy()
    assert (two.roll, two.tray.value, two.status.showing) == ("small", 232, "cooling")
    assert two.door.value == pytest.approx(one.door.value, abs=0.01)
    assert middle(two.plate_place.resource) == OUT
    two.tray.open_to(0)
    assert two.door.value == 0 and one.door.value > 79
