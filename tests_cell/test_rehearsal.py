"""The rehearsal before the run: the same experiment, the same `Lab`, but no time and no real or simulated machine."""

import time

import pytest

from src.cell.rooms.room import Room
from src.cell.workflow.experiment import Experiment
from src.cell.workflow.rehearsal import LIMIT, RehearsalFailed, rehearse
from tests_cell.run_bench import write        # noqa: F401 (a fixture)


def steps_of(name: str, room: str = "g", limit: float = 10):
    return rehearse(Experiment.read(name), room, limit)


@pytest.mark.parametrize("room", "gf")
def test_all_our_experiments_can_be_rehearsed_quickly(room, capsys):
    for name, count in (("tour", 19), ("spin_rounds", 33), ("sample_and_read", 14), ("forgotten_box", 2)):
        begin = time.process_time()             # only our own computing: other programs may keep the computer busy
        planned = steps_of(name, room, limit=30)
        assert len(planned) == count, (name, planned)
        assert time.process_time() - begin < LIMIT, name
    assert capsys.readouterr() == ("", "")


def test_the_steps_come_in_the_order_of_the_run():
    planned = [call for call, _ in steps_of("spin_rounds")]
    assert planned[:6] == ["lab.sleep_until(0)", 'lab.move("P1", "centrifuge.bucket1")', 'lab.move("P2", "centrifuge.bucket2")',
                           "lab.centrifuge.spin(g=300, duration=300)", 'lab.move("P1", "incubator")', 'lab.move("P2", "incubator")']
    assert planned.count("lab.centrifuge.spin(g=300, duration=300)") == 6


def test_what_the_file_prints_and_remembers_stays_in_the_rehearsal(write, capsys):
    path = write('''PLATES = {"P1": "incubator"}
seen = []
async def main(lab):
    print("hello")
    seen.append(1)
    for _ in seen:
        await lab.move("P1", "tecan")
''')
    experiment = Experiment.read(str(path))
    main = experiment.load()
    assert len(rehearse(experiment, "g", 30)) == len(rehearse(experiment, "g", 30)) == 1
    assert main.__globals__["seen"] == [] and capsys.readouterr().out == ""


@pytest.mark.parametrize("line, why", [
    ('await lab.move("P1", "tekan")', "there is no place 'tekan'"),
    ("await lab.centrifuge.spin(g=99999, duration=1)", "g must be"),
    ("1 / 0", "division by zero"),
    ("while True: await lab.sleep(60)", "longer than"),
    ("while True: pass", "longer than"),
    ("import asyncio; await asyncio.Event().wait()", "longer than")])
def test_a_rehearsal_that_fails_or_does_not_end_says_so(write, line, why):
    path = write(f'PLATES = {{"P1": "incubator"}}\nasync def main(lab):\n    {line}\n'.replace(
        "while True: pass", "import time; end = time.time() + 2\n    while time.time() < end: pass"))
    with pytest.raises(RehearsalFailed, match=why):
        steps_of(str(path), limit=0.7 if why == "longer than" else 30)
