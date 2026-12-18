import asyncio

from src.twin.gate import Gate, RunState
from src.twin.workflow import RunContext, Runner, Step, StepStatus, Workflow
from tests.conftest import run

SEGMENTS = 3


def make(n_steps=3, fail_at=None):
    counter = {"n": 0}

    def action_for(i):
        async def action(ctx):
            if i == fail_at:
                raise RuntimeError("boom")
            for _ in range(SEGMENTS):
                await ctx.gate.allow()
                counter["n"] += 1
                await asyncio.sleep(0)
        return action

    steps = [Step(id=f"s{i}", label=f"step {i}", kind="fake", params={}, action=action_for(i))
             for i in range(n_steps)]
    gate = Gate()
    ctx = RunContext(workcell=None, gate=gate, clock=None, timeline=None)
    return Runner(Workflow("test", steps), ctx), gate, steps, counter


async def settle():
    for _ in range(20):
        await asyncio.sleep(0)


def test_nothing_runs_until_play():
    async def go():
        runner, gate, _, counter = make()
        task = asyncio.create_task(runner.run())
        await asyncio.sleep(0.05)
        seen = counter["n"]
        gate.stop()
        await task
        return seen
    assert run(go()) == 0


def test_pause_holds_the_next_segment_whatever_it_is():
    async def go():
        runner, gate, steps, counter = make(n_steps=1)
        hold_after_first = {"done": False}
        original = steps[0].action

        async def action(ctx):
            await ctx.gate.allow()
            counter["n"] += 1
            gate.pause()                      # pressed during the step, not between steps
            for _ in range(SEGMENTS - 1):
                await ctx.gate.allow()
                counter["n"] += 1
            hold_after_first["done"] = True
        steps[0].action = action
        task = asyncio.create_task(runner.run())
        gate.play()
        await asyncio.sleep(0.05)
        held = counter["n"]
        gate.play()
        result = await task
        return held, counter["n"], result
    held, total, result = run(go())
    assert held == 1
    assert total == SEGMENTS
    assert result is RunState.DONE


def test_step_runs_exactly_one_workflow_step():
    async def go():
        runner, gate, steps, _ = make()
        task = asyncio.create_task(runner.run())
        gate.step()
        await asyncio.sleep(0.05)
        statuses = [s.status for s in steps]
        state = gate.state
        gate.stop()
        await task
        return statuses, state
    statuses, state = run(go())
    assert statuses == [StepStatus.DONE, StepStatus.WAITING, StepStatus.WAITING]
    assert state is RunState.PAUSED


def test_stop_ends_within_one_segment():
    async def go():
        runner, gate, steps, counter = make()

        async def action(ctx):
            await ctx.gate.allow()
            counter["n"] += 1
            gate.stop()
            for _ in range(SEGMENTS - 1):
                await ctx.gate.allow()
                counter["n"] += 1
        steps[0].action = action
        task = asyncio.create_task(runner.run())
        gate.play()
        result = await task
        return result, [s.status for s in steps], counter["n"]
    result, statuses, n = run(go())
    assert result is RunState.STOPPED
    assert statuses == [StepStatus.FAILED, StepStatus.NOT_RUN, StepStatus.NOT_RUN]
    assert n == 1


def test_run_to_pauses_before_the_chosen_step():
    async def go():
        runner, gate, steps, _ = make()
        task = asyncio.create_task(runner.run())
        gate.run_to(2, current=-1)
        gate.play()
        await asyncio.sleep(0.05)
        statuses = [s.status for s in steps]
        state = gate.state
        gate.stop()
        await task
        return statuses, state
    statuses, state = run(go())
    assert statuses == [StepStatus.DONE, StepStatus.DONE, StepStatus.WAITING]
    assert state is RunState.PAUSED


def test_a_failing_step_is_marked_and_the_rest_not_run():
    async def go():
        runner, gate, steps, _ = make(n_steps=2, fail_at=0)
        task = asyncio.create_task(runner.run())
        gate.play()
        result = await task
        return result, steps
    result, steps = run(go())
    assert result is RunState.STOPPED
    assert [s.status for s in steps] == [StepStatus.FAILED, StepStatus.NOT_RUN]
    assert "boom" in steps[0].problems[0]


def test_events_are_emitted_in_order():
    async def go():
        runner, gate, steps, _ = make(n_steps=2)
        events = []
        runner.ctx.on_event = events.append
        task = asyncio.create_task(runner.run())
        gate.play()
        await task
        return [(e["type"], e.get("index")) for e in events if e["type"] in ("step_started",
                                                                           "step_finished")]
    assert run(go()) == [("step_started", 0), ("step_finished", 0),
                         ("step_started", 1), ("step_finished", 1)]
