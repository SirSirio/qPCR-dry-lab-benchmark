"""The run server: connects the panel in the browser to the run in Python.

One websocket. The page sends commands (play, pause, step, stop, restart, speed, run_to); the
server applies them to the `Gate` and reports back what happens: the workflow, each step's
status, the run state, problems. The page never decides anything itself.

Messages to the page:
  {"type": "hello", "workflow": [{"id","label","say","round","kind","params","status","problems"}],
   "state", "speed", "sim_time", "current", "problems": [...], "result": [...], "alone": bool}
   (alone: the run was paused because no page was open)
  {"type": "step", "index", "status", "problems", "say", "round"}
  {"type": "state", "state", "speed", "sim_time", "current"}
  {"type": "problem", "step_index", "text", "objects", "resources"}   (resources: 3D view names)
  {"type": "problems", "problems": [...], "fresh"}     all of them again, one has grown; fresh: its key, or null
  {"type": "result", "lines": [...]}                  what the script has printed, when it is over
  {"type": "time"}
  {"type": "log", "text"}
  {"type": "error", "text"}
Each of them has "sim_time", the robot's time at which it was said.
Commands from the page:
  {"cmd": "play" | "pause" | "step" | "stop" | "restart"}
  {"cmd": "speed", "value": x}      {"cmd": "run_to", "index": n}
"""

import asyncio
import json
from typing import Awaitable, Callable, Iterable, Optional

import websockets

from src.twin.gate import RunState
from src.twin.workflow import RunContext, Runner

MakeRun = Callable[[], Awaitable[tuple[Runner, RunContext]]]
SIMPLE_COMMANDS = {"play", "pause", "step", "stop"}


