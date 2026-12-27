"""The 3D model of the Cytation 5: files, sizes, motions and the place for the plate. No Blender, no browser, no internet."""

import json
import math
import re
import shutil

import pytest
from pylabrobot.resources import Resource
from pylabrobot.resources.corning import cor_96_wellplate_360uL_Fb

from src.plr_models.common.check import advice, check_files, read_glb
from src.plr_models.common.parts import MovingPart, values
from src.plr_models.cytation5.resource import FOLDER, Cytation5

PLATE_OUT = (236, -59, 189)
FINGER = (11.5, 107.8, 22.6)            # a straight finger of the PF400 (s23): thick, long, high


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
    """Also the probes: numbers of spec.json against the finished shapes."""
    assert check_files(FOLDER) == []
    assert advice(FOLDER) == []


@pytest.mark.parametrize("what,index,wrong", [("carrier top", None, 207), ("plate seat", None, 174), ("carrier middle", None, 226), ("opening", 2, 200),
                                              ("opening", 3, 205), ("raised rails", 1, 190), ("carrier window", 0, 193), ("rail arm", 1, 192),
                                              ("door frame", 2, 150), ("shell bottom", None, 14), ("carrier front when out", None, -138)])
def test_a_wrong_number_is_noticed(tmp_path, reader, what, index, wrong):
    """The number in spec.json is changed, the shapes stay: the probes or the hand-over place must notice it."""
    copy = tmp_path / "cytation5"
    shutil.copytree(FOLDER, copy)
    spec = json.loads((copy / "spec.json").read_text(encoding="utf-8"))
    feature = next(f for f in spec["features"] if f["what"] == what)
    if index is None:
        feature["value"] = wrong
    else:
        feature["value"][index] = wrong
    (copy / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
    x, y, z = spec["hand_over"][0]["at"]
    numbers = values(spec)
    fits = (x, z) == (numbers["carrier middle"], numbers["plate seat"]) and y == numbers["plate middle when out"] + reader.carrier.end
    assert check_files(copy) != [] or not fits


def test_the_hand_over_place_is_the_measured_one(reader):
    spec = values(reader.spec)
    x, y, z = reader.spec["hand_over"][0]["at"]
    assert (x, z) == (spec["carrier middle"], spec["plate seat"]) and y == spec["plate middle when out"] + reader.carrier.end


def test_every_measured_number_names_its_picture(reader):
    for entry in reader.spec["features"] + reader.spec["motions"] + reader.spec["hand_over"]:
        if entry["label"] in ("published", "measured"):
            assert re.search(r"https?://\S+\.\S+", entry["source"]), entry.get("what", entry.get("part"))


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
    assert (x, z) == pytest.approx((236, 189), abs=0.01) and y > 44 + 64        # the whole plate is inside, behind the flap


def test_a_plate_travels_with_the_carrier_and_lies_portrait(reader):
    plate = cor_96_wellplate_360uL_Fb("p")
    reader.carrier.open_to(1)
    reader.plate_place.assign_child_resource(plate)
    assert middle(plate) == pytest.approx(PLATE_OUT, abs=0.01)
    assert plate.get_absolute_size_y() == pytest.approx(127.76, abs=0.1)
    first = plate.get_item("A1").get_absolute_location("c", "c", "b")
    assert first.x > PLATE_OUT[0] and first.y > PLATE_OUT[1]                    # A1 at the right back corner, as in the manual
    reader.carrier.slide_to(90)
    assert middle(plate)[1] == pytest.approx(PLATE_OUT[1] + reader.carrier.end - 90, abs=0.01)


def test_the_highest_plate_fits_through_the_opening(reader):
    spec = values(reader.spec)
    x_from, x_to, _, top = spec["opening"]
    assert spec["plate seat"] + spec["largest plate height"] < top
    assert x_from < 236 - 85.48 / 2 and 236 + 85.48 / 2 < x_to


def test_a_higher_plate_is_refused(reader):
    with pytest.raises(ValueError, match="25.4 mm at most"):
        reader.plate_place.assign_child_resource(Resource("deep well plate", 127.76, 85.48, 44.2))
    reader.plate_place.assign_child_resource(Resource("just right", 127.76, 85.48, 25.4))


def test_solid_boxes_leave_the_plate_alone(reader):
    x, y, z = PLATE_OUT
    plate = (x - 42.74, y - 63.88, z, x + 42.74, y + 63.88, z + 25.4)
    for solid in reader.spec["solid"]:
        assert all(solid["box"][i] < solid["box"][i + 3] for i in range(3))
        assert not touches(solid["box"], plate), solid["what"]


def touches(box, other):
    return all(box[i] < other[i + 3] and other[i] < box[i + 3] for i in range(3))


def fingers(forward, underside, gap=0.0):
    """Both straight fingers of the PF400 at the long sides; `forward` = in front of the middle of the plate."""
    thick, long, high = FINGER
    y = PLATE_OUT[1] - forward - long / 2
    for inner, outer in ((236 - 42.74 - gap - thick, 236 - 42.74 - gap), (236 + 42.74 + gap, 236 + 42.74 + gap + thick)):
        yield inner, y, underside, outer, y + long, underside + high


@pytest.mark.parametrize("forward,underside,free", [(0, 197.7, False), (20, 194, True), (20, 190, False), (0, 204, True)])
def test_where_straight_fingers_are_free(reader, forward, underside, free):
    """The rule in resource.py and NOTES.md: in the middle of the plate the fingers are in the raised rails, 20 mm further out not."""
    hits = [s["what"] for s in reader.spec["solid"] for gap in (0, 3) for f in fingers(forward, underside, gap) if touches(f, s["box"])]
    assert (hits == []) == free, hits


def test_the_flap_follows_the_carrier(reader):
    assert reader.flap.value == 0
    angles = []
    for way in range(0, 173, 2):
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
    assert y < -45 and z < spec["carrier top"] - spec["carrier bar height"]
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


@pytest.mark.parametrize("name,too_far", [("carrier", 173), ("top_door", 91), ("side_door", 87), ("cube_slide", 127)])
def test_parts_stop_where_they_stop(reader, name, too_far):
    with pytest.raises(ValueError):
        reader.parts[name].set_value(too_far)


def test_the_lamp_shows_one_colour_or_none(reader):
    reader.lamp.show("red")
    lit = [c for c, part in reader.lamp.colours.items() if part.location.y == 0]
    assert lit == ["red"]
    p = reader.lamp.colours["red"].get_absolute_location("c", "c", "c")
    assert (p.x, p.z) == pytest.approx(values(reader.spec)["eject button"], abs=0.5) and 5 < p.y < 25
    reader.lamp.show(None)
    assert all(part.location.y > 0 for part in reader.lamp.colours.values())


def test_the_times_are_those_of_the_videos(reader):
    seconds = {m["part"]: m["seconds"] for m in reader.spec["motions"]}
    assert 2 <= seconds["carrier"] <= 3 and 0.5 <= seconds["flap"] <= 1.2


def test_saved_and_copied_with_its_plate(reader):
    reader.carrier.open_to(1)
    reader.plate_place.assign_child_resource(cor_96_wellplate_360uL_Fb("p"))
    twin = reader.copy()
    assert twin.carrier.value == reader.carrier.end and twin.flap.value == reader.flap.end
    assert middle(twin.plate_place) == pytest.approx(PLATE_OUT, abs=0.01)
    twin.carrier.open_to(0)
    assert twin.flap.value == 0 and reader.flap.value == reader.flap.end        # the copy moves its own flap
