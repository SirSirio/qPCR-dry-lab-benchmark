"""The pipetting robot's own gripper (iSWAP) on its ways outside the robot: it hits no machine, and it stays in the space that it reserves.

The arm never comes into this space while the gripper works: test_collisions_ways.py tries every way with the space filled.
"""

import numpy as np
import pytest

from src.cell.control.robot_gripper import NAME, space_outside
from src.cell.rooms.room import VERSIONS
from src.plr_collisions.boxes import gaps, solid_boxes, solids
from tests_cell.test_machines_stand import make

STEPS = 300
OWN = ("guides of ", "nest_in", "nest_out", "starlet_nest", "camera_reader: carrier")      # what holds the plate: it is put between them


def trips(version: str) -> list[tuple[str, str]]:
    outside = ("robot.in", "robot.out") if version == "g" else ("robot.in",)
    found = [trip for place in outside for trip in ((place, "robot.deck1"), ("robot.deck5", place))]
    return found + [("robot.in", "camera_reader"), ("camera_reader", "robot.in")] * (version == "f")


@pytest.mark.parametrize("version, start, target", [(version, *trip) for version in VERSIONS for trip in trips(version)])
async def test_it_hits_no_machine_and_stays_in_its_space(version, start, target):
    tree = make(version)
    await tree.watch()
    things = [box for root in (tree.tree, tree.unseen) for box in solid_boxes(root, {id(tree.robot)}, {id(one) for one in tree.pictures})]
    tree.add("P1", start)
    plate, hand = tree.tree.get_resource("P1"), tree.robot.iswap.gripper
    needs = space_outside(tree.robot, plate, tree.nest(target))
    film, ways = tree.gripper.carry(plate, tree.nest(target)).fit(12), {}
    for k in range(STEPS + 1):
        film.show(12 * k / STEPS)
        for number, (part, box) in enumerate(solids(hand, {})):
            ways.setdefault((box.name, box.size, "plate" if part is plate else number), []).append(box)
    near, spread = {}, []
    for (name, size, _), boxes in ways.items():
        x, y, z, turn = (np.array([getattr(box, side) for box in boxes]) for side in ("x", "y", "z", "turn"))
        for thing in things:
            gap = float(gaps(x, y, z, turn, size, thing).min())
            if gap < near.get((name, thing.name), 5):
                near[name, thing.name] = round(gap, 1)
        c, s = np.abs(np.cos(np.radians(turn))), np.abs(np.sin(np.radians(turn)))
        half = (c * size[0] + s * size[1]) / 2, (s * size[0] + c * size[1]) / 2, size[2] / 2       # of the upright box around it
        spread += [(x[k] - half[0][k], y[k] - half[1][k], z[k] - half[2], y[k] + half[1][k], z[k] + half[2])
                   for k in range(len(boxes)) if x[k] - half[0][k] < tree.room.boxes["starlet"][0]]
    own = {pair: gap for pair, gap in near.items() if pair[1].startswith(OWN)}
    others = {pair: gap for pair, gap in near.items() if pair not in own}
    assert min(own.values()) >= 0
    assert min(others.values(), default=5) >= 3, f"only the plate goes near the opening of the picture reader: {others}"
    assert version == "f" or not others
    [(left, front, low, _, deep, high)] = needs.values()
    assert list(needs) == [NAME] and spread
    outside = np.array(spread)
    assert np.all(outside[:, 0] >= left) and np.all(outside[:, 1] >= front) and np.all(outside[:, 3] <= front + deep), (outside.min(0), outside.max(0), needs)
    assert np.all(outside[:, 2] >= low - 0.5) and np.all(outside[:, 4] <= low + high), (outside.min(0), outside.max(0), needs)
