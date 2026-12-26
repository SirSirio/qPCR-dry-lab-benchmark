"""The hidden world: where every plate really is, whatever the programs believe."""

import asyncio
import collections
import json
import math
import random

import pytest

from src.cell.net import JsonClient, RemoteError
from src.cell.rooms.room import GRIP_ABOVE_SEAT, Room
from src.cell.world.client import WorldClient
from src.cell.world.model import MANY, World, inner_places
from tests_cell.conftest import ROOT

MODULE = "src.cell.world.server"
LIMIT = 10      # real seconds; only a broken program ever waits this long


@pytest.fixture
def world() -> World:
    return World(Room.load("g"))


def pose(world: World, place: str, grip: str | None = None) -> tuple[float, float, float, float]:
    """Where the gripper is when it holds a plate that stands at `place`."""
    spot = world.room.spot(place)
    way = spot.grips[grip or sorted(spot.grips)[0]][0]
    return spot.x, spot.y, spot.seat + GRIP_ABOVE_SEAT, way.joints[-1][2]


def beside(at, dx=0.0, dy=0.0, dz=0.0, turn=0.0):
    return at[0] + dx, at[1] + dy, at[2] + dz, at[3] + turn


# ---- the arm

def test_the_arm_carries_a_plate(world):
    world.put("P1", "turn.middle")
    assert world.grip(*pose(world, "turn.middle", "short")) == "P1"
    assert (world.at("arm"), world.at("turn.middle"), world.where("P1")) == ("P1", None, "arm")
    assert world.release(*pose(world, "tecan")) == "placed"
    assert (world.at("arm"), world.at("tecan"), world.where("P1")) == (None, "P1", "tecan")


@pytest.mark.parametrize("off", [dict(dx=3), dict(dy=-3), dict(dz=3), dict(turn=3), dict(turn=45)])
def test_a_grip_beside_a_plate_takes_nothing(world, off):
    world.put("P1", "tecan")
    assert world.grip(*beside(pose(world, "tecan"), **off)) is None
    assert world.at("tecan") == "P1" and world.at("arm") is None


@pytest.mark.parametrize("off", [dict(dx=1.9), dict(dy=-1.9), dict(dz=1.9), dict(turn=1.9), dict(turn=360)])
def test_a_grip_within_the_tolerance_takes_the_plate(world, off):
    world.put("P1", "tecan")
    assert world.grip(*beside(pose(world, "tecan"), **off)) == "P1"


def test_an_inexact_grip_is_carried_along_to_the_release(world):
    """1.5 mm at the grip and 1.5 mm at the release add up to 3, or cancel out."""
    for error, result in ((-1.5, "fell"), (1.5, "placed")):
        world.put(result, "tecan")
        assert world.grip(*beside(pose(world, "tecan"), dx=1.5)) == result
        assert world.release(*beside(pose(world, "tecan"), dx=error)) == result


@pytest.mark.parametrize("error, result", [(-1.5, "fell"), (1.5, "placed")])
def test_an_inexact_grip_turns_with_the_gripper(world, error, result):
    """Gripped 1.5 mm off in x at the turning place (gripper to 0 degrees), put down in y (gripper to 90): there it is off in y."""
    start, end = pose(world, "turn.middle", "long"), pose(world, "camera_reader")
    assert (round(start[3]) % 360, round(end[3]) % 360) == (0, 90)
    world.put("P1", "turn.middle")
    assert world.grip(*beside(start, dx=1.5)) == "P1"
    assert world.release(*beside(end, dy=error)) == result


@pytest.mark.parametrize("error, result", [(-1.5, "placed"), (1.5, "fell")])
def test_a_plate_gripped_too_low_stands_higher_in_the_jaws(world, error, result):
    world.put("P1", "tecan")
    assert world.grip(*beside(pose(world, "tecan"), dz=-1.5)) == "P1"
    assert world.release(*beside(pose(world, "sealer"), dz=error)) == result


@pytest.mark.parametrize("axis", range(4))
def test_a_position_that_is_no_number_takes_nothing(world, axis):
    world.put("P1", "incubator")
    at = list(pose(world, "incubator"))
    at[axis] = math.nan
    assert world.grip(*at) is None and world.at("incubator") == "P1"


def test_a_second_grip_does_not_change_what_the_jaws_hold(world):
    world.put("P1", "tecan"), world.put("P2", "sealer")
    world.grip(*pose(world, "tecan"))
    assert world.grip(*pose(world, "sealer")) == "P1"
    assert world.at("sealer") == "P2"


def test_open_jaws_drop_nothing(world):
    assert world.release(*pose(world, "tecan")) == "nothing there"


