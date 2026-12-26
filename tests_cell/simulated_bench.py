"""The lab that is simulated inside PyLabRobot: a real clock process, and nothing else beside the test itself."""

import asyncio
import itertools

import pytest

from src.cell.clock.client import Clock
from src.cell.control.lab import Lab
from src.cell.control.simulated import Simulation

LIMIT = 100     # real seconds; only a mistake ever needs this long


@pytest.fixture
async def simulated(start_module, tmp_path):
    """`await simulated(room, plates, experiment)` runs `experiment(lab, tree)` and gives the lines of the journal.
    `obstacles`: name -> (x, y, z, width, depth, height), things that stand in the room, too.

    After every line that moves a plate, the plate must hang in PyLabRobot's tree where the program believes it.
    """
    count = itertools.count()

    async def run(room: str, plates: dict[str, str], experiment, obstacles=None) -> list[dict]:
        _, port = start_module("src.cell.clock.server", "--speed", "200")
        clock = await Clock.connect(port, "test")
        await clock.resume()
        await clock.close()
        simulation, lines, wrong = Simulation(tmp_path / "collisions.jsonl", obstacles), [], []
        lab = await Lab.connect(room, {}, port, plates, tmp_path / f"journal-{next(count)}.jsonl", more_machines=simulation.machines)
        tree = simulation.room

        def look(line):         # `Lab` only logs an error in here, so it is kept for the end
            lines.append(line)
            if line["kind"] in ("placed", "in_hand", "appeared") and tree.where(line["plate"]) != lab.where(line["plate"]):
                wrong.append((line, tree.where(line["plate"])))
        lab.changed.append(look)
        try:
            await experiment(lab, tree)
        finally:
            await lab.close()
        assert wrong == []
        return lines

    async def limited(*arguments, **more):
        return await asyncio.wait_for(run(*arguments, **more), LIMIT)
    yield limited
