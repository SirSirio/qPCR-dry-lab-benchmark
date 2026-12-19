import asyncio

import numpy as np
from pylabrobot.resources import Coordinate, Resource

from src.lab.workcell import build_workcell
from src.twin.collisions import Box, first_hit, static_boxes, sweep
from src.twin.gate import Gate, RunState
from src.twin.steps import demo_workflow, reset_workcell
from src.twin.timeline import SimClock, Timeline
from src.twin.workflow import RunContext, Runner, StepStatus
from tests.conftest import run

# A post in the gap between the two trough carriers (abs x 400-410, y 390-410): on the plate's
# path from home to the sealer, and on its path from the qPCR machine back home.
OBSTACLE_AT = Coordinate(283.8, 292.2, 0)


def box(name, lo, hi):
    return Box(name, np.array(lo, dtype=float), np.array(hi, dtype=float))


def test_boxes_overlap_and_sweep():
    a = box("a", (0, 0, 0), (10, 10, 10))
    assert not a.overlaps(box("touching", (10, 0, 0), (20, 10, 10)))
    assert a.overlaps(box("two_mm_in", (8, 0, 0), (18, 10, 10)))
    assert not a.overlaps(box("apart", (50, 0, 0), (60, 10, 10)))
    swept = sweep(a, box("a", (50, 0, 0), (60, 10, 10)))
    assert swept.hi[0] - swept.lo[0] == 60
    assert list(swept.lo) == [0, 0, 0] and list(swept.hi) == [60, 10, 10]


def test_first_hit_uses_the_swept_box_so_a_fast_segment_cannot_jump_a_wall():
    wall = box("wall", (20, 0, 0), (25, 10, 10))
    before, after = [box("fingers", (0, 0, 0), (10, 10, 10))], [box("fingers", (40, 0, 0), (50, 10, 10))]
    assert first_hit(before, after, [wall]) == ("fingers", "wall")
    assert first_hit(before, before, [wall]) is None


def test_static_boxes_follow_the_frame_rule_and_leave_out_the_arm_and_the_exempt():
    wc = run(build_workcell())
    boxes = {b.name: b for b in static_boxes(wc.deck, exempt={"pcr_plate"})}
    carrier = boxes["plate_carrier"]                 # a carrier is solid only up to its sites
    assert carrier.hi[2] == wc.home.get_absolute_location().z
    assert boxes["sealer_dock"].hi[2] == wc.sealer_dock.get_absolute_location().z + 124   # full box
    assert boxes["qpcr"].hi[2] == wc.cycler.get_absolute_location().z + 360
    assert "tips" in boxes and not any(n.startswith("tips_") for n in boxes)   # rack whole, no spots
    assert "pcr_plate" not in boxes                  # exempt
    assert not any(n.startswith("STARlet_") and "autoload" not in n for n in boxes)  # the arm moves
    assert "plate_carrier" not in {b.name for b in static_boxes(wc.deck, {"plate_carrier"})}


async def runner_for(wc, events):
    await reset_workcell(wc)
    gate = Gate()
    gate.set_speed(8.0)
    clock = SimClock()
    ctx = RunContext(workcell=wc, gate=gate, clock=clock, timeline=Timeline(None, clock=clock),
                     on_event=events.append)
    return Runner(demo_workflow(wc), ctx), gate


async def run_continuing(runner, gate, limit=60.0):
    """Play the run; whenever it pauses itself, note the step and press Play again."""
    gate.play()
    task = asyncio.create_task(runner.run())
    pauses = []
    loop = asyncio.get_running_loop()
    end = loop.time() + limit
    while not task.done():
        assert loop.time() < end, f"run did not finish; paused at {pauses}"
        await asyncio.sleep(0.02)
        if gate.state is RunState.PAUSED:
            step = runner.workflow.steps[runner.ctx.step_index]
            pauses.append((step.label, step.status, list(step.problems)))
            gate.play()                              # continue: a false alarm must not end the run
    return task.result(), pauses


def test_the_normal_route_has_no_collision():
    async def go():
        wc = await build_workcell()
        events = []
        runner, gate = await runner_for(wc, events)
        result, pauses = await run_continuing(runner, gate)
        return result, events, runner, pauses
    result, events, runner, pauses = run(go())
    assert [e for e in events if e["type"] == "problem"] == []
    assert pauses == []
    assert result is RunState.DONE
    assert all(s.status is StepStatus.DONE for s in runner.workflow.steps)


def test_an_obstacle_in_the_carry_path_pauses_the_run():
    async def go():
        wc = await build_workcell()
        wc.deck.assign_child_resource(Resource(name="obstacle", size_x=10, size_y=20, size_z=400),
                                      location=OBSTACLE_AT, ignore_collision=True)
        events = []
        runner, gate = await runner_for(wc, events)
        result, pauses = await run_continuing(runner, gate)
        return result, events, runner, pauses
    result, events, runner, pauses = run(go())
    label, status_while_paused, problems = pauses[0]
    assert label == "Carry the plate to the sealer"
    assert any("obstacle" in p for p in problems)
    in_this_step = [p for p in pauses if p[0] == "Carry the plate to the sealer"]
    assert 1 <= len(in_this_step) <= 2               # once per moving part, not once per segment
    problem = [e for e in events if e["type"] == "problem"][0]
    assert set(problem["objects"]) == {"fingers", "obstacle"} or set(problem["objects"]) == {"pcr_plate", "obstacle"}
    assert problem["step_index"] == 4
    assert "would hit obstacle" in problem["text"]
    assert result is RunState.DONE                   # Play continued to the end
    carry = runner.workflow.steps[4]
    assert carry.status is StepStatus.WARNING        # the warning is kept
    # The plate passes the post again on its way from the qPCR machine back home: that carry
    # warns as well. The carry from the sealer to the qPCR machine runs behind it, and nothing fails.
    warned = {s.label for s in runner.workflow.steps if s.status is StepStatus.WARNING}
    assert warned == {"Carry the plate to the sealer", "Carry the plate home"}
    assert all(s.status in (StepStatus.DONE, StepStatus.WARNING) for s in runner.workflow.steps)


