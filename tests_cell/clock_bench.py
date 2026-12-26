"""What the test files of the lab clock share. The clock is always a real process."""

import asyncio

import pytest

LIMIT = 15      # real seconds; only a broken clock ever needs this long
DAY = 24 * 3600


@pytest.fixture
def start_clock(start_module):
    """start_clock(speed) -> port"""
    return lambda speed: start_module("src.cell.clock.server", "--speed", str(speed))[1]


def limited(test):
    """Fail instead of hanging. Around the whole test, because wait_for runs what it gets in a new task,
    and the clock counts per task."""
    async def run(start_clock):
        await asyncio.wait_for(test(start_clock), LIMIT)
    run.__name__, run.__doc__ = test.__name__, test.__doc__
    return run


async def start_tasks(*coroutines) -> list[asyncio.Task]:
    """Start them and let each run until it waits for an answer."""
    tasks = [asyncio.create_task(coroutine) for coroutine in coroutines]
    await asyncio.sleep(0)
    return tasks
