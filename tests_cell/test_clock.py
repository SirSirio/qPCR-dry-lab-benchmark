"""The lab clock, always as a real process."""

import asyncio
import random
import subprocess
import sys
import time

import pytest

from src.cell.clock.client import Clock, ClockSync
from src.cell.net import JsonClient, RemoteError
from tests_cell.conftest import ROOT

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


# --- the start, the jump, the order ---------------------------------------------------------------

@limited
async def test_a_day_passes_quickly_when_everybody_sleeps(start_clock):
    clock = await Clock.connect(start_clock(20), "test")

    async def look_every(seconds):
        await clock.join()
        for t in range(seconds, DAY + 1, seconds):
            assert t <= await clock.sleep_until(t) < t + 20

    tasks = await start_tasks(look_every(900), look_every(3600))
    begin = time.perf_counter()
    await clock.resume()
    await asyncio.gather(*tasks)
    assert time.perf_counter() - begin < 2
    assert await clock.now() >= DAY
    await clock.close()


@limited
async def test_nothing_moves_before_resume(start_clock):
    clock = await Clock.connect(start_clock(200), "test")
    sleeper, worker = await start_tasks(clock.sleep_until(5), clock.work(2))
    assert await clock.state() == {"time": 0, "speed": 200, "paused": True}
    await asyncio.wait([sleeper, worker], timeout=0.2)      # 40 lab seconds, if it ran
    assert await clock.now() == 0
    assert not sleeper.done() and not worker.done()
    await clock.resume()
    assert await worker == 2
    assert await sleeper >= 5
    await clock.close()


@limited
async def test_two_programs_wake_in_the_right_order(start_clock):
    port = start_clock(20)
    first, second = await Clock.connect(port, "first"), await Clock.connect(port, "second")
    woken = []

    async def sleep(clock, *times):
        await clock.join()
        for t in times:
            await clock.sleep_until(t)
            woken.append(t)

    tasks = await start_tasks(sleep(first, 3000, 4000), sleep(second, 1000, 2000, 5000))
    await first.now(), await second.now()       # both have joined
    await first.resume()
    await asyncio.gather(*tasks)
    assert woken == [1000, 2000, 3000, 4000, 5000]
    await first.close()
    await second.close()


@limited
async def test_every_woken_task_acts_before_the_next_jump(start_clock):
    """Many tasks, many short sleeps. At speed 1 the clock only gets on by jumping, and a jump that
    comes too early shows up as a wake-up that is a whole second late, or out of order."""
    port = start_clock(1)
    clocks = [await Clock.connect(port, f"program {n}") for n in range(5)]
    dice = random.Random(14)
    woken = []

    async def program(clock, times):
        await clock.join()
        for t in times:
            await clock.sleep_until(t)
            woken.append(t)
            for _ in range(dice.randrange(3)):
                assert t <= await clock.now() < t + 0.9

    plans = [sorted(dice.sample(range(1, 400), 30)) for _ in range(40)]
    tasks = await start_tasks(*(program(clocks[n % 5], plan) for n, plan in enumerate(plans)))
    for clock in clocks:
        await clock.now()
    await clocks[0].resume()
    await asyncio.gather(*tasks)
    assert woken == sorted(t for plan in plans for t in plan)
    for clock in clocks:
        await clock.close()


@limited
async def test_tasks_that_did_not_join_are_counted_while_they_sleep(start_clock):
    clock = await Clock.connect(start_clock(1), "test")
    await clock.resume()
    woken = []

    async def program(*times):
        for t in times:
            assert t <= await clock.sleep_until(t) < t + 0.9
            woken.append(t)
            assert await clock.now() < t + 0.9      # still counted: it asked the clock at once

    await asyncio.gather(program(1000), program(10, 20, 30), program(15, 25))
    assert woken == [10, 15, 20, 25, 30, 1000]
    assert await clock.sleep_until(5000) < 5001     # nobody was left behind
    await clock.close()


@limited
async def test_an_awake_task_stops_the_jump_until_it_leaves(start_clock):
    clock = await Clock.connect(start_clock(1), "test")
    await clock.join()
    await clock.resume()
    sleeper, = await start_tasks(clock.sleep_until(1000))
    assert await clock.now() < 10
    assert not sleeper.done()
    await clock.leave()
    assert 1000 <= await sleeper < 1001
    await clock.close()


@limited
async def test_children_that_were_just_started_are_counted_when_the_parent_leaves(start_clock):
    clock = await Clock.connect(start_clock(1), "test")
    await clock.join()
    other, = await start_tasks(clock.sleep_until(9000))
    await clock.resume()
    children = [asyncio.create_task(clock.sleep_until(t)) for t in (300, 200)]
    await clock.leave()
    assert 200 <= await children[1] < 201
    assert 300 <= await children[0] < 301
    assert 9000 <= await other < 9001
    await clock.close()


# --- machines at work -----------------------------------------------------------------------------

