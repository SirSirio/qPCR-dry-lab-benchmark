import json

from src.lab.workcell import build_workcell
from src.twin.gate import Gate
from src.twin.motion import carry_plate
from src.twin.timeline import SimClock, Timeline
from src.twin.workflow import RunContext
from tests.conftest import run


def test_clock_only_moves_forward():
    clock = SimClock()
    clock.advance(1.5)
    clock.advance(0.25)
    assert clock.now == 1.75


def test_timeline_file_matches_the_events(tmp_path):
    async def go():
        wc = await build_workcell()
        clock = SimClock()
        timeline = Timeline.for_run(clock, root=tmp_path)
        gate = Gate()
        gate.set_speed(8.0)
        gate.play()
        ctx = RunContext(workcell=wc, gate=gate, clock=clock, timeline=timeline)
        await carry_plate(ctx, wc.sealer_dock)
        return timeline
    timeline = run(go())
    lines = timeline.path.read_text(encoding="utf-8").splitlines()
    assert timeline.path.parent.parent == tmp_path
    assert timeline.path.name == "timeline.jsonl"
    assert len(lines) == len(timeline.events) > 0
    parsed = [json.loads(line) for line in lines]
    assert parsed == timeline.events
    times = [e["t"] for e in parsed]
    assert times == sorted(times)
    assert times[-1] > 0
    assert {e["run_id"] for e in parsed} == {timeline.run_id}


def test_two_runs_in_the_same_second_get_two_files(tmp_path):
    clock = SimClock()
    first, second = Timeline.for_run(clock, root=tmp_path), Timeline.for_run(clock, root=tmp_path)
    assert first.path != second.path
    assert first.run_id != second.run_id


def test_a_timeline_without_a_file_keeps_events_in_memory():
    clock = SimClock()
    timeline = Timeline(None, clock=clock)
    clock.advance(2.0)
    timeline.record("note", text="hello")
    assert timeline.events == [{"type": "note", "t": 2.0, "run_id": timeline.run_id, "text": "hello"}]
