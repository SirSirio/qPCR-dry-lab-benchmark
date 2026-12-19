import asyncio
import functools
import time

import pytest

from src.lab.workcell import build_workcell
from src.twin.gate import Gate, RunState
from src.twin.steps import (
    PCR_SECONDS,
    PIPETTE_SECONDS,
    SEAL_SECONDS,
    demo_workflow,
    reset_workcell,
)
from src.twin.timeline import SimClock, Timeline
from src.twin.workflow import RunContext, Runner, StepStatus
from tests.conftest import run

LABELS = [
    "Pick up tips (column 1)", "Draw 20 µL master mix", "Dispense into column 1",
    "Drop tips back in the rack", "Carry the plate to the sealer", "Seal the plate",
    "Carry the plate to the cycler", "Run the PCR gradient", "Carry the plate home", "Park the arm",
]


async def runner_for(wc, on_event):
    await reset_workcell(wc)
    gate = Gate()
    gate.set_speed(8.0)
    clock = SimClock()
    ctx = RunContext(workcell=wc, gate=gate, clock=clock, timeline=Timeline(None, clock=clock),
                     on_event=on_event)
    return Runner(demo_workflow(wc), ctx), gate


async def full_run():
    wc = await build_workcell()
    events = []
    runner, gate = await runner_for(wc, events.append)
    gate.play()
    start = time.perf_counter()
    result = await runner.run()
    return wc, result, events, runner, time.perf_counter() - start


@functools.lru_cache(maxsize=None)
def one_full_run():
    """The full demo run, done once and read by several tests (none of them changes it)."""
    return run(full_run())


def test_the_demo_workflow_reads_as_the_protocol():
    wc = run(build_workcell())
    assert [s.label for s in demo_workflow(wc).steps] == LABELS


def test_demo_workflow_order_is_the_order_run():
    wc, result, events, runner, _ = one_full_run()
    assert result is RunState.DONE
    started = [e["label"] for e in events if e["type"] == "step_started"]
    assert started == [s.label for s in demo_workflow(wc).steps]
    assert all(s.status is StepStatus.DONE for s in runner.workflow.steps)


def test_demo_workflow_puts_liquid_and_brings_the_plate_home():
    wc, result, events, runner, _ = one_full_run()
    assert wc.plate.get_item("A1").tracker.get_used_volume() == pytest.approx(20.0)
    assert wc.plate.get_item("H1").tracker.get_used_volume() == pytest.approx(20.0)
    assert wc.plate.parent is wc.home
    assert ("seal", {"temperature": 170, "duration": 2.0}) in wc.sealer.backend.calls


def test_instrument_steps_take_their_time_on_the_robot_clock_not_on_the_wall():
    """Pipetting, sealing and the PCR are one segment each with a fixed simulated duration. The
    PCR is ~50 robot minutes; it is shown for a few seconds at most."""
    wc, result, events, runner, wall = one_full_run()
    now = runner.ctx.clock.now
    timed = {e["action"]: e["dt"] for e in events if e["type"] == "segment" and e.get("axis") is None}
    assert timed["aspirate"] == PIPETTE_SECONDS
    assert timed["seal"] == SEAL_SECONDS == 4.0
    assert timed["run PCR"] == PCR_SECONDS == 40 * (15 + 30 + 30)
    assert now > PCR_SECONDS + 4 * PIPETTE_SECONDS
    assert wall < 30


def test_stop_mid_carry_leaves_the_plate_in_the_gripper():
    async def go():
        wc = await build_workcell()
        events, current = [], {}

        def stop_once_held(event):
            events.append(event)
            if event["type"] == "step_started":
                current["label"] = event["label"]
            if (event["type"] == "segment" and event["holding"]
                    and current.get("label") == "Carry the plate to the sealer"):
                gate.stop()
        runner, gate = await runner_for(wc, stop_once_held)
        gate.play()
        result = await runner.run()
        return wc, result, runner, events
    wc, result, runner, events = run(go())
    steps = runner.workflow.steps
    carry = LABELS.index("Carry the plate to the sealer")
    assert result is RunState.STOPPED
    assert wc.plate.parent is wc.deck              # in the gripper, not filed at the sealer
    assert steps[carry].status is StepStatus.FAILED
    assert any("in the gripper" in p for p in steps[carry].problems)
    assert all(s.status is StepStatus.NOT_RUN for s in steps[carry + 1:])
    kinds = [e["type"] for e in runner.ctx.timeline.events]
    assert "plate_in_gripper" in kinds
    assert [e for e in events if e["type"] == "plate_in_gripper"][0]["step_index"] == carry


def test_reset_after_a_stop_puts_the_plate_home_and_empties_the_wells():
    async def go():
        wc = await build_workcell()

        def stop_on_lift(event):
            if event["type"] == "action" and event["text"] == "lift the plate":
                gate.stop()
        runner, gate = await runner_for(wc, stop_on_lift)
        gate.play()
        await runner.run()
        held_by = wc.plate.parent
        await reset_workcell(wc)
        return wc, held_by
    wc, held_by = run(go())
    assert held_by is wc.deck
    assert wc.plate.parent is wc.home
    assert wc.plate.get_item("A1").tracker.get_used_volume() == 0.0


