"""A small scripted server for the live page: it serves the page and plays a short made-up scene over the websocket.

A plate goes from the incubator over the middle turning place to the centrifuge and is spun. The joints come from the
checked paths of the page (plan/paths_X.json), so the arm in the picture moves as the real program will move it. No
machine and no control program is behind it. Every machine text here is invented.

To look at it:  python tests_cell/fake_lab_server.py --room g      (then open the printed address)
"""
import argparse
import asyncio
import json
import math
import sys
import time
from pathlib import Path

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.cell.screen.page import build  # noqa: E402

RAIL_ZERO, Z_ZERO = 1452, 152.52          # shoulder x = rail + 1452, grip height = z joint + 152.52
GRIP_ABOVE_SEAT, LIFT, STRAIGHT = 20, 10, 220
WIDTH = {"long sides": 85.5, "short sides": 127.8}
OPEN_MORE = 6
REPORTS_PER_SECOND = 20


class Arm:
    """Computes the joints of one visit to a place, from the checked folding path and the straight way in."""

    def __init__(self, room: str):
        self.layout = build.layout(room)
        self.paths = json.loads(build.rd(f"plan/paths_{room}.json"))
        self.fold = self.paths["home"]
        self.now = self.joints(2400, 1020, *self.fold, WIDTH["long sides"] + OPEN_MORE)

    @staticmethod
    def joints(shoulder_x, grip_height, shoulder, elbow, direction, width, holds=None):
        return {"rail": round(shoulder_x - RAIL_ZERO, 2), "z": round(grip_height - Z_ZERO, 2), "shoulder": round(shoulder, 3),
                "elbow": round(elbow, 3), "wrist": round(direction - shoulder - elbow, 3), "jaws": {"width": round(width, 1), "holds": holds}}

    def reach(self, x, y, shoulder_x, direction, side):
        """Shoulder and elbow in degrees that bring the middle of the gripper to (x, y)."""
        l1, l2, tool = (self.layout["arm"][k] for k in ("L1", "L2", "tool"))
        wx = x - tool * math.cos(math.radians(direction)) - shoulder_x
        wy = y - tool * math.sin(math.radians(direction)) - self.layout["rail"]["y"]
        elbow = side * math.acos((wx * wx + wy * wy - l1 * l1 - l2 * l2) / (2 * l1 * l2))
        shoulder = math.atan2(wy, wx) - math.atan2(l2 * math.sin(elbow), l1 + l2 * math.cos(elbow))
        return (math.degrees(shoulder) + 180) % 360 - 180, math.degrees(elbow) % 360

    def visit(self, station: str, grip: str, plate: str, take: bool):
        """Yields (seconds, function from 0..1 to joints, name of the moment at its end or None)."""
        place = next(s for s in self.layout["stations"] if s["station"] == station and s["grip"] == grip)
        path = next(p for p in self.paths["paths"] if p["station"] == station and p["grip"] == grip)
        before = self.now
        here = before["rail"] + RAIL_ZERO
        way = min(path["ways"], key=lambda w: abs(w["s"] - here))
        x, y = place["plate_centre"]
        (dx, dy), at = path["dir"], way["s"]
        seat = place["seat_height"] + GRIP_ABOVE_SEAT
        shut, wide = WIDTH[grip], WIDTH[grip] + OPEN_MORE
        come, leave = (seat, seat + LIFT) if take else (seat + LIFT, seat)       # a held plate comes and leaves 10 mm higher
        turned = way["way"]
        height0, width0 = before["z"] + Z_ZERO, before["jaws"]["width"]
        width_in, width_out = (wide, shut) if take else (shut, wide)
        held_in, held_out = (None, plate) if take else (plate, None)

        def mix(a, b, t):
            return a + (b - a) * t

        def fold(t, height, width, held):
            i = min(int(t * (len(turned) - 1)), len(turned) - 2)
            part = t * (len(turned) - 1) - i
            return self.joints(at, height, *(mix(a, b, part) for a, b in zip(turned[i], turned[i + 1])), width, held)

        def straight(away, height, width, held):
            shoulder, elbow = self.reach(x - away * dx, y - away * dy, at, turned[-1][2], way["sg"])
            return self.joints(at, height, shoulder, elbow, turned[-1][2], width, held)

        yield 0.5 + abs(at - here) / 520, lambda t: self.joints(mix(here, at, t), height0, *self.fold, width0, held_in), None
        yield 0.5 + abs(come - height0) / 380, lambda t: self.joints(at, mix(height0, come, t), *self.fold, mix(width0, width_in, t), held_in), "ready"
        yield 1.2, lambda t: fold(t, come, width_in, held_in), None
        yield 1.5, lambda t: straight(STRAIGHT * (1 - t), come, width_in, held_in), "at the place"
        if not take:
            yield 0.3, lambda t: straight(0, mix(come, leave, t), width_in, held_in), None
        yield 0.6, lambda t: straight(0, seat, mix(width_in, width_out, t), held_in), "taken" if take else "placed"
        if take:
            yield 0.3, lambda t: straight(0, mix(come, leave, t), width_out, held_out), None
        yield 1.3, lambda t: straight(STRAIGHT * t, leave, width_out, held_out), None
        yield 1.2, lambda t: fold(1 - t, leave, width_out, held_out), "folded"


