"""The films of the machines: every plate gets where it should, everything ends at rest, and it fits into the time of the machine."""

import pytest

from src.cell.control.motions import Film, hand_on, transport, treat
from src.cell.rooms.machines import MODELS, STACKER_REACH, STACKER_SEAT
from src.plr_models.common.parts import load_spec
from tests_cell.test_machines_stand import make


@pytest.fixture(scope="module")
def tree():
    return make("g")


@pytest.fixture(autouse=True)
def tidy(tree):
    """A test that fails must not leave its plate to the next one."""
    yield
    for name in ("P1", "N1"):
        if tree.tree.has_resource(name):
            tree.tree.get_resource(name).unassign()


def moving(model) -> dict:
    return {name: model.parts[name].value for name in model.moving_parts()}


def watch(film: Film, seconds: float, look, steps: int = 200) -> list:
    """Play a film in small steps, and look after each."""
    film.fit(seconds)
    seen = []
    for k in range(steps + 1):
        film.show(seconds * k / steps)
        seen.append(look())
    return seen


def middle(thing) -> tuple:
    at = thing.get_absolute_location("c", "c", "b")
    return at.x, at.y, at.z


def longest_leap(ways: list[tuple]) -> float:
    return max(sum((a - b) ** 2 for a, b in zip(p, q)) ** 0.5 for p, q in zip(ways, ways[1:]))


def test_a_film_fills_its_time_with_the_rest_in_the_middle():
    seen, film = [], Film()
    film.move(2, lambda f: seen.append(("in", f)))
    film.do(lambda: seen.append("lamp on"))
    film.wait()
    film.move(3, lambda f: seen.append(("out", f)))
    film.fit(60)
    film.show(1)
    assert seen == [("in", 0.5)]
    film.show(30)
    assert seen[1:] == [("in", 1), "lamp on"]
    film.show(60)
    assert seen[3:] == [("out", 1)], "a step that nobody saw is done all the same"


def test_a_film_that_is_too_long_is_played_faster():
    seen, film = [], Film()
    film.move(6, lambda f: seen.append(f))
    film.do(lambda: seen.append("end"))
    film.fit(3).show(1.5)
    assert seen == [0.5]
    film.show(3)
    assert seen == [0.5, 1, "end"]


def drawn_places(folder: str) -> dict:
    """What the model itself says about its places: name -> middle of the underside of a plate, in the frame of the machine."""
    return {entry["name"]: entry["at"] for entry in load_spec(MODELS / folder)["hand_over"]}