def test_restart_after_a_stop_in_the_qpcr_machine_brings_the_plate_home():
    """The qPCR machine stands off the deck; Restart still brings the plate home and runs again."""
    async def go():
        wc = await build_workcell()

        def stop_at_pcr(event):
            if event["type"] == "step_started" and event["label"] == "Run the PCR gradient":
                gate.stop()
        runner, gate = await runner_for(wc, stop_at_pcr)
        gate.play()
        await runner.run()
        was_in = wc.plate.parent
        runner, gate = await runner_for(wc, lambda e: None)      # resets the workcell first
        reset_home, wells = wc.plate.parent, wc.plate.get_item("A1").tracker.get_used_volume()
        gate.play()
        again = await runner.run()
        return wc, was_in, reset_home, wells, again
    wc, was_in, reset_home, wells, again = run(go())
    assert was_in is wc.cycler
    assert reset_home is wc.home and wells == 0.0
    assert again is RunState.DONE and wc.plate.parent is wc.home


def test_pause_inside_a_carry_holds_the_arm():
    async def go():
        wc = await build_workcell()
        segments = []

        def pause_at_lower(event):
            if event["type"] == "segment":
                segments.append(event)
            if event["type"] == "action" and event["text"] == "lower onto the plate":
                gate.pause()
        runner, gate = await runner_for(wc, pause_at_lower)
        gate.play()
        task = asyncio.create_task(runner.run())
        for _ in range(400):
            await asyncio.sleep(0.05)
            if gate.state is RunState.PAUSED:
                break
        seen = len(segments)
        await asyncio.sleep(0.5)
        still = len(segments)
        gate.stop()
        await task
        return seen, still, gate.state
    seen, still, state = run(go())
    assert seen == still > 0                       # nothing moved on while paused
    assert state is RunState.STOPPED


def test_pipetting_moves_the_drawn_channels_over_the_wells():
    """Spec §6.3: the 3D view's eight channels travel to the tips, the trough and the wells, row A
    on the backmost channel, and come down to them, paced like the arm."""
    from src.twin.workflow import Workflow

    async def go():
        wc = await build_workcell()
        drawn = [wc.deck.get_resource(f"STARlet_pipette_channel_{i}") for i in range(8)]
        seen, axes = {}, set()

        def look(event):
            if event["type"] == "segment" and event.get("axis"):
                axes.add(event["axis"])
            if event["type"] == "action" and event["text"] in ("pick up tips", "aspirate", "dispense"):
                seen[event["text"]] = [c.get_absolute_location(x="c", y="c", z="b") for c in drawn]
        runner, gate = await runner_for(wc, look)
        runner.workflow = Workflow("pipetting only", demo_workflow(wc).steps[:4])
        top = [c.get_absolute_location(z="b").z for c in drawn]
        gate.play()
        result = await runner.run()
        return wc, result, seen, axes, top
    wc, result, seen, axes, top = run(go())
    assert result is RunState.DONE
    assert {"channels_x", "channels_y", "channels_z"} <= axes
    for text, items in (("pick up tips", wc.tips["A1:H1"]), ("dispense", wc.plate["A1:H1"])):
        for channel, (at, item) in enumerate(zip(seen[text], items)):
            want = item.get_absolute_location(x="c", y="c", z="t")
            assert abs(at.x - want.x) < 1.0 and abs(at.y - want.y) < 1.0, (text, channel)
            assert want.z < at.z < top[channel], (text, channel)      # came down, stays above
    trough = wc.troughs["mastermix"].get_absolute_location(x="c", y="c", z="t")
    assert all(abs(at.x - trough.x) < 1.0 for at in seen["aspirate"])
    assert all(abs(at.y - trough.y) < 40.0 for at in seen["aspirate"])   # all eight in the trough


def test_restart_after_a_full_run_runs_the_workflow_again():
    """Final review C1: after a carry the channels were left 8.9 mm apart (minimum 9.0), so the
    next pipetting move was refused and every Restart failed at step 1."""
    async def go():
        wc = await build_workcell()
        drawn = [wc.deck.get_resource(f"STARlet_pipette_channel_{i}") for i in range(8)]
        await reset_workcell(wc)
        home = [c.get_absolute_location() for c in drawn]
        first, gate = await runner_for(wc, lambda e: None)
        gate.play()
        r1 = await first.run()
        second, gate = await runner_for(wc, lambda e: None)    # Restart: reset, then a new run
        after_reset = [c.get_absolute_location() for c in drawn]
        gate.play()
        r2 = await second.run()
        return r1, r2, second, home, after_reset
    r1, r2, second, home, after_reset = run(go())
    assert r1 is RunState.DONE
    failed = [(s.label, s.problems) for s in second.workflow.steps if s.status is StepStatus.FAILED]
    assert r2 is RunState.DONE, failed
    for h, a in zip(home, after_reset):                  # the drawn channels are back home
        assert abs(h.y - a.y) < 0.5 and abs(h.z - a.z) < 0.5


def test_restart_after_a_stop_with_liquid_in_the_tips_runs_again():
    """Final review I1: tips holding master mix were not dropped by the reset, so every new run
    failed at "Pick up tips"."""
    async def go():
        wc = await build_workcell()

        def stop_before_dispense(event):
            if event["type"] == "step_started" and event["label"] == "Dispense into column 1":
                gate.stop()
        first, gate = await runner_for(wc, stop_before_dispense)
        gate.play()
        r1 = await first.run()
        second, gate = await runner_for(wc, lambda e: None)
        tips_on = [wc.lh.head[ch].has_tip for ch in range(8)]
        gate.play()
        r2 = await second.run()
        return r1, r2, second, tips_on
    r1, r2, second, tips_on = run(go())
    assert r1 is RunState.STOPPED
    assert tips_on == [False] * 8
    failed = [(s.label, s.problems) for s in second.workflow.steps if s.status is StepStatus.FAILED]
    assert r2 is RunState.DONE, failed
