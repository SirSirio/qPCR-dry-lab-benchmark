"""The stand-ins with the real clock, world and process, in a `Lab` that has no other machine."""

import asyncio
import contextlib
import json
import types

from src.cell.control.journal import read_journal
from src.cell.control.lab import Lab
from src.cell.control.places import any_place
from src.cell.world.client import WorldClient
from tests_cell.conftest import ROOT
from tests_cell.lab_bench import assert_safe_moves, assert_the_same_story, run

LIMIT = 30      # real seconds; only a mistake ever needs this long
TIMES = {machine: {job: entry["value"] for job, entry in jobs.items()} for machine, jobs in
         json.loads((ROOT / "src/cell/control/standins.json").read_text(encoding="utf-8")).items() if machine != "note"}


@contextlib.asynccontextmanager
async def standins_bench(start_module, folder, room: str, plates: dict):
    """The clock at speed 200, the world, the process and the lab, with `plates` at their places."""
    _, clock_port = start_module("src.cell.clock.server", "--speed", "200")
    _, world_port = start_module("src.cell.world.server", secret={"token": "secret", "room": room})
    _, port = start_module("src.cell.mocks.standin",
                           secret={"clock_port": clock_port, "world_port": world_port, "token": "secret"})
    world = await WorldClient.connect(world_port, "secret")
    for plate, place in plates.items():
        await world.put(plate, place)
    journal = folder / f"journal-{room}.jsonl"
    lab = await Lab.connect(room, {"standins": f"127.0.0.1:{port}"}, clock_port, plates, journal)
    await lab.clock.resume()

    async def agree():
        """The world and the program's belief are the same."""
        real = {plate: entry["place"] for plate, entry in (await world.plates()).items()}
        assert real == {plate: lab.where(plate) for plate in real}

    async def do(call):
        """One call, and the check that has to hold after every call."""
        result = await asyncio.wait_for(call, LIMIT)
        await agree()
        return result

    async def move(plate, to):
        """What the arm does in the whole lab."""
        assert await world.transfer("test", lab.where(plate), to) == "moved"
        lab.record(plate, any_place(lab.room, to))

    async def acts(machine):
        """[(lab time, from, to)] of everything this machine did in the world."""
        return [(act["t"], act["from"], act["to"]) for act in await world.journal() if act.get("machine") == machine]

    async def same_story():
        """Also in between, not only after each call."""
        await assert_the_same_story(types.SimpleNamespace(world=world), read_journal(journal))

    try:
        yield types.SimpleNamespace(world=world, lab=lab, port=port, do=do, move=move, acts=acts, same_story=same_story)
    finally:
        await lab.close()
        await world.close()


async def sample_and_picture(cell, room: str) -> None:
    """The same script for both rooms, with the real arm and incubator: test_standins_room_g.py and ..._f.py."""
    bench = await cell(room, {"P1": "robot.deck2"}, "standins")
    states = []

    async def steps(robot):
        tips, plate, new = (robot.deck.get_resource(name) for name in ("tips1", "P1", "N1"))
        await robot.pick_up_tips(tips["A1:H1"])
        await robot.aspirate(plate["A1:H1"], vols=[20] * 8)
        await robot.dispense(new["A1:H1"], vols=[20] * 8)
        await robot.discard_tips()

    async def experiment(lab):
        new = await lab.stacker.next()
        await lab.move(new, "robot.in")
        await lab.robot.take_in()
        await lab.robot.pipette(steps)
        await lab.robot.put_out(new)
        await lab.move(new, "camera_reader")
        await lab.camera_reader.picture(new)
        states.append(await lab.state())
        assert (new, lab.where(new), lab.where("P1")) == ("N1", "camera_reader", "robot.deck2")
        assert {plate: entry["place"] for plate, entry in (await bench.world.plates()).items()} == {
            "N1": "camera_reader", "P1": "robot.deck2"}
    await run(bench, experiment)
    await assert_the_same_story(bench, read_journal(bench.journal))
    assert_safe_moves(bench)
    assert states[0]["machines"]["camera_reader"]["stand_in"] is True
    assert states[0]["machines"]["arm"]["stand_in"] is False
