"""Who gets which place, and when waiting makes no sense any more. No machines, only names."""

import asyncio

import pytest

from src.cell.control.locks import Locks
from src.cell.control.places import PlaceError
from tests_cell.fake_cell import FakeClock, soon


class Table:
    """Places with plates on them, and the locks above."""

    def __init__(self, running: int = 1):
        self.plates, self.blocks, self.log = {}, {}, []
        self.locks = Locks(FakeClock(), self.plates.get, self.blocks.get)
        self.locks.running = running

    async def use(self, who, *options, deadline=1e9, until=None, **more):
        """Take one of the options, tell the log, hold it until the event."""
        async with self.locks.take(who, [set(option) for option in options], f"go to {options[0][0]}", deadline, **more) as mine:
            self.log.append((who, *sorted(mine.places)))
            if until:
                await until.wait()

    def start(self, *args, **more) -> asyncio.Task:
        return asyncio.create_task(self.use(*args, **more))


async def turns(count=20):
    for _ in range(count):
        await asyncio.sleep(0)


async def test_all_places_or_none():
    table, end = Table(running=3), asyncio.Event()
    first = table.start("P1", ["a"], until=end)
    await turns()
    second = table.start("P2", ["b", "a"])          # waits for a, and must not hold b meanwhile
    await turns()
    third = table.start("P3", ["b"])
    await turns()
    assert table.log == [("P1", "a"), ("P3", "b")]
    end.set()
    await soon(asyncio.wait({first, second, third}))
    assert table.log[-1] == ("P2", "a", "b")


async def test_the_best_option_that_is_free():
    table = Table()
    table.plates["best"] = "P9"
    await soon(table.use("P1", ["x", "best"], ["x", "second"], ["x", "third"]))
    assert table.log == [("P1", "second", "x")]


async def test_the_earliest_deadline_goes_first_then_who_came_first():
    table, end = Table(running=9), asyncio.Event()
    tasks = [table.start("P1", ["a"], until=end)]
    await turns()
    tasks += [table.start(who, ["a"], deadline=when) for who, when in [("late", 50), ("soon", 10), ("later", 50)]]
    await turns()
    end.set()
    await soon(asyncio.wait(set(tasks)))
    assert [who for who, _ in table.log] == ["P1", "soon", "late", "later"]


async def test_a_place_with_a_plate_is_free_only_for_this_plate():
    table = Table()
    table.plates["a"] = "P1"
    await soon(table.use("P1", ["a"]))
    await soon(table.use("the tecan", ["a"], may_be_occupied=True))
    with pytest.raises(PlaceError, match="P2 cannot go to a: P1 is at a. Nobody else"):
        await soon(table.use("P2", ["a"]))


async def test_waiting_as_long_as_somebody_could_help():
    table = Table(running=2)
    table.plates["a"] = "P1"
    waiting = table.start("P2", ["a"])
    await turns()
    assert not waiting.done()
    table.locks.running = 1                         # the other task has ended
    table.locks.look_again()
    with pytest.raises(PlaceError, match="P1 is at a"):
        await soon(waiting)


async def test_who_is_at_work_will_give_the_place_back():
    """Also if the count of tasks is wrong, because an experiment used `asyncio.gather`."""
    table, end = Table(running=1), asyncio.Event()
    first = table.start("P1", ["a"], until=end)
    await turns()
    second = table.start("P2", ["a"])
    await turns()
    assert not second.done()
    end.set()
    await soon(asyncio.wait({first, second}))
    assert table.log == [("P1", "a"), ("P2", "a")]


async def test_everybody_waits_for_somebody_else():
    table = Table(running=2)
    table.plates.update(a="P1", b="P2")
    one, two = table.start("P1", ["b"]), table.start("P2", ["a"])
    with pytest.raises(PlaceError, match="P1 cannot go to b: P2 is at b. Everybody waits"):
        await soon(one)
    with pytest.raises(PlaceError, match="P2 cannot go to a: P1 is at a. Everybody waits"):
        await soon(two)


async def test_a_task_that_waits_for_what_it_holds_itself():
    table = Table()

    async def silly():
        async with table.locks.take("the tecan", [{"a"}], "work"):
            await table.use("P1", ["a"])
    with pytest.raises(PlaceError, match="a is taken by the tecan"):
        await soon(silly())


async def test_a_blocked_place_is_refused_at_once_although_others_are_at_work():
    table = Table(running=5)
    table.blocks["a"] = "P7 may be there"
    with pytest.raises(PlaceError, match="a is blocked, P7 may be there"):
        await soon(table.use("P1", ["a", "x"], ["a", "y"]))
    await soon(table.use("P1", ["a"], ["y"]))       # there is another way
    assert table.log == [("P1", "y")]


async def test_places_can_be_given_back_one_by_one():
    table, end = Table(running=2), asyncio.Event()

    async def move():
        async with table.locks.take("P1", [{"a", "b"}], "go") as mine:
            table.locks.free(mine, "a")
            await end.wait()
    first = asyncio.create_task(move())
    await soon(table.use("P2", ["a"]))
    assert table.locks.has_places("P1") and not first.done()
    end.set()
    await soon(first)
    assert not table.locks.has_places("P1")


@pytest.mark.parametrize("moment", range(12))
async def test_stopped_at_any_moment_leaves_nothing_behind(moment):
    """Also when the place comes in the same turn of the event loop."""
    table, end = Table(running=5), asyncio.Event()
    first = table.start("P1", ["a"], until=end)
    await turns()
    second = table.start("P2", ["a"])
    await turns(moment % 4)
    end.set()
    await turns(moment // 4)
    second.cancel()
    await soon(asyncio.wait({first, second}))
    await soon(table.use("P3", ["a"]))


async def test_who_waits_does_not_hold_the_clock_and_is_back_before_it_jumps():
    """P2 waits for a place that gets free at 8 h. The next sleeper wakes at 16 h: P2 must have its turn before."""
    table = Table(running=2)
    clock = table.locks._clock
    table.plates["a"] = "P1"

    async def frees_the_place():
        await clock.join()
        await clock.sleep_until(8 * 3600)
        del table.plates["a"]
        table.locks.look_again()
        await table.locks.all_back()
        await clock.sleep_until(16 * 3600)

    async def waits():
        await clock.join()
        await table.use("P2", ["a"])
        assert clock.t == 8 * 3600
    await soon(asyncio.gather(frees_the_place(), waits()))
    assert clock.t == 16 * 3600
