"""The 3D model of the a4S sealer: files, sizes, motions and the place for the plate. No Blender, no browser, no internet."""

import json
import math
import struct
import warnings

import pytest
from pylabrobot.resources import Plate
from pylabrobot.resources.corning import cor_96_wellplate_360uL_Fb

from src.plr_models.a4s_sealer.resource import FOLDER, STATES, A4SSealer, SealFilm
from src.plr_models.common.check import check_files, read_glb
from src.plr_models.common.parts import values

IN, OUT = (118.5, 138, 78.3), (118.5, -94, 78.3)        # middle of the underside of the plate
X = 118.5                                               # the middle of the machine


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
    always = {"door", "tray", "heater", "film_roll", "film", "hatch", "status", "seal_button", "set_temperature", "message"}
    assert set(sealer.parts) == always and set(sealer.nests) == {"plate"}
    assert not any("adapter" in child.name for child in sealer.get_all_children())
    other = A4SSealer("t", adapter="B")
    assert set(other.parts) == always | {"adapter"} and set(other.nests) == {"plate_on_adapter"}
    assert not other.has_resource("t_plate")


def deep_well(name="p", height=44):
    return Plate(name, 127.76, 85.48, height, ordered_items={})


def test_the_plate_travels_with_the_tray(sealer):
    plate = deep_well()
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
    for out in range(0, 233):
        sealer.tray.slide_to(out)
        assert before - 1e-6 <= sealer.door.value <= sealer.door.end      # it only ever opens further
        before = sealer.door.value
    assert sealer.door.value == pytest.approx(79.5, abs=0.5)
    assert tip_of_the_door(sealer)[1:] == pytest.approx((-88, 53), abs=3)  # seen in three photos
    sealer.tray.open_to(0)
    assert sealer.door.value == 0


def test_the_door_is_half_open_when_the_bar_is_level_with_the_front(sealer, size):
    """The position in which a person loads a new film, manual page 23: the door stands at 39 degrees, its corners at y -56, z 110."""
    sealer.tray.slide_to(50)
    assert sealer.door.value == 0                                         # the bar is still inside
    sealer.tray.slide_to(size["tray travel"] - size["bar front"])
    assert sealer.door.value == pytest.approx(39, abs=2)
    assert tip_of_the_door(sealer)[1:] == pytest.approx((-56.4, 110.5), abs=4)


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


@pytest.mark.parametrize("roll, diameter, centre", [("full", 250, (472.7, 268.3)), ("half", 185, (472.7, 268.3)), ("small", 128, (428.7, 202.7))])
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


def test_the_film_leaves_the_roll_in_front_and_goes_down(sealer):
    """A point on the front of the roll goes down when film is pulled. The arrow on the machine shows it."""
    def front_of_the_roll():
        part = sealer.film_roll
        at, turned, pivot = corner(part), part.get_absolute_rotation().get_rotation_matrix(), (part.pivot.x, part.pivot.y, part.pivot.z)
        point = (pivot[0], pivot[1] - 125, pivot[2])
        return [at[i] + sum(turned[i][k] * point[k] for k in range(3)) for i in range(3)]
    before = front_of_the_roll()
    sealer.feed_film(20)
    after = front_of_the_roll()
    assert before[1] == pytest.approx(472.7 - 125, abs=0.1)
    assert after[2] < before[2] - 15


def test_one_seal_turns_the_roll_a_little_and_a_small_roll_more(sealer):
    small = A4SSealer("t", roll="small")
    for one in (sealer, small):
        one.feed_film()
    assert sealer.film_roll.value == pytest.approx(55.9, abs=0.1)
    assert small.film_roll.value > sealer.film_roll.value


def test_an_unknown_roll_is_refused():
    with pytest.raises(ValueError):
        A4SSealer("s", roll="empty")


def colour_of(file):
    """The strongest glowing colour in a GLB, as a word."""
    data = (FOLDER / file).read_bytes()
    scene = json.loads(data[20:20 + struct.unpack("<I", data[12:16])[0]])
    fields = [m["pbrMetallicRoughness"]["baseColorFactor"][:3] for m in scene["materials"] if "deep" not in m["name"] and m["name"] not in ("ui_text", "ui_yellow", "ui_rim")]
    red, green, blue = max(fields, key=lambda c: max(c) - min(c))
    return "red" if red > 2 * max(green, blue) else "green" if green > 2 * max(red, blue) else "blue" if blue > 2 * red else "pale"


