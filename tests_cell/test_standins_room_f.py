"""A new plate gets samples from the robot and is photographed, in room F, with the real mock servers."""

from tests_cell.lab_bench import cell  # noqa: F401
from tests_cell.standins_bench import sample_and_picture


async def test_sample_and_picture(cell):
    await sample_and_picture(cell, "f")
