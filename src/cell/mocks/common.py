"""What every mock of a machine does in the same way: find the clock and the world, and keep a private log."""

import json
import sys

from ..clock.client import Clock
from ..net import end_if_deaf, read_secret
from ..world.client import WorldClient


async def connect(who: str) -> tuple[Clock, WorldClient, dict]:
    """The clock, the world and the whole secret line {"clock_port", "world_port", "token", ...}."""
    end_if_deaf()
    secret = read_secret()
    clock = await Clock.connect(secret["clock_port"], who)
    world = await WorldClient.connect(secret["world_port"], secret["token"])
    return clock, world, secret


def log(t: float, event: str, **facts) -> None:
    """One JSON line of the private log. It goes to standard error, which the supervisor writes to a file."""
    print(json.dumps({"t": round(t, 3), "event": event, **facts}), file=sys.stderr, flush=True)
