import asyncio
import json

import websockets

from src.twin.gate import Gate
from src.twin.server import TwinServer
from src.twin.workflow import RunContext, Runner, Step, Workflow

PAGE = "http://127.0.0.1:8765"
SEGMENTS = 4


async def make_run():
    """Stand-in steps: each runs a few gated segments with a short pause between them."""
    async def action(ctx):
        for _ in range(SEGMENTS):
            await ctx.gate.allow()
            await asyncio.sleep(0.01)
    steps = [Step(id=f"s{i}", label=f"Step {i}", kind="fake", params={"n": i}, action=action)
             for i in range(3)]
    gate = Gate()
    gate.set_speed(8)
    return Runner(Workflow("test", steps), RunContext(None, gate, None, None)), None


async def make_run_pair():
    runner, _ = await make_run()
    return runner, runner.ctx


async def started():
    server = TwinServer(make_run_pair, port=0, allowed_origins={PAGE})
    await server.start()
    return server


async def until(ws, predicate, timeout=3.0):
    """Read messages until one matches."""
    async def read():
        while True:
            message = json.loads(await ws.recv())
            if predicate(message):
                return message
    return await asyncio.wait_for(read(), timeout)


def run(coro):
    return asyncio.run(coro)


def test_hello_lists_the_workflow():
    async def go():
        server = await started()
        try:
            async with websockets.connect(server.url) as ws:
                return json.loads(await ws.recv())
        finally:
            await server.stop()
    hello = run(go())
    assert hello["type"] == "hello"
    assert [s["label"] for s in hello["workflow"]] == ["Step 0", "Step 1", "Step 2"]
    assert all(s["status"] == "waiting" for s in hello["workflow"])
    assert hello["state"] == "idle"
    assert hello["workflow"][1]["params"] == {"n": 1}


def test_play_pause_step_stop_over_the_socket():
    async def go():
        server = await started()
        try:
            async with websockets.connect(server.url) as ws:
                await ws.recv()
                await ws.send(json.dumps({"cmd": "step"}))
                first = await until(ws, lambda m: m["type"] == "step" and m["status"] == "done")
                paused = await until(ws, lambda m: m["type"] == "state" and m["state"] == "paused")
                await ws.send(json.dumps({"cmd": "stop"}))
                stopped = await until(ws, lambda m: m["type"] == "state" and m["state"] == "stopped")
                statuses = [s.status.value for s in server.runner.workflow.steps]
                return first, paused, stopped, statuses
        finally:
            await server.stop()
    first, paused, stopped, statuses = run(go())
    assert first["index"] == 0
    assert paused["state"] == "paused"
    assert statuses == ["done", "not_run", "not_run"]


def test_bad_command_is_answered_and_ignored():
    async def go():
        server = await started()
        try:
            async with websockets.connect(server.url) as ws:
                await ws.recv()
                await ws.send("not json")
                a = await until(ws, lambda m: m["type"] == "error")
                await ws.send(json.dumps({"cmd": "fly"}))
                b = await until(ws, lambda m: m["type"] == "error")
                await ws.send(json.dumps({"cmd": "speed", "value": 3}))
                c = await until(ws, lambda m: m["type"] == "error")
                return a, b, c, server.ctx.gate.state.value, server.ctx.gate.speed
        finally:
            await server.stop()
    a, b, c, state, speed = run(go())
    assert "not a command" in a["text"]
    assert "unknown command" in b["text"]
    assert "speed" in c["text"]
    assert state == "idle" and speed == 8


def test_foreign_origin_is_refused():
    async def go():
        server = await started()
        try:
            try:
                async with websockets.connect(server.url, origin="http://evil.example"):
                    return "accepted"
            except websockets.InvalidStatus as error:
                return error.response.status_code
        finally:
            await server.stop()
    assert run(go()) == 403


