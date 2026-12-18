"""Run control: the single place that decides whether the next bit of motion may happen.

Every motion segment of a run awaits `Gate.allow()` before it starts. The browser only sends
commands here; it never paces or skips anything itself. So Pause, Step and Stop work whether or
not a page is open, and a hidden or stalled browser tab cannot let the run race ahead.
"""

import asyncio
from enum import Enum
from typing import Callable, Optional

ALLOWED_SPEEDS = (0.25, 0.5, 1.0, 2.0, 4.0, 8.0)


class RunState(str, Enum):
    IDLE = "idle"           # built, nothing has run yet
    RUNNING = "running"
    PAUSED = "paused"
    STEPPING = "stepping"   # running until the current workflow step ends, then paused
    STOPPED = "stopped"
    DONE = "done"


class StopRun(Exception):
    """Raised inside a run when Stop was pressed; the runner turns it into a stopped run."""


class Gate:
    def __init__(self) -> None:
        self.state = RunState.IDLE
        self.speed = 1.0
        self.pause_before: Optional[int] = None
        self._changed: Optional[asyncio.Event] = None
        self._listeners: list[Callable[[], None]] = []

    # --- commands -------------------------------------------------------------------------
    def play(self) -> None:
        if self.state not in (RunState.STOPPED, RunState.DONE):
            self._set(RunState.RUNNING)

    def pause(self) -> None:
        if self.state in (RunState.RUNNING, RunState.STEPPING):
            self._set(RunState.PAUSED)

    def step(self) -> None:
        if self.state in (RunState.IDLE, RunState.PAUSED, RunState.RUNNING):
            self._set(RunState.STEPPING)

    def stop(self) -> None:
        if self.state is not RunState.DONE:
            self._set(RunState.STOPPED)

    def set_speed(self, speed: float) -> None:
        if speed not in ALLOWED_SPEEDS:
            raise ValueError(f"speed must be one of {ALLOWED_SPEEDS}, is {speed}")
        self.speed = float(speed)
        self._notify()

    def run_to(self, index: int, current: int) -> None:
        """Pause before step `index`. Only forward: the run cannot go back in time."""
        if index <= current:
            raise ValueError(f"cannot run to step {index}: the run is already at step {current}")
        self.pause_before = index
        self._notify()

    # --- used by the runner ---------------------------------------------------------------
    async def allow(self) -> None:
        """Return when the next segment may run; raise StopRun if the run was stopped."""
        while True:
            if self.state is RunState.STOPPED:
                raise StopRun()
            if self.state in (RunState.RUNNING, RunState.STEPPING):
                return
            event = self._event()
            event.clear()
            await event.wait()

    async def at_step_start(self, index: int) -> None:
        if self.pause_before == index:
            self.pause_before = None
            self._set(RunState.PAUSED)
        await self.allow()

    def step_finished(self) -> None:
        if self.state is RunState.STEPPING:
            self._set(RunState.PAUSED)

    def finish(self) -> None:
        self._set(RunState.DONE)

    def subscribe(self, callback: Callable[[], None]) -> None:
        self._listeners.append(callback)

    # --- internals ------------------------------------------------------------------------
    def _event(self) -> asyncio.Event:
        if self._changed is None:
            self._changed = asyncio.Event()
        return self._changed

    def _set(self, state: RunState) -> None:
        self.state = state
        self._notify()

    def _notify(self) -> None:
        self._event().set()
        for callback in self._listeners:
            callback()
