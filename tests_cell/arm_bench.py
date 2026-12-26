"""The arm control with its mock, a world and a clock of their own, for several test files."""

import asyncio
import json

import pytest

from src.cell.clock.client import Clock
from src.cell.control.arm import ArmControl, EmptyGrip
from src.cell.rooms.room import Room
from src.cell.world.client import WorldClient

LIMIT = 20      # real seconds; only a mistake ever needs this long


class ArmBench:
    """One arm in one world. `arm` is the control class under test, `world` the hidden truth."""

    def __init__(self, room: str, clock: Clock, world: WorldClient, port: int, log):
        self.room, self.clock, self.world, self._log = Room.load(room), clock, world, log
        self.address = f"127.0.0.1:{port}"
        self.arm = self.new_arm()

    def new_arm(self, **settings) -> ArmControl:
        return ArmControl(self.address, self.clock, self.room, **settings)

    def log(self, *events) -> list[dict]:
        """The mock's private log."""
        lines = [json.loads(line) for line in self._log.read_text().splitlines()]
        return [line for line in lines if line["event"] in events]

    def last_position(self) -> dict[str, float]:
        return self.log("move")[-1]["target"]

    def is_folded(self) -> bool:
        at = self.last_position()
        return [round(at[axis], 3) for axis in ("shoulder", "elbow", "wrist")] == [-36, 186, 210]


async def benches(start_module, tmp_path, room: str, count: int = 1) -> tuple[Clock, list[ArmBench]]:
    """A running clock at speed 200, and `count` arms, each in its own world."""
    _, clock_port = start_module("src.cell.clock.server", "--speed", "200")
    clock = await Clock.connect(clock_port, "test")
    await clock.resume()
    found = []
    for _ in range(count):
        before = set(tmp_path.glob("*.log"))
        _, world_port = start_module("src.cell.world.server", secret={"token": "secret", "room": room})
        _, port = start_module("src.cell.mocks.pf400",
                               secret={"clock_port": clock_port, "world_port": world_port, "token": "secret"})
        [log] = [path for path in set(tmp_path.glob("*.log")) - before if "pf400" in path.name]
        found.append(ArmBench(room, clock, await WorldClient.connect(world_port, "secret"), port, log))
    return clock, found


async def close(clock: Clock, all_benches: list[ArmBench]) -> None:
    for bench in all_benches:
        await asyncio.wait_for(bench.arm.stop(), LIMIT)
        await bench.world.close()
    await clock.close()


@pytest.fixture
async def bench(start_module, tmp_path):
    """One arm in room G."""
    clock, [one] = await benches(start_module, tmp_path, "g")
    yield one
    await close(clock, [one])


# ---- wait for a moment in a trip

async def on_the_way(bench, moves: int) -> None:
    """Until the arm is in its next move after `moves` finished ones."""
    while len(bench.log("move")) < moves or (await bench.arm.device.driver.send_command("state")) == "1":
        await asyncio.sleep(0.002)


async def jaws_begin_to_close(arm) -> None:
    while not arm.state()["last_messages"][-1].startswith("> GraspPlate 69"):
        await asyncio.sleep(0.002)


# ---- every place of a room

def places(room: Room, grip: str) -> list[str]:
    """Every place that the arm reaches with this grip, each spot once."""
    return [name for name in room.places() if name == room.canonical(name) and grip in room.spot(name).grips]


async def go_round(bench: ArmBench, names: list[str], grip: str) -> None:
    """One plate goes from place to place and back to the first: at every place it is put down and taken once.

    What was thrown into the waste bin does not come back. So the waste bin is the last stop, and the grip there is empty.
    """
    arm, world = bench.arm, bench.world
    ring = [name for name in names if name != "waste"]
    stops = [*ring, ring[0], *(["waste"] if "waste" in names else [])]
    await world.put("P1", ring[0])
    await arm.start()
    for start, goal in zip(stops, stops[1:]):
        await _open_door(bench, start)
        await arm.pick("P1", bench.room.spot(start), grip)
        assert await world.where("P1") == "arm" and await world.held_by() == grip, f"taking at {start}"
        assert bench.is_folded(), f"after taking at {start}"
        await _open_door(bench, goal)
        await arm.place("P1", bench.room.spot(goal), grip)
        assert await world.where("P1") == ("gone" if goal == "waste" else goal), f"putting to {goal}"
        assert bench.is_folded(), f"after putting to {goal}"
    if stops[-1] == "waste":
        with pytest.raises(EmptyGrip, match="waste"):
            await arm.pick("P1", bench.room.spot("waste"), grip)
        assert bench.is_folded()
    assert not bench.log("unsafe-move", "refused", "missed")
    assert {entry["result"] for entry in await world.journal()} <= {"placed", "gripped", "open", "nothing there"}


async def _open_door(bench: ArmBench, place: str) -> None:
    """The centrifuge's mock is not here, so the test opens its door."""
    if place.startswith("centrifuge."):
        await bench.world.expose("centrifuge", place)


async def try_every_place(start_module, tmp_path, room: str, grip: str) -> None:
    """The places shared between some arms that work side by side, because most of a trip is waiting."""
    arms = 4 if grip == "short" else 3          # more places have the short grip
    clock, all_benches = await benches(start_module, tmp_path, room, arms)
    names = places(all_benches[0].room, grip)
    shares = [names[k::arms] for k in range(arms)]
    assert sorted(sum(shares, [])) == sorted(names) and len(names) >= 8
    try:
        await asyncio.gather(*(go_round(bench, share, grip) for bench, share in zip(all_benches, shares)))
    finally:
        await close(clock, all_benches)