def test_our_page_origin_is_accepted():
    async def go():
        server = await started()
        try:
            async with websockets.connect(server.url, origin=PAGE) as ws:
                return json.loads(await ws.recv())["type"]
        finally:
            await server.stop()
    assert run(go()) == "hello"


def test_last_client_leaving_pauses_the_run():
    async def go():
        server = await started()
        try:
            async with websockets.connect(server.url) as ws:
                await ws.recv()
                await ws.send(json.dumps({"cmd": "play"}))
                await until(ws, lambda m: m["type"] == "state" and m["state"] == "running")
            await asyncio.sleep(0.1)
            return server.ctx.gate.state.value
        finally:
            await server.stop()
    assert run(go()) == "paused"


def test_restart_rebuilds_everything():
    async def go():
        server = await started()
        try:
            async with websockets.connect(server.url) as ws:
                await ws.recv()
                await ws.send(json.dumps({"cmd": "step"}))
                await until(ws, lambda m: m["type"] == "step" and m["status"] == "done")
                old_runner = server.runner
                await ws.send(json.dumps({"cmd": "restart"}))
                hello = await until(ws, lambda m: m["type"] == "hello")
                return hello, server.runner is not old_runner
        finally:
            await server.stop()
    hello, fresh = run(go())
    assert fresh
    assert hello["state"] == "idle" and hello["current"] == -1
    assert all(s["status"] == "waiting" for s in hello["workflow"])
    assert hello["problems"] == []


def test_run_to_plays_and_pauses_before_the_target():
    async def go():
        server = await started()
        try:
            async with websockets.connect(server.url) as ws:
                await ws.recv()
                await ws.send(json.dumps({"cmd": "run_to", "index": 2}))
                await until(ws, lambda m: m["type"] == "step" and m["index"] == 1 and m["status"] == "done")
                await until(ws, lambda m: m["type"] == "state" and m["state"] == "paused")
                return [s.status.value for s in server.runner.workflow.steps]
        finally:
            await server.stop()
    assert run(go()) == ["done", "done", "waiting"]


def one_step_run(action):
    async def make():
        steps = [Step(id="s0", label="Step 0", kind="fake", params={}, action=action)] + [
            Step(id=f"s{i}", label=f"Step {i}", kind="fake", params={},
                 action=lambda ctx: ctx.gate.allow()) for i in (1, 2)]
        gate = Gate()
        gate.set_speed(8)
        runner = Runner(Workflow("test", steps), RunContext(None, gate, None, None))
        return runner, runner.ctx
    return make


def test_a_failing_step_shows_its_error_and_the_rest_as_not_run():
    """Final review I2: the page kept the later steps "waiting" and "What stopped the run" empty."""
    async def boom(ctx):
        await ctx.gate.allow()
        raise RuntimeError("Channels 4 and 5 must be at least 9.0mm apart")

    async def go():
        server = TwinServer(one_step_run(boom), port=0, allowed_origins={PAGE})
        await server.start()
        try:
            async with websockets.connect(server.url) as ws:
                await ws.recv()
                await ws.send(json.dumps({"cmd": "play"}))
                problem = await until(ws, lambda m: m["type"] == "problem")
                last = await until(ws, lambda m: m["type"] == "step" and m["index"] == 2)
                return problem, last, server.problems
        finally:
            await server.stop()
    problem, last, problems = run(go())
    assert problem["step_index"] == 0 and "9.0mm apart" in problem["text"]
    assert last["status"] == "not_run"
    assert len(problems) == 1


