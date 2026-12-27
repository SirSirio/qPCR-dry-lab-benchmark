"""Shows a running lab on the live 3D page, and lets the player start, pause and change the speed.

    page = await PageServer.start(lab)
    open_in_browser(page.url)
    await page.wait_for_start()                 # the lab stands still until somebody presses Start
    ...                                         # the experiment
    await page.status("finished")
    await page.close()

The page gets what `Lab.state()` says plus "run" and "message", and nothing else: first everything
({"type": "state", ...}), then only the keys that changed ({"type": "change", ...}). It may send {"type": "start"},
"pause", "resume" and {"type": "speed", "value": 20} (or "auto"). With `steps` (workflow/steps.py) also "step", and {"type": "run_to", "step": 7}.

The run never waits for a page. One task looks at the lab: at once when the journal has a new line, else about 20
times a second while somebody watches. Every page has a task of its own that sends. If a page is slow, its news pile up
in one dict, where a new position of the arm replaces the old one.
"""

import asyncio
import concurrent.futures
import json
import logging
import os
import subprocess
import sys
import time
import webbrowser

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

from .page import build

BEAT = 1 / 20               # real seconds between two looks at the lab while somebody watches
QUARTER = 0.25              # real seconds between two messages that only say how late it is
WORDS = ("waiting", "running", "finished", "failed")
OVER = ("finished", "failed")
SPEEDS = (1, 200)           # what the clock allows
PATIENCE = 2                # real seconds that `status` and `close` wait at most
NO_BROWSER = "CELL_LAB_NO_BROWSER"
SILENT_AFTER = 2            # real seconds without an answer of the program, for the run panel

log = logging.getLogger(__name__)
quiet = logging.getLogger(__name__ + ".network")        # a browser that hangs up early is no news for the player
quiet.setLevel(logging.CRITICAL)