def machine(state: str, stand_in: bool = False, *messages: str) -> dict:
    return {"state": state, "stand_in": stand_in, "last_messages": list(messages)}


class FakeRun:
    """The state of the made-up run. `advance` moves lab time on; `state` is always the full message."""

    def __init__(self, room: str = "g", speed: float = 1, fail: bool = False):
        self.arm, self.fail = Arm(room), fail
        self.started = False
        self.moments = []                 # (moment, station, joints): what the tests look at
        self.state = {
            "room": room, "run": "waiting", "time": 0.0, "speed": speed, "paused": True, "rate": 0, "alarms": [],
            "message": "The lab is ready. Press Start.", "step": "", "arm": self.arm.now,
            "plates": {
                "P1": {"place": "incubator.slot1", "certain": True, "minutes_outside": 0},
                "P2": {"place": "incubator.slot2", "certain": True, "minutes_outside": 0},
                "P3": {"place": "incubator.slot3", "certain": True, "minutes_outside": 0},
                "Water": {"place": "centrifuge.bucket2", "certain": True, "minutes_outside": 12.4},
                "P4": {"place": "robot.in", "certain": True, "minutes_outside": 26.2},
                "P5": {"place": "camera_reader", "certain": True, "minutes_outside": 33.5},
                "P6": {"place": "uncertain: turn.right or stacker", "certain": False, "minutes_outside": 8.1},
                "P0": {"place": "gone", "certain": True, "minutes_outside": 0}},
            "machines": {
                "arm": machine("ready", False, "> wherej", "< 0 867.48 -36.0 186.0 -150.0 91.5 948.0"),
                "incubator": machine("37.0 °C, gate closed", False, "> ch:bs", "< bs 01"),
                "cold": machine("4.0 °C, gate closed"),
                "centrifuge": {**machine("ready, door closed", False, "> status", "< SIM-UNVERIFIED ready"), "door": "closed"},
                "robot": machine("ready", True), "camera_reader": machine("takes pictures", True), "tecan": machine("ready", True),
                "sealer": machine("ready", True), "capper": machine("ready", True), "freezer": machine("ready", True), "stacker": machine("ready", True)},
        }
        self.steps = self.scene()
        self.current, self.into = next(self.steps), 0.0

    # ---- what happens in the scene
    def put(self, plate: str, place: str):
        self.state["plates"] = {**self.state["plates"], plate: {**self.state["plates"][plate], "place": place}}

    def say(self, name: str, state: str, *messages: str, **more):
        old = self.state["machines"][name]
        new = {**old, "state": state, "last_messages": (old["last_messages"] + list(messages))[-6:], **more}
        self.state["machines"] = {**self.state["machines"], name: new}

    def visit(self, text: str, station: str, grip: str, plate: str, take: bool, place: str):
        self.state["step"] = text
        for seconds, joints, moment in self.arm.visit(station, grip, plate, take):
            yield seconds, joints
            if moment == "ready" and station == "MicroSpin":
                self.say("centrifuge", "door opens", "> open 1", "< SIM-UNVERIFIED ok")
                yield 1.5, None
                self.say("centrifuge", "ready, door open", door="open")
            if moment == "taken":
                self.put(plate, "arm")
            if moment == "placed":
                self.put(plate, place)
            if moment:
                self.moments.append((moment, station, grip, self.state["arm"]))

    def scene(self):
        yield 0.0, None
        self.state["step"] = "The incubator brings P1 to its outside shelf"
        self.say("incubator", "moves a plate out", "> mv:st 001", "< ok 01")
        yield 6.0, None
        self.put("P1", "incubator")
        self.say("incubator", "37.0 °C, plate on the outside shelf", "> ch:bs", "< bs 03")
        yield from self.visit("The arm takes P1 from the incubator", "Cytomat warm, above", "long sides", "P1", True, "")
        yield from self.visit("The arm puts P1 on the middle turning place", "turning place, middle", "long sides", "P1", False, "turn.middle")
        yield from self.visit("The arm takes P1 by its short sides", "turning place, middle", "short sides", "P1", True, "")
        yield from self.visit("The arm brings P1 to the centrifuge", "MicroSpin", "short sides", "P1", False, "centrifuge.bucket1")
        if self.fail:
            self.say("centrifuge", "error", "< SIM-UNVERIFIED door did not close")
            self.state["alarms"] = ["Centrifuge, 0:00:39: SIM-UNVERIFIED door did not close. Plates: P1, Water.", "The run stopped after the first error."]
            self.state.update(run="failed", message="The centrifuge did not close its door. The run stopped.")
            return
        self.say("centrifuge", "spins, 1000 x g", "> spin 1000 60", "< SIM-UNVERIFIED ok", door="closed")
        self.state["step"] = "The centrifuge spins P1 and Water"
        yield 20.0, None
        self.say("centrifuge", "ready, door closed", "< SIM-UNVERIFIED done")
        self.state.update(run="finished", message="All plates are done.", step="")

    # ---- time
    def advance(self, seconds: float):
        """Moves lab time on. Every report of the arm is a point of its path."""
        if self.state["run"] != "running" or self.state["paused"]:
            return
        self.state["time"] = round(self.state["time"] + seconds, 3)
        plates = self.state["plates"]
        outside = [n for n, p in plates.items() if p["place"] != "gone" and ".slot" not in p["place"]]
        self.state["plates"] = {n: {**p, "minutes_outside": p["minutes_outside"] + seconds / 60} if n in outside else p for n, p in plates.items()}
        self.into += seconds
        while self.current and self.into >= self.current[0]:
            self.into -= self.current[0]
            self.show(1)
            self.current = next(self.steps, None)
        if self.current:
            self.show(self.into / self.current[0])

    def show(self, t: float):
        if self.current[1]:
            self.state["arm"] = self.arm.now = self.current[1](t)

    def order(self, message: dict):
        """What the page asks for."""
        kind = message.get("type")
        if kind == "start" and self.state["run"] == "waiting":
            self.state.update(run="running", paused=False, message="")
        elif kind in ("pause", "resume") and self.state["run"] == "running":
            self.state["paused"] = kind == "pause"
        elif kind == "speed":
            self.state["speed"] = message["value"]
        self.state["rate"] = 0 if self.state["paused"] else self.state["speed"]


