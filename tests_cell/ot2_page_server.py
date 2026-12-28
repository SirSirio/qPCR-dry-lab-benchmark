"""A small server for looking at the page of the gel run and for its tests, without the lab: the real plan, a pretended run.

    python -m tests_cell.ot2_page_server 8731       # then open http://127.0.0.1:8731/

It answers as the real one (src/ot2/desk) does. What the page needs and the plan does not say yet is added in `wished`.
"""

import json
import pathlib
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from src.ot2.gels import plan as planning
from src.ot2.gels.tips import Tips

PAGE = pathlib.Path(__file__).resolve().parents[1] / "src" / "ot2" / "desk" / "page"
KINDS = {".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml"}
LINES = ["1-1", "1-2", "2-1", "2-2"]
USED = {10: {row + str(column) for row in "ABCDEFGH" for column in (1, 2)}, 11: {"H12", "G12", "F12"}}


class Desk:
    """What the server knows. The tests set `run` and `answers` by hand."""

    def __init__(self):
        self.tips, self.old = Tips(USED), {}
        self.choices = {"strips": "6", "in_tube": "10", "to_load": "6", "buffer": "mix", "ladders": ",".join(["ladder_1"] * 4)}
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
        keys = list(getattr(planning, "LINES")) if not hasattr(planning, "read_choices") else LINES
        choices = planning.Choices(int(float(said["strips"])), float(said["in_tube"]), float(said["to_load"]), said["buffer"],
                                   dict(zip(keys, said["ladders"].split(","))))
        return wished(planning.make_plan(choices, self.tips).to_json())

    def start(self) -> None:
        plan = self.plan({})
        self.run = {"state": "starting", "text": "The robot gets ready", "viewer": None, "step": 0, "of": len(plan["steps"]),
                    "seconds_left": plan["seconds"], "starts_in": 8, "choices": plan["choices"], "plan": plan}


class Wrong(Exception):
    def __init__(self, field: str, text: str):
        super().__init__(text)
        self.field = field


def wished(plan: dict) -> dict:
    """The wishes of the page (30-ot2/page-wishes.md), as far as the plan does not fulfil them yet."""
    strips, wells = plan["choices"]["strips"], plan["wells"]
    if not wells:
        return plan
    gels = max(well["gel"] for well in wells)
    if "strips" not in plan:
        plan["strips"] = [{"strip": strip, "there": strip <= strips, "gel": 1 + (strip - 1) // 6, "slot": 7 + (strip - 1) // 6, "rack": (strip - 1) % 6 // 2 + 1,
                           "side": "left" if strip % 2 else "right", "numbers": planning.samples_of(strip)} for strip in range(1, 6 * gels + 1)]
    for well in wells:
        well.setdefault("number", planning.number_of(well["gel"], well["line"], well["well"]))
        well.setdefault("tube", planning.samples_of(well["strip"]).index(well["sample"]) + 1 if well["sample"] else None)
    for ladder in plan["ladders"]:
        ladder.setdefault("possible", any(w["sample"] for w in wells if (w["gel"], w["line"]) == (ladder["gel"], ladder["line"])))
        ladder.setdefault("choice", plan["choices"]["ladders"].get(f"{ladder['gel']}-{ladder['line']}", "none"))
    for slot, tips in plan["tips"].items():
        columns, now, gone = slot == "10", len(tips["now"]), set(tips["used"])
        free = sum(not any(row + str(c) in gone for row in "ABCDEFGH") for c in range(1, 13)) if columns else 96 - len(gone)
        tips.setdefault("needed", now // 8 if columns else now)
        tips.setdefault("free", free)
        tips.setdefault("unit", "columns" if columns else "tips")
    for message in plan["messages"]:
        if message["field"] == "tips":
            message.setdefault("slot", 10 if "slot 10" in message["text"] else 11)
    seconds = plan["seconds"] - sum(step["seconds"] for step in plan["steps"])
    for step in plan["steps"]:
        step.setdefault("starts", round(seconds, 1))
        seconds += step["seconds"]
        step.setdefault("short", short(step))
        step.setdefault("why", why(step))
    plan.setdefault("limits", {"strips": [2, 12], "in_tube": [1, 95], "to_load": [1, 19]})
    plan.setdefault("title", f"{8 * strips} samples on {'one gel' if gels == 1 else 'two gels'}")
    if not all("id" in thing for thing in plan["deck"]):
        plan["deck"] = deck(plan, gels)
    return plan


def short(step: dict) -> str:
    if step["kind"] == "buffer":
        return "Loading buffer into the buffer strip"
    if step["kind"] == "ladder":
        return "{} into gel {}, line {}".format(step["ladder"].replace("_", " ").capitalize(), *step["line_of_ladder"])
    half = f", {step['half']} half," if step["half"] else ""
    return f"Strip {step['strip']}{half} into gel {step['wells'][0][0]}, line {step['wells'][0][1]}"


def why(step: dict) -> str:
    if step["kind"] == "half":
        return "4 tips take the last places of this line." if step["half"] == "front" else "The other 4 tips begin the next line."
    if step["kind"] == "strip":
        return "The tips stand twice as far apart as the wells, so this strip takes every second well." if step["strip"] % 2 else "This strip fills the gaps."
    return "One tip fills the 8 tubes, one after the other." if step["kind"] == "buffer" else "One tip, into the narrow well at the end of the line."


def deck(plan: dict, gels: int) -> list[dict]:
    found = [{"id": f"gel_{gel}", "kind": "gel", "what": f"Gel {gel}", "amount": "wells empty", "slot": gel} for gel in range(1, gels + 1)]
    there = [strip for strip in plan["strips"] if strip["there"]]
    for left in there[::2]:
        number, both, first = left["strip"], len(there) > left["strip"], left["numbers"][0]
        what = f"Samples {first} to {first + 15}" if both else f"Samples {first} to {first + 14}, odd numbers"
        found.append({"id": f"strips_{number}", "kind": "strips", "what": what, "amount": f"strips {number}, {number + 1}" if both else f"strip {number}",
                      "slot": left["slot"], "strips": [number, number + 1][:1 + both],
                      **({"note": f"The rack says {first - 48} to {first - 33}"} if first > 48 else {})})
    for thing in plan["deck"]:
        for word, name in (("Buffer strip", "buffer_strip"), ("loading buffer", "buffer"), ("ladder 1", "ladder_1"), ("ladder 2", "ladder_2")):
            if word in thing["what"]:
                found.append({"id": name, "kind": name.split("_")[0] if "ladder" in name else name, "what": thing["what"].replace("Tube of ", "").capitalize(),
                              "amount": thing["amount"].replace("at least ", "") + (" or more" if "at least" in thing["amount"] else ""), "slot": 7})
    for slot, name in (("10", "Tips for the strips"), ("11", "Single tips")):
        if needed := plan["tips"][slot]["needed"]:
            unit = plan["tips"][slot]["unit"]
            found.append({"id": f"tips_{slot}", "kind": "tips", "what": name, "amount": f"{needed} {unit if needed > 1 else unit[:-1]}", "slot": int(slot)})
    return found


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
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


if __name__ == "__main__":
    serve(Desk(), int(sys.argv[1]) if len(sys.argv) > 1 else 8731)
    threading.Event().wait()
