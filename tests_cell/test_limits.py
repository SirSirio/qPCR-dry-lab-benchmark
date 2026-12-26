"""Our own time limit for a command, in lab time, with a real clock process."""

import asyncio
import contextlib
import time

import pytest

from src.cell.clock.client import Clock
from src.cell.control.limits import TooSlow, within

REAL_LIMIT = 15     # real seconds; only a mistake ever needs this long
DAY = 24 * 3600


@pytest.fixture
def start_clock(start_module):
    """await start_clock(speed) -> a running Clock; `paused=True` leaves it as it starts."""
    async def start(speed, paused=False):
        clock = await Clock.connect(start_module("src.cell.clock.server", "--speed", str(speed))[1], "test")
        if not paused:
            await clock.resume()
        return clock
    return start


@contextlib.asynccontextmanager
async def another_machine_works(clock):
    """So that lab time runs at the chosen speed, although our own machine is silent."""
    working = asyncio.create_task(clock.work(DAY))
    try:
        yield
    finally:
        working.cancel()
        await asyncio.gather(working, return_exceptions=True)


async def answer_after(real_seconds, answer="OK!"):
    """A machine that is known to nobody at the clock: only the wire takes time."""
    await asyncio.sleep(real_seconds)
    return answer


async def test_the_answer_of_a_healthy_command_comes_through(start_clock):
    clock = await start_clock(200)
    assert await within(clock, 60, "a test", clock.work(5, since=0)) == 5
    await clock.close()


async def test_an_error_of_the_machine_comes_through(start_clock):
    async def refused():
        raise ValueError("not homed")

    clock = await start_clock(200)
    with pytest.raises(ValueError, match="not homed"):
        await within(clock, 60, "a test", refused())
    await clock.close()


async def test_a_command_without_an_answer_ends_after_its_lab_time(start_clock):
    sent, ended = [], []

    async def hangs():
        sent.append("spin")
        try:
            await asyncio.Event().wait()
        finally:
            ended.append("spin")

    clock = await start_clock(200)
    async with another_machine_works(clock):
        begin = await clock.now()
        with pytest.raises(TooSlow, match="the spin .* 100 lab seconds") as error:
            await within(clock, 100, "the spin", hangs())
        assert 100 <= await clock.now() - begin < 150
    assert (error.value.what, error.value.seconds) == ("the spin", 100)
    assert sent == ended == ["spin"], "sent once, and given up"
    await clock.close()


async def test_the_limit_passes_in_real_seconds_if_no_machine_works(start_clock):
    """The driver's own waits then cost little lab time. The price: a silent machine is noticed late."""
    clock = await start_clock(200)
    assert await within(clock, 5, "a test", answer_after(0.3)) == "OK!", "at speed 200 this would be 60 lab seconds"
    begin = time.perf_counter()
    with pytest.raises(TooSlow):
        await within(clock, 0.5, "a test", asyncio.Event().wait())
    assert 0.5 <= time.perf_counter() - begin < 1
    await clock.close()


async def test_the_clock_does_not_jump_while_an_answer_is_on_its_way(start_clock):
    """The trap: the machine is ready, its answer is not here yet, and everybody else sleeps. A clock that
    jumps now goes straight to the limit, and a healthy command fails."""
    async def answer_while_others_sleep():
        sleepers.append(asyncio.create_task(clock.sleep_until(DAY)))
        await asyncio.sleep(0.3)
        return await clock.now()

    clock, sleepers = await start_clock(1), []
    assert await within(clock, 600, "a test", answer_while_others_sleep()) < 5
    await asyncio.wait_for(sleepers[0], REAL_LIMIT)     # and now it may jump
    await clock.close()


async def test_nothing_stays_behind_that_holds_the_clock_or_wakes_it(start_clock):
    clock = await start_clock(1)
    await within(clock, 600, "a test", answer_after(0))
    begin = time.perf_counter()
    assert DAY <= await asyncio.wait_for(clock.sleep_until(DAY), REAL_LIMIT) < DAY + 5
    assert time.perf_counter() - begin < 2, "it should have jumped"
    await clock.close()


