import asyncio
import time

import pytest

from src.lab.workcell import build_workcell
from src.twin.gate import Gate, RunState
from src.twin.motion import carry_plate, move_axis, trapezoid_time
from src.twin.timeline import SimClock
from src.twin.workflow import RunContext
from tests.conftest import run


def playing_ctx(wc, speed, on_event=None, timeline=None):
    gate = Gate()
    gate.set_speed(speed)
    gate.play()
    return RunContext(workcell=wc, gate=gate, clock=SimClock(), timeline=timeline, on_event=on_event)


def test_trapezoid_long_move():
    assert trapezoid_time(100, 100, 200, 500) == pytest.approx(0.9)
    assert trapezoid_time(50, 100, 200, 500) == pytest.approx(0.45)


def test_trapezoid_short_move():
    assert trapezoid_time(10, 10, 200, 500) == pytest.approx(0.28284, abs=1e-4)


def test_plate_follows_the_fingers_on_the_whole_route():
    async def go():
        wc = await build_workcell()
        gaps, held = [], []

        def check(event):
            if event["type"] == "segment" and event["holding"]:
                plate = wc.plate
                corner = plate.get_absolute_location()
                fingers = ctx.arm.finger_centre()
                held.append(event)
                gaps.append(max(abs(corner.x + plate.get_size_x() / 2 - fingers.x),
                                abs(corner.y + plate.get_size_y() / 2 - fingers.y)))
        ctx = playing_ctx(wc, 8.0, on_event=check)
        for stop in (wc.sealer_dock, wc.cycler, wc.home):
            await carry_plate(ctx, stop)
        return wc, gaps, held
    wc, gaps, held = run(go())
    assert len(held) > 50                       # the check really ran while carrying
    assert {e.get("axis") for e in held} >= {"x", "y", "z"}
    assert max(gaps) < 1.0
    assert wc.plate.parent is wc.home


def test_simulated_time_is_the_same_at_every_speed():
    async def route(speed, switch_to=None):
        wc = await build_workcell()
        seen = []

        def maybe_switch(event):
            seen.append(event)
            if switch_to is not None and len(seen) == 40:
                ctx.gate.set_speed(switch_to)
        ctx = playing_ctx(wc, speed, on_event=maybe_switch)
        await carry_plate(ctx, wc.sealer_dock)
        await carry_plate(ctx, wc.home)
        return ctx.clock.now
    at_8 = run(route(8.0))
    at_4 = run(route(4.0))
    switched = run(route(4.0, switch_to=8.0))
    assert at_8 > 1.0
    assert at_4 == pytest.approx(at_8, abs=1e-9)
    assert switched == pytest.approx(at_8, abs=1e-9)


def test_wall_time_is_simulated_time_divided_by_speed():
    """A 100 mm X move takes 0.9 s simulated; at speed 8 that is about 0.11 s of wall time,
    even though Windows sleeps at least ~16 ms per call."""
    async def go():
        wc = await build_workcell()
        ctx = playing_ctx(wc, 8.0)
        await move_axis(ctx, "x", 400.0)          # get the arm to a known place first
        before = ctx.clock.now
        start = time.perf_counter()
        await move_axis(ctx, "x", 500.0)
        return ctx.clock.now - before, time.perf_counter() - start
    sim, wall = run(go())
    assert sim == pytest.approx(0.9)
    assert 0.09 < wall < 0.25


def test_pause_holds_the_arm_between_two_segments_of_one_move():
    async def go():
        wc = await build_workcell()
        segments, counting = [], False

        def pause_on_third(event):
            if counting and event["type"] == "segment":
                segments.append(event)
                if len(segments) == 3:
                    ctx.gate.pause()
        ctx = playing_ctx(wc, 8.0, on_event=pause_on_third)
        await move_axis(ctx, "x", 400.0)          # get the arm to a known place first
        counting = True
        task = asyncio.create_task(move_axis(ctx, "x", 600.0))
        await asyncio.sleep(0.3)
        held_at = len(segments)
        x_while_paused = await wc.star.iswap.elbow_request_x_position()
        ctx.gate.play()
        await task
        return held_at, x_while_paused, segments, ctx.gate.state
    held_at, x_paused, segments, state = run(go())
    assert held_at == 3
    assert x_paused == pytest.approx(segments[2]["to"])
    assert segments[-1]["to"] == pytest.approx(600.0)
    assert state is RunState.RUNNING


def drawn_grip(wc):
    """Where the 3D view draws the grip: between the two pads, at their underside."""
    pads = [r for r in wc.deck.get_all_children() if r.name.endswith("_pad") and "iswap" in r.name]
    assert len(pads) == 2
    centres = [p.get_absolute_location(x="c", y="c", z="b") for p in pads]
    return (sum(c.x for c in centres) / 2, sum(c.y for c in centres) / 2,
            min(c.z for c in centres))