def test_released_in_the_air_the_plate_falls(world):
    world.put("P1", "tecan")
    world.grip(*pose(world, "tecan"))
    assert world.release(1452, 1100, 900, 0) == "fell"
    assert world.where("P1") == "floor" and world.at("arm") is None


def test_released_onto_another_plate(world):
    world.put("P1", "tecan"), world.put("P2", "sealer")
    world.grip(*pose(world, "tecan"))
    assert world.release(*pose(world, "sealer")) == "crash"
    assert (world.at("sealer"), world.where("P1"), world.at("arm")) == ("P2", "floor", None)


def test_the_sides_must_fit(world):
    """The incubator's plate is held on its long sides and would stand crosswise in the Tecan reader."""
    world.put("P1", "incubator")
    world.grip(*pose(world, "incubator"))
    assert world.release(*pose(world, "tecan")) == "crash"
    assert world.at("tecan") is None and world.where("P1") == "floor"


@pytest.mark.parametrize("version", ["g", "f"])
def test_a_turning_place_changes_the_sides(version):
    world = World(Room.load(version))
    for turn in ("turn.left", "turn.middle", "turn.right"):
        world.put(turn, "incubator")
        world.expose("centrifuge", "centrifuge.bucket1")
        for start, end, grip in (("incubator", turn, "long"), (turn, "centrifuge.bucket1", "short")):
            assert world.held_by() is None
            assert world.grip(*pose(world, start, grip)) == turn
            assert world.held_by() == grip
            assert world.release(*pose(world, end, grip)) == "placed"
        world.transfer("test", "centrifuge.bucket1", "gone")


def test_a_plate_has_two_ends(world):
    """Half a turn fits as well, and the world remembers it."""
    world.put("P1", "tecan")
    assert world.plates()["P1"] == {"place": "tecan", "turned": False}
    assert world.grip(*beside(pose(world, "tecan"), turn=180)) == "P1"
    assert world.release(*pose(world, "tecan")) == "placed"
    assert world.plates()["P1"] == {"place": "tecan", "turned": True}
    assert world.transfer("reader", "tecan", "tecan.inside") == "moved"     # a machine keeps it as it is
    assert world.plates()["P1"] == {"place": "tecan.inside", "turned": True}


def test_the_turning_place_decides_which_end_is_in_front():
    """From the incubator to the centrifuge, the left turning place gives the other end than the two others."""
    turned = {}
    for turn in ("turn.left", "turn.middle", "turn.right"):
        world = World(Room.load("g"))
        world.put("P1", "incubator")
        world.expose("centrifuge", "centrifuge.bucket1")
        for start, end, grip in (("incubator", turn, "long"), (turn, "centrifuge.bucket1", "short")):
            world.grip(*pose(world, start, grip)), world.release(*pose(world, end, grip))
        turned[turn] = world.plates()["P1"]["turned"]
    assert turned["turn.middle"] == turned["turn.right"] != turned["turn.left"]


@pytest.mark.parametrize("start", ["tecan", "camera_reader"])      # held on the short sides, on the long sides
def test_the_waste_bin_takes_any_plate_and_keeps_none(world, start):
    for plate in ("P1", "P2"):
        world.put(plate, start)
        world.grip(*pose(world, start))
        grip = "short" if start == "tecan" else "long"
        assert world.release(*pose(world, "waste", grip)) == "placed"
        assert world.where(plate) == "gone" and world.at("waste") is None


@pytest.mark.parametrize("start", ["tecan", "camera_reader"])
def test_the_rescue_place_takes_and_gives_a_plate_either_way(world, start):
    grip = "short" if start == "tecan" else "long"
    world.put("P1", start)
    world.grip(*pose(world, start))
    assert world.release(*pose(world, "rescue", grip)) == "placed"
    assert world.grip(*pose(world, "rescue")) == "P1"
    assert world.held_by() == grip                  # it lies as it was put down, so the jaws meet the same sides


# ---- the centrifuge's door

def test_only_the_open_bucket_can_be_reached(world):
    world.put("P1", "centrifuge.bucket1"), world.put("P2", "centrifuge.bucket2")
    here = pose(world, "centrifuge.bucket1")
    assert world.grip(*here) is None                                # the door is shut at the start
    world.expose("centrifuge", "centrifuge.bucket2")
    assert world.grip(*here) == "P2"
    world.expose("centrifuge", "centrifuge.bucket1")
    assert world.release(*here) == "crash"                          # bucket 1 is full
    world.expose("centrifuge", None)
    world.put("P3", "tecan")
    world.grip(*pose(world, "tecan"))
    assert world.release(*here) == "crash"                          # onto the shut door
    assert world.where("P3") == "floor" and world.at("centrifuge.bucket1") == "P1"


