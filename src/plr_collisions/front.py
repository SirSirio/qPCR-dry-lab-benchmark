"""Additions to the page of PyLabRobot's 3D viewer, without changing a file of PyLabRobot.

    front = Front(Viewer3D(tree, open_browser=False), [Addon("collisions", FOLDER, data={"findings.json": findings})])
    await front.start()             # open `front.url` in a browser, not the address of the viewer itself
    await front.stop()

A small server stands in front of the viewer's own one and hands everything on. The main page gets two more lines for every addition:
its style and its script. The idea comes from the older qPCR model of this project.
"""

from __future__ import annotations

import http.client
import http.server
import json
import os
import mimetypes
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple, Union
from urllib.parse import urlsplit

from pylabrobot.visualizer3D import Viewer3D

PATIENCE = 4        # seconds that we ask PyLabRobot's own server again if it gives no answer

OWN_NAMES = {"127.0.0.1", "localhost"}
LONGEST_ORDER = 1000        # bytes
READ_AT_MOST = 65536        # bytes of a request that we refuse


@dataclass(frozen=True)
class Addon:
    """`NAME.js` and, if there is one, `NAME.css` in `folder` go into the page. All that belongs to it is under the address /NAME/."""
    name: str
    folder: Path
    data: Dict[str, Callable[[], object]] = field(default_factory=dict)     # file name -> what the page gets when it asks for it
    order: Optional[Callable[[dict], object]] = None                        # gets what the page sends to "order"; its result is the answer
    # A file of PyLabRobot's page -> a text in it, and the new text; or several of such pairs.
    changes: Dict[str, Union[Tuple[str, str], Tuple[Tuple[str, str], ...]]] = field(default_factory=dict)


class SteadyViewer(Viewer3D):
    """PyLabRobot's viewer, with one mistake less. To take this out: when `_flush` in visualizer3D/server.py holds back more than locations.

    When a plate changes its carrier, the viewer waits 0.05 s and then sends the new places. Meanwhile it holds back every location, but
    not the rotations. So what turns about a point that is not its corner, like the rotor of a centrifuge or a link of an arm, stands beside
    its axis for some pictures. Here everything about such a thing waits, and comes right after the new places.
    """

    def __init__(self, *arguments, **more):
        super().__init__(*arguments, **more)
        self._held: Dict[str, tuple] = {}

    async def _flush(self) -> None:
        if self._scene_timer is not None:
            moved = {name: state for name, state in self._pending.items() if state[0].keys() & {"location", "rotation"}}
            self._held.update(moved)
            self._pending = {name: state for name, state in self._pending.items() if name not in moved}
        await super()._flush()

    async def _flush_scene(self) -> None:
        await super()._flush_scene()
        held, self._held = self._held, {}
        self._pending = {name: state for name, state in held.items() if self.root.has_resource(name)} | self._pending
        if self._pending:
            await self._flush()


class Front:
    """`data`, `order` and `changes` of the additions are called from another thread.

    The environment variable PLR_FRONT_PORT gives the port when nobody else does: so a page that is open finds a program that was started again.
    """

    def __init__(self, viewer: Viewer3D, addons: Optional[List[Addon]] = None, port: int = 0):
        self.viewer, self.addons = viewer, list(addons or [])
        self._port = port or int(os.environ.get("PLR_FRONT_PORT", 0))
        self._server: Optional[http.server.ThreadingHTTPServer] = None
        self._behind: Optional[int] = None

    @property
    def port(self) -> int:
        return self._server.server_address[1]

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/#token={self.viewer.token}"

    @property
    def viewers_port(self) -> int:
        """Where PyLabRobot's own server answers."""
        return self._behind or self.viewer.fs_port

    async def start(self) -> None:
        await self.viewer.start()
        self.open()

    def open(self, behind: Optional[int] = None) -> None:
        """Only this server, for a viewer that somebody else starts and stops. `behind`: the port of the viewer's own server, if
        `viewer.fs_port` is going to be ours."""
        self._behind = behind
        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", self._port), _handler(self))
        self._server.daemon_threads = True
        self._server.handle_error = lambda *_: None         # a browser that leaves in the middle is no error of ours
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True, name="viewer front").start()

    def close(self) -> None:
        if self._server:
            self._server.shutdown()
            self._server.server_close()
            self._server = None

    async def stop(self) -> None:
        self.close()
        await self.viewer.stop()

    def page(self, body: bytes) -> bytes:
        """PyLabRobot's main page with our lines."""
        for addon in self.addons:
            if (addon.folder / f"{addon.name}.css").is_file():
                line = f'<link rel="stylesheet" href="/{addon.name}/{addon.name}.css">\n'
                body = body.replace(b"</head>", line.encode() + b"</head>", 1)
            line = f'<script type="module" src="/{addon.name}/{addon.name}.js"></script>\n'
            body = body.replace(b"</body>", line.encode() + b"</body>", 1)
        return body

    def fresh_scene(self) -> None:
        """A page that is opened now must get a scene of its own.

        PyLabRobot keeps the first scene and moves plates in it. After a plate has gone to a part that comes later in the tree, a new
        page cannot read this kept scene and stays empty. So we let PyLabRobot forget it, and it builds one for the new page. To take
        this out: when `_moves` in visualizer3D/server.py keeps parents before their children.
        """
        loop = self.viewer._live_loop()
        if loop:
            loop.call_soon_threadsafe(setattr, self.viewer, "_scene_payload", None)


