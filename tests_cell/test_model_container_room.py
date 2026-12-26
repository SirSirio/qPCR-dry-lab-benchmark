"""The 3D model of the room: files, places and motions against spec.json and the room files. No Blender, no internet."""

import copy
import json
import re

import pytest

pytest.importorskip("pylabrobot.visualizer3D")

from pylabrobot.resources import Coordinate, Resource

from src.cell.rooms.room import CARRIAGE_START, GRIP_ABOVE_SEAT, RAIL_Y, Room
from src.plr_models.common.check import _check_probes, advice, read_glb
from src.plr_models.container_room import pieces
from src.plr_models.container_room.resource import FOLDER, ContainerRoom, Rail, boxes_of_others, container_mesh, solid_parts, stands

LABELS = {"published", "code", "measured", "estimate"}
SPEC = json.loads((FOLDER / "spec.json").read_text(encoding="utf-8"))
VALUES = {f["what"]: f["value"] for f in SPEC["features"]}
JAWS_REACH_DOWN = 16.5          # mm below the grip line, the fingers of PyLabRobot's v23 gripper


@pytest.fixture(params=["g", "f"])
def data(request):
    return pieces.load_room(request.param)


def with_moved_machines(version):
    """A room as it can become when machines move and their shelves go along: other heights, a deeper Cytomat shelf on a lower post."""
    data = copy.deepcopy(pieces.load_room(version))
    boxes = data["boxes"]
    top = max((name for name in boxes if name.startswith("rackA_shelf") and boxes[name][2] < 1000), key=lambda name: boxes[name][2])
    for name in (top, "benchcel_table", "microspin_frame"):
        boxes[name][2] -= 37
    if boxes["cyto_post3"][2] + boxes["cyto_post3"][5] <= boxes["cytomat_shelf"][2]:
        return data                             # that one has moved in the room file already
    for name in ("cyto_post0", "cyto_post1", "cyto_post2", "cytomat_skid", "cytomat_shelf", "cytomat_cold", "cytomat_warm"):
        boxes[name][0] += 66.5
    x, y, z, w, d, _ = boxes["cytomat_shelf"]
    boxes["cyto_post3"] = [x + w - 25, y + d + 1, 0, 45, 45, z]
    boxes["cytomat_shelf"][4] = d + 46
    return data


@pytest.fixture(params=["g", "f", "g moved", "f moved"])
def any_room(request):
    version, *moved = request.param.split()
    return with_moved_machines(version) if moved else pieces.load_room(version)


def glb(name):
    return read_glb(FOLDER / "glb" / name)


def test_every_number_has_a_label_and_a_source():
    for entry in SPEC["features"] + SPEC["motions"]:
        assert entry["label"] in LABELS and len(entry["source"]) > 10, entry
    names = [entry["what"] for entry in SPEC["features"]]
    assert len(names) == len(set(names))
    assert not advice(FOLDER)


def test_the_shapes_have_the_numbers_of_the_spec():
    assert not _check_probes(FOLDER, SPEC)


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
    assert rail["min"] == pytest.approx([0, 0, 0], abs=0.5)
    assert rail["max"] == pytest.approx([2381 + VALUES["socket stick-out"], 206, 104.6], abs=0.5)      # sockets at the door end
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
        assert sum(files[n]["triangles"] for n in shown) < 25_000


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


def gap(one, two):
    """mm of air between two boxes (x, y, z, width, depth, height); 0 or less when they touch."""
    return max(max(one[i], two[i]) - min(one[i] + one[i + 3], two[i] + two[i + 3]) for i in range(3))


def drawn_boxes(data):
    found = {}
    for stand in pieces.stands(data):
        for piece in stand.pieces:
            low, high = piece.corners()
            found[piece.name] = (piece, (*low, *(h - l for l, h in zip(low, high))))
    return found


def test_everything_stands_on_the_floor(any_room):
    """From the floor up, each piece must touch one that is held already."""
    waiting = drawn_boxes(any_room)
    held = {name: waiting.pop(name) for name, (_, box) in list(waiting.items()) if box[2] < 0.5}
    while True:
        new = [name for name, (_, box) in waiting.items() if any(gap(box, other) <= 0.5 for _, other in held.values())]
        if not new:
            break
        held.update({name: waiting.pop(name) for name in new})
    assert not waiting, f"these hang in the air: {', '.join(waiting)}"


