"""The 3D model of the Tecan Infinite M Plex: files, sizes, motions and the place for the plate. No Blender, no browser, no internet."""

import math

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
    assert spec["plate seat height"] + spec["largest plate height with lid"] < spec["inner rim top"]
    left, right = spec["inner rim left right"]
    assert left < spec["plate centre sideways"] - spec["tray half width"] and spec["plate centre sideways"] + spec["tray half width"] < right


def push_angle(spec, front):
    """The angle to which the tray alone pushes the flap: its lower front edge lies against the inner side of the flap."""
    pivot_y, pivot_z = spec["flap pivot"]
    height = spec["plate seat height"] - spec["tray thickness"] - pivot_z
    deep = spec["flap thickness"] + 1 - pivot_y                         # inner side of the flap behind the pivot
    low, high = 0.0, 89.9
    if front >= pivot_y + deep:
        return 0.0
    for _ in range(60):
        half = math.radians((low + high) / 2)
        if pivot_y + deep / math.cos(half) - height * math.tan(half) > front:
            low = (low + high) / 2
        else:
            high = (low + high) / 2
    return high


def test_the_tray_opens_the_flap_and_nothing_else_does(reader):
    """In steps of 0.5 mm: shut until the tray touches it, then never behind the push, and not more than one fall ahead of it."""
    spec, angles = values(reader.spec), []
    assert push_angle(spec, 12) == 0 and 25 < push_angle(spec, 5) < 32 and 35 < push_angle(spec, 3) < 40
    for step in range(0, 465):
        reader.slide_tray_to(step / 2)
        front, angle = box_of(reader.tray)[0][1], reader.flap.value
        angles.append(angle)
        push = push_angle(spec, front)
        assert angle >= push - 1.5, f"the tray would stand in the flap: front at {front:.1f}, {angle:.0f} deg, needed {push:.0f}"
        if front > 12:
            assert angle == 0                                           # nothing touches it yet
        if front > 2.5:
            assert angle <= push + 5                                    # M Nano at 41.5 s: tray at 3, flap under 40 deg
        if front < -12:
            assert angle == 90
    assert angles == sorted(angles) and max(b - a for a, b in zip(angles, angles[1:])) < 4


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
    reader.open_cuvette_door(1)
    low, high = box_of(reader.cuvette_door)
    assert low[1] < -60 and low[0] > right_edge - 20 and high[0] < values(reader.spec)["door opening right top"][0] + 7
    assert reader.cuvette_holder.value == 0                             # the door is opened by hand, the holder is not touched


def holder_corners(reader):
    """The four upright edges of the block for the cuvette, seen from above, as it stands now."""
    spec = values(reader.spec)
    (hx, hy), (reach, wide, _) = spec["cuvette door pivot"], spec["cuvette holder"]
    a = math.radians(130 + reader.cuvette_holder.value)
    return [(hx + r * math.cos(a) - t * math.sin(a), hy + r * math.sin(a) + t * math.cos(a))
            for r in (reach - wide / 2, reach + wide / 2) for t in (-wide / 2, wide / 2)]


def test_the_cuvette_holder_comes_out_only_through_the_open_door(reader):
    spec = values(reader.spec)
    hx, hy = spec["cuvette door pivot"]
    for step in range(0, 101):
        reader.open_cuvette_port(step / 100)
        if reader.cuvette_holder.value > 0:
            assert reader.cuvette_door.value == reader.cuvette_door.end     # door first, then holder
        turned = math.radians(180 + reader.cuvette_door.value)              # direction of the door from its hinge
        for x, y in holder_corners(reader):
            ahead = -math.sin(turned) * (x - hx) + math.cos(turned) * (y - hy)      # > 0: on the side to which the door opens
            assert ahead < -3, f"step {step}: the holder stands in the door"
            assert spec["opening left right"][0] + 2 < x < spec["door opening right top"][0] - 2
    ys = [y for _, y in holder_corners(reader)]
    assert min(ys) < 0 and sum(ys) / 4 > -15                                # it looks out of the opening, no more
    reader.move_cuvette(0)
    assert reader.cuvette_door.value == reader.cuvette_door.end and reader.cuvette_holder.value == 0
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