class FakeServer:
    """The page on `/` and the websocket on `/ws`. Use it as `async with FakeServer(...) as server`."""

    def __init__(self, room: str = "g", speed: float = 1, port: int = 0, fail: bool = False):
        self.run, self.port = FakeRun(room, speed, fail), port
        self.page = build.html(live={"room": room, "ws": "/ws"})
        self.clients = {}                 # connection -> the state it knows

    async def __aenter__(self):
        self.server = await serve(self.client, "127.0.0.1", self.port, process_request=self.http)
        self.port = self.server.sockets[0].getsockname()[1]
        self.play = asyncio.create_task(self.keep_playing())
        return self

    async def __aexit__(self, *_):
        self.play.cancel()
        self.server.close()
        await self.server.wait_closed()

    def http(self, connection, request):
        if request.path == "/ws":
            return None
        answer = connection.respond(200 if request.path == "/" else 404, self.page if request.path == "/" else "not found")
        if request.path == "/":
            del answer.headers["Content-Type"]
            answer.headers["Content-Type"] = "text/html; charset=utf-8"
        return answer

    async def client(self, connection):
        await connection.send(json.dumps({"type": "state", **self.run.state}))
        self.clients[connection] = dict(self.run.state)
        try:
            async for text in connection:
                self.run.order(json.loads(text))
        except ConnectionClosed:
            pass
        finally:
            del self.clients[connection]

    async def keep_playing(self):
        before = time.perf_counter()
        while True:
            await asyncio.sleep(1 / REPORTS_PER_SECOND)
            now = time.perf_counter()
            self.run.advance((now - before) * self.run.state["speed"])
            before = now
            for connection, known in list(self.clients.items()):
                news = {k: v for k, v in self.run.state.items() if v != known[k]}
                if news:
                    known.update(news)
                    try:
                        await connection.send(json.dumps({"type": "change", **news}))
                    except ConnectionClosed:
                        pass


async def main():
    ask = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ask.add_argument("--room", choices="gf", default="g")
    ask.add_argument("--speed", type=float, default=1)
    ask.add_argument("--port", type=int, default=0, help="0: any free port")
    ask.add_argument("--fail", action="store_true", help="the run fails at the centrifuge, to look at alarms")
    options = ask.parse_args()
    async with FakeServer(**vars(options)) as server:
        print(f"http://127.0.0.1:{server.port}/", flush=True)
        await asyncio.Future()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
