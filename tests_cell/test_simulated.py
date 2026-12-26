"""The lab simulated only inside PyLabRobot: plates hang in one tree, and no place holds two."""

import asyncio
import math

import pytest
from pylabrobot.legacy.centrifuge import MicroSpin
from pylabrobot.legacy.centrifuge.chatterbox import CentrifugeChatterboxBackend
from pylabrobot.legacy.storage import IncubatorChatterboxBackend
from pylabrobot.resources import Coordinate, Resource

from src.cell.control.places import STORES, PlaceError
from src.cell.control.simulated_room import PlaceTaken, SimulatedRoom
from src.cell.rooms.room import GRIP_ABOVE_SEAT, JAW_WIDTH, Room
from tests_cell.simulated_bench import simulated        # noqa: F401 (a fixture)


@pytest.mark.parametrize("room, bucket", [("g", 1), ("f", 2)])
async def test_a_plate_is_spun_and_goes_home(simulated, room, bucket, capsys):
    states = []

    async def experiment(lab, tree):
        await lab.move("P1", f"centrifuge.bucket{bucket}")
        assert tree.tree.get_resource("P1").parent is getattr(tree.centrifuge, f"bucket{bucket}")
        await lab.centrifuge.spin(g=300, duration=60)
        await lab.move("P1", "incubator")
        assert tree.tree.get_resource("P1").parent is tree.incubators["incubator"].racks[0].sites[1]
        assert lab.where("P1") == "incubator.slot2" and 2 < lab.longest_outside("P1") < 15
        states.append(await lab.state())
    await simulated(room, {"P1": "incubator.slot2"}, experiment)
    [state] = states
    assert state["arm"]["jaws"]["holds"] is None and state["alarms"] == []
    for name in ("arm", "incubator", "centrifuge"):
        messages = state["machines"][name]["last_messages"]
        assert messages and all(line.startswith("(simulated) ") for line in messages), name
    assert capsys.readouterr().out == "", "PyLabRobot's simulators print; that must not reach the terminal"


async def test_an_occupied_place_is_refused(simulated):
    async def experiment(lab, tree):
        await lab.incubator.fetch("P4")
        with pytest.raises(PlaceError, match="P1.*tecan.*P2"):              # by the lab, before anything moves
            await lab.move("P1", "tecan")
        with pytest.raises(PlaceTaken, match="P2 cannot go to rescue: P3 is there"):       # and by the machines themselves
            await lab.arm.place("P2", lab.room.spot("rescue"), "short")
        with pytest.raises(PlaceTaken, match="P1 cannot go to incubator: P4 is there"):
            await lab.incubator.fetch("P1")
        answer = await lab.tecan._connection.call("carry", machine="tecan", src="tecan", dst="sealer")
        assert answer["result"] == "P2 cannot go to sealer: P5 is there"
        assert {plate: tree.where(plate) for plate in ("P1", "P2", "P3", "P4", "P5")} == {
            "P1": "incubator.slot1", "P2": "tecan", "P3": "rescue", "P4": "incubator", "P5": "sealer"}
    await simulated("g", {"P1": "incubator", "P2": "tecan", "P3": "rescue", "P4": "incubator", "P5": "sealer"}, experiment)


@pytest.mark.parametrize("version", "gf")
def test_at_every_place_the_arm_finds_the_right_sides_of_a_plate(version):
    """The tree alone, without lab and clock. A plate is put to every place, and the jaws close there from every side."""
    room = Room.load(version)
    tree = SimulatedRoom(room, {store: IncubatorChatterboxBackend() for store in STORES},
                         MicroSpin("centrifuge", host="", backend=CentrifugeChatterboxBackend()))
    tree.add_arm(Resource("arm", 1, 1, 1), hand := Resource("hand", 1, 1, 1))
    tree.tree.assign_child_resource(hand, Coordinate(1000, 1000, 1000))
    for place in {room.canonical(place) for place in room.places()} - {"waste"}:
        spot, tree.at_door = room.spot(place), place
        for sides, ways in list(spot.grips.items())[:1]:        # at some places the plate may lie in both directions
            x, y = ways[0].inward
            tree.add("P1", place)
            assert tree.grip(spot.x, spot.y, spot.seat + GRIP_ABOVE_SEAT, math.degrees(math.atan2(y, x))) == JAW_WIDTH[sides], place
            assert tree.where("P1") == "arm"
            tree.let_go()
            assert tree.where("P1") == place
            tree.tree.get_resource("P1").unassign()


async def test_somebody_who_watches_sees_the_arm_on_its_way(simulated, monkeypatch):
    """Without a viewer the tree jumps from the start of a move to its end. The time between two pictures is counted here, not waited for."""
    async def experiment(lab, tree):
        arm, moves = lab.arm, []
        follow, move = arm._follow, tree.move_arm

        async def in_small_steps(passing, closing):
            motion, places = arm._motion, []

            class Tenths:                       # every look at the clock is a tenth of a lab second later
                t = motion.start

                async def now(self):
                    self.t += 0.1
                    if self.t >= motion.end:
                        over.set_result(None)
                    return min(self.t, motion.end)

            def seen(rail):
                move(rail)
                hand = tree.tree.get_resource("arm_gripper")
                places.append((hand.get_absolute_location(), hand.jaw_width))
            over = asyncio.get_running_loop().create_future()
            clock, arm._clock, tree.move_arm = arm._clock, Tenths(), seen
            try:
                await follow(over, closing)
            finally:
                arm._clock, tree.move_arm = clock, move
            moves.append((closing, motion, places))
        arm._follow, arm.watched = in_small_steps, True
        await arm.pick("P1", lab.room.spot("tecan"), "short")
        rail = max((places for _, _, places in moves), key=len)
        ways = [math.dist((a.x, a.y, a.z), (b.x, b.y, b.z)) for (a, _), (b, _) in zip(rail, rail[1:])]
        assert len(rail) > 20 and 0 < max(ways) < 0.1 * 1200, "never more than the arm can do in a tenth of a second"
        turning = max((places for _, motion, places in moves if motion.begin[5] == motion.target[5]), key=len)
        assert len({(round(at.x), round(at.y)) for at, _ in turning}) > len(turning) / 2, "also when only the joints turn"
        [(shut, closing)] = [(motion.target[4], places) for closing, motion, places in moves if closing]
        assert shut < 100 and min(width for _, width in closing) == JAW_WIDTH["short"], "the jaws stop at the plate, not at the end of their way"
        for _, motion, places in moves:
            assert len(places) >= motion.seconds / 0.1 - 1
    monkeypatch.setattr("src.cell.control.simulated.PICTURE", 0)
    await simulated("g", {"P1": "tecan"}, experiment)