@pytest.mark.parametrize("machine, folder, slots", [("incubator", "cytomat", 32), ("cold", "cytomat/c425", 32), ("freezer", "liconic_stx44", 44)])
@pytest.mark.parametrize("turned", [0, 180])
def test_a_plate_in_a_slot_stands_exactly_in_the_middle_of_it(tree, machine, folder, slots, turned):
    """In the middle, for both directions in which the arm may have brought it, and it lies as the shovel carries it."""
    model, drawn = tree.models[machine], drawn_places(folder)
    corner = model.get_absolute_location()          # none of the three is turned
    for slot in range(1, slots + 1):
        tree.add("P1", f"{machine}.slot{slot}")
        plate, nest = tree.tree.get_resource("P1"), tree.nest(f"{machine}.slot{slot}")
        plate.unassign()
        plate.rotate_to(z=turned)
        nest.assign_child_resource(plate)
        number = slot if machine == "freezer" else model.slot_number((slot - 1) // 16 + 1, (slot - 1) % 16 + 1)
        x, y, z = drawn[f"slot_{number}"]
        assert middle(plate) == pytest.approx((corner.x + x, corner.y + y, corner.z + z), abs=0.05), slot
        deep = abs(plate.get_absolute_location("r", "b", "b").y - plate.get_absolute_location("l", "f", "b").y)
        if machine != "freezer":
            assert deep == pytest.approx(127.76, abs=0.1), "its long side goes in, as on the shovel"
        plate.unassign()


@pytest.mark.parametrize("machine, slots", [("incubator", 32), ("cold", 32), ("freezer", 44)])
def test_no_plate_jumps_when_it_changes_its_carrier(tree, machine, slots):
    """Slot, shovel, station: at the moment of each change the two carriers must hold it at the same point, in every slot."""
    model = tree.models[machine]
    for slot in range(1, slots + 1):
        tree.add("P1", f"{machine}.slot{slot}")
        plate = tree.tree.get_resource("P1")
        for way in ("fetch", "store"):
            if machine == "freezer":
                steps = getattr(model, way)(slot)
            else:
                steps = getattr(model, way)((slot - 1) // 16 + 1, (slot - 1) % 16 + 1)
            jumps, pass_plate = [], type(model).pass_plate

            def noted(step):
                before = middle(plate)
                pass_plate(step)
                jumps.append(longest_leap([before, middle(plate)]))
            model.pass_plate = noted
            try:
                transport(model, steps).fit(12).show(12)
            finally:
                del model.pass_plate
            assert len(jumps) == 2 and max(jumps) < 0.05, (slot, way, jumps)
        plate.unassign()


@pytest.mark.parametrize("store, slot", [("incubator", 1), ("incubator", 32), ("cold", 16), ("cold", 17)])
def test_the_incubator_fetches_and_stores_on_its_shovel(tree, store, slot):
    model, place = tree.models[store], f"{store}.slot{slot}"
    tree.add("P1", place)
    plate, station = tree.tree.get_resource("P1"), tree.nest(store)
    tower, level = divmod(slot - 1, 16)
    rest = moving(model)
    for way, end in (("fetch", store), ("store", place)):
        steps = getattr(model, way)(tower + 1, level + 1)
        ways = watch(transport(model, steps), 12, lambda: (middle(plate), model.gate.value), 400)
        assert plate.parent is tree.nest(end)
        assert longest_leap([at for at, _ in ways]) < 45, "it travels, it does not jump"
        assert max(gate for _, gate in ways) == model.gate.end and model.gate.value == 0
    assert set(moving(model)) == set(rest) and station.resource is None
    plate.unassign()


@pytest.mark.parametrize("slot", [1, 22, 23, 44])
def test_the_freezer_does_the_same(tree, slot):
    model = tree.models["freezer"]
    tree.add("P1", "freezer")
    plate, rest = tree.tree.get_resource("P1"), moving(model)
    for storing in (True, False):
        ways = watch(transport(model, (model.store if storing else model.fetch)(slot)), 20, lambda: middle(plate), 400)
        assert plate.parent is (model.slots[slot] if storing else model.transfer)
        assert longest_leap(ways) < 25
        now = moving(model)
        now["turntable"] = rest["turntable"]        # it stays turned to the stacker where it was last
        assert now == pytest.approx(rest, abs=1e-6)
    plate.unassign()


@pytest.mark.parametrize("machine, seconds", [("camera_reader", 360), ("tecan", 60), ("sealer", 30), ("capper", 30)])
def test_a_tray_goes_in_with_the_plate_and_comes_out_again(tree, machine, seconds):
    model = tree.models[machine]
    tree.add("P1", machine)
    plate, rest = tree.tree.get_resource("P1"), moving(model)
    start = middle(plate)
    ways = watch(treat(machine, model), seconds, lambda: middle(plate), 30 * seconds)
    assert longest_leap(ways) < 12
    assert max(((x - start[0]) ** 2 + (y - start[1]) ** 2) ** 0.5 for x, y, _ in ways) > 150, "it was inside"
    assert middle(plate) == pytest.approx(start)
    still = {name for name in rest if name != "film_roll"}
    assert {name: model.parts[name].value for name in still} == pytest.approx({name: rest[name] for name in still}, abs=1e-6)
    plate.unassign()


def test_the_stacker_brings_the_lowest_plate_to_its_nest(tree):
    model = tree.models["stacker"]
    stock = len(model.stacks[1].children)
    tree.add("N1", "stacker.stack1")
    assert len(model.stacks[1].children) == stock, "it is one of the new plates that were there"
    plate = tree.tree.get_resource("N1")
    ways = watch(transport(model, model.fetch(1, -STACKER_REACH, STACKER_SEAT, tree.nest("stacker"))), 10, lambda: middle(plate), 400)
    spot = tree.room.spot("stacker")
    assert tree.where("N1") == "stacker" and middle(plate) == pytest.approx((spot.x, spot.y, spot.seat))
    assert longest_leap(ways) < 40, "the robot sets it down exactly where the nest is"
    assert model.arms.value == 0 and model.gripper_place.resource is None, "its arms stand up again, out of the way of our arm"
    plate.unassign()


def test_a_plate_keeps_its_direction_when_it_changes_its_carrier(tree):
    tree.add("P1", "turn.left")
    plate = tree.tree.get_resource("P1")
    for place in ("sealer", "freezer", "camera_reader"):
        hand_on(plate, tree.nest(place))
        assert plate.get_absolute_rotation().z % 360 == 0
    plate.unassign()