def test_every_shelf_is_held_at_its_four_corners(any_room):
    """A post, a strut or a bracket touches it within 100 mm of each corner. The board of a table stands on its legs."""
    found = drawn_boxes(any_room)
    for name, (piece, box) in found.items():
        if piece.kind != "shelf" or box[2] < 0.5:           # the frame under the cooler lies on the floor
            continue
        x, y, z, w, d, h = box
        carriers = [other for n, (p, other) in found.items() if p.kind in ("post", "strut", "bracket") and gap(box, other) <= 0.5]
        for right in (0, 1):
            for back in (0, 1):
                corner = (x + right * w - 100 * right, y + back * d - 100 * back, z - 1, 100, 100, h + 2)
                assert any(gap(corner, other) <= 0 for other in carriers), f"{name}: nothing at its {'right' if right else 'left'} {'back' if back else 'front'}"


def test_a_shelf_in_the_air_is_noticed(data, monkeypatch):
    """The two tests above must be able to fail: here without what holds the shelves and the nests."""
    monkeypatch.setattr(pieces, "_shelf_holders", lambda boxes: [])
    monkeypatch.setattr(pieces, "_nest_holder", lambda name, boxes: [])
    monkeypatch.setattr(pieces, "_stands", pieces._stands.__wrapped__)
    with pytest.raises(AssertionError, match="hang in the air.*nest"):
        test_everything_stands_on_the_floor(data)
    with pytest.raises(AssertionError, match="nothing at its"):
        test_every_shelf_is_held_at_its_four_corners(data)


def test_pieces_without_a_box_stand_in_free_space(any_room):
    """Legs, holders, beams and brackets that the room file does not know."""
    for name, (piece, own) in drawn_boxes(any_room).items():
        if not piece.extra or piece.kind.startswith("guides"):
            continue
        for other, box in any_room["boxes"].items():
            if other != piece.box:              # a holder reaches into the box of the thing that it carries
                assert gap(own, box) >= -1, f"{name} cuts {-gap(own, box):g} mm into {other}"


def test_no_two_pieces_cut_into_each_other(any_room):
    found = [(name, box) for name, (piece, box) in drawn_boxes(any_room).items() if not piece.kind.startswith("guides")]
    for k, (name, box) in enumerate(found):
        for other, its_box in found[k + 1:]:
            assert gap(box, its_box) >= -1, f"{name} and {other}"


def test_solid_parts_are_the_boxes_and_the_pieces_nobody_knew(data):
    solid = solid_parts(data)
    for stand in stands(data):
        for box in stand.replaces:
            assert solid[box] == tuple(data["boxes"][box])
    assert {"microspin_frame leg 0", "rackA_shelf600 support 1", "benchcel_nest upright", "cytomat_shelf beam 0", "guides of turn.left, corner 1 along"} <= set(solid)
    assert not set(solid) & set(boxes_of_others(data))


def test_a_plate_at_its_place_is_no_collision(data):
    solid = solid_parts(data)
    for place in pieces.plate_places(data):
        x, y, z = place.middle
        w, d = (85.48, 127.76) if place.turn else (127.76, 85.48)
        plate = (x - w / 2, y - d / 2, z, w, d, 14)
        near = {name: gap(plate, box) for name, box in solid.items() if gap(plate, box) < 0.5}
        near.pop("turning_nest_left", None)     # 0.1 mm of paint on the shelf, as the room file has it
        assert list(near.values()) == pytest.approx([0]), f"{place.name}: {near}"                  # only the shelf below it
        beside = [name for name, box in solid.items() if name.startswith(f"guides of {place.name},") and gap(plate, box) < 1]
        assert len(beside) == 8


def test_the_rail_is_solid_only_on_demand(data):
    assert not {"rail", "rail_carriage"} & set(solid_parts(data))
    rail = Rail(data)
    for value in (-1000, 0, 250):
        rail.carriage.slide_to(value)
        solid, place = solid_parts(data, rail_at=value), rail.corner + rail.carriage.location
        assert solid["rail_carriage"] == pytest.approx((place.x, place.y, place.z, 234, 234, 61.2))
        assert solid["rail"][:2] == (rail.corner.x, rail.corner.y)
    with pytest.raises(ValueError):
        solid_parts(data, rail_at=1200)


