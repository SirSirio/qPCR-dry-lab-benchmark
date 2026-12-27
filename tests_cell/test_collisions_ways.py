"""Every checked way of the arm to every place, with a plate standing there or in the jaws: nothing may be hit.

Slow, about 2 minutes for both rooms. Run it after a change of the layout or of the ways:
python -m pytest tests_cell/test_collisions_ways.py -m slow
"""

import dataclasses
import json

import pytest
from pylabrobot.legacy.centrifuge import MicroSpin
from pylabrobot.resources import Coordinate, Resource

from src.cell.control.collisions import ArmWatch
from src.cell.control.places import STORES
from src.cell.control.robot_gripper import space_outside
from src.cell.control.simulated import SimulatedArm, TimedCentrifuge, TimedIncubator
from src.cell.control.simulated_room import SimulatedRoom
from src.cell.rooms.export import HIT_THE_PLATE, WAYS
from src.cell.rooms.room import Room, Way
from tests_cell.test_machines_stand import make


class NoClock:
    """Work takes no time."""
    t = 0.0

    async def work(self, seconds, since=None, scenes=None):
        self.t += seconds

    async def now(self):
        return self.t


async def go_everywhere(version: str, place: str, grips: dict, gripper_at: str | None = None) -> ArmWatch:
    """Take a plate at `place` and put it down again, once for every way in `grips`. Meanwhile the pipetting robot's own gripper works at `gripper_at`:
    all the space that it needs there is full."""
    room, clock = Room.load(version), NoClock()
    tree = SimulatedRoom(room, {store: TimedIncubator(clock) for store in STORES},
                         MicroSpin("centrifuge", host="", backend=TimedCentrifuge(clock)))
    watch = ArmWatch(tree)
    arm = SimulatedArm(tree, clock, watch)
    await arm.start()
    spot, tree.at_door = room.spot(place), place
    if gripper_at:
        for name, (x, y, z, *size) in space_of_the_gripper(version, gripper_at):
            tree.unseen.assign_child_resource(Resource(name, *size), Coordinate(x, y, z))
    for grip, ways in grips.items():
        tree.add("P1", place)
        plate = tree.tree.get_resource("P1")
        if place not in STORES:             # lay it so that these sides fit
            nest, across = plate.parent, ways[0].inward[1] != 0
            plate.unassign()
            plate.rotate_to(z=((90 if across == (grip == "long") else 0) - nest.get_absolute_rotation().z) % 360)
            nest.assign_child_resource(plate)
        for way in ways:
            only = dataclasses.replace(spot, grips={grip: [way]})
            await arm.pick("P1", only, grip)
            await arm.place("P1", only, grip)
        plate.unassign()
    return watch


def space_of_the_gripper(version: str, place: str) -> list[tuple]:
    """In room F the gripper also goes from here to the picture reader. The lock of `place` is held all the time, the arm's lock is not."""
    tree = make(version)
    tree.add("P1", place)
    target = "camera_reader" if version == "f" else "robot.deck1"
    return list(space_outside(tree.robot, tree.tree.get_resource("P1"), tree.nest(target)).items())


LOCKED_TOGETHER = "robot.in", "robot.out"       # while the gripper works at the first one, nobody may use the second: standins.py, `take_in`
PLACES = [(version, place) for version in "gf" for place, spot in ((name, Room.load(version).spot(name)) for name in Room.load(version).places())
          if spot.grips and Room.load(version).canonical(place) == place and place not in ("waste", "centrifuge.bucket2")]


@pytest.mark.slow
@pytest.mark.parametrize("version, place", PLACES)
async def test_no_way_hits_anything(version, place):
    """And while the arm is there, the pipetting robot's own gripper may be at any place that the arm has not locked."""
    working = [other for other in dict.fromkeys(map(Room.load(version).canonical, ("robot.in", "robot.out"))) if other != place]
    others = [other for other in working if (other, place) != LOCKED_TOGETHER]
    for gripper_at in others or [None]:
        watch = await go_everywhere(version, place, Room.load(version).spot(place).grips, gripper_at)
        look_at(watch)


def look_at(watch: ArmWatch) -> None:
    assert watch.checks > 40        # a collision would have ended the trip with an error
    print([found["text"] for found in watch.reported])
    assert watch.reported == [], "nothing is nearer than 5 mm"


async def test_why_taking_in_locks_both_spots_of_the_robot():
    """The arm goes to robot.out over robot.in, and there would be the gripper."""
    with pytest.raises(Exception, match="would hit the pipetting robot's own gripper"):
        await go_everywhere("g", "robot.out", Room.load("g").spot("robot.out").grips, "robot.in")


@pytest.mark.parametrize("rail", HIT_THE_PLATE["turn.middle", "long"])
async def test_the_two_ways_that_are_left_out_do_hit_the_plate(rail):
    """Why export.py leaves them out. They are still in the drawing of the ways."""
    [way] = [way for path in json.loads((WAYS / "paths_g.json").read_text(encoding="utf-8"))["paths"]
             if path["station"].startswith("turning place, middle") and path["grip"].startswith("long")
             for way in path["ways"] if way["s"] - 1452 == rail]
    with pytest.raises(Exception, match="would hit plate P1"):
        await go_everywhere("g", "turn.middle", {"long": [Way(rail, [tuple(joints) for joints in way["way"]], (1, 0))]})
