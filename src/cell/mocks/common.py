"""What every mock of a machine does in the same way: find the clock and the world, and keep a private log."""

import json
import pathlib
import sys

from ..clock.client import Clock
from ..net import read_secret
from ..world.client import WorldClient


async def connect(who: str) -> tuple[Clock, WorldClient, dict]:
    """The clock, the world and the whole secret line {"clock_port", "world_port", "token", ...}."""
    secret = read_secret()
    clock = await Clock.connect(secret["clock_port"], who)
    world = await WorldClient.connect(secret["world_port"], secret["token"])
    return clock, world, secret


def log(t: float, event: str, **facts) -> None:
    """One JSON line of the private log. It goes to standard error, which the supervisor writes to a file."""
    print(json.dumps({"t": round(t, 3), "event": event, **facts}), file=sys.stderr, flush=True)


def timing(machine: str) -> dict:
    """The numbers of MACHINE_timing.json without their labels: {"home": {"value": 15, "label": ...}} -> {"home": 15}."""
    table = json.loads((pathlib.Path(__file__).parent / f"{machine}_timing.json").read_text(encoding="utf-8"))
    return {name: entry["value"] for name, entry in table.items() if name != "note"}
