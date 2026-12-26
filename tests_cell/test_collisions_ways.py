"""Every checked way of the arm to every place, with a plate standing there or in the jaws: nothing may be hit.

Slow, about 2 minutes for both rooms. Run it after a change of the layout or of the ways:
python -m pytest tests_cell/test_collisions_ways.py -m slow
"""

import dataclasses
import json

import pytest
from pylabrobot.legacy.centrifuge import MicroSpin

from src.cell.control.collisions import ArmWatch
from src.cell.control.places import STORES
from src.cell.control.simulated import SimulatedArm, TimedCentrifuge, TimedIncubator
from src.cell.control.simulated_room import SimulatedRoom
from src.cell.rooms.export import HIT_THE_PLATE, HIT_THE_STATION, WAYS
from src.cell.rooms.room import Room, Way


class NoClock:
    """Work takes no time."""
    t = 0.0

    async def work(self, seconds, since=None):
        self.t += seconds

    async def now(self):
        return self.t


async def go_everywhere(version: str, place: str, grips: dict) -> ArmWatch:
    """Take a plate at `place` and put it down again, once for every way in `grips`."""
    room, clock = Room.load(version), NoClock()
    tree = SimulatedRoom(room, {store: TimedIncubator(clock) for store in STORES},
                         MicroSpin("centrifuge", host="", backend=TimedCentrifuge(clock)))
    watch = ArmWatch(tree)
    arm = SimulatedArm(tree, clock, watch)
    await arm.start()
    spot, tree.at_door = room.spot(place), place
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


# What is known to be nearer than 5 mm, without contact: room and place -> thing and mm. docs/plr-collisions.md tells more.
VERY_CLOSE = {("g", "robot.in"): {"the pipetting robot": 4.5}, ("f", "robot.in"): {"the pipetting robot": 4.5}, ("f", "turn.right"): {"plate P1": 3.0}}
PLACES = [(version, place) for version in "gf" for place, spot in ((name, Room.load(version).spot(name)) for name in Room.load(version).places())
          if spot.grips and Room.load(version).canonical(place) == place and place not in ("waste", "centrifuge.bucket2")]


@pytest.mark.slow
@pytest.mark.parametrize("version, place", PLACES)
async def test_no_way_hits_anything(version, place):
    watch = await go_everywhere(version, place, Room.load(version).spot(place).grips)
    assert watch.checks > 40        # a collision would have ended the trip with an error
    print([found["text"] for found in watch.reported])
    assert {found["thing"]: found["gap"] for found in watch.reported} == VERY_CLOSE.get((version, place), {})


@pytest.mark.parametrize("rail", HIT_THE_PLATE["turn.middle", "long"])
async def test_the_two_ways_that_are_left_out_do_hit_the_plate(rail):
    """Why export.py leaves them out. They are still in the drawing of the ways."""
    [way] = [way for path in json.loads((WAYS / "paths_g.json").read_text(encoding="utf-8"))["paths"]
             if path["station"].startswith("turning place, middle") and path["grip"].startswith("long")
             for way in path["ways"] if way["s"] - 1452 == rail]
    with pytest.raises(Exception, match="would hit plate P1"):
        await go_everywhere("g", "turn.middle", {"long": [Way(rail, [tuple(joints) for joints in way["way"]], (1, 0))]})


async def test_the_way_past_the_warm_incubator_does_hit_its_station():
    [rail] = HIT_THE_STATION["camera_reader", "long"]
    [way] = [way for path in json.loads((WAYS / "paths_g.json").read_text(encoding="utf-8"))["paths"] if path["station"] == "Cytation 5"
             for way in path["ways"] if way["s"] - 1452 == rail]
    with pytest.raises(Exception, match="would hit the incubator"):
        await go_everywhere("g", "camera_reader", {"long": [Way(rail, [tuple(joints) for joints in way["way"]], (0, 1))]})
