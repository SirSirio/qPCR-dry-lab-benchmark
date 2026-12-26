"""The whole control program with the real mock servers and the unmodified drivers: the program and the world tell the same.

The long runs: `python -m pytest tests_cell -m slow`
"""

import asyncio
import random

import pytest

from src.cell.control.journal import read_journal
from src.cell.control.places import PlaceError
from tests_cell.lab_bench import assert_safe_moves, assert_the_same_story, cell, run  # noqa: F401


async def test_two_plates_that_want_each_others_place(cell):
    """P1 is in the centrifuge. P2 wants to go there, and P1 wants to go to the incubator, where P2 is."""
    bench = await cell("g", {"P1": "centrifuge.bucket1", "P2": "incubator"})
    states = []

    async def experiment(lab):
        lab.changed.append(lambda line: states.append(asyncio.ensure_future(lab.state())))
        await lab.together(lab.move("P2", "centrifuge.bucket1"), lab.move("P1", "incubator"))
        await lab.centrifuge.spin(g=300, duration=60)
        assert lab.where("P1") == "incubator.slot2" and lab.where("P2") == "centrifuge.bucket1"
        assert lab.minutes_outside("P1") == 0 < lab.minutes_outside("P2") < 30
        await asyncio.wait(states)
    await run(bench, experiment)
    lines = read_journal(bench.journal)
    await assert_the_same_story(bench, lines)
    assert_safe_moves(bench)
    assert lines[-1]["kind"] == "spun" and lines[-1]["plates"] == {"centrifuge.bucket1": "P2"}
    assert [line["t"] for line in lines] == sorted(line["t"] for line in lines)
    held = [state.result() for state in states if state.result()["arm"]["jaws"]["holds"]]
    assert {state["arm"]["jaws"]["holds"] for state in held} == {"P1", "P2"}
    assert all(state["arm"]["jaws"]["width"] > 80 for state in held)


async def test_gather_with_a_sleep_says_what_to_write(cell):
    bench = await cell("g", {})

    async def experiment(lab):
        with pytest.raises(PlaceError, match="lab.together"):
            await asyncio.gather(lab.sleep(3600), lab.sleep_until(7200))
        await lab.together(lab.sleep(3600), lab.sleep_until(7200))
        await lab.sleep(3600)
        assert await lab.clock.now() >= 3 * 3600
    await run(bench, experiment)


@pytest.mark.slow
@pytest.mark.parametrize("room", "gf")
async def test_four_plates_with_few_places(cell, room):
    bench = await cell(room, {"P1": "centrifuge.bucket1", "P2": "incubator", "P3": "incubator", "P4": "sealer"})
    chance = random.Random(room)

    async def there_and_back(lab, plate, place):
        await lab.sleep_until(chance.randrange(0, 600))
        if lab.where(plate) != "incubator.slot1":
            await lab.move(plate, "incubator")
        await lab.move(plate, place)
        await lab.centrifuge.spin(g=300, duration=60)
        await lab.move(plate, "incubator")

    async def experiment(lab):
        await lab.together(there_and_back(lab, "P1", "centrifuge.bucket1"), there_and_back(lab, "P2", "centrifuge.bucket1"),
                           there_and_back(lab, "P3", "tecan"), there_and_back(lab, "P4", "centrifuge.bucket2"))
        assert {lab.where(f"P{k}").split(".")[0] for k in range(1, 5)} == {"incubator"}
    await run(bench, experiment)
    await assert_the_same_story(bench, read_journal(bench.journal))
    assert_safe_moves(bench)
