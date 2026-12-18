"""Add the twin's run panel to PyLabRobot's own 3D viewer page, without editing PyLabRobot.

A small pass-through server sits in front of `Viewer3D`'s file server. Every request is forwarded
to it unchanged, except the viewer's main page, where one stylesheet and one script of ours are
added. Our own files are served under `/twin/`. So PyLabRobot's files stay untouched and its
updates keep arriving; the only coupling is the handful of page landmarks in `ANCHORS`, which
`tests/twin/test_overlay.py` checks against the installed viewer so an update that moves them
fails loudly instead of quietly breaking the page.
"""

import http.server
import json
import mimetypes
import socket
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

STATIC_DIR = Path(__file__).parent / "static"

# Landmarks in PyLabRobot's viewer page that the overlay attaches to. overlay.js uses the same.
ANCHORS = {
    "navbar": 'class="navbar"',
    "device_tools": 'id="navbar-device-tools"',
    "left_rail": 'id="toolbar-left"',
    "viewport": 'id="viewport"',
}

ALLOWED_HOSTS = {"127.0.0.1", "localhost"}
PORT_TRIES = 20


class OverlayError(RuntimeError):
    """The viewer page no longer has the shape the overlay expects."""


def inject(page: str, run_ws_url: Optional[str]) -> str:
    """Add our stylesheet before </head> and our config + script before the last </body>."""
    head_at, body_at = page.find("</head>"), page.rfind("</body>")
    if head_at < 0 or body_at < 0:
        raise OverlayError("the viewer page has no </head> or </body> to attach the panel to")
    config = json.dumps({"ws": run_ws_url, "anchors": list(ANCHORS)})
    head = '<link rel="stylesheet" href="/twin/overlay.css">\n'
    body = (f"<script>window.TWIN_CONFIG = {config};</script>\n"
            '<script src="/twin/overlay.js"></script>\n')
    page = page[:body_at] + body + page[body_at:]
    return page[:head_at] + head + page[head_at:]


def _hostname(value: Optional[str]) -> str:
    if not value:
        return ""
    value = value.strip().lower()
    if value.startswith("["):
        return value[1:value.find("]")]
    return value.split(":", 1)[0]


class _QuietServer(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        # A browser that closes mid-download is not an error of ours (PyLabRobot's viewer does
        # the same); anything else is still reported.
        import sys
        if isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError, socket.timeout)):
            return
        super().handle_error(request, client_address)


class OverlayServer:
    """Serve PyLabRobot's viewer page with the twin's panel added. Binds to 127.0.0.1 only."""

    def __init__(self, viewer, run_ws_url: Optional[str] = None, host: str = "127.0.0.1",
                 port: int = 8765, static_dir: Path = STATIC_DIR) -> None:
        self.viewer = viewer
        self.run_ws_url = run_ws_url
        self.host = host
        self.port = port
        self.static_dir = Path(static_dir).resolve()
        self._httpd: Optional[http.server.ThreadingHTTPServer] = None

    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.port}/#token={self.viewer.token}"

    def start(self) -> None:
        handler = self._handler_class()
        for attempt in range(PORT_TRIES):
            try:
                self._httpd = _QuietServer((self.host, self.port), handler)
                break
            except OSError:
                if attempt == PORT_TRIES - 1:
                    raise
                self.port += 1
        threading.Thread(target=self._httpd.serve_forever, kwargs={"poll_interval": 0.05},
                         daemon=True, name="twin_overlay").start()

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None

    def _handler_class(self):
        overlay = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            timeout = 30.0

            def log_message(self, fmt, *args):
                pass

            def do_GET(self):
                if _hostname(self.headers.get("Host")) not in ALLOWED_HOSTS:
                    return self._send(403, b"unrecognised Host", "text/plain")
                path = self.path.split("?", 1)[0].split("#", 1)[0]
                if path.startswith("/twin/"):
                    return self._own_file(path[len("/twin/"):])
                return self._forward(path)

            def _own_file(self, name: str):
                target = (overlay.static_dir / name).resolve()
                if overlay.static_dir not in target.parents or not target.is_file():
                    return self._send(404, b"not found", "text/plain")
                kind = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
                if kind.startswith("text/") or kind.endswith("javascript"):
                    kind += "; charset=utf-8"
                return self._send(200, target.read_bytes(), kind, "no-cache")

            def _forward(self, path: str):
                upstream = f"http://127.0.0.1:{overlay.viewer.fs_port}{self.path}"
                request = urllib.request.Request(upstream, headers={"Host": "127.0.0.1"})
                try:
                    with urllib.request.urlopen(request, timeout=30) as response:
                        body, status = response.read(), response.status
                        kind = response.headers.get("Content-Type", "application/octet-stream")
                        cache = response.headers.get("Cache-Control", "no-cache")
                except urllib.error.HTTPError as error:
                    return self._send(error.code, error.read(), "text/plain")
                except (urllib.error.URLError, socket.timeout):
                    return self._send(502, b"the 3D viewer is not answering", "text/plain")
                if path in ("/", "/index.html"):
                    try:
                        body = inject(body.decode("utf-8"), overlay.run_ws_url).encode("utf-8")
                    except OverlayError:
                        pass  # serve the viewer as it is: a plain viewer beats a broken page
                    cache = "no-store"
                return self._send(status, body, kind, cache)

            def _send(self, status: int, body: bytes, kind: str, cache: str = "no-store"):
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", cache)
                self.end_headers()
                self.wfile.write(body)

        return Handler
