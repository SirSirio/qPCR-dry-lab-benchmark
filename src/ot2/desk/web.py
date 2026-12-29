"""The page and its questions, over the network of this computer only.

    GET  /?key=...              the page. Its key comes back as a cookie, so the page itself never has to think of it
    GET  /page/NAME             a file of the page
    GET  /plan?strips=6&...     the plan of a run as JSON (gels/plan.py, `Plan.to_json`). Without choices: for the last ones
    GET  /run.json              how the run goes: {"state", "text", "viewer", "step", "of", "seconds_left", "starts_in", "ended", "choices", "plan"}
    POST /start {choices}       -> {"ok": true}, or 409 {"error", "field"}. More beside the choices: "theme", dark or light
    POST /stop                  the run ends where it is -> as /run.json
    POST /new_rack {"slot": "10"}, /old_rack {"slot": "10"}     -> the plan with the tips as they are now

What cannot be done: 400 or 409 with {"error": plain words, "field": the choice that it is about, or null}.
"""

import http.cookies
import http.server
import json
import pathlib
import re
import secrets
import threading
import traceback
from urllib.parse import parse_qsl, urlsplit

from .desk import Desk, Refused, as_words

PAGE = pathlib.Path(__file__).parent / "page"
OWN_NAMES = {"127.0.0.1", "localhost"}
LONGEST_ORDER, READ_AT_MOST = 10_000, 65_536            # bytes
KINDS = {".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml",
         ".png": "image/png", ".woff2": "font/woff2"}                        # not from Windows: its list sometimes says text/plain, and then a browser refuses modules
NO_KEY = "This page needs its whole address, with the key at its end, as it stands in the terminal."


class Web:
    """`url` is known at once, and `serve` begins to answer: so the desk can tell its robots the address before it stands. `before`: the address of the
    last time. With the same one, a page that is still open finds the new program. If somebody else has the port now, it gets another one."""

    def __init__(self, page: pathlib.Path = PAGE, before: str = ""):
        self.page, self.desk = page, None
        old = re.fullmatch(r"http://127\.0\.0\.1:(\d+)/\?key=([\w-]{22})", before)
        self.key = old[2] if old else secrets.token_urlsafe(16)
        try:
            self._server = _Server(("127.0.0.1", int(old[1]) if old else 0), _handler(self))
        except OSError:
            self._server = _Server(("127.0.0.1", 0), _handler(self))
        self._server.daemon_threads = True
        self._server.handle_error = lambda *_: None         # a browser that leaves in the middle is no error of ours
        self.port = self._server.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}/?key={self.key}"

    def serve(self, desk: Desk) -> None:
        self.desk = desk
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True, name="page").start()

    def close(self) -> None:
        if self.desk:
            self._server.shutdown()
        self._server.server_close()


class _Server(http.server.ThreadingHTTPServer):
    allow_reuse_address = False         # on Windows it would mean: also a port that another program is using now


def _handler(web: Web) -> type:
    def of(order: dict) -> dict:
        return as_words(order.get("choices", order))

    def start(order: dict) -> dict:
        theme = "dark" if order.pop("theme", "light") == "dark" else "light"        # of the page: the 3D lab follows
        return web.desk.start(of(order), theme)
    orders = {"/start": start, "/stop": lambda order: web.desk.stop(),
              "/new_rack": lambda order: web.desk.new_rack(order.get("slot")), "/old_rack": lambda order: web.desk.old_rack(order.get("slot"))}

    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = 60.0

        def log_message(self, *_) -> None:
            pass

        def do_GET(self) -> None:
            path, words = urlsplit(self.path).path, dict(parse_qsl(urlsplit(self.path).query, keep_blank_values=True))
            if not self.may_ask(words.pop("key", None)):
                return
            if path in ("/", "/index.html"):
                self.file(web.page / "index.html", {"Set-Cookie": f"{self.cookie}={web.key}; HttpOnly; SameSite=Strict; Path=/"})
            elif path == "/run.json":
                self.data(web.desk.run)
            elif path == "/plan":
                self.data(lambda: web.desk.plan(words))
            elif path.startswith("/page/"):
                file = (web.page / path.removeprefix("/page/")).resolve()
                self.file(file) if file.is_relative_to(web.page.resolve()) and file.suffix in KINDS else self.answer(404)
            else:
                self.answer(404)

        def do_POST(self) -> None:
            host, length = self.headers.get("Host", ""), self.headers.get("Content-Length", "0")
            self.close_connection = True                    # what we do not read must not be taken for the next request
            sent = self.read_order(int(length) if length.isdigit() else 0)      # before any answer, or Windows cuts it off
            if self.headers.get("Origin") != f"http://{host}":
                return self.answer(403)                     # only our own page may steer: a browser always says where a request comes from
            if not self.may_ask(None):
                return
            path = urlsplit(self.path).path
            if path not in orders:
                return self.answer(404)
            try:
                order = json.loads(sent or b"{}")
                if not isinstance(order, dict):
                    raise ValueError
            except ValueError:
                return self.answer(400, _json({"error": "The page has sent something that is no order.", "field": None}), "application/json")
            self.data(lambda: orders[path](order))

        @property
        def cookie(self) -> str:
            """Cookies belong to a computer and not to a port, and several programs can run on it."""
            return f"gel_{web.port}"

        def may_ask(self, key: str | None) -> bool:
            if urlsplit(f"//{self.headers.get('Host', '')}").hostname not in OWN_NAMES:
                self.answer(403)                            # a page from elsewhere must not read ours under another name
                return False
            cookies = http.cookies.SimpleCookie()
            try:
                cookies.load(self.headers.get("Cookie", ""))
            except http.cookies.CookieError:
                pass
            told = key or (cookies[self.cookie].value if self.cookie in cookies else "")
            if secrets.compare_digest(told.encode(), web.key.encode()):
                return True
            self.answer(403, NO_KEY.encode())
            return False

        def read_order(self, length: int) -> bytes:
            self.connection.settimeout(2)
            try:
                return self.rfile.read(min(length, READ_AT_MOST)) if length <= LONGEST_ORDER else b"?"
            except OSError:                                 # it said that more would come
                return b"?"

        def data(self, ask) -> None:
            try:
                status, told = 200, ask()
            except Refused as error:
                status, told = error.status, {"error": str(error), "field": error.field}
            except Exception as error:
                traceback.print_exc()
                status, told = 500, {"error": f"Something is wrong in the program: {type(error).__name__}: {error}", "field": None}
            self.answer(status, _json(told), "application/json")

        def file(self, file: pathlib.Path, more: dict | None = None) -> None:
            if not file.is_file():
                return self.answer(404)
            self.answer(200, file.read_bytes(), KINDS[file.suffix], more)

        def answer(self, status: int, body: bytes = b"", kind: str = "text/plain", more: dict | None = None) -> None:
            self.send_response(status)
            letters = "; charset=utf-8" if kind.startswith("text/") or kind == "application/json" else ""
            always = {"Cache-Control": "no-store", "X-Frame-Options": "DENY", "Content-Security-Policy": "frame-ancestors 'none'",
                      "Referrer-Policy": "no-referrer"}
            for name, value in {"Content-Type": kind + letters, "Content-Length": str(len(body)), **always, **(more or {})}.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)

    return Handler


def _json(told: dict) -> bytes:
    return json.dumps(told, allow_nan=False).encode()
