"""The 3D model of the Cytation 5: files, sizes, motions and the place for the plate. No Blender, no browser, no internet."""

import math

import pytest
from pylabrobot.resources.corning import cor_96_wellplate_360uL_Fb

from src.plr_models.common.check import check_files, read_glb
from src.plr_models.common.parts import MovingPart, values
from src.plr_models.cytation5.resource import FOLDER, Cytation5

PLATE_OUT = (236, -67.5, 189)


@pytest.fixture
def reader():
    return Cytation5("r")


def middle(resource):
    p = resource.get_absolute_location("c", "c", "b")
    return p.x, p.y, p.z


def in_machine(part, point):
    """Where a point of the drawing (machine frame, part as drawn) is now, from the part's own place and turn."""
    turned = part.rotation.get_rotation_matrix()
    home = part._home
    p = [point[i] - (home.x, home.y, home.z)[i] for i in range(3)]
    moved = [sum(turned[row][i] * p[i] for i in range(3)) for row in range(3)]
    return moved[0] + part.location.x, moved[1] + part.location.y, moved[2] + part.location.z


def test_files_and_spec_agree():
    assert check_files(FOLDER) == []


def test_the_outer_size_is_the_published_one(reader):
    assert (reader.get_size_x(), reader.get_size_y(), reader.get_size_z()) == (416, 514, 445)
    assert read_glb(FOLDER / "body.glb")["size"] == pytest.approx([416, 514, 445], abs=1)


def test_every_number_has_a_label_and_a_source(reader):
    for entry in reader.spec["features"] + reader.spec["motions"] + reader.spec["hand_over"]:
        assert entry["label"] in ("published", "code", "measured", "estimate") and len(entry["source"]) > 10


def test_every_glb_is_one_part_with_its_name():
    for name in ("body", "carrier", "flap", "top_door", "side_door", "cube_slide"):
        assert name in read_glb(FOLDER / f"{name}.glb")["nodes"]


def test_the_model_is_small():
    files = list(FOLDER.glob("*.glb"))
    assert sum(f.stat().st_size for f in files) < 1_500_000
    assert sum(read_glb(f)["triangles"] for f in files) < 60_000


def test_only_real_parts_hang_in_the_tree(reader):
    """The owner sees and selects everything in the tree: moving parts, the lamp and the plate place, nothing else."""
    movers = {name for name, part in reader.parts.items() if isinstance(part, MovingPart)}
    assert movers == {"carrier", "flap", "top_door", "side_door", "cube_slide"}
    assert {child.name for child in reader.children} == {f"r_{n}" for n in movers} | {"r_eject_lamp"}


def test_the_plate_place_comes_out_to_the_measured_point(reader):
    reader.carrier.open_to(1)
    assert middle(reader.plate_place) == pytest.approx(PLATE_OUT, abs=0.01)
    reader.carrier.open_to(0)
    x, y, z = middle(reader.plate_place)
    assert (x, z) == pytest.approx((236, 189), abs=0.01) and y > 45 + 64        # the whole plate is inside, behind the flap


def test_a_plate_travels_with_the_carrier_and_lies_portrait(reader):
    plate = cor_96_wellplate_360uL_Fb("p")
    reader.carrier.open_to(1)
    reader.plate_place.assign_child_resource(plate)
    assert middle(plate) == pytest.approx(PLATE_OUT, abs=0.01)
    assert plate.get_absolute_size_y() == pytest.approx(127.76, abs=0.1)
    first = plate.get_item("A1").get_absolute_location("c", "c", "b")
    assert first.x > PLATE_OUT[0] and first.y > PLATE_OUT[1]                    # A1 at the right back corner, as in the manual
    reader.carrier.slide_to(90)
    assert middle(plate)[1] == pytest.approx(PLATE_OUT[1] + 90, abs=0.01)


def test_the_highest_plate_fits_through_the_opening(reader):
    spec = values(reader.spec)
    x_from, x_to, _, top = spec["opening"]
    assert spec["plate seat"] + spec["largest plate height"] < top
    assert x_from < 236 - 85.48 / 2 and 236 + 85.48 / 2 < x_to


def test_the_flap_follows_the_carrier(reader):
    assert reader.flap.value == 0
    angles = []
    for way in range(0, 181, 2):
        reader.carrier.slide_to(way)
        angles.append(reader.flap.value)
    assert angles == sorted(angles) and angles[-1] == reader.flap.end
    assert max(b - a for a, b in zip(angles, angles[1:])) < 5                   # no jump between two pictures
    reader.carrier.open_to(0)
    assert reader.flap.value == 0


def test_the_open_flap_lies_under_the_carrier_and_reaches_forward(reader):
    spec = values(reader.spec)
    hinge_y, hinge_z = spec["flap hinge"]
    tip = (236, hinge_y - spec["flap length"] * math.sin(math.radians(8)), hinge_z + spec["flap length"] * math.cos(math.radians(8)))
    reader.carrier.open_to(1)
    x, y, z = in_machine(reader.flap, tip)
    assert y < -50 and z < spec["carrier top"] - spec["carrier bar height"]
    assert math.degrees(math.atan2(z - hinge_z, hinge_y - y)) == pytest.approx(spec["flap angle when open"], abs=1)


def test_the_doors_open_to_the_right_side(reader):
    reader.top_door.open_to(1)
    x, y, z = in_machine(reader.top_door, (244, 10, 293))                       # its lower front edge goes up
    assert z > 600
    reader.side_door.open_to(1)
    x, y, z = in_machine(reader.side_door, (1, 216, 183))                       # its upper edge goes out to the left and down
    assert x < -140 and 0 < z < 40


def test_the_cube_slide_comes_out_over_the_side_door(reader):
    assert reader.cube_slide.location.x > 0
    reader.cube_slide.open_to(1)
    assert reader.cube_slide.location.x < -80 and reader.cube_slide.location.z > 30


@pytest.mark.parametrize("name,too_far", [("carrier", 181), ("top_door", 91), ("side_door", 87), ("cube_slide", 127)])
def test_parts_stop_where_they_stop(reader, name, too_far):
    with pytest.raises(ValueError):
        reader.parts[name].set_value(too_far)


def test_the_lamp_shows_one_colour_or_none(reader):
    reader.lamp.show("red")
    lit = [c for c, part in reader.lamp.colours.items() if part.location.y == 0]
    assert lit == ["red"]
    reader.lamp.show(None)
    assert all(part.location.y > 0 for part in reader.lamp.colours.values())
