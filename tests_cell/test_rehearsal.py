"""The rehearsal before the run: the same experiment, the same `Lab`, but in a process of its own, without time and without machines."""

import pathlib
import time

import pytest

from src.cell.workflow.experiment import Experiment
from src.cell.workflow.rehearsal import Rehearsal
from tests_cell.run_bench import write        # noqa: F401 (a fixture)

PATIENT = 60        # real seconds, on a busy computer


def rehearse(name, room: str = "g", start: float = 40, limit: float = PATIENT) -> Rehearsal:
    rehearsal = Rehearsal(Experiment.read(str(name)), room)
    rehearsal.run(start, limit)
    return rehearsal


@pytest.mark.parametrize("name, count", [("tour", 21), ("spin_rounds", 33), ("sample_and_read", 14), ("forgotten_box", 2)])
def test_all_our_experiments_can_be_rehearsed(name, count):
    done = rehearse(name)
    assert len(done.steps) == count and done.broken is None and done.why_none == ""
    assert done.seconds < 3, "of computing"


def test_the_steps_come_in_the_order_of_the_run():
    planned = rehearse("spin_rounds", "f").steps
    assert [step.call for step in planned][:6] == [
        "lab.sleep_until(0)", 'lab.move("P1", "centrifuge.bucket1")', 'lab.move("P2", "centrifuge.bucket2")',
        "lab.centrifuge.spin(g=300, duration=300)", 'lab.move("P1", "incubator")', 'lab.move("P2", "incubator")']
    assert planned[1].source.startswith("await lab.together(lab.move(a,") and planned[1].line > planned[0].line


def test_it_begins_at_the_lab_time_of_the_real_lab(write):
    path = write('PLATES = {"P1": "tecan"}\nasync def main(lab):\n    await lab.sleep_until(lab.now() + 600)\n')
    assert rehearse(path, start=41.5).steps[0].call == "lab.sleep_until(641.5)"


def test_nothing_of_it_reaches_the_real_run(write, tmp_path, monkeypatch, capfd):
    """A module that the file imports, a number that is used up, a file that is written, words that are printed."""
    write("number = 0\n\ndef next_number():\n    global number\n    number += 1\n    return number\n", "my_counter.py")
    path = write('''"""Writes its results."""
import my_counter
PLATES = {"P1": "tecan"}

async def main(lab):
    print("hello")
    with open("results.csv", "a") as file:
        file.write(f"plate {my_counter.next_number()}")
    if not lab.rehearsal:
        raise RuntimeError("this is the real one")
    await lab.tecan.measure("P1")
''')
    monkeypatch.chdir(tmp_path)
    assert len(rehearse(path).steps) == len(rehearse(path).steps) == 1
    assert not (tmp_path / "results.csv").exists() and capfd.readouterr() == ("", "")
    Experiment.read(str(path)).load()
    import my_counter
    assert my_counter.next_number() == 1


@pytest.mark.parametrize("line, why, steps", [
    ('await lab.move("P1", "sealre")', "there is no place 'sealre'. Did you mean 'sealer'?", 2),
    ("await lab.centrifuge.spin(g=99999, duration=1)", "g must be", 2),
    ("1 / 0", "division by zero", 1),
    ("input()", "input() does not work in an experiment", 1)])
def test_a_mistake_keeps_the_steps_before_it_and_its_line(write, line, why, steps):
    path = write(f'PLATES = {{"P1": "incubator"}}\nasync def main(lab):\n    await lab.sleep(5)\n    {line}\n    await lab.sleep(6)\n')
    done = rehearse(path)
    assert why in done.broken.text and (done.broken.line, done.broken.source) == (4, line)
    assert len(done.steps) == steps and [bool(step.trouble) for step in done.steps] == [False, True][:steps]


@pytest.mark.parametrize("line", ["while True: await lab.sleep(60)", "while True: pass", "import time; time.sleep(100)", "import asyncio; await asyncio.Event().wait()"])
def test_a_rehearsal_that_does_not_end_is_ended(write, line, tmp_path):
    """Really ended: what comes after the long wait must never happen."""
    late = (tmp_path / "late.txt").as_posix()
    path = write(f'PLATES = {{"P1": "incubator"}}\nasync def main(lab):\n    {line}\n    open("{late}", "w")\n'.replace("sleep(100)", "sleep(3)"))
    done = rehearse(path, limit=1)
    assert done.steps == [] and "longer than 1 second" in done.why_none
    assert done.process.poll() is not None
    if "sleep(3)" in path.read_text():
        time.sleep(3)
        assert not pathlib.Path(late).exists()
