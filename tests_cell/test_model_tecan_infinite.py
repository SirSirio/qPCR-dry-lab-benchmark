"""The 3D model of the Tecan Infinite M Plex: files, sizes, motions and the place for the plate. No Blender, no browser, no internet."""

import pytest
from pylabrobot.resources import Plate
from pylabrobot.resources.corning import cor_96_wellplate_360uL_Fb

from src.plr_models.common.check import check_files, read_glb
from src.plr_models.common.parts import values
from src.plr_models.tecan_infinite.resource import FOLDER, InfiniteMPlex

OUTSIDE = (233.8, -74, 60.5)        # middle of the underside of the plate, tray out


@pytest.fixture
def reader():
    return InfiniteMPlex("r")


def middle(resource):
    p = resource.get_absolute_location("c", "c", "b")
    return p.x, p.y, p.z


def box_of(resource):
    """Lowest and highest corner of a part as it stands now."""
    corners = [resource.get_absolute_location(x, y, z) for x in "lr" for y in "fb" for z in "bt"]
    return [[f(getattr(c, axis) for c in corners) for axis in "xyz"] for f in (min, max)]


def test_files_and_spec_agree():
    assert check_files(FOLDER) == []


def test_the_outer_size_is_the_published_one(reader):
    assert (reader.get_size_x(), reader.get_size_y(), reader.get_size_z()) == (425, 457, 253)
    body = read_glb(FOLDER / "body.glb")
    filter_depth = values(reader.spec)["filter depth"]
    assert body["size"][0] == pytest.approx(425, abs=1) and body["size"][2] == pytest.approx(253, abs=1)
    assert body["size"][1] == pytest.approx(457 + filter_depth, abs=1)


def test_every_glb_is_one_part_with_its_name():
    for name in ("body", "tray", "flap", "cuvette_door", "cuvette_holder", "lamp_green"):
        assert name in read_glb(FOLDER / f"{name}.glb")["nodes"]


def test_the_plate_place_stands_in_front_of_the_machine_when_the_tray_is_out(reader):
    assert middle(reader.plate_place)[1] > 100                  # at the start: deep inside
    reader.move_tray(1)
    assert middle(reader.plate_place) == pytest.approx(OUTSIDE, abs=0.01)
    spec = values(reader.spec)
    assert OUTSIDE == (spec["plate centre sideways"], -spec["plate centre in front"], spec["plate seat height"])


@pytest.mark.parametrize("fraction", [0, 0.25, 0.5, 0.75, 1])
def test_a_plate_goes_with_the_tray_and_keeps_its_height(reader, fraction):
    plate = cor_96_wellplate_360uL_Fb("p")
    reader.plate_place.assign_child_resource(plate)
    reader.move_tray(fraction)
    assert middle(plate) == pytest.approx((233.8, 158 - 232 * fraction, 60.5), abs=0.01)
    assert plate.get_absolute_size_x() == pytest.approx(127.76, abs=0.1)        # the long side looks to the front
    a1 = plate.get_item("A1").get_absolute_location("c", "c", "b")
    assert a1.x < middle(plate)[0] and a1.y > middle(plate)[1]                  # A1 at the back on the left, as in the manual


def test_the_highest_plate_passes_the_opening(reader):
    spec = values(reader.spec)
    assert spec["plate seat height"] + spec["largest plate height with lid"] < spec["opening bottom top"][1]
    left, right = spec["opening left right"]
    assert left < spec["plate centre sideways"] - spec["tray half width"] and spec["plate centre sideways"] + spec["tray half width"] < right


def test_the_flap_is_open_before_the_tray_comes_through_it(reader):
    """Small steps over the whole way: the tray is never in front of a flap that still stands."""
    angles = []
    for step in range(0, 233):
        reader.slide_tray_to(step)
        angles.append(reader.flap.value)
        front = box_of(reader.tray)[0][1]
        if front < 9:
            assert reader.flap.value == 90
        if reader.flap.value == 0:
            assert front > 15
    assert angles == sorted(angles) and angles[0] == 0 and angles[-1] == 90
    assert any(20 < angle < 70 for angle in angles)             # it is seen on its way


def test_the_open_flap_lies_under_the_tray(reader):
    shut = box_of(reader.flap)
    reader.move_tray(1)
    low, high = box_of(reader.flap)
    assert shut[1][1] < 20 and shut[1][2] > 90                  # shut: it stands in the front
    assert low[1] == pytest.approx(-43, abs=5)                  # open: it lies, its edge about 43 mm in front
    assert high[2] < box_of(reader.tray)[0][2]
    reader.move_tray(0)
    assert box_of(reader.flap) == [pytest.approx(shut[0]), pytest.approx(shut[1])]


def test_the_small_door_opens_to_the_front_about_its_right_edge(reader):
    right_edge = box_of(reader.cuvette_door)[1][0]
    reader.open_cuvette_port(1)
    low, high = box_of(reader.cuvette_door)
    assert low[1] < -60 and low[0] > right_edge - 20 and high[0] < values(reader.spec)["door opening right top"][0] + 7
    assert reader.cuvette_holder.value == reader.cuvette_holder.end
    with pytest.raises(ValueError):
        reader.open_cuvette_port(1.2)


def test_the_tray_stops_where_it_stops(reader):
    with pytest.raises(ValueError):
        reader.slide_tray_to(233)
    with pytest.raises(ValueError):
        reader.move_tray(-0.1)


def test_the_lamp_hides_inside_the_body_when_it_is_off(reader):
    green = reader.lamp.colours["green"]
    behind = box_of(green)[0][1]
    reader.lamp.show("green")
    lit = box_of(green)
    assert behind > lit[1][1] + 20
    spec = values(reader.spec)["light"]
    assert lit[0][0] == pytest.approx(min(x for x, _ in spec), abs=1) and lit[1][0] == pytest.approx(max(x for x, _ in spec), abs=1)
    with pytest.raises(ValueError):
        reader.lamp.show("red")                                 # no other colour was seen in any picture


def test_a_plate_above_the_makers_limit_is_refused(reader):
    high = Plate("deep", 127.76, 85.48, 44, ordered_items={})
    with pytest.raises(ValueError):
        reader.plate_place.assign_child_resource(high)


def test_the_boxes_for_the_collision_check_leave_the_plate_free(reader):
    """The plate itself touches none of the solid boxes, and the pins stand close around it."""
    x, y, z = OUTSIDE
    plate = (x - 63.88, y - 42.74, z + 0.1, x + 63.88, y + 42.74, z + 23)
    for solid in reader.spec["solid"]:
        x0, y0, z0, x1, y1, z1 = solid["box"]
        assert x0 < x1 and y0 < y1 and z0 < z1, solid["what"]
        apart = x1 <= plate[0] or x0 >= plate[3] or y1 <= plate[1] or y0 >= plate[4] or z1 <= plate[2] or z0 >= plate[5]
        assert apart or solid["what"].startswith("frame of the tray"), solid["what"]     # its rim runs around the plate


def test_a_copy_keeps_the_tray_where_it_is(reader):
    reader.move_tray(0.8)
    twin = reader.copy()
    assert middle(twin.plate_place) == pytest.approx(middle(reader.plate_place))
    assert twin.flap.value == reader.flap.value
