"""The shared tools for the 3D models: the tree of parts, the reader of GLB files, and the check of a machine folder.

No Blender, no browser and no internet here. The GLB files are plain boxes, written by the test itself.
"""

import hashlib
import json
import math
import pathlib
import struct

import pytest
from pylabrobot.resources import Coordinate, Resource
from pylabrobot.resources.corning import cor_96_wellplate_360uL_Fb

from src.plr_models.common import parts
from src.plr_models.common.check import advice, check_files, read_glb
from src.plr_models.common.parts import Lamp, Machine, PLATE_LONG, PLATE_SHORT

SOURCE = {"source": "test", "label": "estimate"}
SPEC = {
    "name": "test machine", "variant": "none", "size": [300, 260, 200],
    "features": [{"what": "wall", "value": 8, "unit": "mm", **SOURCE}],
    "parts": [
        {"name": "door", "glb": "door.glb", "at": [40, 0, 60], "size": [220, 5, 100]},
        {"name": "rotor", "glb": "rotor.glb", "at": [100, 100, 50], "size": [100, 60, 20]},
        {"name": "bucket", "glb": "bucket.glb", "on": "rotor", "at": [180, 110, 30], "size": [20, 40, 30]},
        {"name": "tray", "glb": "tray.glb", "at": [80, 20, 170], "size": [140, 180, 6]},
        {"name": "lamp", "colours": {"green": "green.glb", "red": "red.glb"}, "at": [10, 5, 180], "size": [9, 3, 9],
         "hide_by": [0, 6, 0]},
    ],
    "motions": [
        {"part": "door", "kind": "turn", "axis": "x", "pivot": [150, 5, 60], "from": 0, "to": 90, "unit": "deg", **SOURCE},
        {"part": "rotor", "kind": "turn", "axis": "z", "pivot": [150, 130, 50], "from": 0, "to": 360, "endless": True,
         "unit": "deg", **SOURCE},
        {"part": "bucket", "kind": "turn", "axis": "y", "pivot": [190, 130, 55], "from": 0, "to": 90, "unit": "deg", **SOURCE},
        {"part": "tray", "kind": "slide", "axis": "-y", "from": 0, "to": 150, "unit": "mm", **SOURCE},
    ],
    "hand_over": [{"name": "plate", "on": "tray", "at": [150, 110, 176], "turn": 90, **SOURCE}],
}


def write_box(path, size):
    """A GLB with one box of this size in mm, its corner at 0, 0, 0. Metres, Z up."""
    x, y, z = (v / 1000 for v in size)
    points = [(a, b, c) for a in (0, x) for b in (0, y) for c in (0, z)]
    faces = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4),
             (1, 5, 7), (1, 7, 3)]
    data = b"".join(struct.pack("<3f", *p) for p in points) + b"".join(struct.pack("<3H", *f) for f in faces)
    scene = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": path.stem}],
             "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "material": 0}]}],
             "materials": [{"name": "white_steel"}], "buffers": [{"byteLength": len(data)}],
             "bufferViews": [{"buffer": 0, "byteLength": 96}, {"buffer": 0, "byteOffset": 96, "byteLength": 72}],
             "accessors": [{"bufferView": 0, "componentType": 5126, "count": 8, "type": "VEC3", "min": [0, 0, 0],
                            "max": [x, y, z]},
                           {"bufferView": 1, "componentType": 5123, "count": 36, "type": "SCALAR"}]}
    text = json.dumps(scene).encode()
    text += b" " * (-len(text) % 4)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(data)) + struct.pack("<I4s", len(text), b"JSON")
                     + text + struct.pack("<I4s", len(data), b"BIN\0") + data)


def write_folder(folder, spec):
    (folder / "spec.json").write_text(json.dumps(spec))
    write_box(folder / "body.glb", spec["size"])
    for part in spec["parts"]:
        for name in part.get("colours", {"": part.get("glb")}).values():
            write_box(folder / name, part["size"])
    return folder


@pytest.fixture
def folder(tmp_path):
    return write_folder(tmp_path, json.loads(json.dumps(SPEC)))


@pytest.fixture
def machine(folder):
    return Machine("m", folder)


def near(place, x, y, z):
    assert (place.x, place.y, place.z) == pytest.approx((x, y, z), abs=1e-6)


def point_of(part, x, y, z):
    """Where a point of the part, given in its own frame, stands in the machine."""
    turned = part.get_absolute_rotation().get_rotation_matrix()
    corner = part.get_absolute_location()
    return Coordinate(*(c + sum(turned[row][i] * p for i, p in enumerate((x, y, z)))
                        for row, c in enumerate((corner.x, corner.y, corner.z))))


def test_parts_stand_where_the_spec_says(machine):
    for entry in SPEC["parts"]:
        near(machine.parts[entry["name"]].get_absolute_location(), *entry["at"])


def test_every_part_shows_its_own_file(machine, folder):
    assert machine.mesh == {"path": str((folder / "body.glb").resolve()), "units": "m", "up": "Z"}
    assert machine.parts["door"].mesh["path"].endswith("door.glb")


