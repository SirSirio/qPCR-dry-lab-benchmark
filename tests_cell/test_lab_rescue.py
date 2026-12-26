"""Plates that stop at the rescue place, with the real mock servers: the world knows how a plate really lies there."""

import pytest

from src.cell.control.journal import read_journal
from tests_cell.lab_bench import assert_safe_moves, assert_the_same_story, cell, run  # noqa: F401


@pytest.mark.parametrize("room, start, way", [("g", "tecan", ["rescue", "incubator"]), ("f", "rescue", ["incubator"]),
                                              ("g", "incubator", ["rescue", "tecan"])])
async def test_a_stop_at_the_rescue_place(cell, room, start, way):
    """There the arm must take a plate by the same sides as before: it cannot come from another direction."""
    bench = await cell(room, {"P1": start})

    async def experiment(lab):
        for place in way:
            await lab.move("P1", place)
    await run(bench, experiment)
    await assert_the_same_story(bench, read_journal(bench.journal))
    assert_safe_moves(bench)