def test_guides_stay_below_the_jaws_of_the_arm():
    assert pieces.GUIDES[2] == VALUES["guide height"] < GRIP_ABOVE_SEAT - JAWS_REACH_DOWN


def test_plate_places_are_those_of_the_room_file(data):
    room, lab = ContainerRoom(data), Room.load(data["version"])
    for name, nest in room.places.items():
        plate = Resource(f"plate {name}", 127.76, 85.48, 14)
        nest.assign_child_resource(plate)
        middle = plate.get_absolute_location("c", "c", "b")
        spot = lab.spot(name)
        assert (middle.x, middle.y, middle.z) == pytest.approx((spot.x, spot.y, spot.seat)), name
        grip, ways = next(iter(data["spots"][name]["grips"].items()))
        along_x = (ways[0]["inward"][1] != 0) == (grip == "short")
        assert round(plate.get_absolute_rotation().z) % 180 == (0 if along_x else 90)
    assert {"rescue", "turn.left", "turn.middle", "turn.right", "robot.in", "stacker"} <= set(room.places)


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


def test_the_arm_looks_to_the_sockets_and_both_ends_are_free(data):
    """Rail manual, p. 24 and 26. The rail stands 22 mm beside its box, so its surroundings are looked at here."""
    rail = Rail(data)
    x, y, z = rail.corner.x, rail.corner.y, rail.corner.z
    assert x - data["boxes"]["rail"][0] == pytest.approx(22)
    assert rail.arm_corner().x + VALUES["arm shoulder on foot plate"][0] > 234 / 2           # the shoulder is on the side of the door
    plugs = (x - 100, y, z, 100 + 2381 + 150, 206, 126.2)                                     # room for plugs and hands
    for name, box in {**solid_parts(data), **{n: data["boxes"][n] for n in boxes_of_others(data)}}.items():
        assert gap(plugs, box) > 0, name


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
        for angle in range(0, 256, 15):
            door.turn_to(angle)
            turned = door.rotation.get_rotation_matrix()
            now = door.get_absolute_location() + Coordinate(*[sum(turned[r][i] * p[i] for i in range(3)) for r in range(3)])
            assert (now.x, now.y, now.z) == pytest.approx((hinge.x, hinge.y, hinge.z), abs=1e-6)
        door.turn_to(90)                        # the leaf points away from the room
        assert max(door.get_absolute_location(x, y, "b").x for x in "lr" for y in "fb") > length + 1000
        door.turn_to(255)                       # and here it lies beside the long wall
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


def test_nothing_is_pure_metal():
    """A slow computer takes the reflections away in PyLabRobot's viewer. Then full metal turns black."""
    for path in (FOLDER / "glb").glob("*.glb"):
        raw = path.read_bytes()
        for material in json.loads(raw[20:20 + int.from_bytes(raw[12:16], "little")])["materials"]:
            assert material["pbrMetallicRoughness"].get("metallicFactor", 1) <= 0.4, f"{path.name}: {material['name']}"


def test_a_saved_room_comes_back_as_it_was():
    room = ContainerRoom("g", view="closed")
    room.rail.carriage.slide_to(333)
    room.doors["door_front"].turn_to(70)
    plate = Resource("plate", 127.76, 85.48, 14)
    room.places["turn.left"].assign_child_resource(plate)
    again = ContainerRoom.deserialize(json.loads(json.dumps(room.serialize())))
    assert (again.rail.carriage.value, again.doors["door_front"].value) == (333, 70)
    assert again.get_resource("plate").get_absolute_location() == plate.get_absolute_location()
    assert len(again.get_all_children()) == len(room.get_all_children())


def test_walls_of_the_open_container_are_not_drawn_from_behind():
    """The viewer leaves out the back of a face only if the file does not call its material double sided."""
    raw = (FOLDER / "glb" / pieces.files(pieces.load_room("g"))["container_open"]).read_bytes()
    scene = json.loads(raw[20:20 + int.from_bytes(raw[12:16], "little")])
    kinds = {m["name"]: m.get("doubleSided", False) for m in scene["materials"]}
    assert not any(double for name, double in kinds.items() if name.endswith("one_sided"))
    assert {name for name in kinds if not name.endswith("one_sided")} <= {"shell_white", "trim"}        # the edge of the floor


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