def test_door_turns_about_its_hinge(machine):
    door = machine.parts["door"]
    door.open_to(1)
    assert door.value == 90 and door.fraction == 1
    near(point_of(door, 110, 5, 0), 150, 5, 60)         # the hinge stays
    near(point_of(door, 110, 5, 100), 150, -95, 60)     # the upper edge comes forward: the door lies flat


def test_tray_slides_and_the_plate_goes_with_it(machine):
    plate = cor_96_wellplate_360uL_Fb("p")
    machine.nests["plate"].assign_child_resource(plate)
    near(plate.get_absolute_location("c", "c", "b"), 150, 110, 176)
    machine.parts["tray"].slide_to(150)
    near(plate.get_absolute_location("c", "c", "b"), 150, -40, 176)
    assert plate.get_absolute_size_x() == pytest.approx(PLATE_SHORT, abs=0.1)     # the nest is turned by 90 degrees
    assert plate.get_absolute_size_y() == pytest.approx(PLATE_LONG, abs=0.1)


def test_a_nest_takes_only_one_plate(machine):
    machine.nests["plate"].assign_child_resource(cor_96_wellplate_360uL_Fb("p"))
    with pytest.raises(Exception):
        machine.nests["plate"].assign_child_resource(cor_96_wellplate_360uL_Fb("q"))
    assert len(machine.nests["plate"].children) == 1


def test_a_bucket_goes_round_with_its_rotor_and_swings_by_itself(machine):
    rotor, bucket = machine.parts["rotor"], machine.parts["bucket"]
    rotor.turn_to(90)
    near(point_of(bucket, 10, 20, 25), 150, 170, 55)    # its hinge was 40 mm to the right of the axis, now 40 mm behind it
    bucket.turn_to(90)
    near(point_of(bucket, 10, 20, 25), 150, 170, 55)
    near(point_of(bucket, 10, 20, 0), 150, 145, 55)


def test_a_rotor_does_not_drift_away(machine):
    rotor = machine.parts["rotor"]
    for step in range(5000):
        rotor.turn_to(step * 37.3)
    rotor.turn_to(3600)
    near(rotor.location, 100, 100, 50)


@pytest.mark.parametrize("value", [-1, 91, math.nan, math.inf])
def test_a_part_refuses_what_it_cannot_do(machine, value):
    door = machine.parts["door"]
    door.turn_to(30)
    with pytest.raises(ValueError):
        door.turn_to(value)
    assert door.value == 30


def test_lamp_shows_one_colour_and_hides_the_others(machine):
    lamp = machine.parts["lamp"]
    assert isinstance(lamp, Lamp) and lamp.showing is None
    lamp.show("red")
    near(lamp.colours["red"].location, 0, 0, 0)
    near(lamp.colours["green"].location, 0, 6, 0)
    with pytest.raises(ValueError):
        lamp.show("pink")


def test_two_machines_do_not_mix_their_names(folder):
    room = Resource("room", 1000, 1000, 1000)
    room.assign_child_resource(Machine("a", folder), Coordinate(0, 0, 0))
    room.assign_child_resource(Machine("b", folder), Coordinate(500, 0, 0))
    near(room.get_resource("b_door").get_absolute_location(), 540, 0, 60)


def test_glb_reader(folder):
    found = read_glb(folder / "door.glb")
    assert found["size"] == pytest.approx([220, 5, 100])
    assert found["triangles"] == 12 and found["materials"] == ["white_steel"] and found["nodes"] == ["door"]


def test_a_good_folder_has_no_complaints(folder):
    assert check_files(folder) == []


@pytest.mark.parametrize("change, words", [
    (lambda s: s["features"][0].pop("source"), "has no source"),
    (lambda s: s["features"][0].update(label="guess"), "has the label 'guess'"),
    (lambda s: s["motions"][0].pop("pivot"), "has no pivot"),
    (lambda s: s["motions"][0].update(part="lid"), "no such part"),
    (lambda s: s["parts"][0].update(size=[220, 5, 104]), "door.glb goes from"),
    (lambda s: s.update(size=[300, 260, 204]), "the whole machine goes from"),
    (lambda s: s["parts"][0].update(glb="other.glb"), "other.glb is missing"),
    (lambda s: s["hand_over"][0].update(name="tray"), "have the name 'tray'"),
    (lambda s: s["hand_over"][0].pop("source"), "hand-over 'plate'"),
])
def test_check_finds_a_mistake(folder, change, words):
    spec = json.loads(json.dumps(SPEC))
    change(spec)
    (folder / "spec.json").write_text(json.dumps(spec))
    assert any(words in text for text in check_files(folder)), check_files(folder)


def test_the_example_is_a_good_machine_folder():
    folder = pathlib.Path(parts.__file__).parent / "example"
    assert check_files(folder) == []
    assert not any("probes" in hint or "solid" in hint for hint in advice(folder))
    assert Machine("example", folder).moving_parts() == ["door", "tray"]


