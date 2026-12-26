"""The arm takes and puts a plate at every place of room F where it can hold it by its short sides.

A file of its own, because files run side by side.
"""

from tests_cell.arm_bench import try_every_place


async def test_every_place(start_module, tmp_path):
    await try_every_place(start_module, tmp_path, "f", "short")