@limited
async def test_work_takes_its_time_and_is_never_jumped_over(start_clock):
    clock = await Clock.connect(start_clock(200), "test")
    sleeper, worker = await start_tasks(clock.sleep_until(DAY), clock.work(300))
    begin = time.perf_counter()
    await clock.resume()
    assert await worker == 300
    assert time.perf_counter() - begin == pytest.approx(1.5, abs=0.2)
    assert await sleeper >= DAY         # and now nothing holds the clock any more
    assert time.perf_counter() - begin < 2
    await clock.close()


@limited
async def test_steps_that_follow_each_other_do_not_add_up_their_lateness(start_clock):
    port = start_clock(200)
    machine, program = await Clock.connect(port, "machine"), await Clock.connect(port, "program")
    sleeper, = await start_tasks(program.sleep_until(DAY))
    end = await machine.now()
    await machine.join()
    await machine.resume()
    begin = time.perf_counter()
    for _ in range(100):                # each step is 10 ms of real time, less than one Windows tick
        end = await machine.work(2, since=end)
    assert end == 200
    assert time.perf_counter() - begin == pytest.approx(1, abs=0.1)
    assert not sleeper.done()           # no jump between two steps
    await machine.leave()
    await sleeper
    await machine.close()
    await program.close()


@limited
async def test_steps_without_join_are_not_torn_apart_by_a_jump(start_clock):
    clock = await Clock.connect(start_clock(200), "test")

    async def machine():
        end = None
        for _ in range(20):
            end = await clock.work(1, since=end)
            assert await clock.now() < 1000
        return end

    working, sleeper = await start_tasks(machine(), clock.sleep_until(DAY))
    await clock.resume()
    assert await working == 20
    await sleeper
    await clock.close()


@limited
async def test_a_short_step_ends_almost_on_time(start_clock):
    """Windows wakes a program every 15.6 ms, which is 3 lab seconds here. The clock must do better."""
    clock = await Clock.connect(start_clock(200), "test")
    await clock.resume()
    late = []
    for _ in range(50):
        end = await clock.work(1)
        late.append(await clock.now() - end)
    assert min(late) >= 0
    assert sorted(late)[25] < 1.5
    await clock.close()


@limited
async def test_a_new_speed_in_the_middle_of_a_spin(start_clock):
    clock = await Clock.connect(start_clock(20), "test")
    await clock.resume()
    times = [await clock.now()]
    begin = time.perf_counter()

    async def spin():
        begin = await clock.now()
        end = await clock.work(300)
        return end - begin, await clock.now() - begin

    async def watch():
        while True:
            times.append(await clock.now())

    spinning, watching, short = await start_tasks(spin(), watch(), clock.work(10))
    await short
    await clock.set_speed(200)
    asked, measured = await spinning
    watching.cancel()
    assert asked == pytest.approx(300, rel=0.02)
    assert measured == pytest.approx(300, rel=0.02)
    assert time.perf_counter() - begin == pytest.approx(10 / 20 + 290 / 200, abs=0.2)
    assert len(times) > 100 and times == sorted(times)
    assert max(b - a for a, b in zip(times, times[1:])) < 30       # no step at the change
    await clock.close()


@limited
async def test_pause_stops_everything_and_resume_goes_on_without_a_step(start_clock):
    clock = await Clock.connect(start_clock(200), "test")
    await clock.resume()
    sleeper, worker, short = await start_tasks(clock.sleep_until(60), clock.work(60), clock.work(10))
    await short
    await clock.pause()
    stopped = await clock.state()
    assert 10 <= stopped["time"] < 60 and stopped["paused"]
    await asyncio.wait([sleeper, worker], timeout=0.4)      # 80 lab seconds, if it ran
    assert await clock.state() == stopped
    assert not sleeper.done() and not worker.done()
    await clock.set_speed(1)                                # still paused
    assert await clock.state() == {**stopped, "speed": 1}
    await clock.resume()
    assert stopped["time"] < await clock.now() < stopped["time"] + 1
    await clock.set_speed(200)
    await asyncio.gather(sleeper, worker)
    await clock.close()


@limited
async def test_wrong_numbers_are_refused(start_clock):
    clock = await Clock.connect(start_clock(20), "test")
    for speed in (0, 0.5, 201, -20, float("nan"), "fast", None):
        with pytest.raises(RemoteError, match="speed must be a number from 1 to 200"):
            await clock.set_speed(speed)
    with pytest.raises(RemoteError, match="seconds"):
        await clock.work(-1)
    with pytest.raises(RemoteError, match="until"):
        await clock.sleep_until(float("inf"))
    assert await clock.state() == {"time": 0, "speed": 20, "paused": True}
    await clock.resume()
    assert await clock.sleep_until(DAY) >= DAY      # the refused calls left nothing behind
    await clock.close()


def test_a_wrong_speed_on_the_command_line_is_refused():
    done = subprocess.run([sys.executable, "-m", "src.cell.clock.server", "--speed", "500"], cwd=ROOT,
                          input=b"{}\n", capture_output=True, timeout=LIMIT)
    assert done.returncode != 0 and done.stdout == b""
    assert b"speed must be a number from 1 to 200" in done.stderr


# --- tasks and programs that go away --------------------------------------------------------------