def test_expose_refuses_what_is_not_there(world):
    for station, place in (("tecan", None), ("centrifuge", "tecan"), ("centrifuge", "centrifuge.bucket3")):
        with pytest.raises((KeyError, ValueError)):
            world.expose(station, place)


# ---- machines, and the start

def test_a_machine_moves_a_plate(world):
    world.put("P1", "incubator.slot7")
    assert world.transfer("incubator", "incubator.slot7", "incubator.shovel") == "moved"
    assert world.transfer("incubator", "incubator.slot7", "incubator.shovel") == "nothing there"
    world.put("P2", "incubator")
    assert world.transfer("incubator", "incubator.shovel", "incubator") == "crash"
    assert world.at("incubator.shovel") == "P1" and world.at("incubator") == "P2"      # both stay


def test_two_names_of_one_spot():
    world = World(Room.load("f"))
    world.put("P1", "robot.out")
    assert world.at("robot.in") == world.at("robot.out") == "P1"
    assert world.where("P1") == "robot.in"
    assert world.transfer("robot", "robot.in", "robot.out") == "moved"     # nothing to do
    with pytest.raises(ValueError, match="robot.in: P1"):
        world.put("P2", "robot.in")


def test_wrong_requests_change_nothing(world):
    world.put("P1", "tecan")
    before = world.plates(), len(world.journal)
    for wrong in (lambda: world.put("P1", "sealer"), lambda: world.put("P2", "tecan"), lambda: world.put("P2", "oven"),
                  lambda: world.put("P2", "arm"), lambda: world.put("", "sealer"), lambda: world.at("floor"),
                  lambda: world.transfer("x", "tecan", "oven"), lambda: world.transfer("x", "oven", "tecan"),
                  lambda: world.transfer("x", "tecan", "arm"), lambda: world.transfer("x", "arm", "tecan")):
        with pytest.raises((KeyError, ValueError)):
            wrong()
    assert (world.plates(), len(world.journal)) == before


def test_the_journal_numbers_every_act(world):
    world.put("P1", "tecan", t=1.0)
    world.grip(*pose(world, "sealer"), t=2.0)
    world.grip(*pose(world, "tecan"), t=3.0)
    world.release(*pose(world, "sealer"), t=4.0)
    world.transfer("sealer", "sealer", "sealer.inside", t=5.0)
    world.expose("centrifuge", "centrifuge.bucket1")
    assert [entry["n"] for entry in world.journal] == [1, 2, 3, 4, 5, 6]
    assert [entry["t"] for entry in world.journal] == [1.0, 2.0, 3.0, 4.0, 5.0, None]
    assert [(e["act"], e["plate"], e["from"], e["to"], e["result"]) for e in world.journal[:5]] == [
        ("put", "P1", None, "tecan", "placed"), ("grip", None, None, None, "nothing there"),
        ("grip", "P1", "tecan", "arm", "gripped"), ("release", "P1", "arm", "sealer", "placed"),
        ("transfer", "P1", "sealer", "sealer.inside", "moved")]
    json.dumps(world.journal)


@pytest.mark.parametrize("version", ["g", "f"])
def test_random_acts_never_lose_or_double_a_plate(version):
    rng = random.Random(14)
    world = World(Room.load(version))
    places = sorted({*world.room.places(), *inner_places()})
    reachable = [place for place in world.room.places() if world.room.spot(place).grips]
    plates, results = set(), collections.Counter()

    def somewhere():
        place = rng.choice(reachable)
        at = pose(world, place, rng.choice(sorted(world.room.spot(place).grips)))
        return beside(at, dx=rng.choice([0, 0, 0, 1, 3, 50]), turn=rng.choice([0, 0, 0, 180, 90, 3]))

    def act():
        kind = rng.choice(["put", "grip", "release", "transfer", "expose"])
        if kind == "put":
            plate = f"P{rng.randrange(60)}"
            world.put(plate, rng.choice(places))
            plates.add(plate)
            return kind
        if kind == "grip":
            # mostly where a plate is, or almost nothing would ever be gripped
            full = [p for p in reachable if world.at(p)]
            spot = pose(world, rng.choice(full)) if full and rng.random() < 0.7 else somewhere()
            return kind, world.grip(*spot) is not None
        if kind == "release":
            return kind, world.release(*somewhere())
        if kind == "transfer":
            full = [entry["place"] for entry in world.plates().values() if entry["place"] not in (*MANY, "arm")]
            src = rng.choice(full) if full and rng.random() < 0.7 else rng.choice([*places, "oven"])
            return kind, world.transfer("test", src, rng.choice([*places, "gone", "oven"]))
        return kind, world.expose("centrifuge", rng.choice([None, "centrifuge.bucket1", "centrifuge.bucket2", "tecan"]))

    for _ in range(1000):
        try:
            results[act()] += 1
        except (KeyError, ValueError):
            results["refused"] += 1
        now = {plate: entry["place"] for plate, entry in world.plates().items()}
        assert set(now) == plates                                               # none lost, none invented
        single = [place for place in now.values() if place not in MANY]
        assert len(single) == len(set(single))                                  # never two at one place
        for plate, place in now.items():                                        # both ways of asking agree
            assert world.where(plate) == place and (place in MANY or world.at(place) == plate)
        assert sum(world.at(place) is not None for place in {world.canonical(p) for p in [*places, "arm"]}) == len(single)
    for wanted in ("put", "refused", ("grip", True), ("grip", False), ("release", "placed"), ("release", "crash"),
                   ("release", "fell"), ("transfer", "moved"), ("transfer", "crash"), ("transfer", "nothing there")):
        assert results[wanted] >= 5, (wanted, results)                          # the test really tried it


