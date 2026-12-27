"""How fast lab time runs: at the chosen speed while a machine works, at real speed while somebody is
awake and nobody works, and with a jump while everybody sleeps."""

import asyncio
import time

import pytest

from src.cell.clock.client import Clock
from src.cell.clock.server import FOLLOW
from tests_cell.clock_bench import DAY, limited, start_clock, start_tasks


@limited
async def test_waiting_for_a_driver_costs_real_seconds_only(start_clock):
    """The reason for the rule: the arm's driver waits about 0.2 real seconds around every move. At speed
    200 a trip of 11 s took 9 lab minutes, and the plates looked far too long outside the incubator."""
    clock = await Clock.connect(start_clock(200), "test")
    await clock.join()
    await clock.resume()
    lab, real = await clock.now(), time.perf_counter()
    await asyncio.sleep(1)              # like a driver: the clock knows nothing about it
    assert await clock.now() - lab == pytest.approx(time.perf_counter() - real, abs=0.05)
    await clock.close()


@limited
async def test_the_rate_follows_who_works(start_clock):
    clock = await Clock.connect(start_clock(200), "test")

    async def rate():
        return (await clock.state())["rate"]

    await clock.join()
    assert await rate() == 0
    await clock.resume()
    assert await rate() == 1
    long, short = await start_tasks(clock.work(DAY), clock.work(20))
    assert await rate() == 200
    await short
    assert await rate() == 200          # the other one still works
    await clock.set_speed(20)
    assert await rate() == 20
    await clock.pause()
    assert await rate() == 0
    await clock.resume()
    long.cancel()
    await asyncio.wait([long])
    assert await rate() == 1
    await clock.set_speed(100)          # nobody works: it counts from the next work on
    assert await clock.state() == {"time": pytest.approx(await clock.now(), abs=0.5), "speed": 100, "paused": False, "rate": 1}
    begin = time.perf_counter()
    await clock.work(50)
    assert time.perf_counter() - begin == pytest.approx(0.5, abs=0.1)
    await clock.close()


@limited
async def test_the_time_before_a_change_counts_at_the_old_rate(start_clock):
    """Nobody asks the clock during the waits, so the change itself must count them."""
    clock = await Clock.connect(start_clock(200), "test")
    await clock.join()
    await clock.resume()
    lab, real = await clock.now(), time.perf_counter()
    await asyncio.sleep(0.3)
    waited = time.perf_counter() - real
    end = await clock.work(10)          # begins after about 0.3 lab seconds, not at once and not after 60
    assert end - lab == pytest.approx(waited + 10, abs=0.05)
    await clock.pause()
    lab = await clock.now()
    working, = await start_tasks(clock.work(DAY))
    await asyncio.sleep(0.3)
    await clock.resume()
    assert await clock.now() - lab < 20     # the pause would be 60
    working.cancel()
    await clock.close()


@limited
async def test_a_program_without_members_runs_at_real_speed(start_clock):
    clock = await Clock.connect(start_clock(200), "test")
    await clock.resume()
    assert (await clock.state())["rate"] == 1
    await clock.close()


@limited
async def test_a_sleeper_wakes_on_time_through_every_change_of_the_rate(start_clock):
    clock = await Clock.connect(start_clock(200), "test")
    await clock.join()                  # awake all the time: nothing is jumped over
    # wake-up in a slow phase that follows a fast one: 0.5 s for the work, then 0.3 s
    worker, sleeper = await start_tasks(clock.work(100), clock.sleep_until(100.3))
    begin = time.perf_counter()
    await clock.resume()
    await worker
    assert not sleeper.done()
    assert 100.3 <= await sleeper < 100.4
    assert time.perf_counter() - begin == pytest.approx(0.8, abs=0.1)
    # and in a fast phase that follows a slow one: 0.2 s, then 0.5 s
    lab, begin = await clock.now(), time.perf_counter()
    sleeper, = await start_tasks(clock.sleep_until(lab + 100))
    await asyncio.sleep(0.2)
    assert not sleeper.done()
    worker, = await start_tasks(clock.work(DAY))
    assert await sleeper >= lab + 100
    assert time.perf_counter() - begin == pytest.approx(0.7, abs=0.1)
    worker.cancel()
    await clock.close()


