import pytest

from src.twin.gate import Gate, RunState
from tests.conftest import run


def test_run_to_backwards_is_refused():
    gate = Gate()
    with pytest.raises(ValueError):
        gate.run_to(1, current=1)
    with pytest.raises(ValueError):
        gate.run_to(0, current=2)


def test_speed_outside_the_set_is_refused():
    gate = Gate()
    for bad in (0, 3, -1, 16):
        with pytest.raises(ValueError):
            gate.set_speed(bad)
    gate.set_speed(0.25)
    assert gate.speed == 0.25


def test_a_new_gate_is_idle_and_listeners_hear_changes():
    async def go():
        gate = Gate()
        heard = []
        gate.subscribe(lambda: heard.append(gate.state))
        assert gate.state is RunState.IDLE
        gate.play()
        gate.pause()
        gate.stop()
        return heard
    assert run(go()) == [RunState.RUNNING, RunState.PAUSED, RunState.STOPPED]
