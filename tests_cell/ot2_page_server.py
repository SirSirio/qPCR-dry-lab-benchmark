"""A small server for looking at the page of the gel run and for its tests, without the lab: the real plan, a pretended run.

    python -m tests_cell.ot2_page_server 8731       # then open http://127.0.0.1:8731/

It answers as the real one (src/ot2/desk) does.
"""

import json
import pathlib
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from src.ot2.gels.plan import Choices, make_plan
from src.ot2.gels.tips import Tips

PAGE = pathlib.Path(__file__).resolve().parents[1] / "src" / "ot2" / "desk" / "page"
KINDS = {".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml"}
LINES = ["1-1", "1-2", "2-1", "2-2"]
USED = {10: {row + str(column) for row in "ABCDEFGH" for column in (1, 2)}, 11: {"H12", "G12", "F12"}}


class Desk:
    """What the server knows. The tests set `run` and `answers` by hand."""

    def __init__(self):
        self.tips, self.old = Tips(USED), {}
        self.choices = {"strips": "6", "in_tube": "10", "to_load": "6", "buffer": "mix", "ladders": ",".join(["ladder_1"] * 4), "ladders_start": ",".join(["none"] * 4)}
        self.run = {"state": "none", "text": "", "viewer": None, "step": 0, "of": 0, "seconds_left": 0}
        self.answers, self.slow, self.asked = True, 0.0, []

    def plan(self, words: dict) -> dict:
        self.choices |= words
        said = self.choices
        for name in ("strips", "in_tube", "to_load"):
            try:
                float(said[name])
            except ValueError:
                raise Wrong(name, "Write a number here.") from None
        choices = Choices(int(float(said["strips"])), float(said["in_tube"]), float(said["to_load"]), said["buffer"], dict(zip(LINES, said["ladders"].split(","))), dict(zip(LINES, said["ladders_start"].split(","))))
        return make_plan(choices, self.tips).to_json()

    def start(self) -> None:
        plan = self.plan({})
        self.run = {"state": "starting", "text": "The robot gets ready", "viewer": None, "step": 0, "of": len(plan["steps"]),
                    "seconds_left": plan["seconds"], "starts_in": 8, "choices": plan["choices"], "plan": plan}


class Wrong(Exception):
    def __init__(self, field: str, text: str):
        super().__init__(text)
        self.field = field


def handler(desk: Desk):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_):
            pass

        def send(self, status: int, body, kind: str = "application/json") -> None:
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(status)
            for name, value in (("Content-Type", kind + "; charset=utf-8"), ("Content-Length", len(data)), ("Cache-Control", "no-store")):
                self.send_header(name, str(value))
            self.end_headers()
            self.wfile.write(data)

        def gone(self) -> bool:
            if desk.slow:
                time.sleep(desk.slow)
            if not desk.answers:
                self.close_connection = True
            return not desk.answers

        def do_GET(self):
            path, _, query = self.path.partition("?")
            file = PAGE / ("index.html" if path == "/" else path.removeprefix("/page/"))
            if path in ("/plan", "/run.json"):
                if self.gone():
                    return
                desk.asked.append(self.path)
                if path == "/run.json":
                    return self.send(200, desk.run)
                return self.planned(dict(urllib.parse.parse_qsl(query)))
            if file.is_file() and PAGE in file.resolve().parents:
                return self.send(200, file.read_bytes(), KINDS.get(file.suffix, "application/octet-stream"))
            self.send(404, {"error": "not here"})

        def planned(self, words: dict) -> None:
            words.pop("key", None)
            try:
                self.send(200, desk.plan(words))
            except Wrong as error:
                self.send(400, {"error": str(error), "field": error.field})

        def do_POST(self):
            order = json.loads(self.rfile.read(int(self.headers["Content-Length"] or 0)) or b"{}")
            if self.gone():
                return
            desk.asked.append((self.path, order))
            path = self.path.partition("?")[0]
            if path == "/start":
                desk.start()
                return self.send(200, {"ok": True})
            slot = int(order["slot"])
            if path == "/new_rack":
                desk.old[slot] = desk.tips.gone(slot)
                desk.tips.new_rack(slot)
            else:
                desk.tips.used(slot, *desk.old.pop(slot, []))
            self.planned({})
    return Handler


def serve(desk: Desk, port: int = 0) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", port), handler(desk))
    server.daemon_threads = True
    server.handle_error = lambda *_: None               # a browser that leaves in the middle
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


if __name__ == "__main__":
    serve(Desk(), int(sys.argv[1]) if len(sys.argv) > 1 else 8731)
    threading.Event().wait()
