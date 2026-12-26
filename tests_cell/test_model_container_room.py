"""The 3D model of the room: files, places and motions against spec.json and the room files. No Blender, no internet."""

import copy
import json
import re

import pytest

pytest.importorskip("pylabrobot.visualizer3D")

from pylabrobot.resources import Coordinate, Resource

from src.cell.rooms.room import CARRIAGE_START, GRIP_ABOVE_SEAT, RAIL_Y, Room
from src.plr_models.common.check import read_glb
from src.plr_models.container_room import pieces
from src.plr_models.container_room.resource import FOLDER, ContainerRoom, boxes_of_others, container_mesh, solid_parts, stands

LABELS = {"published", "code", "measured", "estimate"}
SPEC = json.loads((FOLDER / "spec.json").read_text(encoding="utf-8"))
VALUES = {f["what"]: f["value"] for f in SPEC["features"]}
JAWS_REACH_DOWN = 11            # mm below the grip line, the fingers of the v23 gripper (layout_e.py, BAND)


@pytest.fixture(params=["g", "f"])
def data(request):
    return pieces.load_room(request.param)


def glb(name):
    return read_glb(FOLDER / "glb" / name)


def test_every_number_has_a_label_and_a_source():
    for entry in SPEC["features"] + SPEC["motions"]:
        assert entry["label"] in LABELS and len(entry["source"]) > 10, entry
    names = [entry["what"] for entry in SPEC["features"]]
    assert len(names) == len(set(names))


def test_every_stand_has_a_model_of_its_size(data):
    for stand in stands(data):
        found = read_glb(stand.mesh["path"])
        assert found["min"] == pytest.approx([0, 0, 0], abs=1), stand.name
        assert found["max"] == pytest.approx([stand.get_size_x(), stand.get_size_y(), stand.get_size_z()], abs=1), stand.name


def test_container_and_rail_have_the_published_sizes(data):
    names = pieces.files(data)
    closed, opened = glb(names["container_closed"]), glb(names["container_open"])
    assert closed["size"] == pytest.approx([VALUES[f"outside {side}"] for side in ("length", "width", "height")], abs=1)
    assert opened["min"][2] == pytest.approx(-VALUES["floor thickness"], abs=1)
    rail, carriage = glb(names["rail"]), glb(names["carriage"])
    assert rail["max"] == pytest.approx([2381, 206, 104.6], abs=0.5)
    assert rail["min"] == pytest.approx([-VALUES["socket stick-out"], 0, 0], abs=0.5)
    assert carriage["size"] == pytest.approx([234, 234, 126.2 - VALUES["carriage bottom"]], abs=0.5)
    for name in ("door_front", "door_back"):
        size = next(piece.size for piece in pieces.doors(data) if piece.name == name)
        assert all(a <= b + 1 for a, b in zip(glb(names[name])["max"], size))


def test_files_are_small_and_all_in_use():
    used = {name for room in ("g", "f") for name in pieces.files(pieces.load_room(room)).values()}
    files = {path.name: read_glb(path) for path in (FOLDER / "glb").glob("*.glb")}
    assert set(files) == used
    assert sum(f["bytes"] for f in files.values()) < 1_500_000
    for room in ("g", "f"):                     # what the viewer draws at one time
        shown = [n for k, n in pieces.files(pieces.load_room(room)).items() if k not in ("container_closed", "door_front", "door_back")]
        assert sum(files[n]["triangles"] for n in shown) < 90_000


def test_every_box_of_the_room_is_replaced_once_or_left_to_others(data):
    replaced = [box for stand in stands(data) for box in stand.replaces] + ["rail"]
    assert len(replaced) == len(set(replaced))
    others = boxes_of_others(data)
    assert "unknown" not in others.values()
    assert set(replaced) | set(others) == set(data["boxes"]) and not set(replaced) & set(others)


def test_every_box_is_drawn_exactly_where_the_room_file_has_it(data):
    drawn = {}
    for stand in pieces.stands(data):
        for piece in stand.pieces:
            if not piece.extra:
                drawn.setdefault(piece.box, []).append(piece.corners())
    flat = {"turning_nest_left"}                # 0.1 mm high: only its corner guides are drawn, on the shelf
    assert set(drawn) == {box for stand in stands(data) for box in stand.replaces} - flat
    for name, found in drawn.items():
        x, y, z, w, d, h = data["boxes"][name]
        low = [min(c[0][i] for c in found) for i in range(3)]
        high = [max(c[1][i] for c in found) for i in range(3)]
        if pieces.kind_of(name) == "nest":      # what holds the nest reaches further than its box, see `_nest_holder`
            low[2] = z
        assert low == pytest.approx([x, y, z], abs=1) and high == pytest.approx([x + w, y + d, z + h], abs=1), name


def test_pieces_without_a_box_stand_in_free_space(data):
    """Legs, holders and guides that the room file does not know."""
    boxes = data["boxes"]
    for stand in pieces.stands(data):
        for piece in stand.pieces:
            if not piece.extra or piece.kind.startswith("guides"):
                continue
            low, high = piece.corners()
            for name, (x, y, z, w, d, h) in boxes.items():
                deep = [min(b, o + s) - max(a, o) for a, b, o, s in zip(low, high, (x, y, z), (w, d, h))]
                if name != piece.box:           # a holder reaches into the box of the thing that it carries
                    assert min(deep) <= 1, f"{piece.name} cuts into {name} by {deep}"


