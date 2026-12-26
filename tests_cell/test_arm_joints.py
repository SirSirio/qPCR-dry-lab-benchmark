"""What the page may ask at any moment: the joints, and the last lines on the wire."""

import asyncio

from tests_cell.arm_bench import LIMIT, bench, jaws_begin_to_close  # noqa: F401  `bench` is a fixture


async def test_the_page_may_ask_for_the_joints_at_any_moment(bench):
    arm = bench.arm
    assert await arm.joints() == {}
    await bench.world.put("P1", "tecan")
    await arm.start()
    await bench.clock.set_speed(5)
    trip = asyncio.create_task(arm.pick("P1", bench.room.spot("tecan"), "short"))
    seen, slowest, loop = [], 0, asyncio.get_running_loop()
    while not trip.done():
        begin = loop.time()
        asked = [asyncio.create_task(arm.joints()) for _ in range(3)]
        await asyncio.sleep(0)                  # now all three wait for the answer
        asked[0].cancel()                       # a page that is closed in the middle of its question
        seen += (await asyncio.gather(*asked, return_exceptions=True))[1:]
        slowest = max(slowest, loop.time() - begin)
        await asyncio.sleep(0.01)
    await trip
    assert list(seen[0]) == ["rail", "z", "shoulder", "elbow", "wrist", "jaws"]
    assert len({round(joints["rail"], 1) for joints in seen}) > 5, "also in the middle of a move"
    assert slowest < 0.15 and (await arm.joints())["jaws"] == 127.8


async def test_the_joints_are_there_while_the_jaws_move_in_a_pause(bench):
    arm = bench.arm
    await bench.world.put("P1", "turn.middle")
    await arm.start()
    await bench.clock.set_speed(20)
    trip = asyncio.create_task(arm.pick("P1", bench.room.spot("turn.middle"), "long"))
    await jaws_begin_to_close(arm)
    await bench.clock.pause()
    begin = asyncio.get_running_loop().time()
    assert (await arm.joints())["jaws"] == 91.5
    assert asyncio.get_running_loop().time() - begin < 0.05
    await bench.clock.resume()
    await asyncio.wait_for(trip, LIMIT)
    assert (await arm.joints())["jaws"] == 85.5


async def test_the_last_lines_show_more_than_the_polls(bench):
    await bench.arm.start()
    lines = bench.arm.state()["last_messages"]
    assert any(line.startswith("> moveJ") for line in lines) and "> state" not in lines and "> wherej" not in lines