def _handler(front: Front) -> type:
    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = 30.0

        def log_message(self, *_) -> None:
            pass

        def do_GET(self) -> None:
            path = urlsplit(self.path).path
            if urlsplit(f"//{self.headers.get('Host', '')}").hostname not in OWN_NAMES:
                return self.answer(403)                     # a page from elsewhere must not read ours under another name
            addon, name = self.of_an_addon(path)
            if addon is None:
                self.hand_on(path)
            elif name in addon.data:
                self.answer(200, json.dumps(addon.data[name]()).encode(), "application/json")
            else:
                file = addon.folder / name
                if file.resolve().parent == addon.folder.resolve() and file.suffix in (".js", ".css") and file.is_file():
                    self.answer(200, file.read_bytes(), mimetypes.types_map.get(file.suffix, "text/plain") + "; charset=utf-8")
                else:
                    self.answer(404)

        def do_POST(self) -> None:
            """Only our own page may steer: a browser always says where such a request comes from."""
            host, length = self.headers.get("Host", ""), self.headers.get("Content-Length", "")
            addon, name = self.of_an_addon(self.path)
            self.close_connection = True                    # what we do not read must not be taken for the next request
            sent = self.read_order(int(length) if length.isdigit() else 0)      # before any answer: see there
            if urlsplit(f"//{host}").hostname not in OWN_NAMES or self.headers.get("Origin") != f"http://{host}":
                return self.answer(403)
            if addon is None or addon.order is None or name != "order":
                return self.answer(404)
            if not length.isdigit() or int(length) > LONGEST_ORDER:
                return self.answer(413)
            try:
                order = json.loads(sent)
            except ValueError:
                order = None
            if not isinstance(order, dict):
                return self.answer(400)
            self.answer(200, json.dumps(addon.order(order)).encode(), "application/json")

        def read_order(self, length: int) -> bytes:
            """Windows cuts a connection that is closed with something unread, and the answer is lost with it."""
            self.connection.settimeout(2)
            try:
                return self.rfile.read(min(length, READ_AT_MOST))
            except OSError:                                 # it said that more would come
                return b""

        def of_an_addon(self, path: str) -> Tuple[Optional[Addon], str]:
            _, first, *rest = path.split("/", 2)
            return next((addon for addon in front.addons if rest and addon.name == first), None), rest[0] if rest else ""

        def hand_on(self, path: str) -> None:
            """The answer of PyLabRobot's own server."""
            main = path in ("/", "/index.html")
            if main:
                front.fresh_scene()
            give_up = time.monotonic() + PATIENCE
            while True:
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{front.viewers_port}{self.path}", timeout=30) as answer:
                        body, kind = answer.read(), answer.headers.get("Content-Type", "application/octet-stream")
                    break
                except urllib.error.HTTPError as error:
                    return self.answer(error.code)
                except (OSError, http.client.HTTPException):        # a busy computer drops a connection now and then: ask again
                    if time.monotonic() > give_up:
                        return self.answer(502)
                    time.sleep(0.05)
            for addon in front.addons:
                if path in addon.changes:
                    pairs = addon.changes[path]
                    for old, new in [pairs] if isinstance(pairs[0], str) else pairs:
                        body = body.replace(old.encode(), new.encode(), 1)
            self.answer(200, front.page(body) if main else body, kind)

        def answer(self, status: int, body: bytes = b"", kind: str = "text/plain") -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")     # no other page may show it inside itself and catch a click on it
            self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)

    return Handler
