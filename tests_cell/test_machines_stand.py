"""Every machine stands in the simulated room as its 3D model: with its plate place where the arm goes, on its shelf, and inside nothing else."""

import pytest
from pylabrobot.legacy.centrifuge import MicroSpin
from pylabrobot.legacy.centrifuge.chatterbox import CentrifugeChatterboxBackend
from pylabrobot.legacy.storage import IncubatorChatterboxBackend

from src.cell.control.places import INNER_PLACES, STORES
from src.cell.control.simulated_room import SimulatedRoom
from src.cell.rooms import machines
from src.cell.rooms.room import VERSIONS, Room

CARRIED_BY = {"sealer": "rackA_shelf", "capper": "rackB_shelf", "centrifuge": "microspin_frame", "stacker": "benchcel_table", "cold": "cytomat_skid",
              "incubator": "cytomat_shelf", "freezer": "", "tecan": ("rackC_shelf", "rackD_shelf"), "camera_reader": ("rackC_shelf", "reader_table")}


def make(version: str) -> SimulatedRoom:
    return SimulatedRoom(Room.load(version), {store: IncubatorChatterboxBackend() for store in STORES},
                         MicroSpin("centrifuge", host="", backend=CentrifugeChatterboxBackend()))


@pytest.fixture(scope="module", params=VERSIONS)
def tree(request) -> SimulatedRoom:
    return make(request.param)


def test_every_plate_place_is_where_the_arm_goes(tree):
    for place in set(tree.room.places()) - {"waste"}:
        if place.startswith("centrifuge"):
            tree.at_door = place
        spot, nest = tree.room.spot(place), tree.nest(tree.room.canonical(place))
        middle = nest.get_absolute_location("c", "c", "b")
        assert (middle.x, middle.y, middle.z) == pytest.approx((spot.x, spot.y, spot.seat), abs=0.01), place


def test_the_room_file_has_every_machine_where_its_model_stands(tree):
    """It is made by export.py. After a correction of a model somebody has to run that again, and build.py of the container room."""
    for machine, stand in machines.STANDS.items():
        model, (wide, deep, high) = tree.models[machine], tree.models[machine].spec["size"]
        at = model.get_absolute_location()
        box = machines.box_in_the_room((at.x, at.y, at.z), machines.turn_of(machine, tree.room.version), (0, 0, 0), (wide, deep, high))
        assert box == pytest.approx(list(tree.room.boxes[stand.box]), abs=0.1), machine


def test_every_machine_stands_on_something(tree):
    for machine, below in CARRIED_BY.items():
        x, y, feet, wide, deep, _ = tree.room.boxes[machines.STANDS[machine].box]
        tops = [0] if machine == "freezer" else [
            z + h for name, (bx, by, z, w, d, h) in tree.room.boxes.items()
            if name.startswith(below) and bx < x + wide / 2 < bx + w and by < y + deep / 2 < by + d]
        assert any(0 <= feet - top < 1 for top in tops), (machine, feet, tops)


def test_nothing_stands_in_anything_else(tree):
    """All solid pieces against each other. Pieces of one machine, and shelves with their own posts, may touch and overlap."""
    boxes, owner = tree.solids, lambda name: name.split(": ")[0] if ": " in name else "room"
    names, found = list(boxes), []
    for k, a in enumerate(names):
        for b in names[k + 1:]:
            if owner(a) != owner(b):
                deep = min(min(boxes[a][i] + boxes[a][i + 3], boxes[b][i] + boxes[b][i + 3]) - max(boxes[a][i], boxes[b][i]) for i in range(3))
                if deep > 1:
                    found.append((a, b, round(deep, 1)))
    assert found == []


def test_a_person_finds_machines_and_no_boxes(tree):
    """One thing for every machine, stand and rack. The solid pieces for the collision check are in the other tree."""
    top = {thing.name for thing in tree.tree.children}
    assert set(STORES) | {"centrifuge", "robot", "camera_reader", "tecan", "sealer", "capper", "freezer", "plate_stacker", "rail", "cooler"} <= top
    assert len(top) <= 22
    assert all(getattr(thing, "mesh", None) for thing in tree.tree.children if thing is not tree.robot)
    assert not any(tree.tree.has_resource(name) for name in tree.solids if ": " in name)


def test_every_place_inside_a_machine_takes_a_plate_and_knows_its_name():
    tree = make("g")
    for place in INNER_PLACES:
        tree.add("P1", place)
        assert tree.where("P1") == place and tree.plate_at(place).name == "P1"
        if place.endswith(".inside"):
            assert tree.plate_at(place.split(".")[0]) is None, "the tray is in"
        tree.tree.get_resource("P1").unassign()
        assert tree.plate_at(place) is None
