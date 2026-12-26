"""One machine to try things out: the clock, the hidden world and its mock server, started in one line.

    with small_lab("microspin") as lab:
        centrifuge = MicroSpin("centrifuge", host=lab.host, port=lab.port)
        print(lab.clock(), "ready")

At the end of the `with` block all three processes are gone. Use it outside of `async` functions.
"""

import asyncio
import contextlib
import secrets

from ..clock.client import Clock, ClockSync
from .supervisor import ROOT, Supervisor

MACHINES = ("microspin",)       # mocks that were tried alone; add the next one here
LOGS = ROOT / "runs" / "small-lab"      # not in git


class SmallLab:
    """Where the machine is, and what time it is."""

    def __init__(self, port: int, clock: ClockSync):
        self.host, self.port = "127.0.0.1", port
        self._clock = clock

    def clock(self) -> str:
        """The lab time since the start, for example "0:03:35"."""
        seconds = int(self._clock.now())
        return f"{seconds // 3600}:{seconds // 60 % 60:02}:{seconds % 60:02}"


@contextlib.contextmanager
def small_lab(machine: str, speed: float = 30, room: str = "g"):
    """`machine` is one of MACHINES. Lab time runs `speed` times faster than real time while it works."""
    if machine not in MACHINES:
        raise ValueError(f"there is no machine {machine!r}. There are: {', '.join(MACHINES)}")
    token = secrets.token_hex()
    with Supervisor(LOGS) as supervisor:
        ports = supervisor.start_many({
            "clock": ("src.cell.clock.server", ("--speed", speed), None),
            "world": ("src.cell.world.server", (), {"token": token, "room": room})})
        port = supervisor.start(machine, f"src.cell.mocks.{machine}", secret={
            "clock_port": ports["clock"], "world_port": ports["world"], "token": token})
        asyncio.run(_let_time_run(ports["clock"]))
        clock = ClockSync.connect(ports["clock"], "small lab")
        try:
            yield SmallLab(port, clock)
        finally:
            clock.close()


async def _let_time_run(port: int) -> None:
    clock = await Clock.connect(port, "small lab")
    await clock.resume()
    await clock.close()
