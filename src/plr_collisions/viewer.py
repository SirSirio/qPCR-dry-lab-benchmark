"""The findings in PyLabRobot's own 3D viewer: red and orange boxes, and the text of the report.

    view = CollisionView(Viewer3D(tree, open_browser=False))
    await view.start()              # open `view.url` in a browser, not the address of the viewer itself
    view.found = findings           # the page shows them within half a second
    await view.stop()

No file of PyLabRobot is changed. A small server stands in front of the viewer's own one and hands everything on. Only the
main page gets two more lines, for our style and our script. The idea comes from the older qPCR model (src/twin/overlay.py).
"""

import http.server
import json
import mimetypes
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable, List, Optional
from urllib.parse import urlsplit

from pylabrobot.visualizer3D import Viewer3D

from .boxes import Box
from .check import Finding

STATIC = Path(__file__).parent / "static"
OURS = "/collisions/"
HEAD = f'<link rel="stylesheet" href="{OURS}collisions.css">\n'
BODY = f'<script type="module" src="{OURS}collisions.js"></script>\n'
OWN_NAMES = {"127.0.0.1", "localhost"}
# What our script uses of PyLabRobot's page: file -> names. A test looks whether they are still there.
LANDMARKS = {
    "/": ['id="viewport"', '"three"'],
    "/app.js": ["plrViewer"],
    "/tools.js": ["export function pick(event) {", "selected, showHoverBox", "import { modelOf, treeDepth, world }"],
    "/renderer.js": ["export const view", "export function frameBox", "export function setProjection"],
    "/frame.js": ["export function invalidate"],
    "/live.js": ["export function setGlideSeconds"]}


# A click takes a whole machine, or a plate. When the machine is selected already, the next click takes the part under the mouse.
PICK = "export function pick(event) {"
PICK_WHOLE = """export function pick(event) {
  const hit = pickPart(event);
  if (!hit) return hit;
  let whole = hit.index;
  for (let at = whole; world.parentOf[at] >= 0; at = world.parentOf[at]) {
    if (at === selected && modelOf(at).category !== "plate") return hit;
    whole = at;
    if (modelOf(at).category === "plate") break;
  }
  return { index: whole };
}

function pickPart(event) {"""


class CollisionView:
    """`say` makes the text of a finding; normally it is the finding's own."""

    def __init__(self, viewer: Viewer3D, port: int = 0, say: Callable[[Finding], str] = str):
        self.viewer, self.found, self.say = viewer, [], say
        self.state: Callable[[], Optional[dict]] = lambda: None     # {"run", "paused", "speed", "time"}: then the page shows a play button
        self.order: Callable[[dict], None] = lambda order: None     # gets what the player pressed: {"type": "start"}, ... From another thread
        self._port, self._server = port, None  # type: int, Optional[http.server.ThreadingHTTPServer]

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self._server.server_address[1]}/#token={self.viewer.token}"

    async def start(self) -> None:
        await self.viewer.start()
        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", self._port), _handler(self))
        self._server.daemon_threads = True
        self._server.handle_error = lambda *_: None         # a browser that leaves in the middle is no error of ours
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True, name="collision view").start()

    async def stop(self) -> None:
        if self._server:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        await self.viewer.stop()

    def as_data(self) -> List[dict]:
        """What the page asks for, again and again."""
        return [{"kind": finding.kind, "text": self.say(finding), "part": finding.part, "thing": finding.thing, "at": finding.at,
                 "boxes": [_box(box) for box in finding.boxes]} for finding in list(self.found)]


def _box(box: Box) -> dict:
    return {"middle": [box.x, box.y, box.z], "size": list(box.size), "turn": box.turn}


def _handler(view: CollisionView) -> type:
    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = 30.0

        def log_message(self, *_) -> None:
            pass

        def do_GET(self) -> None:
            path = urlsplit(self.path).path
            if urlsplit(f"//{self.headers.get('Host', '')}").hostname not in OWN_NAMES:
                self.answer(403)                            # a page from elsewhere must not read ours under another name
            elif path == OURS + "findings.json":
                self.answer(200, json.dumps(view.as_data()).encode(), "application/json")
            elif path == OURS + "run.json":
                self.answer(200, json.dumps(view.state()).encode(), "application/json")
            elif path.startswith(OURS):
                file = STATIC / path[len(OURS):]
                if file.resolve().parent == STATIC.resolve() and file.is_file():
                    self.answer(200, file.read_bytes(), mimetypes.types_map.get(file.suffix, "text/plain") + "; charset=utf-8")
                else:
                    self.answer(404)
            else:
                self.hand_on(path)

        def do_POST(self) -> None:
            """Only our own page may steer: a browser always says where such a request comes from."""
            host, length = self.headers.get("Host", ""), int(self.headers.get("Content-Length") or 0)
            if urlsplit(f"//{host}").hostname not in OWN_NAMES or self.headers.get("Origin") != f"http://{host}" or self.path != OURS + "order" \
                    or length > 1000:
                self.close_connection = True
                return self.answer(403)
            view.order(json.loads(self.rfile.read(length)))
            self.answer(200, b"{}", "application/json")

        def hand_on(self, path: str) -> None:
            """The answer of PyLabRobot's own server."""
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{view.viewer.fs_port}{self.path}", timeout=30) as answer:
                    body, kind = answer.read(), answer.headers.get("Content-Type", "application/octet-stream")
            except urllib.error.HTTPError as error:
                return self.answer(error.code)
            except OSError:
                return self.answer(502)
            if path == "/tools.js":
                body = body.replace(PICK.encode(), PICK_WHOLE.encode(), 1)
            if path in ("/", "/index.html"):
                body = body.replace(b"</head>", HEAD.encode() + b"</head>", 1).replace(b"</body>", BODY.encode() + b"</body>", 1)
            self.answer(200, body, kind)

        def answer(self, status: int, body: bytes = b"", kind: str = "text/plain") -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

    return Handler