def test_an_obstacle_on_the_empty_approach_is_reported_too():
    """From the first move: the empty arm travelling from where it rests to the plate is checked."""
    from src.twin.motion import carry_plate

    async def go():
        wc = await build_workcell()
        # Where the fingers start the approach: after the carry's first act, turning to face left.
        await wc.star.iswap.rotate_to_angles(elbow_absolute_angle="left", gripper_absolute_angle="left")
        fingers = (await wc.star.iswap.request_pose()).gripper_center_location   # deck frame
        source = wc.home.get_absolute_location()
        deck = wc.deck.get_absolute_location()
        # A post halfway along the first leg (X), on the fingers' line, rising from the deck.
        x = (fingers.x + deck.x + source.x + wc.plate.get_size_x() / 2) / 2 - deck.x
        wc.deck.assign_child_resource(Resource(name="post", size_x=10, size_y=10, size_z=400),
                                      location=Coordinate(x - 5, fingers.y - 5, 0),
                                      ignore_collision=True)
        gate = Gate()
        gate.set_speed(8.0)
        actions, problems = [], []

        def note(event):
            if event["type"] == "action":
                actions.append(event["text"])
            if event["type"] == "problem":
                problems.append((event["text"], actions[-1]))
        ctx = RunContext(workcell=wc, gate=gate, clock=SimClock(), timeline=None, on_event=note)
        gate.play()
        carry = asyncio.create_task(carry_plate(ctx, wc.sealer_dock))
        loop = asyncio.get_running_loop()
        end = loop.time() + 30
        while not carry.done():
            assert loop.time() < end, f"carry did not finish: {problems}"
            await asyncio.sleep(0.02)
            if gate.state is RunState.PAUSED:
                gate.play()                          # carry on after noting it
        carry.result()
        return problems
    problems = run(go())
    assert problems and problems[0] == ("fingers would hit post", "travel to the plate on plate_carrier-2")


def test_a_collision_names_the_3d_objects_to_outline():
    """Spec §4: the colliding objects are outlined in the 3D view. The page can only outline what
    the viewer knows by name: the drawn gripper for "fingers", the plate, the obstacle."""
    from src.twin.motion import carry_plate

    async def go():
        wc = await build_workcell()
        wc.deck.assign_child_resource(Resource(name="obstacle", size_x=10, size_y=20, size_z=400),
                                      location=OBSTACLE_AT, ignore_collision=True)
        gate = Gate()
        gate.set_speed(8.0)
        problems = []
        ctx = RunContext(workcell=wc, gate=gate, clock=SimClock(), timeline=None,
                         on_event=lambda e: problems.append(e) if e["type"] == "problem" else None)
        gate.play()
        carry = asyncio.create_task(carry_plate(ctx, wc.sealer_dock))
        while not carry.done():
            await asyncio.sleep(0.02)
            if gate.state is RunState.PAUSED:
                gate.play()
        carry.result()
        names = {r.name for r in wc.facility.get_all_children()}
        return problems, names, wc
    problems, names, wc = run(go())
    assert problems
    for p in problems:
        assert len(p["resources"]) == 2 and p["resources"][1] == "obstacle"
        assert all(name in names for name in p["resources"])        # the viewer can find them
    moving = {p["objects"][0]: p["resources"][0] for p in problems}
    assert moving.get("pcr_plate", "pcr_plate") == "pcr_plate"
    assert "fingers" not in moving or moving["fingers"] == wc.star.iswap.gripper.name


def test_the_96_head_passes_clear_of_the_instruments_with_the_arm_at_its_leftmost():
    """Reaching into the qPCR machine takes the arm almost to its leftmost X, where the 96-head
    stands ~190 mm out past the chassis (Hamilton sells a side housing for exactly that). It must
    not run into the sealer under it or the qPCR machine beside it. The collision checks do not
    cover the arm's own parts, so this pins the layout instead."""
    async def go():
        wc = await build_workcell()
        await wc.star.iswap.make_space()
        pip = wc.star.driver.pipettes
        await pip.move_to_x_position(95.0)          # the X-arm's travel starts at 95.0 mm (simulator)
        head = next(r for r in wc.deck.get_all_children() if r.name.endswith("head96"))
        return wc, head
    wc, head = run(go())
    at = head.get_absolute_location()
    head_box = box("head96", (at.x, at.y, at.z),
                   (at.x + head.get_size_x(), at.y + head.get_size_y(), at.z + head.get_size_z()))
    assert head_box.lo[0] < wc.star.get_absolute_location().x            # it does stand outside
    instruments = {b.name: b for b in static_boxes(wc.deck, exempt=set())
                   if b.name in ("sealer_dock", "qpcr")}
    for name, b in instruments.items():
        assert not head_box.overlaps(b), name
    assert head_box.lo[2] - instruments["sealer_dock"].hi[2] > 100.0       # well above the sealer