class PageServer:
    """Use `await PageServer.start(lab)`. It lives in the program that runs the experiment."""

    def __init__(self, lab, note: str = ""):
        self.url, self._note = "", note
        self.viewer_url = ""                # PyLabRobot's viewer beside this page, if there is one
        self.steps = None                   # workflow/steps.py; then a player can stop between two steps
        self._lab = lab
        self._run, self._message = "waiting", "The lab is ready."
        self._state: dict = {}              # the last answer of the lab; it stays when the lab is gone
        self._closed_book = False           # the run is over, and we have its last state
        self._news = News()
        self._viewers: set[Viewer] = set()
        self._look_now = asyncio.Event()
        self._after_look: list[asyncio.Future] = []     # who waits until the next look is over
        self._started = asyncio.Event()

    @classmethod
    async def start(cls, lab, note: str = "") -> "PageServer":
        """Serve the page on a free port of this computer. The run is "waiting" then. `note` stands before every message."""
        self = cls(lab, note)
        self._state = await lab.state()
        self._page = await asyncio.to_thread(build.html, {"room": lab.room.version, "ws": "/ws"})
        self._server = await serve(self._serve_viewer, "127.0.0.1", 0, process_request=self._answer, logger=quiet, compression=None,
                                   max_size=10_000, open_timeout=5, close_timeout=1)
        port = self._server.sockets[0].getsockname()[1]
        self.url = f"http://127.0.0.1:{port}/"
        self._names = {f"127.0.0.1:{port}", f"localhost:{port}"}
        lab.changed.append(self._journal_line)
        self._loop = asyncio.get_running_loop()
        self._watching = asyncio.create_task(self._watch())
        return self

    async def wait_for_start(self) -> None:
        """Pause the lab until somebody presses Start on a page."""
        if not self._started.is_set():
            await self._lab.clock.pause()
        await self._started.wait()

    async def status(self, run: str, message: str = "") -> None:
        """Say how the run goes: "waiting", "running", "finished" or "failed".

        Say "finished" or "failed" before the lab is closed: the page then takes its last look at the lab.
        """
        if run not in WORDS:
            raise ValueError(f"the run cannot be {run!r}, only {', '.join(WORDS)}")
        self._run, self._message = run, message
        looked = asyncio.get_running_loop().create_future()
        self._after_look.append(looked)
        self._look_now.set()
        await asyncio.wait({looked}, timeout=PATIENCE)

    async def close(self) -> None:
        """Send what is left, and end. A page that is open keeps its last picture. A second call does nothing."""
        if self._watching.done():
            return
        self._lab.changed.remove(self._journal_line)
        self._watching.cancel()
        await asyncio.gather(self._watching, return_exceptions=True)
        if self._viewers:
            await asyncio.wait({asyncio.create_task(viewer.up_to_date.wait()) for viewer in self._viewers}, timeout=PATIENCE / 2)
        self._server.close()
        await asyncio.wait({asyncio.create_task(self._server.wait_closed())}, timeout=PATIENCE)

    # ---- looking at the lab

    def _journal_line(self, line: dict) -> None:
        self._look_now.set()

    async def _watch(self) -> None:
        loop = asyncio.get_running_loop()
        while True:
            beat = loop.call_later(BEAT, self._look_now.set) if self._viewers and not self._closed_book else None
            await self._look_now.wait()
            if beat:
                beat.cancel()
            self._look_now.clear()
            waiting, self._after_look = self._after_look, []
            try:
                await self._look()
                self._publish()
            except Exception:               # a mistake of ours must not end the page, and never the run
                log.exception("the page could not be brought up to date")
            for looked in waiting:
                if not looked.done():
                    looked.set_result(None)

    async def _look(self) -> None:
        if self._closed_book:
            return
        over = self._run in OVER            # asked first: what happens during this look belongs to the next one
        try:
            self._state = await self._lab.state()
        except Exception as error:          # the clock or a machine is gone. The run itself will say so
            log.debug("the lab did not answer: %r", error)
        self._closed_book = over

    def _publish(self) -> None:
        everything = {**self._state, "run": self._run, "message": f"{self._note} {self._message}".strip()}
        news = self._news.pick(everything, time.perf_counter())
        for viewer in self._viewers:
            if viewer.is_new:
                viewer.tell({"type": "state", **everything})
            elif news:
                viewer.tell(news)

    # ---- the pages

    async def _serve_viewer(self, connection) -> None:
        viewer = Viewer(connection)
        self._viewers.add(viewer)
        self._look_now.set()
        sending = asyncio.create_task(viewer.send_news())
        try:
            async for text in connection:
                await self._obey(text)
        except ConnectionClosed:
            pass
        finally:
            self._viewers.discard(viewer)
            viewer.up_to_date.set()         # nobody needs to wait for it any more
            sending.cancel()
            await asyncio.gather(sending, return_exceptions=True)

    async def _obey(self, text: str | bytes) -> str:
        """Do what a page asks for. Whatever it sends, the run goes on. Returns why it was not done, or nothing."""
        why = ""
        try:
            order = json.loads(text)
            if not await self._do(order["type"], order):
                why = f"this does not fit now, the run is {self._run}"
        except Exception as error:
            why = str(error) if isinstance(error, ValueError) else f"{type(error).__name__}: {error}"
        if why:
            log.warning("message of a page ignored: %.80r (%s)", text, why)
        self._look_now.set()
        return why

    async def _do(self, kind: str, order: dict) -> bool:
        """False if it makes no sense now."""
        clock = self._lab.clock
        if kind == "start" and self._run != "waiting":
            return True                     # two pages pressed it at the same time
        if kind in ("step", "run_to"):
            if not self.steps or self._run in OVER:
                return False
            if kind == "step":
                self.steps.one_step()
            else:
                self.steps.run_to(order["step"])
        elif kind in ("start", "resume") and self.steps:
            self.steps.play()
        if kind in ("start", "step", "run_to") and self._run == "waiting":
            await clock.resume()            # first: if it fails, somebody can press Start again
            self._run, self._message = "running", ""
            self._started.set()
        elif kind in ("step", "run_to"):
            await clock.resume()
        elif kind == "speed" and self._run not in OVER:
            await clock.set_speed(_checked_speed(order["value"]))
        elif kind == "pause" and self._run == "running":
            await clock.pause()
        elif kind == "resume" and self._run == "running":
            await clock.resume()
        else:
            return False
        return True

    # ---- for the run panel in PyLabRobot's viewer (run_panel.py). Both are called from another thread

    def short_state(self) -> dict:
        async def look() -> dict:
            await self._look()              # a fresh one: after "start", an old one would still say "paused"
            return self._short()
        try:
            return asyncio.run_coroutine_threadsafe(look(), self._loop).result(SILENT_AFTER)
        except concurrent.futures.TimeoutError:             # the experiment holds the whole program, for example with time.sleep
            return {**self._short(), "run": "silent"}

    @property
    def last_state(self) -> dict:
        """What the lab said at the last look, see `Lab.state`. For other threads: it is never changed, only replaced."""
        return self._state

    def _short(self) -> dict:
        return {"run": self._run, "message": self._message if self._run in OVER else "",
                **{name: self._state.get(name) for name in ("paused", "speed", "time")}}

    def order_from_a_thread(self, order: dict) -> str:
        """Why it was not done, or nothing."""
        try:
            return asyncio.run_coroutine_threadsafe(self._obey(json.dumps(order)), self._loop).result(SILENT_AFTER)
        except concurrent.futures.TimeoutError:
            return "the program does not answer just now. It will do this as soon as it can"

    # ---- plain web requests

    def _answer(self, connection, request):
        """The page itself. None lets a websocket in.

        Other web pages in the same browser can also reach this port. They must not steer or read the lab, so the
        request has to use our own name (Host), and a websocket has to come from our own page (Origin).
        """
        origins = request.headers.get_all("Origin")         # programs that are not browsers send none
        if request.headers.get_all("Host") not in [[name] for name in self._names] \
                or not {*origins} <= {f"http://{name}" for name in self._names}:
            return connection.respond(403, "Only the page of this lab may ask here.\n")
        if request.path == "/ws":
            return None
        if request.path != "/":
            return connection.respond(404, "There is only one page here: /\n")
        answer = connection.respond(200, self._page)
        del answer.headers["Content-Type"]
        answer.headers["Content-Type"] = "text/html; charset=utf-8"
        answer.headers["Cache-Control"] = "no-store"        # the next run may have the same port
        answer.headers["X-Frame-Options"] = "DENY"          # no other page may show it inside itself
        return answer