def test_the_solid_boxes_are_the_shapes(reader):
    """Every box is worked out again from the numbers and the parts. `probes` tie the same numbers to the GLB files."""
    spec, solid = values(reader.spec), {}
    for entry in reader.spec["solid"]:
        solid.setdefault(entry["what"].replace(", tray out", ""), []).append(entry["box"])
    reader.move_tray(1)
    x, y, seat = OUTSIDE
    left, right = spec["opening left right"]
    low, high = spec["opening bottom top"]
    foot, top, wide = spec["foot height"], spec["body top"], spec["width"]
    half, side, _, back = spec["tray hood"]
    tray, flap = box_of(reader.tray), box_of(reader.flap)
    hood_top, hood_back = seat + spec["tray hood height"], y + back

    def post(px, py, z):
        r = spec["pin radius"]
        return [x + px - r, y + py - r, seat, x + px + r, y + py + r, seat + z]

    (fx, fy), (s1, s2), (_, s3), (rx, ry) = spec["pins from plate centre"]
    kx, ky = spec["clamp knob"]
    front_y, deep = 0, 25
    wanted = {
        "front of the housing above the opening": [[0, front_y, high, wide, deep, top]],
        "front of the housing left of the opening": [[0, front_y, foot, left, deep, top]],
        "front of the housing right of the opening": [[right, front_y, foot, wide, deep, top]],
        "inner rim over the way of the plate": [[*(spec["inner rim left right"][0], spec["inner rim depth"], spec["inner rim top"]),
                                                 spec["inner rim left right"][1], 15, high]],
        "front of the housing under the opening": [[left, 2, foot, right, deep, low]],
        "frame of the tray with its rim": [[tray[0][0], tray[0][1], tray[0][2], tray[1][0], y + side, seat + spec["tray rim height"]]],
        "hood of the tray behind the plate": [[x - half, y + side, tray[0][2], x + half, hood_back, hood_top]],
        "pin in front of the plate": [post(q * fx, fy, spec["pin height"]) for q in (-1, 1)],
        "pin beside the plate": [post(q * s1, py, spec["pin height"]) for py in (s2, s3) for q in (-1, 1)],
        "pin behind the plate": [post(q * rx, ry, spec["rear pin height"]) for q in (-1, 1)],
        "second post at the left rear": [post(*spec["second post at the left"], spec["pin height"])],
        "knob of the clamp at the right rear": [[x + kx - 2, y + ky - 2, seat, x + kx + 2, y + ky + 2, seat + 3]],
        "open flap": [[flap[0][0], flap[0][1], flap[0][2], flap[1][0], flap[1][1], flap[1][2]]],
    }
    assert set(solid) == set(wanted)
    for what, boxes in wanted.items():
        for box, true in zip(solid[what], boxes, strict=True):
            assert box == pytest.approx(true, abs=1.2), what
    assert all(entry.get("when") for entry in reader.spec["solid"] if "tray out" in entry["what"])


def test_no_pin_and_no_clamp_stands_in_the_plate(reader):
    spec = values(reader.spec)
    posts = [(q * a, b, spec["pin radius"]) for a, b in spec["pins from plate centre"] for q in (-1, 1)]
    posts += [(*spec["second post at the left"], spec["pin radius"]), (*spec["clamp knob"], 2.0)]
    for px, py, r in posts:
        dx, dy = max(abs(px) - 63.88, 0), max(abs(py) - 42.74, 0)
        assert math.hypot(dx, dy) >= r, (px, py)


def test_a_copy_keeps_the_tray_where_it_is(reader):
    reader.move_tray(0.8)
    twin = reader.copy()
    assert middle(twin.plate_place) == pytest.approx(middle(reader.plate_place))
    assert twin.flap.value == reader.flap.value