def test_nests_and_lamps_carry_the_empty_model(machine):
    """Without it the viewer draws them as sheets and boxes."""
    for thing in (machine.nests["plate"], machine.parts["lamp"]):
        assert thing.mesh["path"] == str(parts.NOTHING)
    assert b'"meshes"' not in parts.NOTHING.read_bytes()


def ways_to_load(machine):
    """The machine after saving and loading in every way that PyLabRobot knows."""
    deck = Resource("deck", 2000, 2000, 1000)
    yield machine.copy()
    yield Resource.deserialize(json.loads(json.dumps(machine.serialize())))
    deck.assign_child_resource(machine, Coordinate(100, 50, 0))
    yield Resource.deserialize(json.loads(json.dumps(deck.serialize()))).children[0]


def test_a_machine_can_be_saved_loaded_and_copied(machine):
    machine.parts["door"].turn_to(33)
    machine.parts["rotor"].turn_to(215)
    machine.parts["bucket"].turn_to(80)
    machine.parts["tray"].slide_to(70)
    machine.parts["lamp"].show("red")
    machine.nests["plate"].assign_child_resource(cor_96_wellplate_360uL_Fb("p"))
    for other in ways_to_load(machine):
        assert type(other) is Machine and other is not machine
        assert {name: other.parts[name].value for name in other.moving_parts()} == \
            pytest.approx({"door": 33, "rotor": 215, "bucket": 80, "tray": 70})
        assert other.parts["lamp"].showing == "red"
        assert other.nests["plate"].resource.name == "p"
        here = machine.get_resource("p").get_location_wrt(machine)
        near(other.get_resource("p").get_location_wrt(other), here.x, here.y, here.z)
        other.parts["tray"].slide_to(0)
        near(other.get_resource("p").get_location_wrt(other, "c", "c", "b"), 150, 110, 176)     # the copy lives by itself


def test_a_machine_with_arguments_of_its_own_is_loaded_with_them(folder):
    class Variant(Machine):
        def __init__(self, name="v", colour="green"):
            super().__init__(name, folder)
            self.parts["lamp"].show(colour)
            self.colour = colour

    other = Resource.deserialize(json.loads(json.dumps(Variant("w", colour="red").serialize())))
    assert type(other) is Variant and (other.name, other.colour) == ("w", "red")


def test_a_part_alone_is_not_copied(machine):
    with pytest.raises(TypeError, match="copy the machine"):
        machine.parts["door"].copy()


def test_two_parts_with_one_name_are_still_refused(machine):
    with pytest.raises(ValueError):
        machine.assign_child_resource(Resource("m_door", 1, 1, 1), Coordinate(0, 0, 0))


def test_a_nest_refuses_a_plate_that_is_too_high(folder):
    spec = json.loads(json.dumps(SPEC))
    spec["hand_over"][0]["highest"] = 14
    (folder / "spec.json").write_text(json.dumps(spec))
    with pytest.raises(ValueError, match="14 mm at most"):
        Machine("m", folder).nests["plate"].assign_child_resource(cor_96_wellplate_360uL_Fb("p"))


@pytest.fixture
def probed(folder):
    """A folder whose door was measured: a ray from above hits its upper edge at z = 160."""
    spec = json.loads(json.dumps(SPEC))
    spec["features"].append({"what": "door top", "value": 160, "unit": "mm", **SOURCE})
    ray = {"glb": "door.glb", "from": [150, 2, 300], "towards": "-z"}
    spec["probes"] = [{"what": "door top", **ray}]
    mark = hashlib.sha256((folder / "door.glb").read_bytes()).hexdigest()
    (folder / "spec.json").write_text(json.dumps(spec))
    (folder / "measured.json").write_text(json.dumps({"files": {"door.glb": mark}, "probes": [{**ray, "hit": [150, 2, 160]}]}))
    return folder, spec


def test_a_number_that_fits_the_shape_is_fine(probed):
    assert check_files(probed[0]) == []


@pytest.mark.parametrize("change, words", [
    (lambda s: s["features"][-1].update(value=170), "spec.json says 170, the shape in door.glb has 160"),
    (lambda s: s["probes"][0].update({"from": [150, 3, 300]}), "was not measured"),
    (lambda s: s["probes"][0].update(what="door bottom"), "there is no such feature"),
])
def test_a_number_that_does_not_fit_the_shape_is_found(probed, change, words):
    folder, spec = probed
    change(spec)
    (folder / "spec.json").write_text(json.dumps(spec))
    assert any(words in text for text in check_files(folder)), check_files(folder)


def test_a_file_that_changed_after_measuring_is_found(probed):
    write_box(probed[0] / "door.glb", (220, 5, 100.5))
    assert any("not the file that was measured" in text for text in check_files(probed[0]))


def test_advice_names_weak_numbers(folder):
    hints = " ".join(advice(folder))
    assert "tells nobody where to look" in hints and "no probes" in hints and 'no "solid"' in hints