class TwinServer:
    def __init__(self, make_run: MakeRun, host: str = "127.0.0.1", port: int = 8766,
                 allowed_origins: Iterable[str] = ()) -> None:
        self.make_run = make_run
        self.host = host
        self.port = port
        self.allowed_origins = set(allowed_origins)
        self.runner: Optional[Runner] = None
        self.ctx: Optional[RunContext] = None
        self.problems: list[dict] = []
        self.result: list[str] = []
        self._alone = False
        self._clients: set = set()
        self._server = None
        self._task: Optional[asyncio.Task] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    @property
    def url(self) -> str:
        return f"ws://{self.host}:{self.port}"

    # --- lifecycle --------------------------------------------------------------------------
    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        await self._new_run()
        self._server = await websockets.serve(self._handler, self.host, self.port,
                                              process_request=self._check_origin)
        self.port = self._server.sockets[0].getsockname()[1]   # port 0 means "any free port"

    async def stop(self) -> None:
        await self._end_run()
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None

    async def _new_run(self) -> None:
        self.runner, self.ctx = await self.make_run()
        self.problems, self.result, self._alone = [], [], False
        self.ctx.on_event = self._on_event
        self.ctx.gate.subscribe(self._on_gate_change)
        self._task = asyncio.create_task(self.runner.run())

    async def _end_run(self) -> None:
        if self._task is not None:
            self.ctx.gate.stop()
            await asyncio.gather(self._task, return_exceptions=True)
            self._task = None

    # --- websocket --------------------------------------------------------------------------
    def _check_origin(self, connection, request):
        """Refuse a browser page from anywhere but ours. Tools that send no Origin are allowed."""
        origin = request.headers.get("Origin")
        if origin is None or origin in self.allowed_origins:
            return None
        return connection.respond(403, "origin not allowed\n")

    async def _handler(self, websocket) -> None:
        self._clients.add(websocket)
        try:
            await websocket.send(json.dumps(self._hello()))
            async for raw in websocket:
                reply = await self._command(raw)
                if reply is not None:
                    await websocket.send(json.dumps(reply))
        except websockets.ConnectionClosed:
            pass
        finally:
            self._clients.discard(websocket)
            if not self._clients and self.ctx is not None and \
                    self.ctx.gate.state in (RunState.RUNNING, RunState.STEPPING):
                self.ctx.gate.pause()   # nobody is watching: hold the run, do not race ahead
                self._alone = True

    async def _command(self, raw) -> Optional[dict]:
        try:
            message = json.loads(raw)
            cmd = message["cmd"]
        except (ValueError, TypeError, KeyError):
            return {"type": "error", "text": "not a command"}
        gate = self.ctx.gate
        try:
            if cmd in SIMPLE_COMMANDS:
                getattr(gate, cmd)()
            elif cmd == "speed":
                gate.set_speed(float(message["value"]))
            elif cmd == "run_to":
                gate.run_to(int(message["index"]), current=self.ctx.step_index)
                if gate.state in (RunState.IDLE, RunState.PAUSED):
                    gate.play()
            elif cmd == "restart":
                await self._end_run()
                await self._new_run()
                await self._broadcast(self._hello())
            else:
                return {"type": "error", "text": f"unknown command: {cmd}"}
        except (ValueError, TypeError, KeyError) as error:
            return {"type": "error", "text": str(error)}
        return None

    # --- reporting --------------------------------------------------------------------------
    def _hello(self) -> dict:
        steps = self.runner.workflow.steps
        return {"type": "hello", **self._state_fields(),
                "alone": self._alone and self.ctx.gate.state is RunState.PAUSED, "result": list(self.result),
                "workflow": [{"id": s.id, "label": s.label, "say": s.say, "round": s.round, "kind": s.kind,
                              "params": _plain(s.params), "status": s.status.value,
                              "problems": list(s.problems)} for s in steps],
                "problems": list(self.problems)}

    def _state_fields(self) -> dict:
        clock = self.ctx.clock
        return {"state": self.ctx.gate.state.value, "speed": self.ctx.gate.speed,
                "sim_time": round(clock.now, 3) if clock is not None else 0.0,
                "current": self.ctx.step_index}

    def _on_gate_change(self) -> None:
        if self.ctx.gate.state is RunState.RUNNING:
            self._alone = False
        self._post({"type": "state", **self._state_fields()})

    def _step_fields(self, index: int) -> dict:
        step = self.runner.workflow.steps[index]
        return {"index": index, "status": step.status.value, "problems": list(step.problems), "say": step.say, "round": step.round}

    def _on_event(self, event: dict) -> None:
        kind = event.get("type")
        steps = self.runner.workflow.steps
        if kind == "step_started":
            self._post({"type": "step", **self._step_fields(event["index"]), "status": "running", "problems": []})
            self._post({"type": "state", **self._state_fields()})
        elif kind == "step_finished":
            self._post({"type": "step", **self._step_fields(event["index"])})
        elif kind == "problems":
            self.problems = list(event["problems"])
            self._post({"type": "problems", "problems": self.problems, "fresh": event.get("fresh")})
        elif kind == "result":
            self.result = list(event["lines"])
            self._post({"type": "result", "lines": self.result})
        elif kind == "time":
            self._post({"type": "time"})
        elif kind == "problem":
            problem = {k: event.get(k) for k in ("step_index", "text", "objects", "resources")}
            self.problems.append(problem)
            self._post({"type": "problem", **problem})
            index = event.get("step_index")
            if index is not None and 0 <= index < len(steps):   # the row shows it too
                self._post({"type": "step", **self._step_fields(index)})
        elif kind in ("run_stopped", "run_done"):
            for i in range(len(steps)):
                self._post({"type": "step", **self._step_fields(i)})
            self._post({"type": "state", **self._state_fields()})
        elif kind not in ("segment",):
            self._post({"type": "log", "text": _describe(event)})

    def _post(self, message: dict) -> None:
        """Called from synchronous callbacks: hand the send to the event loop."""
        if self._loop is not None and self._clients:
            message.setdefault("sim_time", self._state_fields()["sim_time"])
            self._loop.create_task(self._broadcast(message))

    async def _broadcast(self, message: dict) -> None:
        text = json.dumps(message)
        for client in list(self._clients):
            try:
                await client.send(text)
            except websockets.ConnectionClosed:
                self._clients.discard(client)


def _plain(value):
    """Parameters as JSON-safe values for the page."""
    return json.loads(json.dumps(value, default=str))


def _describe(event: dict) -> str:
    if event.get("type") == "print":
        return str(event.get("text"))
    fields = ", ".join(f"{k}={v}" for k, v in event.items() if k not in ("type", "t", "run_id"))
    return f"{event.get('type')}" + (f": {fields}" if fields else "")
