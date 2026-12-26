"""Collision reports in the lab that is simulated inside PyLabRobot: a healthy trip is silent, an obstacle stops the arm."""

import json

import pytest

from src.cell.control.arm import CollisionAhead
from src.cell.control.collisions import ArmWatch
from src.cell.control.places import Blocked
from src.cell.rooms.room import forward
from src.cell.times.motion import plan
from src.plr_collisions import Way
from src.plr_collisions.boxes import gaps, solid_boxes, solids
from tests_cell.simulated_bench import simulated        # noqa: F401 (a fixture)

BOX = {"forgotten box": (1560, 1500, 500, 60, 80, 120)}     # on the shelf of turn.middle, where the arm comes in from the left


async def test_a_healthy_trip_through_the_centrifuge_reports_nothing(simulated):
    async def experiment(lab, tree):
        await lab.move("P1", "centrifuge.bucket1")
        await lab.move("P2", "centrifuge.bucket2")          # both buckets are at the same opening
        await lab.move("P1", "incubator")
        assert lab.alarms == [] and lab.arm.watch.checks > 100
        assert lab.arm.watch.reported == []
    await simulated("g", {"P1": "incubator", "P2": "incubator"}, experiment)


async def test_the_arm_stops_before_a_forgotten_box(simulated, tmp_path):
    async def experiment(lab, tree):
        with pytest.raises(CollisionAhead) as stopped:
            await lab.move("P1", "centrifuge.bucket1")
        text = str(stopped.value)
        assert "would hit forgotten box at x 15" in text or "would hit forgotten box at x 16" in text, text
        assert "putting P1 to turn.middle" in text and "P1: incubator to centrifuge.bucket1" in text and "lab time" in text
        # the arm stands just before the contact, with the plate in its jaws, and nobody has to search for it
        assert lab.where("P1") == "arm" == tree.where("P1") and lab.alarms and text in lab.alarms[0]
        joints = await lab.arm.joints()
        x, y, height, _ = forward(*(joints[name] for name in ("rail", "z", "shoulder", "elbow", "wrist")))
        assert height == pytest.approx(535) and y < 1539, "on the way in, 10 mm higher than the place"
        box = next(box for box in solid_boxes(tree.tree) if box.name == "forgotten box")
        gap = min(gaps(part.x, part.y, part.z, part.turn, part.size, box)[0] for part in solid_boxes(tree.tree)
                  if part.name == "P1" or part.name.startswith("arm"))
        assert 5 <= gap < 40, "it has stopped before the margin, and not long before"
        with pytest.raises(Blocked, match="forgotten box"):         # and nobody uses the arm after it
            await lab.move("P1", "incubator")
    lines = await simulated("g", {"P1": "incubator"}, experiment, obstacles=BOX)
    [error] = [line for line in lines if line["kind"] == "error"]
    assert "forgotten box" in error["error"] and not any(line["kind"] == "uncertain" for line in lines)
    [line] = [json.loads(line) for line in (tmp_path / "collisions.jsonl").read_text(encoding="utf-8").splitlines()]
    assert line["kind"] == "collision" and line["thing"] == "forgotten box" and line["during"] == "putting P1 to turn.middle"
    assert line["t"] <= error["t"] + 1


async def test_a_box_in_front_of_the_plate_leaves_the_plate_where_it_was(simulated):
    async def experiment(lab, tree):
        with pytest.raises(CollisionAhead, match="taking P1 from tecan"):
            await lab.move("P1", "sealer")
        assert lab.where("P1") == "tecan" == tree.where("P1")
    await simulated("g", {"P1": "tecan"}, experiment, obstacles={"jar": (2300, 1290, 485, 40, 40, 80)})


async def test_a_stack_that_is_too_high_is_hit_by_what_passes_above(simulated):
    """The gripper goes 20 mm above the seat of the plate, so a neighbour of 45 mm is in the way of the arm, one of 10 mm is not."""
    def neighbour(height):
        return {"plate stack": (1600, 1500, 500, 60, 80, height)}

    async def fine(lab, tree):
        await lab.move("P1", "turn.middle")

    async def hit(lab, tree):
        with pytest.raises(CollisionAhead, match="plate stack"):
            await lab.move("P1", "turn.middle")
    await simulated("g", {"P1": "incubator"}, fine, obstacles=neighbour(3))
    await simulated("g", {"P1": "incubator"}, hit, obstacles=neighbour(45))