@limited
async def test_many_short_works_with_gaps_keep_lab_time_continuous(start_clock):
    clock, watcher = [await Clock.connect(port, "test") for port in [start_clock(200)] for _ in range(2)]
    times = []

    async def watch():
        while True:
            times.append(((await watcher.now()), time.perf_counter()))

    await clock.join()
    watching, = await start_tasks(watch())
    await clock.resume()
    begin, real, gaps = await clock.now(), time.perf_counter(), 0
    for _ in range(40):
        await clock.work(2)
        gap = time.perf_counter()
        await asyncio.sleep(0)
        await watcher.state()
        gaps += time.perf_counter() - gap
    lab, real = await clock.now() - begin, time.perf_counter() - real
    watching.cancel()
    assert 80 + gaps <= lab < 80 + real     # the works, and what lies between them in real seconds
    labs = [t for t, _ in times]
    assert len(labs) > 100 and labs == sorted(labs)
    await clock.close()
    await watcher.close()


@limited
async def test_a_late_wake_up_does_not_add_lab_time(start_clock):
    """The clock process may be woken late. Lab time still turns slow at the exact end of the work."""
    clock = await Clock.connect(start_clock(200), "test")
    await clock.join()
    await clock.resume()
    for _ in range(50):
        end = await clock.work(1)
        asked = time.perf_counter()
        late = await clock.now() - end
        assert 0 <= late < 0.1 + time.perf_counter() - asked
    await clock.close()


# ---- the speed "auto"

@limited
async def test_auto_is_slow_where_there_is_something_to_watch_and_quick_in_between(start_clock):
    """Six lab minutes with a tray that goes in at the beginning and comes out at the end, like a photo."""
    clock = await Clock.connect(start_clock(200), "test")
    await clock.set_speed("auto")
    await clock.join()
    await clock.resume()
    begin = time.perf_counter()
    work, = await start_tasks(clock.work(360, scenes=[[0, 1.5], [357.5, 360]]))
    seen = []
    while not work.done():
        state = await clock.state()
        seen.append((state["time"], state["rate"], time.perf_counter() - begin))
        await asyncio.sleep(0.01)
    assert await work == pytest.approx(seen[0][0] + 360, abs=0.05), "it lasts as long as ever"
    took = time.perf_counter() - begin
    first, last = ([rate for lab, rate, _ in seen if low <= lab < high] for low, high in ((0.1, 1.4), (357.7, 359.9)))
    assert len(first) > 10 and len(last) > 10 and set(first) | set(last) == {FOLLOW}
    assert max(rate for _, rate, _ in seen) == 100 and took < 12, "a watcher would wait two and a half minutes at the slow speed"
    leaps = [abs(b - a) / (t1 - t0) / max(a, b) for (_, a, t0), (_, b, t1) in zip(seen, seen[1:]) if t1 - t0 > 0.005]
    assert sorted(leaps)[-len(leaps) // 20] < 5, "soft: it takes about half a second to become twice as fast"
    await clock.close()


@limited
async def test_auto_stays_slow_for_work_that_says_nothing_and_beside_a_long_one(start_clock):
    clock = await Clock.connect(start_clock(200), "test")
    await clock.set_speed("auto")
    await clock.join()
    await clock.resume()
    long, = await start_tasks(clock.work(DAY, scenes=[]))
    await asyncio.sleep(3)
    assert (await clock.state())["rate"] == 100
    begin = time.perf_counter()
    await clock.work(2)                                     # the arm moves meanwhile
    assert time.perf_counter() - begin == pytest.approx(2 / FOLLOW, abs=0.1)
    await clock.set_speed(20)
    assert (await clock.state())["rate"] == 20
    long.cancel()
    await clock.close()


@limited
async def test_auto_comes_softly_to_the_end_of_a_work(start_clock):
    """Nobody knows what begins there."""
    clock = await Clock.connect(start_clock(200), "test")
    await clock.set_speed("auto")
    await clock.join()
    await clock.resume()
    work, = await start_tasks(clock.work(300, scenes=[]))
    rates = {}
    while not work.done():
        state = await clock.state()
        rates[state["time"]] = state["rate"]
        await asyncio.sleep(0.01)
    assert max(rates.values()) == 100 and all(rate < 9 for lab, rate in rates.items() if 297 < lab < 300)
    await clock.close()


@limited
async def test_auto_shows_more_of_the_same_at_a_middle_pace(start_clock):
    """The robot fills a plate: the first column slowly, the others at the pace that the scene gives."""
    clock = await Clock.connect(start_clock(200), "test")
    await clock.set_speed("auto")
    await clock.join()
    await clock.resume()
    begin = (await clock.state())["time"]
    work, = await start_tasks(clock.work(90, scenes=[[0, 6], [6, 90, 12]]))
    rates = []
    while not work.done():
        state = await clock.state()
        rates.append((state["time"] - begin, state["rate"]))
        await asyncio.sleep(0.01)
    assert {rate for lab, rate in rates if 0.1 < lab < 5.9} == {FOLLOW}
    assert {rate for lab, rate in rates if 12 < lab < 84} == {12}
    assert all(rate <= 12 for _, rate in rates)
    await clock.close()