def test_a_collision_marks_the_step_as_soon_as_the_run_pauses():
    """Final review: the step row said "Running" beside "Paused", without its problem."""
    async def hits(ctx):
        await ctx.gate.allow()
        ctx.flag("fingers would hit post", objects=["fingers", "post"])
        await ctx.gate.allow()

    async def go():
        server = TwinServer(one_step_run(hits), port=0, allowed_origins={PAGE})
        await server.start()
        try:
            async with websockets.connect(server.url) as ws:
                await ws.recv()
                await ws.send(json.dumps({"cmd": "play"}))
                marked = await until(ws, lambda m: m["type"] == "step" and m["index"] == 0
                                     and m["status"] == "warning")
                state = server.ctx.gate.state.value
                await ws.send(json.dumps({"cmd": "stop"}))
                return marked, state
        finally:
            await server.stop()
    marked, state = run(go())
    assert marked["problems"] == ["fingers would hit post"]
    assert state == "paused"


def test_a_problem_reaches_the_page_with_the_objects_to_outline():
    async def hits(ctx):
        await ctx.gate.allow()
        ctx.flag("fingers would hit post", objects=["fingers", "post"],
                 resources=["STARlet_iswap_gripper", "post"])
        await ctx.gate.allow()

    async def go():
        server = TwinServer(one_step_run(hits), port=0, allowed_origins={PAGE})
        await server.start()
        try:
            async with websockets.connect(server.url) as ws:
                await ws.recv()
                await ws.send(json.dumps({"cmd": "play"}))
                problem = await until(ws, lambda m: m["type"] == "problem")
                await ws.send(json.dumps({"cmd": "stop"}))
                return problem
        finally:
            await server.stop()
    problem = run(go())
    assert problem["resources"] == ["STARlet_iswap_gripper", "post"]


def test_problems_that_grow_come_as_a_whole_list_and_each_message_has_the_robots_time():
    async def dry(ctx):
        await ctx.gate.allow()
        ctx.emit("problems", problems=[{"key": "a", "text": "short"}], fresh="a")
        ctx.emit("problems", problems=[{"key": "a", "text": "short, and now empty"}], fresh="a")
        ctx.emit("time")
        ctx.emit("result", lines=["400 uL are left"])

    async def go():
        server = TwinServer(one_step_run(dry), port=0, allowed_origins={PAGE})
        await server.start()
        try:
            async with websockets.connect(server.url) as ws:
                await ws.recv()
                await ws.send(json.dumps({"cmd": "play"}))
                seen = [await until(ws, lambda m: m["type"] == kind) for kind in ("problems", "problems", "time", "result")]
            async with websockets.connect(server.url) as again:
                return seen, json.loads(await again.recv())
        finally:
            await server.stop()
    (_, grown, clock, result), hello = run(go())
    assert grown["problems"] == hello["problems"] == [{"key": "a", "text": "short, and now empty"}] and grown["fresh"] == "a"
    assert clock == {"type": "time", "sim_time": 0.0} and result["lines"] == hello["result"] == ["400 uL are left"]
    assert not hello["alone"]


def test_a_page_that_comes_back_hears_why_the_run_stands_still():
    async def waits(ctx):
        for _ in range(200):
            await ctx.gate.allow()
            await asyncio.sleep(0.01)

    async def go():
        server = TwinServer(one_step_run(waits), port=0, allowed_origins={PAGE})
        await server.start()
        try:
            async with websockets.connect(server.url) as ws:
                await ws.recv()
                await ws.send(json.dumps({"cmd": "play"}))
                await until(ws, lambda m: m["type"] == "step")
            await asyncio.sleep(0.1)
            async with websockets.connect(server.url) as ws:
                back = json.loads(await ws.recv())
                await ws.send(json.dumps({"cmd": "play"}))
                await until(ws, lambda m: m["type"] == "state" and m["state"] == "running")
                await ws.send(json.dumps({"cmd": "pause"}))
                await until(ws, lambda m: m["type"] == "state" and m["state"] == "paused")
                async with websockets.connect(server.url) as other:
                    return back, json.loads(await other.recv())
        finally:
            await server.stop()
    back, paused = run(go())
    assert back["alone"] and back["state"] == "paused"
    assert not paused["alone"] and paused["state"] == "paused", "this time somebody has pressed Pause"