# ---- the server

def start_world(start_module, room="g", token="right"):
    return start_module(MODULE, secret={"token": token, "room": room})


async def test_the_client_has_the_same_methods(start_module):
    _, port = start_world(start_module)
    model = World(Room.load("g"))
    async with await WorldClient.connect(port, "right") as client:
        here, there = pose(model, "tecan"), pose(model, "sealer")
        await client.put("P1", "tecan", t=1.5)
        assert await client.at("tecan") == "P1"
        assert await client.grip(*here, t=2.5) == "P1"
        assert await client.held_by() == "short"
        assert await client.release(*there) == "placed"
        assert await client.grip(*here) is None
        assert await client.where("P1") == "sealer"
        assert await client.transfer("sealer", "sealer", "sealer.inside") == "moved"
        assert await client.expose("centrifuge", "centrifuge.bucket2") is None
        assert await client.plates() == {"P1": {"place": "sealer.inside", "turned": True}}     # the gripper made half a turn
        journal = await client.journal()
        assert [entry["act"] for entry in journal] == ["put", "grip", "release", "grip", "transfer", "expose"]
        assert journal[0]["t"] == 1.5
        with pytest.raises(RemoteError, match="oven"):
            await client.at("oven")


async def test_all_clients_see_one_world(start_module):
    _, port = start_world(start_module, room="f")
    one, two = await asyncio.gather(*(WorldClient.connect(port, "right") for _ in range(2)))
    async with one, two:
        await one.put("P1", "robot.out")
        assert await two.at("robot.in") == "P1"


async def test_a_wrong_token_gets_an_error_and_no_data(start_module):
    _, port = start_world(start_module)
    async with await WorldClient.connect(port, "right") as client:
        await client.put("P1", "tecan")
        for wrong in ("wrong", "", None, "rightt", "réght"):
            with pytest.raises(RemoteError, match="token") as caught:
                await asyncio.wait_for(WorldClient.connect(port, wrong), LIMIT)
            assert "right" not in str(caught.value).split()

        stranger = await JsonClient.connect(port)       # does not say hello, or says it wrongly and goes on
        try:
            with pytest.raises(RemoteError, match="token"):
                await stranger.call("hello", token="wrong")
            for op, fields in (("plates", {}), ("journal", {}), ("at", {"place": "tecan"}),
                               ("put", {"plate": "P2", "place": "sealer"}), ("nonsense", {})):
                with pytest.raises(RemoteError, match="token") as caught:
                    await stranger.call(op, **fields)
                assert "P1" not in str(caught.value)
        finally:
            await stranger.close()
        assert list(await client.plates()) == ["P1"]


async def test_only_the_named_questions_are_answered(start_module):
    _, port = start_world(start_module)
    stranger = await JsonClient.connect(port)
    try:
        await stranger.call("hello", token="right")
        for op in ("__init__", "room", "canonical", "_note", "nonsense"):
            with pytest.raises(RemoteError, match="unknown question"):
                await stranger.call(op)
    finally:
        await stranger.close()


@pytest.mark.parametrize("secret", [{}, {"room": "g"}, {"token": "", "room": "g"}, {"token": "right"}])
def test_no_start_without_token_and_room(start_module, secret):
    with pytest.raises(RuntimeError, match="did not start") as caught:
        start_module(MODULE, secret=secret)
    assert "right" not in str(caught.value)