@pytest.mark.parametrize("file, colour", [("status_heating", "red"), ("status_ready", "green"), ("status_cooling", "blue"), ("seal_button_ready", "green"),
                                          ("seal_button_busy", "pale"), ("message_error", "red")])
def test_every_field_of_the_screen_has_its_own_colour(sealer, file, colour):
    lamp, name = file.rsplit("_", 1)
    shown = pathlib_name(sealer.parts[lamp].colours[name].mesh["path"])
    assert shown == f"{file}.glb"
    assert colour_of(shown) == colour or (colour == "pale" and colour_of(shown) not in ("red", "green"))


def pathlib_name(path):
    return path.replace("\\", "/").rsplit("/", 1)[-1]


@pytest.mark.parametrize("state, status, button, message", [("heating", "heating", "busy", None), ("ready", "ready", "ready", None), ("cooling", "cooling", "busy", None),
                                                            ("sealing", "ready", "busy", None), ("warning", "ready", "busy", "warning"), ("error", "ready", "busy", "error")])
def test_a_state_sets_all_fields_together(sealer, state, status, button, message):
    sealer.show_state(state)
    assert (sealer.status.showing, sealer.seal_button.showing, sealer.message.showing) == (status, button, message)
    assert len(STATES) == 6
    with pytest.raises(ValueError):
        sealer.show_state("tired")


def test_the_screen_never_shows_a_wrong_temperature(sealer):
    assert sealer.set_temperature.showing == "170"
    sealer.show_temperature(165.0)
    assert sealer.set_temperature.showing == "165"
    sealer.show_temperature(168)
    assert sealer.set_temperature.showing == "other"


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


def test_the_boxes_for_the_collision_check_fit_the_parts(sealer):
    """`solid` is written for the tray outside. Its boxes must be as large as the shapes they stand for."""
    sealer.tray.open_to(1)
    box = {one["what"]: one["box"] for one in sealer.spec["solid"]}
    door, tray = box["open door below the tray"], sealer.tray
    tip = tip_of_the_door(sealer)
    assert door[1] == pytest.approx(tip[1], abs=2) and door[2] <= tip[2] <= door[5]
    assert door[3] - door[0] == pytest.approx(sealer.door.get_size_x(), abs=1)
    assert box["white bar at the front of the tray"][1] == pytest.approx(corner(tray)[1], abs=1)
    whole = [b for name, b in box.items() if "tray" in name and "door" not in name]
    assert max(b[5] for b in whole) == pytest.approx(78.3)
    body = read_glb(FOLDER / "body.glb")
    assert box["front of the machine"][5] == pytest.approx(body["max"][2], abs=1)


def test_a_plate_above_the_limit_of_the_maker_is_refused(sealer):
    with pytest.raises(ValueError):
        sealer.plate_place.assign_child_resource(deep_well("high", 60))


def test_a_copy_has_the_same_roll_the_same_positions_and_the_plate():
    one = A4SSealer("s", roll="small", adapter="B")
    one.plate_place.assign_child_resource(cor_96_wellplate_360uL_Fb("p"))
    one.put_film_on(one.plate_place.resource)
    one.tray.open_to(1)
    one.show_state("cooling")
    two = one.copy()
    assert (two.roll, two.adapter, two.tray.value, two.status.showing) == ("small", "B", 232, "cooling")
    assert two.is_sealed(two.plate_place.resource)
    assert two.door.value == pytest.approx(one.door.value, abs=0.01)
    assert middle(two.plate_place.resource) == (OUT[0], OUT[1], 109)
    two.tray.open_to(0)
    assert two.door.value == 0 and one.door.value > 79


# ---------------------------------------------------------------------------------------------------- adapter
@pytest.mark.parametrize("height, needed", [(14.2, "B"), (20, "B"), (21, "A"), (33, "A"), (34, None), (53, None)])
def test_which_adapter_a_plate_needs(sealer, height, needed):
    assert sealer.adapter_for(height) == needed


def test_a_flat_plate_on_the_bare_tray_gives_a_warning(sealer):
    with pytest.warns(UserWarning, match="needs adapter B"):
        sealer.plate_place.assign_child_resource(cor_96_wellplate_360uL_Fb("p"))