@limited
async def test_a_cancelled_sleep_leaves_no_ghost(start_clock):
    clock = await Clock.connect(start_clock(1), "test")
    await clock.resume()
    cancelled = asyncio.Event()

    async def gives_up():
        await clock.join()
        try:
            await clock.sleep_until(1000)
        except asyncio.CancelledError:
            cancelled.set()
        await asyncio.sleep(0.1)                # real time, in which a wrong jump could happen
        assert await clock.now() < 10           # awake again: it stops the jump
        assert 3000 <= await clock.sleep_until(3000) < 3001

    await clock.join()
    task, = await start_tasks(gives_up())
    await clock.now()
    task.cancel()
    assert 2000 <= await clock.sleep_until(2000) < 2001     # not woken by a jump to 1000
    assert cancelled.is_set()
    await clock.leave()
    await task
    await clock.close()


@limited
async def test_cancelled_work_no_longer_holds_the_clock(start_clock):
    clock = await Clock.connect(start_clock(1), "test")
    await clock.resume()
    worker, sleeper = await start_tasks(clock.work(DAY), clock.sleep_until(DAY))
    await clock.now()
    worker.cancel()
    assert DAY <= await sleeper < DAY + 1
    await clock.close()


@limited
async def test_a_task_that_ends_without_leave_does_not_block(start_clock):
    clock = await Clock.connect(start_clock(1), "test")
    await clock.resume()

    async def forgets():
        await clock.join()

    async def fails():
        await clock.join()
        raise ValueError("a mistake in the program")

    await asyncio.gather(forgets(), fails(), return_exceptions=True)
    assert 1000 <= await clock.sleep_until(1000) < 1001
    await clock.close()


@limited
async def test_a_client_that_disappears_no_longer_blocks(start_clock):
    port = start_clock(1)
    clock, other = await Clock.connect(port, "test"), await Clock.connect(port, "other")
    await clock.resume()
    await other.join()
    gone, sleeper = await start_tasks(other.work(DAY), clock.sleep_until(DAY))
    assert await other.now() < 10
    assert not sleeper.done()
    await other.close()
    assert DAY <= await sleeper < DAY + 1
    with pytest.raises(ConnectionError):
        await gone
    await clock.close()


@limited
async def test_a_machine_that_is_killed_in_the_middle_of_its_work(start_clock):
    port = start_clock(1)
    code = f"from src.cell.clock.client import ClockSync; c = ClockSync.connect({port}, 'machine'); " \
           f"c.join(); print('joined', flush=True); c.work({DAY})"
    machine = subprocess.Popen([sys.executable, "-c", code], cwd=ROOT, stdout=subprocess.PIPE)
    try:
        assert await asyncio.to_thread(machine.stdout.readline)
        clock = await Clock.connect(port, "test")
        await clock.resume()
        sleeper, = await start_tasks(clock.sleep_until(DAY))
        assert await clock.now() < 10
        assert not sleeper.done()
        machine.kill()
        assert DAY <= await sleeper < DAY + 10
        await clock.close()
    finally:
        machine.kill()
        machine.wait()
        machine.stdout.close()


# --- the client for threads, and what the clock tells -----------------------------------------------

@limited
async def test_the_client_for_a_thread(start_clock):
    port = start_clock(200)
    clock = await Clock.connect(port, "test")

    def machine():
        mine = ClockSync.connect(port, "machine")
        mine.join()
        end = mine.now()
        for _ in range(10):
            end = mine.work(2, since=end)
        mine.leave()
        late = mine.now() - end
        with pytest.raises(RemoteError, match="seconds"):
            mine.work(-1)
        mine.work(1)
        mine.close()
        return end, late

    working = asyncio.create_task(asyncio.to_thread(machine))
    sleeper, = await start_tasks(clock.sleep_until(DAY))
    await clock.resume()
    end, late = await working
    assert end >= 20 and late >= 0
    await sleeper
    await clock.close()


@limited
async def test_closing_the_thread_client_ends_its_work(start_clock):
    machine = ClockSync.connect(start_clock(1), "machine")
    working = asyncio.create_task(asyncio.to_thread(machine.work, DAY))
    await asyncio.wait([working], timeout=0.1)
    machine.close()
    with pytest.raises(ConnectionError):
        await working


@limited
async def test_the_answers_hold_the_time_and_nothing_else(start_clock):
    client = await JsonClient.connect(start_clock(200))
    busy = asyncio.create_task(client.call("work", task=7, wait=1, seconds=1))
    for op, fields in [("join", {"task": 1}), ("now", {}), ("resume", {}), ("sleep", {"task": 1, "wait": 2, "until": 1}),
                       ("leave", {"task": 1}), ("set_speed", {"speed": 20}), ("pause", {})]:
        assert set(await client.call(op, **fields)) == {"time"}, op
    assert set(await client.call("state")) == {"time", "speed", "paused"}
    assert set(await busy) == {"time"}
    with pytest.raises(RemoteError, match="unknown question: who is busy"):
        await client.call("who is busy")
    await client.close()