class Viewer:
    """One open page, and the news that it has not got yet."""

    def __init__(self, connection):
        self.is_new = True
        self.up_to_date = asyncio.Event()
        self._connection = connection
        self._news: dict = {}
        self._something = asyncio.Event()

    def tell(self, news: dict) -> None:
        """Newer values replace the ones that are not sent yet. Never waits."""
        self.is_new = False
        self._news = {"type": "change", **self._news, **news}
        self.up_to_date.clear()
        self._something.set()

    async def send_news(self) -> None:
        try:
            while True:
                await self._something.wait()
                self._something.clear()
                news, self._news = self._news, {}
                await self._connection.send(json.dumps(news))       # waits as long as the page is slow
                if not self._news:
                    self.up_to_date.set()
        except ConnectionClosed:
            pass
        except Exception:
            log.exception("a page gets no more news")
            await self._connection.close()                          # it connects again by itself


class News:
    """Picks what is worth a message: the time and the minutes of the plates change all the time."""

    def __init__(self):
        self._sent: dict = {}
        self._time_sent = self._plates_sent = 0.0       # real time

    def pick(self, state: dict, now: float) -> dict:
        """The keys that the pages need now, `now` in real seconds. They count as sent."""
        news = {key: value for key, value in state.items() if key not in self._sent or value != self._sent[key]}
        if "plates" in news and self._only_minutes(state["plates"], now):
            del news["plates"]
        if set(news) == {"time"} and not self._time_is_due(state["time"], now):
            return {}
        if "time" in news:
            self._time_sent = now
        if "plates" in news:
            self._plates_sent = now
        self._sent.update(news)
        return news

    def _time_is_due(self, lab_time: float, now: float) -> bool:
        """After a quarter of a second, or if the page, which counts on at the last rate, is wrong: the clock jumped."""
        passed, rate = now - self._time_sent, self._sent["rate"]
        return passed >= QUARTER or abs(lab_time - self._sent["time"] - rate * passed) > 1 + rate * BEAT

    def _only_minutes(self, plates: dict, now: float) -> bool:
        """Has nothing changed that the page would show? It shows full minutes."""
        before = self._sent.get("plates")
        if before is None or _in_full_minutes(plates, None) != _in_full_minutes(before, None):
            return False
        return now - self._plates_sent < QUARTER or _in_full_minutes(plates) == _in_full_minutes(before)


def _in_full_minutes(plates: dict, rounded=int) -> dict:
    """With `rounded=None` without the minutes."""
    return {name: {**plate, "minutes_outside": rounded and rounded(plate["minutes_outside"])} for name, plate in plates.items()}


def _checked_speed(speed) -> float | str:
    if speed == "auto":
        return speed
    slowest, fastest = SPEEDS
    if type(speed) not in (int, float) or not slowest <= speed <= fastest:      # refuses true and NaN, too
        raise ValueError(f"the speed must be a number from {slowest} to {fastest}")
    return speed


def open_in_browser(url: str, text: str = "The lab is shown at") -> None:
    """Print the address, and open it in the player's browser. With the environment variable CELL_LAB_NO_BROWSER=1 only print it: for tests
    and for programs that must leave the player's browser alone. (Python's own BROWSER variable does not count on Windows.)

    On Windows we ask Explorer to open it. All that a run starts ends together with the run (referee side), and a browser
    that we start ourselves would end with it. Tried out: Explorer starts the browser outside of our group of processes.
    """
    print(f"{text} {url}", flush=True)
    if os.environ.get(NO_BROWSER, "0") not in ("", "0"):
        return
    try:
        if sys.platform == "win32":
            explorer = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "explorer.exe")
            subprocess.Popen(f'"{explorer}" "{url}"')       # without the quotes it stumbles over a "=" in the address
        else:
            webbrowser.open(url)
    except OSError as error:
        log.warning("the browser could not be opened (%s). Please open the address yourself", error)