def test_solid_parts_are_the_boxes_and_the_pieces_nobody_knew(data):
    solid = solid_parts(data)
    for stand in stands(data):
        for box in stand.replaces:
            assert solid[box] == tuple(data["boxes"][box])
    assert {"microspin_frame leg 0", "rackA_shelf600 support 1", "benchcel_nest upright", "guides of turn.left"} <= set(solid)
    assert not set(solid) & set(boxes_of_others(data))


def test_guides_stay_below_the_jaws_of_the_arm():
    assert pieces.GUIDES[2] <= GRIP_ABOVE_SEAT - JAWS_REACH_DOWN - 2


def test_plate_places_are_those_of_the_room_file(data):
    room, lab = ContainerRoom(data), Room.load(data["version"])
    for name, nest in room.places.items():
        plate = Resource(f"plate {name}", 127.76, 85.48, 14)
        nest.assign_child_resource(plate)
        middle = plate.get_absolute_location("c", "c", "b")
        if name in data["spots"]:
            spot = lab.spot(name)
            assert (middle.x, middle.y, middle.z) == pytest.approx((spot.x, spot.y, spot.seat)), name
        assert round(plate.get_absolute_rotation().z) % 180 == (90 if name == "stacker" else 0)
    assert {"rescue", "turn.left", "turn.middle", "turn.right", "robot.in", "buffer_1", "stacker"} <= set(room.places)


def test_the_carriage_carries_the_shoulder_where_the_arm_program_expects_it(data):
    rail, arm = ContainerRoom(data).rail, Resource("arm", 201, 235, 1440)
    rail.mount_arm(arm)
    for value in (-1000, 0, 333, 1000):
        rail.carriage.slide_to(value)
        shoulder = rail.shoulder()
        assert (shoulder.x, shoulder.y, shoulder.z) == pytest.approx((CARRIAGE_START + value, RAIL_Y, 126.2))
        assert arm.get_absolute_location().x == pytest.approx(shoulder.x - 201)
    rail.carriage.move_to(0)
    assert rail.carriage.value == -1000
    with pytest.raises(ValueError):
        rail.carriage.slide_to(1001)


def test_the_carriage_never_leaves_the_rail(data):
    rail = ContainerRoom(data).rail
    for value in range(-1000, 1001, 100):
        rail.carriage.slide_to(value)
        x = rail.carriage.location.x
        assert VALUES["rail end cap"] < x and x + 234 < rail.get_size_x() - VALUES["rail end cap"]


def test_doors_turn_about_their_hinges(data):
    room = ContainerRoom(data, view="closed")
    length, width, _ = data["size"]
    for name, side in (("door_front", 0), ("door_back", width)):
        door = room.doors[name]
        p = (door.pivot.x, door.pivot.y, door.pivot.z)
        hinge = door.get_absolute_location() + door.pivot
        assert abs(hinge.y - side) == 45 and hinge.x - length == 109
        for angle in range(0, 261, 20):
            door.turn_to(angle)
            turned = door.rotation.get_rotation_matrix()
            now = door.get_absolute_location() + Coordinate(*[sum(turned[r][i] * p[i] for i in range(3)) for r in range(3)])
            assert (now.x, now.y, now.z) == pytest.approx((hinge.x, hinge.y, hinge.z), abs=1e-6)
        door.turn_to(90)                        # the leaf points away from the room
        assert max(door.get_absolute_location(x, y, "b").x for x in "lr" for y in "fb") > length + 1000
        door.turn_to(260)                       # and here it lies beside the long wall
        middle = door.get_absolute_location("c", "c", "b")
        assert middle.x < length and not 0 < middle.y < width


def test_the_open_container_is_only_a_look_and_adds_nothing_to_select():
    room = ContainerRoom("g")
    assert {child.name for child in room.children} == {stand.name for stand in stands("g")} | {"rail"}
    assert not room.doors and room.mesh == container_mesh("g")
    assert "one_sided" in " ".join(read_glb(room.mesh["path"])["materials"])
    names = [r.name for r in room.get_all_children()]
    assert len(names) == len(set(names))
    with pytest.raises(ValueError, match="open or closed"):
        ContainerRoom("g", view="glass")


def test_walls_of_the_open_container_are_not_drawn_from_behind():
    """The viewer leaves out the back of a face only if the file does not call its material double sided."""
    raw = (FOLDER / "glb" / pieces.files(pieces.load_room("g"))["container_open"]).read_bytes()
    scene = json.loads(raw[20:20 + int.from_bytes(raw[12:16], "little")])
    kinds = {m["name"]: m.get("doubleSided", False) for m in scene["materials"]}
    assert not any(double for name, double in kinds.items() if name.endswith("one_sided"))


def test_a_changed_room_file_changes_the_model(data):
    changed = copy.deepcopy(data)
    changed["boxes"]["waste_bin"][0] += 100
    assert next(s for s in stands(changed) if s.name == "waste_bin").corner.x == data["boxes"]["waste_bin"][0] + 100
    changed["boxes"]["rackB_shelf1000"][3] += 7         # a size that nobody has built yet
    with pytest.raises(FileNotFoundError, match="build.py"):
        ContainerRoom(changed)


def test_no_container_number_is_written_anywhere():
    for path in FOLDER.glob("*.*"):
        if path.suffix in (".py", ".json", ".md"):
            assert not re.search(r"\b[A-Z]{3}[UJZ][ -]?\d{6}", path.read_text(encoding="utf-8")), path.name