async def test_very_close_is_noted_and_the_trip_goes_on(simulated, tmp_path):
    async def experiment(lab, tree):
        await lab.move("P1", "tecan")
        assert lab.alarms == []
        assert [(found["kind"], found["thing"]) for found in lab.arm.watch.reported][:1] == [("very close", "near thing")]
    # the outer side of an open finger is 78 mm beside the middle of the plate: at x 2403
    await simulated("g", {"P1": "incubator"}, experiment, obstacles={"near thing": (2406, 1300, 485, 30, 60, 60)})
    assert "near thing" in (tmp_path / "collisions.jsonl").read_text(encoding="utf-8")


def loose(arm) -> set[int]:
    """All parts of the arm, so that none is left out because it is inside another one just now."""
    device = arm.device
    return {id(part) for part in (device, *device.get_all_children())}


async def test_the_check_and_the_simulated_arm_agree_about_every_place(simulated):
    """The check works out in advance where every part will be. After the move PyLabRobot's tree must say the same."""
    async def experiment(lab, tree):
        arm, seen = lab.arm, []
        look = arm.watch.look

        def follow(known, goal, *more):
            seen.append(Way(arm.watch._moves(known, goal)).tracks([1]))
            return look(known, goal, *more)
        arm.watch.look = follow
        drive = arm._drive

        async def then_compare(limit, call, target):
            before = len(seen)
            await drive(limit, call, target)
            if len(seen) > before:
                really = [box for _, box in solids(tree.tree.get_resource("arm"), {}, loose=loose(arm))]
                for name in {track.name for track in seen[-1]}:
                    mine = [track[0] for track in seen[-1] if track.name == name]
                    for a, b in zip(mine, [box for box in really if box.name == name], strict=True):
                        assert (a.x, a.y, a.z) == pytest.approx((b.x, b.y, b.z), abs=0.01), (name, limit)
        arm._drive = then_compare
        await lab.move("P1", "turn.middle")
        assert len(seen) > 40
    await simulated("g", {"P1": "incubator"}, experiment)


async def test_without_its_exceptions_the_check_would_report_the_meant_contacts(simulated, monkeypatch):
    """Damage test: the short list of exceptions is really used, and only the centrifuge needs an opening."""
    monkeypatch.setattr(ArmWatch, "_meant", lambda self, known, goal: [])

    async def experiment(lab, tree):
        await lab.arm.pick("P1", lab.room.spot("tecan"), "short")
        assert {found["kind"] for found in lab.arm.watch.reported} == {"very close", "touches"}
        assert {found["thing"] for found in lab.arm.watch.reported} >= {"plate P1", "the Tecan reader (frame of the tray with its rim, tray out)"}
        with pytest.raises(CollisionAhead, match="would hit the centrifuge"):
            await lab.arm.place("P1", lab.room.spot("centrifuge.bucket1"), "short")
    await simulated("g", {"P1": "tecan"}, experiment)


async def test_a_shut_centrifuge_is_a_wall(simulated):
    async def experiment(lab, tree):
        await lab.arm.pick("P1", lab.room.spot("tecan"), "short")
        with pytest.raises(CollisionAhead, match="would hit the centrifuge's door"):      # nobody has opened the door
            await lab.arm.place("P1", lab.room.spot("centrifuge.bucket1"), "short")
    await simulated("g", {"P1": "tecan"}, experiment)


def test_the_lab_time_of_a_point_on_the_way():
    for way, speeds in ((1000, 100), (10, 1000)):               # a long move, and one that brakes before it is fast
        motion = plan([0], [way], 50, [speeds], [200], deceleration=50)
        for part in (0, 0.01, 0.3, 0.5, 0.9, 0.999, 1):
            assert motion.at(motion.time_of(part))[0] == pytest.approx(way * part, abs=1e-6)


def test_the_robots_left_side_is_open_as_in_our_design():
    """PyLabRobot's STARlet comes with a housing at its left side, unless one says no. The plate spots would be inside of it."""
    from pylabrobot.legacy.centrifuge import MicroSpin
    from pylabrobot.legacy.centrifuge.chatterbox import CentrifugeChatterboxBackend
    from pylabrobot.legacy.storage import IncubatorChatterboxBackend

    from src.cell.control.simulated_room import SimulatedRoom
    from src.cell.rooms.room import Room
    room = Room.load("g")
    tree = SimulatedRoom(room, {store: IncubatorChatterboxBackend() for store in ("incubator", "cold")},
                         MicroSpin("centrifuge", host="", backend=CentrifugeChatterboxBackend()))
    assert tree.tree.get_resource("robot").left_extension_housing is None
