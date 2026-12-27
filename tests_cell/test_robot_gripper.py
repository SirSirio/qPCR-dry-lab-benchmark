"""The pipetting robot's own gripper in the simulated lab: PyLabRobot's drawing of it carries the plate."""

import pytest

from src.cell.control.robot_gripper import NAME
from src.cell.control.standins import DECK as DECK_PLACES
from src.cell.rooms.room import VERSIONS
from tests_cell.simulated_bench import simulated        # noqa: F401 (a fixture)
from tests_cell.test_machines_stand import make
from tests_cell.test_motions import longest_leap, middle, watch


@pytest.fixture(params=VERSIONS)
async def tree(request):
    room = make(request.param)
    await room.watch()
    return room


def places(tree) -> list[str]:
    """All that it has to reach: the plate spots at its left side, its deck, and in room F the picture reader."""
    return [*dict.fromkeys(map(tree.room.canonical, ("robot.in", "robot.out"))), *DECK_PLACES] + ["camera_reader"] * (tree.room.version == "f")


async def test_it_carries_a_plate_between_all_its_places(tree):
    hand = tree.robot.iswap.gripper
    for start in places(tree):
        for target in places(tree):
            if start == target or start in DECK_PLACES and target in DECK_PLACES:
                continue
            tree.add("P1", start)
            plate = tree.tree.get_resource("P1")
            film = tree.gripper.carry(plate, tree.nest(target))
            seen = watch(film, 12, lambda: (middle(plate), plate.parent is hand, grip_error(hand, plate)), 240)
            assert plate.parent is tree.nest(target), (start, target)
            assert longest_leap([at for at, _, _ in seen]) < 60, "it is carried, it does not jump"
            held = [error for _, in_hand, error in seen if in_hand]
            assert len(held) > 50 and max(held) < 0.1, "the plate is in the middle of the jaws all the way"
            assert middle(plate) == pytest.approx(middle(tree.nest(target))[:2] + (middle(plate)[2],), abs=0.5), "PyLabRobot's carrier has 0.4 mm of play"
            plate.unassign()


def grip_error(hand, plate) -> float:
    """How far the plate is from the middle between the two pads, seen from above, in mm."""
    left, right = (middle(finger.children[0]) for finger in hand.fingers)
    return abs((left[1] + right[1]) / 2 - middle(plate)[1])


async def test_it_says_what_it_cannot_reach(tree):
    for x, y, seat in ((743, 1400, 1000), (300, 1700, 1000), (743, 1700, 700)):
        with pytest.raises(ValueError, match="does not reach"):
            tree.gripper.pose(x, y, seat, 85.48)


async def test_nobody_looks_so_nothing_is_set_up(simulated):
    async def experiment(lab, tree):
        await lab.robot.take_in("P1")
        assert tree.gripper is None and tree.where("P1") == "robot.deck1"
        await tree.watch()
        await lab.robot.put_out("P1")
        assert tree.gripper and tree.where("P1") == "robot.out"
    await simulated("g", {"P1": "robot.in"}, experiment)


@pytest.mark.parametrize("room", VERSIONS)
async def test_the_arm_and_the_gripper_take_turns(simulated, room):
    """While the gripper takes a plate from robot.in, the arm waits, also for robot.out: its way there goes over robot.in."""
    async def experiment(lab, tree):
        await lab.robot.put_out("P2")
        if lab.room.canonical("robot.out") == "robot.in":
            await lab.robot.take_in("P2")
            return
        busy, seen = lab.robot.bring, []

        async def bring(doing, *more):
            seen.append((doing, lab.locks.owner("robot.in"), lab.locks.owner("robot.out")))
            await busy(doing, *more)
        lab.robot.bring = bring
        await lab.together(lab.robot.take_in("P1"), lab.move("P2", "turn.right"))
        assert seen == [("taking in", "the robot", "the robot")]
    await simulated(room, {"P2": "robot.deck2"} | ({"P1": "robot.in"} if room == "g" else {}), experiment)


async def test_its_space_is_full_for_the_arm_while_it_works(simulated):
    async def experiment(lab, tree):
        full = []
        unseen = tree.unseen.assign_child_resource
        tree.unseen.assign_child_resource = lambda piece, *more: (full.append(piece.name), unseen(piece, *more))
        await lab.robot.take_in("P1")
        assert full == [NAME] and not tree.unseen.has_resource(NAME)
    await simulated("f", {"P1": "robot.in"}, experiment)
