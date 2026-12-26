"""The 3D model of the room: files, places and motions against spec.json and the room files. No Blender, no internet."""

import copy
import json
import re

import pytest

pytest.importorskip("pylabrobot.visualizer3D")

from pylabrobot.resources import Coordinate, Resource

from src.cell.rooms.room import CARRIAGE_START, RAIL_Y, Room
from src.plr_models.common.check import read_glb
from src.plr_models.container_room import pieces
from src.plr_models.container_room.resource import FOLDER, ContainerRoom

LABELS = {"published", "code", "measured", "estimate"}
SPEC = json.loads((FOLDER / "spec.json").read_text(encoding="utf-8"))
SHELL_EXTRA = 1.5       # mm that a drawn piece may differ from its size: rounding of the files and thin prints


@pytest.fixture(params=["g", "f"])
def room(request):
    return ContainerRoom(request.param)


def corners(piece):
    """Lowest and highest corner in the room."""
    w, d, h = piece.size
    if piece.turn in (90, 270):
        w, d = d, w
    return piece.at, tuple(a + s for a, s in zip(piece.at, (w, d, h)))


def test_every_number_has_a_label_and_a_source():
    for entry in SPEC["features"] + SPEC["motions"]:
        assert entry["label"] in LABELS and len(entry["source"]) > 10, entry
    names = [entry["what"] for entry in SPEC["features"]]
    assert len(names) == len(set(names))


def test_every_piece_has_a_file_of_its_size(room):
    shell = pieces.container(room.data)
    for piece in [*shell, *pieces.rail(room.data)[:2], *pieces.furniture(room.data)]:
        found = read_glb(FOLDER / "glb" / piece.glb)
        out = SPEC_STICK_OUT if piece.kind == "rail" else 0
        assert found["min"] == pytest.approx([-out, 0, 0], abs=SHELL_EXTRA), piece.name
        assert found["max"] == pytest.approx(piece.size, abs=SHELL_EXTRA), piece.name


SPEC_STICK_OUT = next(f["value"] for f in SPEC["features"] if f["what"] == "socket stick-out")


def test_files_are_small_and_all_in_use():
    used = set()
    for name in ("g", "f"):
        data = pieces.load_room(name)
        shell = pieces.container(data)
        used |= {p.glb for p in [*shell, *pieces.rail(data)[:2], *pieces.furniture(data)]}
        used |= {p.glass for p in shell if p.kind not in ("floor", "frame")}
    files = {path.name: read_glb(path) for path in (FOLDER / "glb").glob("*.glb")}
    assert set(files) == used
    assert sum(f["bytes"] for f in files.values()) < 1_500_000
    assert sum(f["triangles"] for f in files.values()) < 60_000


def test_every_box_of_the_room_is_ours_or_known_to_belong_to_others(room):
    assert "unknown" not in room.boxes_of_others().values()


def test_furniture_fills_its_boxes_and_nothing_sticks_out(room):
    boxes, drawn = room.data["boxes"], {}
    for piece in pieces.furniture(room.data):
        if not piece.extra:
            name = next(n for n in sorted(boxes, key=len, reverse=True) if piece.name.startswith(n))
            drawn.setdefault(name, []).append(corners(piece))
    for name, found in drawn.items():
        x, y, z, w, d, h = boxes[name]
        low = [min(c[0][i] for c in found) for i in range(3)]
        high = [max(c[1][i] for c in found) for i in range(3)]
        assert low == pytest.approx([x, y, z], abs=1) and high == pytest.approx([x + w, y + d, z + h], abs=1), name


def test_pieces_without_a_box_do_not_cut_into_a_box(room):
    """Legs, holders and guides that the room file does not know stand in free space."""
    boxes = room.data["boxes"]
    for piece in pieces.furniture(room.data):
        if not piece.extra or piece.kind.startswith("guides"):
            continue
        low, high = corners(piece)
        for name, (x, y, z, w, d, h) in boxes.items():
            deep = [min(b, o + s) - max(a, o) for a, b, o, s in zip(low, high, (x, y, z), (w, d, h))]
            if name in piece.name:                      # a holder may reach into the box of the thing it carries
                continue
            assert min(deep) <= 1, f"{piece.name} cuts into {name} by {deep}"