def test_a_plate_that_fits_gives_no_warning():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        A4SSealer("s").plate_place.assign_child_resource(deep_well())
        A4SSealer("t", adapter="B").plate_place.assign_child_resource(cor_96_wellplate_360uL_Fb("q"))


def test_a_flat_plate_on_the_adapter_ends_where_the_block_can_reach_it():
    sealer = A4SSealer("s", adapter="B")
    plate = cor_96_wellplate_360uL_Fb("p")
    sealer.plate_place.assign_child_resource(plate)
    assert middle(plate) == (X, 138, 109)
    v = values(sealer.spec)
    top = 109 + plate.get_size_z() - v["seat height"]
    assert v["lowest plate without adapter"] <= top <= v["highest plate"]
    assert top > v["adapter B, height"]                         # the block touches the plate and not the corners of the adapter
    under_the_wells = 109 + plate.get_well("A1").location.z - plate.get_well("A1").material_z_thickness
    assert under_the_wells == pytest.approx(v["seat height"] + v["adapter B, platform"], abs=0.1)     # the platform carries the wells
    sealer.tray.open_to(1)
    assert middle(plate) == (X, -94, 109)


# ---------------------------------------------------------------------------------------------------- one whole sealing
def play(sealer, steps, pieces=5):
    """As a caller does it. Gives back the seconds and what was seen on the way."""
    seconds, seen = 0, []
    for step in steps:
        if step.part == "plate":
            sealer.pass_plate(step)
        else:
            part = sealer.parts[step.part]
            first = part.value
            for i in range(1, pieces + 1):
                part.set_value(first + (step.value - first) * i / pieces)
                seen.append((sealer.tray.value, sealer.heater.value, sealer.film_roll.value, sealer.is_sealed(sealer.plate_place.resource)))
        seconds += step.seconds
    return seconds, seen


@pytest.mark.parametrize("adapter, plate", [(None, lambda: deep_well()), ("B", lambda: cor_96_wellplate_360uL_Fb("p"))])
def test_a_whole_sealing(adapter, plate):
    sealer = A4SSealer("s", adapter=adapter)
    sealer.tray.open_to(1)
    sealer.plate_place.assign_child_resource(plate())
    seconds, seen = play(sealer, sealer.seal(seconds=2))
    assert seconds < values(sealer.spec)["seal cycle"]                      # published: shorter than 15 s
    assert (sealer.tray.value, sealer.heater.value) == (232, 0)
    assert sealer.is_sealed(sealer.plate_place.resource)
    top = max(heater for _, heater, _, _ in seen)
    block = values(sealer.spec)["heater bottom"] - top
    assert block == pytest.approx(sealer.plate_place.get_absolute_location().z + sealer.plate_place.resource.get_size_z(), abs=0.1)
    for tray, heater, roll, sealed in seen:
        assert heater == 0 or tray == 0                                     # the tray never moves under a lowered block
        assert roll == 0 or sealed                                          # film is pulled only while the tray goes out again
    assert sealer.film_roll.value == pytest.approx(math.degrees(122 / 125), abs=0.1)


def test_the_film_goes_with_the_plate(sealer):
    plate = deep_well()
    sealer.plate_place.assign_child_resource(plate)
    film = sealer.put_film_on(plate)
    assert isinstance(film, SealFilm) and film.get_absolute_location("c", "c", "b").z == pytest.approx(78.3 + 44, abs=0.1)
    sealer.plate_place.unassign_child_resource(plate)
    assert sealer.is_sealed(plate)
    again = A4SSealer("t")
    again.plate_place.assign_child_resource(plate)
    assert again.put_film_on(plate).name != film.name                       # sealed twice: two films, two names


def test_sealing_refuses_what_the_machine_cannot_do(sealer):
    with pytest.raises(ValueError, match="no plate"):
        sealer.seal()
    sealer.plate_place.assign_child_resource(deep_well())
    for seconds in (0, 11):
        with pytest.raises(ValueError, match="sealing time"):
            sealer.seal(seconds)
    with pytest.warns(UserWarning):
        low = A4SSealer("t")
        low.plate_place.assign_child_resource(cor_96_wellplate_360uL_Fb("q"))
    with pytest.raises(ValueError, match="adapter"):
        low.seal()