def test_drawn_gripper_is_at_the_fingers():
    """The arm the 3D view draws, the fingers the model moves and the carried plate agree, on the
    whole route (spec §6.1: they were ~170 mm apart, the deck's own position)."""
    async def go():
        wc = await build_workcell()
        gaps, plate_gaps = [], []

        def check(event):
            if event["type"] != "segment":
                return
            fingers = ctx.arm.finger_centre()
            x, y, z = drawn_grip(wc)
            gaps.append(max(abs(x - fingers.x), abs(y - fingers.y), abs(z - fingers.z)))
            if event["holding"]:
                plate = wc.plate
                corner = plate.get_absolute_location()
                plate_gaps.append(max(abs(corner.x + plate.get_size_x() / 2 - x),
                                      abs(corner.y + plate.get_size_y() / 2 - y)))
        ctx = playing_ctx(wc, 8.0, on_event=check)
        for stop in (wc.sealer_dock, wc.cycler, wc.home):
            await carry_plate(ctx, stop)
        return gaps, plate_gaps
    gaps, plate_gaps = run(go())
    assert len(gaps) > 100 and len(plate_gaps) > 50
    assert max(gaps) < 5.0            # the pads stand 3.7 mm off centre in Y by their own shape
    assert max(plate_gaps) < 5.0


def test_the_gripper_reaches_into_the_qpcr_machine_from_the_left():
    """The CFX Opus stands beside the robot, left of its chassis: the arm faces left (its jaws
    then stand apart along Y) and sets the plate down off the deck. The grip width itself is
    checked by `test_the_drawn_jaws_close_on_the_plate_while_it_is_held`."""
    async def go():
        wc = await build_workcell()
        seen = {}

        def at_release(event):
            if event["type"] == "segment" and event.get("action") == "close the jaws":
                seen["closed"] = pad_gaps()
            if event["type"] == "segment" and event.get("action") == "release":
                left_of_robot = ctx.arm.finger_centre().x - wc.star.get_absolute_location().x
                seen[wc.plate.parent.name] = (left_of_robot, *pad_gaps())

        def pad_gaps():
            pads = [r for r in wc.deck.get_all_children()
                    if r.name.endswith("_pad") and "iswap" in r.name]
            a, b = [p.get_absolute_location(x="c", y="c", z="b") for p in pads]
            return abs(a.x - b.x), abs(a.y - b.y)
        ctx = playing_ctx(wc, 8.0, on_event=at_release)
        await carry_plate(ctx, wc.sealer_dock)
        await carry_plate(ctx, wc.cycler)
        return wc, seen
    wc, seen = run(go())
    assert wc.plate.parent is wc.cycler
    finger_x, _, _ = seen["qpcr"]
    assert finger_x < 0.0                     # left of the robot's chassis
    apart_x, apart_y = seen["closed"]
    assert apart_y > apart_x                  # facing left: the jaws stand apart along Y


def test_the_drawn_jaws_close_on_the_plate_while_it_is_held():
    """The simulator's force-sensed close feels nothing, so its jaws would stay open (140.7 mm)
    while the model carries the plate. The twin draws them shut at the width a real grip ends at
    (PyLabRobot: a plate stated at 85.5 mm was held at 80.3 mm), and open again at release."""
    async def go():
        wc = await build_workcell()
        held, after = [], []

        def gap():
            pads = [r for r in wc.deck.get_all_children()
                    if r.name.endswith("_pad") and "iswap" in r.name]
            a, b = [p.get_absolute_location(x="c", y="c", z="b") for p in pads]
            # Facing left the jaws close along Y; the inner faces, a pad's thickness inside centres.
            return abs(a.y - b.y) - pads[0].get_size_y()

        def check(event):
            if event["type"] == "segment":
                (held if event["holding"] else after).append(gap())
        ctx = playing_ctx(wc, 8.0, on_event=check)
        await carry_plate(ctx, wc.sealer_dock)
        return wc, held, after
    wc, held, after = run(go())
    width = wc.plate.get_size_y()
    assert held and all(width - 15.0 < g < width for g in held), (min(held), max(held))
    assert after[-1] > width                         # open again once the plate is put down


def test_the_liquid_handler_records_each_carry_as_a_left_grip():
    """The books must match the picture: PyLabRobot is told the plate was gripped from the left,
    the way the arm turns, at the depth the fingers really close (a real backend would act on it)."""
    from pylabrobot.legacy.liquid_handling.standard import GripDirection
    from src.lab.workcell import GRIP_DEPTH_MM

    async def go():
        wc = await build_workcell()
        seen = []
        backend = wc.lh.backend
        real_pick, real_drop = backend.pick_up_resource, backend.drop_resource

        async def record_pick(pickup, **kw):
            seen.append(("pick", pickup.direction, pickup.pickup_distance_from_top))
            return await real_pick(pickup, **kw)

        async def record_drop(drop, **kw):        # PyLabRobot checks the parameter's name
            seen.append(("drop", drop.direction, drop.pickup_distance_from_top))
            return await real_drop(drop, **kw)
        backend.pick_up_resource, backend.drop_resource = record_pick, record_drop
        ctx = playing_ctx(wc, 8.0)
        for stop in (wc.sealer_dock, wc.cycler):
            await carry_plate(ctx, stop)
        return seen
    seen = run(go())
    assert len(seen) == 4
    assert all(d is GripDirection.LEFT and depth == GRIP_DEPTH_MM for _, d, depth in seen), seen