def test_guides_stay_below_the_jaws_of_the_arm(room):
    lowest_jaw = 20 - 11                                # room.py grips 20 mm above the seat; the fingers reach 11 mm lower
    assert pieces.GUIDES[2] < lowest_jaw - 2


def test_plate_places_are_those_of_the_room_file(room):
    lab = Room.load(room.data["version"])
    for name, nest in room.places.items():
        plate = Resource(f"plate {name}", 127.76, 85.48, 14)
        nest.assign_child_resource(plate)
        middle = plate.get_absolute_location("c", "c", "b")
        if name in room.data["spots"]:
            spot = lab.spot(name)
            assert (middle.x, middle.y, middle.z) == pytest.approx((spot.x, spot.y, spot.seat)), name
        turned = round(plate.get_absolute_rotation().z) % 180
        assert turned == (90 if name == "stacker" else 0)
    assert {"rescue", "turn.left", "turn.middle", "turn.right", "robot.in", "buffer_1"} <= set(room.places)


def test_the_carriage_carries_the_shoulder_where_the_arm_program_expects_it(room):
    arm = Resource("arm", 201, 235, 1440)
    room.mount_arm(arm)
    for value in (-1000, 0, 333, 1000):
        room.carriage.slide_to(value)
        shoulder = room.shoulder()
        assert (shoulder.x, shoulder.y) == pytest.approx((CARRIAGE_START + value, RAIL_Y))
        assert shoulder.z == pytest.approx(126.2)
        assert arm.get_absolute_location().x == pytest.approx(shoulder.x - 201)
    room.carriage.open_to(0)
    assert room.carriage.value == -1000
    with pytest.raises(ValueError):
        room.carriage.slide_to(1001)


def test_doors_turn_about_their_hinges(room):
    for name, side in (("door_front", 0), ("door_back", room.data["size"][1])):
        door = room.pieces[name]
        length, pivot = room.data["size"][0], door.pivot
        closed = door.get_absolute_location()
        hinge = closed + pivot
        assert abs(hinge.y - side) == 45 and hinge.x - length == 109
        for angle in (0, 90, 260):
            door.turn_to(angle)
            turned = door.rotation.get_rotation_matrix()
            p = (pivot.x, pivot.y, pivot.z)
            now = door.get_absolute_location() + Coordinate(*[sum(turned[r][i] * p[i] for i in range(3)) for r in range(3)])
            assert (now.x, now.y, now.z) == pytest.approx((hinge.x, hinge.y, hinge.z), abs=1e-6)
        door.turn_to(90)                                # wide open: the leaf points away from the room
        outer = [door.get_absolute_location(x, y, "b") for x in "lr" for y in "fb"]
        assert max(p.x for p in outer) > length + 1000


def test_looks_and_mistakes():
    seen = ContainerRoom("g", look={"ceiling": "hidden", "wall_back": "glass"})
    assert "ceiling" not in seen.pieces
    assert "glass" in seen.pieces["wall_back"].mesh["path"] and "glass" in seen.pieces["wall_front"].mesh["path"]
    assert "glass" not in ContainerRoom("g", look={"wall_front": "solid"}).pieces["wall_front"].mesh["path"]
    with pytest.raises(ValueError, match="unknown look"):
        ContainerRoom("g", look={"roof": "glass"})
    assert "benchcel_nest" not in ContainerRoom("g", skip=["benchcel_nest"]).pieces


def test_a_changed_room_file_changes_the_model():
    data = copy.deepcopy(pieces.load_room("g"))
    data["boxes"]["waste_bin"][0] += 100
    assert ContainerRoom(data).pieces["waste_bin"].get_absolute_location().x == 2970
    data["boxes"]["rackB_shelf1000"][3] += 7            # a size nobody has built yet
    with pytest.raises(FileNotFoundError, match="build.py"):
        ContainerRoom(data)


def test_names_are_unique_and_no_container_number_is_written_anywhere(room):
    names = [r.name for r in room.get_all_children()]
    assert len(names) == len(set(names))
    for path in FOLDER.glob("*.*"):
        if path.suffix in (".py", ".json", ".md"):
            assert not re.search(r"\b[A-Z]{3}[UJZ][ -]?\d{6}", path.read_text(encoding="utf-8")), path.name
