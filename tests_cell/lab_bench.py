"""The whole lab of three real mock servers, with clock and world, for several test files."""

import asyncio
import json
import types

import pytest

from src.cell.clock.client import Clock
from src.cell.control.lab import Lab
from src.cell.control.places import start_places
from src.cell.rooms.room import Room
from src.cell.world.client import WorldClient

LIMIT = 100     # real seconds; only a mistake ever needs this long
MOCKS = {"microspin": ("src.cell.mocks.microspin",),
         "incubator": ("src.cell.mocks.cytomat", "--name", "incubator"),
         "arm": ("src.cell.mocks.pf400",)}
MORE = {"standins": ("src.cell.mocks.standin",)}         # only for the tests that ask for it


async def side_by_side(start_module, wanted: dict[str, tuple]) -> dict[str, int]:
    """Start several processes at the same time: {name: (module, args, secret)} -> {name: port}."""
    started = await asyncio.gather(*(asyncio.to_thread(start_module, module, *args, secret=secret)
                                     for module, args, secret in wanted.values()))
    return {name: port for name, (_, port) in zip(wanted, started)}


@pytest.fixture
async def cell(start_module, tmp_path):
    """`await cell(room, plates, "standins")` starts everything, puts the plates into the world and lets time run."""
    open_connections = []

    async def start(room: str, plates: dict[str, str], *more: str):
        ports = await side_by_side(start_module, {
            "clock": ("src.cell.clock.server", ("--speed", "200"), None),
            "world": ("src.cell.world.server", (), {"token": "secret", "room": room})})
        secret = {"clock_port": ports["clock"], "world_port": ports["world"], "token": "secret"}
        mocks = MOCKS | {name: MORE[name] for name in more}
        ports |= await side_by_side(start_module, {name: (module, args, secret) for name, (module, *args) in mocks.items()})
        world = await WorldClient.connect(ports["world"], "secret")
        open_connections.append(world)
        for plate, place in start_places(Room.load(room), plates).items():
            await world.put(plate, place)
        clock = await Clock.connect(ports["clock"], "test")
        open_connections.append(clock)
        await clock.resume()
        return types.SimpleNamespace(
            world=world, clock=clock, journal=tmp_path / "journal.jsonl", folder=tmp_path,
            wanted={"room": room, "clock_port": ports["clock"], "plates": plates,
                    "addresses": {"microspin": f"127.0.0.1:{ports['microspin']}", "arm": f"127.0.0.1:{ports['arm']}",
                                  "incubator": f"socket://127.0.0.1:{ports['incubator']}",
                                  **{name: f"127.0.0.1:{ports[name]}" for name in more}}})
    yield start
    for connection in open_connections:
        await connection.close()


async def run(bench, experiment) -> None:
    """Connect, `await experiment(lab)`, close: all in one task, because `connect` joins the clock for its task."""
    async def whole():
        lab = await Lab.connect(**bench.wanted, journal_path=bench.journal)
        try:
            await experiment(lab)
        finally:
            await lab.close()
    await asyncio.wait_for(whole(), LIMIT)


async def assert_the_same_story(bench, lines: list[dict]) -> None:
    """Every place that a plate really had, in the right order, is in the program's journal, and no other one."""
    truth, belief = {}, {}
    for act in await bench.world.journal():
        if act["act"] == "grip" and act["plate"] is None:
            continue                # the arm shut its empty jaws while homing. A grip of ours would raise EmptyGrip
        assert act["result"] in ("placed", "gripped", "moved", "open", "shut"), act
        if act["act"] != "expose" and not act["to"].endswith(".shovel"):
            truth.setdefault(act["plate"], []).append(act["to"])
    for line in lines:
        if line["kind"] in ("appeared", "placed", "in_hand"):
            belief.setdefault(line["plate"], []).append(line.get("at", "arm"))
        assert line["kind"] not in ("uncertain", "error"), line
    assert belief == truth


def assert_safe_moves(bench) -> None:
    [log] = bench.folder.glob("*pf400.log")
    events = [json.loads(line) for line in log.read_text().splitlines()]
    assert events and not [event for event in events if event["event"] in ("unsafe-move", "refused", "missed")]
