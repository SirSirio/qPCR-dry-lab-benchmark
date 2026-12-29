"""What the run panel in the viewer asks and wants: Play, Pause, Step, speed, Run to here. The panel itself is the one of src/cell/screen.

The page asks from another thread; everything is done in the thread of the lab.
"""

import asyncio
import concurrent.futures
import time

from src.cell.workflow.steps import Planned, Steps

SILENT_AFTER = 2            # real seconds without an answer
OVER = ("finished", "failed")


class OwnSteps(Steps):
    """The steps of a protocol, each with the small commands that the robot gets in it. `commands`: for each step of the rehearsal, its commands."""

    def __init__(self, lab, planned=(), commands=(), note: str = "", ending: str = ""):
        super().__init__(lab, list(planned), note, ending)
        self.commands = {step.id: list(some) for step, some in zip(self.all, commands)}
        self.at: dict[int, int] = {}                    # step -> the number of the command that runs
        self.touches: dict[int, list[dict]] = {}          # step -> light touches: no warning, only for who asks. text, numbers

    def describe(self, name: str, arguments: dict, file: str, line: int) -> Planned:
        text, source = arguments["text"], arguments["source"]
        return Planned(source, text, name, (text,), file, line, source)

    def touched(self, id: int | None, text: str, numbers: list[str]) -> None:
        if id is not None:
            self.touches.setdefault(id, []).append({"text": text, "numbers": numbers})

    def command(self, id: int | None, text: str) -> None:
        """The robot begins this small command."""
        if id is None:
            return
        k = self.at.get(id, -1) + 1
        self.at[id] = k
        some = self.commands.setdefault(id, [])
        some[k:k + 1] = [text]                          # what really happens has the last word

    def doing(self) -> str:
        running = next((step for step in self.all if step.status == "running"), None)
        some = self.commands.get(running.id, []) if running else []
        k = self.at.get(running.id, -1) if running else -1
        return some[k] if 0 <= k < len(some) else ""

    def as_data(self) -> list[dict]:
        return [{**step, "commands": self.commands.get(step["id"], []), "at": self.at.get(step["id"], -1), "notes": self.touches.get(step["id"], [])}
                for step in super().as_data()]


class LabOfSteps:
    """What `Steps` needs of a lab."""

    class NoLocks:
        @staticmethod
        def is_waiting(task) -> bool:
            return False                                # there is one machine, so nobody waits for another one

    def __init__(self, clock):
        self._clock, self.clock, self.locks = clock, self, self.NoLocks()

    def now(self) -> float:
        return self._clock.time

    async def pause(self) -> None:
        self._clock.pause()


class Desk:
    """In the place of the `PageServer` of the other lab, for `run_panel`."""

    def __init__(self, clock, steps: OwnSteps):
        self.clock, self.steps = clock, steps
        self.viewer_url = ""
        self.last_state: dict = {}                      # for the info window, which this lab fills by itself
        self.run, self.message = "waiting", ""
        self.table: list[dict] = []                     # what is where, at the end
        self.in_the_tips = lambda: ""
        self.started = asyncio.Event()
        self.loop = asyncio.get_running_loop()
        self.home = ""                                  # the address of the page that prepares a run, if there is one: "New gel run" goes there
        self.first = 1                                  # number of the first step in the list
        self.asked = 0.0                                # when a page has asked last how it goes: `time.monotonic()`
        self.begins = False                             # somebody has pressed Start already: the run begins as soon as its picture is there
        self.leave = None                               # a coroutine function that ends the run at once, for who goes back to that page

    def over(self, run: str, message: str, table: list[dict]) -> None:
        self.run, self.message, self.table = run, message, table

    def short_state(self) -> dict:
        self.asked = time.monotonic()
        return {"run": self.run, "message": self.message, "paused": self.clock.paused, "speed": self.clock.speed, "time": self.clock.time,
                "doing": self.steps.doing(), "tips": self.in_the_tips(), "table": self.table, "home": self.home, "begins": self.begins,
                "first": self.first}

    def order_from_a_thread(self, order: dict) -> str:
        """Why it was not done, or nothing."""
        async def obey() -> str:
            if order.get("type") == "leave" and self.leave:
                await self.leave()
                return ""
            try:
                return "" if self._do(order.get("type"), order) else f"this does not fit now, the run is {self.run}"
            except (ValueError, KeyError) as error:
                return str(error)
        try:
            return asyncio.run_coroutine_threadsafe(obey(), self.loop).result(SILENT_AFTER)
        except concurrent.futures.TimeoutError:
            return "the program does not answer just now"

    def begin(self) -> None:
        """As if somebody had pressed Play."""
        if self.run == "waiting":
            self._do("start", {})

    def _do(self, kind: str, order: dict) -> bool:
        """False if it makes no sense now."""
        if self.run in OVER or kind not in ("start", "resume", "pause", "step", "run_to", "speed"):
            return False
        if kind == "speed":
            self.clock.set_speed(order["value"])
        elif kind == "pause":
            if self.run != "running":
                return False
            self.clock.pause()
        else:
            if kind == "step":
                self.steps.one_step()
            elif kind == "run_to":
                self.steps.run_to(order["step"])
            else:
                self.steps.play()
            self.run = "running"
            self.started.set()
            self.clock.resume()
        return True
