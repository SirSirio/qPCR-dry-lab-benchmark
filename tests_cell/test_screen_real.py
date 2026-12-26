"""The live page on a real run: what a page is told fits the journal, the arm and the lab's own state."""

import asyncio
import json
import time

import pytest
from websockets.asyncio.client import connect

from src.cell.control.journal import read_journal
from src.cell.rooms.room import GRIP_ABOVE_SEAT, Room, forward
from src.cell.screen.server import PageServer
from tests_cell.lab_bench import assert_safe_moves, assert_the_same_story, cell, run  # noqa: F401

SPEED = 5       # slow enough that an arm that has just let go is still at its place when it is asked


def gripper(arm: dict) -> tuple:
    return forward(*(arm[name] for name in ("rail", "z", "shoulder", "elbow", "wrist")))[:3]


async def test_a_page_sees_a_real_trip(cell):
    bench = await cell("g", {"P1": "incubator"})
    seen, last_state = [], {}

    async def watch(url):
        async with connect(url.replace("http", "ws") + "ws") as page:
            async for text in page:
                seen.append((time.perf_counter(), json.loads(text)))
                if len(seen) == 1:
                    await page.send(json.dumps({"type": "speed", "value": SPEED}))
                    await page.send('{"type": "start"}')

    async def experiment(lab):
        page = await PageServer.start(lab)
        watching = asyncio.create_task(watch(page.url))
        try:
            await page.wait_for_start()
            await lab.move("P1", "turn.middle")
            answered = lab.machines["arm"].state()["last_messages"][:-1]        # a question on its way may stand at the end
            assert answered and "wherej" not in " ".join(answered)
            await page.status("finished", "done")
            last_state.update(await lab.state())
        finally:
            await page.close()
            await asyncio.wait({watching}, timeout=5)
        watching.result()
    await run(bench, experiment)

    # the messages, put together as the page does it
    (_, first), *changes = seen
    assert first["type"] == "state" and first["run"] == "waiting"
    state, moments, times = dict(first), [], [first["time"]]
    for _, message in changes:
        assert message["type"] == "change" and message.keys() <= first.keys()
        before = state["plates"]["P1"]["place"]
        state.update(message)
        times.append(state["time"])
        if state["plates"]["P1"]["place"] != before:
            moments.append((state["plates"]["P1"]["place"], state["arm"]))
    assert times == sorted(times)
    assert (state["run"], state["message"], state["speed"]) == ("finished", "done", SPEED)
    assert state.keys() - {"type", "run", "message"} == last_state.keys()
    moving = {"time", "rate"}               # the clock goes on between the last look and ours
    assert {key: state[key] for key in last_state.keys() - moving - {"plates"}} == \
        {key: value for key, value in last_state.items() if key not in moving | {"plates"}}

    # the arm is at the place at the moment when the plate changes hands
    lines = read_journal(bench.journal)
    assert [place for place, _ in moments] == [line.get("at", "arm") for line in lines if line["kind"] in ("placed", "in_hand")]
    room = Room.load("g")
    for place, (_, arm) in zip(("incubator", "turn.middle"), moments[1:]):
        spot = room.spot(place)
        assert gripper(arm) == pytest.approx((spot.x, spot.y, spot.seat + GRIP_ABOVE_SEAT), abs=10), place
    assert [arm["jaws"]["holds"] for _, arm in moments] == [None, "P1", None]

    reports = [when for when, message in changes if "arm" in message]
    assert len(reports) > 15 and len(reports) / (reports[-1] - reports[0]) < 25
    await assert_the_same_story(bench, lines)
    assert_safe_moves(bench)
