"""The control program is killed hard while the arm holds a plate. The journal must tell the truth."""

import asyncio

from src.cell.control.journal import PlateList, read_journal
from tests_cell.lab_bench import LIMIT, assert_the_same_story, cell  # noqa: F401


async def test_the_journal_is_complete_after_the_program_was_killed(cell, start_module):
    bench = await cell("g", {"P1": "incubator"})
    program, _ = start_module("tests_cell.lab_child", secret={**bench.wanted, "journal_path": str(bench.journal)})

    async def until_the_arm_holds_it():
        while not (bench.journal.exists() and "in_hand" in bench.journal.read_text(encoding="utf-8")):
            assert program.poll() is None, "the program has ended by itself"
            await asyncio.sleep(0.01)
    await asyncio.wait_for(until_the_arm_holds_it(), LIMIT)
    program.kill()
    program.wait()
    lines = read_journal(bench.journal)
    assert [line["kind"] for line in lines] == ["appeared", "planned", "placed", "planned", "in_hand"]
    assert PlateList(lines).where("P1") == "arm" == await bench.world.where("P1")
    await assert_the_same_story(bench, lines)
