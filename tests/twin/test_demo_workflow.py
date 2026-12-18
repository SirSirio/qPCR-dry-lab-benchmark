import asyncio

import pytest

from src.lab.workcell import build_workcell
from src.twin.demo_workflow import build_workflow, reset_workcell
from src.twin.gate import Gate, RunState
from src.twin.timeline import SimClock
from src.twin.workflow import RunContext, Runner, StepStatus
from tests.conftest import run

FAST = 60.0

LABELS = [
    "Pick up tips (column 1)", "Draw 20 µL master mix", "Dispense into column 1",
    "Drop tips back in the rack", "Carry the plate to the sealer", "Seal the plate",
    "Carry the plate to the cycler", "Run the PCR gradient", "Carry the plate home", "Park the arm",
]


async def runner_for(wc, events):
    await reset_workcell(wc)
    gate = Gate()
    gate.set_speed(8.0)                           # plate moves follow the gate's speed
    ctx = RunContext(workcell=wc, gate=gate, clock=SimClock(), timeline=None, on_event=events.append)
    return Runner(build_workflow(wc, speedup=FAST), ctx), gate


def test_the_workflow_reads_as_the_protocol():
    wc = run(build_workcell())
    assert [s.label for s in build_workflow(wc).steps] == LABELS


def test_the_whole_workflow_fills_seals_cycles_and_brings_the_plate_home():
    async def go():
        wc = await build_workcell()
        events = []
        runner, gate = await runner_for(wc, events)
        gate.play()
        result = await runner.run()
        return wc, result, events, runner
    wc, result, events, runner = run(go())
    assert result is RunState.DONE
    assert all(s.status is StepStatus.DONE for s in runner.workflow.steps)
    assert wc.plate.get_item("A1").tracker.get_used_volume() == pytest.approx(20.0)
    assert wc.plate.parent is wc.home
    assert ("seal", {"temperature": 170, "duration": 2.0}) in wc.sealer.backend.calls
    started = [e["label"] for e in events if e["type"] == "step_started"]
    assert started == LABELS


def test_stop_mid_carry_leaves_the_plate_in_the_gripper_and_reset_puts_it_back():
    async def go():
        wc = await build_workcell()
        events = []
        runner, gate = await runner_for(wc, events)

        def stop_after_lift(event):
            events.append(event)
            if event["type"] == "action" and event["text"] == "lift the plate":
                gate.stop()
        runner.ctx.on_event = stop_after_lift
        gate.play()
        result = await runner.run()
        held_by = wc.plate.parent
        statuses = [s.status for s in runner.workflow.steps]
        await reset_workcell(wc)
        return wc, result, held_by, statuses
    wc, result, held_by, statuses = run(go())
    assert result is RunState.STOPPED
    assert held_by is wc.deck                     # in the gripper, not filed at the sealer
    assert statuses[4] is StepStatus.FAILED
    assert all(s is StepStatus.NOT_RUN for s in statuses[5:])
    assert wc.plate.parent is wc.home             # reset brought it back
    assert wc.plate.get_item("A1").tracker.get_used_volume() == 0.0


def test_pause_holds_between_actions_inside_a_carry():
    async def go():
        wc = await build_workcell()
        events = []
        runner, gate = await runner_for(wc, events)

        def pause_at_lower(event):
            events.append(event)
            if event["type"] == "action" and event["text"] == "lower onto the plate":
                gate.pause()
        runner.ctx.on_event = pause_at_lower
        gate.play()
        task = asyncio.create_task(runner.run())
        for _ in range(400):
            await asyncio.sleep(0.05)
            if gate.state is RunState.PAUSED:
                break
        seen = len([e for e in events if e["type"] == "action"])
        await asyncio.sleep(0.5)
        still = len([e for e in events if e["type"] == "action"])
        gate.stop()
        await task
        return seen, still
    seen, still = run(go())
    assert seen == still                          # nothing moved on while paused
