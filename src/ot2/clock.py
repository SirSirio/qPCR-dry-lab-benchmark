"""The time of the lab, inside this program: it runs, stands still, or runs faster. One machine works here, one thing after the other.

    clock = Clock("auto")
    await clock.work(1.5, show)         # 1.5 seconds of the lab. `show(t)` is called again and again with the seconds since the beginning
    clock.pause(), clock.resume()       # also in the middle of a move
"""

import asyncio
import time

SLOWEST, FASTEST = 1, 200
AUTO = "auto"
LOOK, WAIT = 1.5, 5         # with "auto": times real time, while something moves over the deck, and while only the plunger works or something is done once more
HICCUP = 0.25               # real seconds: after a pause of the computer that is longer than this, nothing jumps
PICTURE = 1 / 45            # real seconds from one position to the next. The page draws the way between two of them


class Clock:
    def __init__(self, speed: float | str = AUTO):
        self.speed = checked_speed(speed)
        self.time = 0.0
        self.paused = True
        self._go = asyncio.Event()
        self._spare = 0.0               # real seconds that the last work was shorter than its last picture

    def set_speed(self, speed: float | str) -> None:
        self.speed = checked_speed(speed)

    def pause(self) -> None:
        self.paused = True
        self._go.clear()

    def resume(self) -> None:
        self.paused = False
        self._go.set()

    def rate(self, quick: bool) -> float:
        return (WAIT if quick else LOOK) if self.speed == AUTO else self.speed

    async def work(self, seconds: float, show=lambda t: None, quick: bool = False) -> None:
        """`quick`: there is not much to see, so the speed "auto" passes it faster."""
        begin, gone = self.time, 0.0
        last, self._spare = time.perf_counter() - self._spare, 0.0
        while gone < seconds:
            if not self._go.is_set():
                await self._go.wait()
                last = time.perf_counter()
            left = (seconds - gone) / self.rate(quick)
            await asyncio.sleep(max(min(PICTURE, left) - (time.perf_counter() - last), 0))
            now = time.perf_counter()
            real, last = min(now - last, HICCUP), now
            if not self._go.is_set():
                continue
            gone += real * self.rate(quick)
            if gone < seconds:
                self.time = begin + gone
                show(gone)
        self._spare = min((gone - seconds) / self.rate(quick), PICTURE)
        self.time = begin + seconds
        show(seconds)


class NoClock(Clock):
    """For the rehearsal and for tests: it only counts, and only the end of each work is shown."""

    def __init__(self):
        super().__init__(FASTEST)
        self.resume()

    async def work(self, seconds: float, show=lambda t: None, quick: bool = False) -> None:
        self.time += seconds
        show(seconds)


def checked_speed(speed) -> float | str:
    if speed == AUTO:
        return AUTO
    if type(speed) not in (int, float) or not SLOWEST <= speed <= FASTEST:      # refuses true and NaN, too
        raise ValueError(f"the speed must be a number from {SLOWEST} to {FASTEST}, or {AUTO}")
    return speed