async def test_the_clock_does_not_jump_to_the_limit_when_the_answer_is_there(start_clock):
    """The command ends, and for a moment only its alarm is left at the clock, asleep."""
    clock = await start_clock(1)
    for _ in range(10):
        await within(clock, 600, "a test", answer_after(0.02))      # so that the alarm is asleep by then
    assert await clock.now() < 5
    await clock.close()


async def test_a_task_that_takes_part_still_does_so_afterwards(start_clock):
    clock = await start_clock(1)
    sleeper = asyncio.create_task(clock.sleep_until(DAY))
    await clock.join()
    await within(clock, 600, "a test", answer_after(0))
    await asyncio.wait({sleeper}, timeout=0.2)
    assert not sleeper.done(), "we are awake, so nobody may jump"
    await clock.leave()
    await asyncio.wait_for(sleeper, REAL_LIMIT)
    await clock.close()


async def test_questions_are_answered_while_the_clock_is_paused(start_clock):
    clock = await start_clock(20, paused=True)
    assert await within(clock, 1, "a question", answer_after(0.2, "homed")) == "homed"
    await clock.close()


async def test_a_pause_does_not_count(start_clock):
    clock = await start_clock(200)
    async with another_machine_works(clock):
        command = asyncio.create_task(within(clock, 100, "a test", answer_after(0.6)))
        await asyncio.sleep(0.05)
        await clock.pause()
        await asyncio.wait({command}, timeout=REAL_LIMIT)
    assert command.result() == "OK!", "0.6 real seconds would be 120 lab seconds"
    await clock.close()


async def test_who_gives_up_waiting_gives_up_the_command(start_clock):
    ended = asyncio.Event()

    async def hangs():
        try:
            await asyncio.Event().wait()
        finally:
            ended.set()

    clock = await start_clock(20)
    waiting = asyncio.create_task(within(clock, 600, "a test", hangs()))
    await asyncio.sleep(0.1)
    waiting.cancel()
    with pytest.raises(asyncio.CancelledError):
        await waiting
    assert ended.is_set()
    await clock.close()


async def test_a_lost_clock_is_not_a_slow_machine(start_clock):
    clock = await start_clock(20)
    waiting = asyncio.create_task(within(clock, 600, "a test", asyncio.Event().wait()))
    await asyncio.sleep(0.1)
    await clock.close()
    with pytest.raises(ConnectionError):
        await asyncio.wait_for(waiting, REAL_LIMIT)


async def test_a_command_that_forgets_a_cancellation_still_ends(start_clock, monkeypatch):
    """`asyncio.wait_for` of Python 3.10 forgets it if an answer arrives in the same moment; PyLabRobot uses it."""
    monkeypatch.setattr("src.cell.control.limits.CANCEL_AGAIN", 0.05)
    clock, forgotten = await start_clock(200), []

    async def forgetful():
        while True:
            try:
                await asyncio.sleep(REAL_LIMIT)
            except asyncio.CancelledError:
                if forgotten:
                    raise
                forgotten.append("the first one")

    async with another_machine_works(clock):
        with pytest.raises(TooSlow):
            await asyncio.wait_for(within(clock, 20, "a forgetful driver", forgetful()), 5)
    assert forgotten


@pytest.mark.parametrize("words", ["OK!", ValueError("Error 1: imbalance")])
async def test_what_the_machine_says_in_the_moment_of_the_limit_counts(words):
    """The alarm rings first, and the answer comes before anybody has looked."""
    now = asyncio.Event()

    class ClockThatRingsNow:
        async def join(self): pass
        async def now(self): return 0
        async def sleep_until(self, t): await now.wait()

    async def machine():
        await asyncio.sleep(0)          # so that the alarm waits first, and wakes first
        await now.wait()
        if isinstance(words, Exception):
            raise words
        return words

    command = asyncio.create_task(within(ClockThatRingsNow(), 10, "a test", machine()))
    await asyncio.sleep(0.05)
    now.set()
    [result] = await asyncio.gather(command, return_exceptions=True)
    assert result is words
