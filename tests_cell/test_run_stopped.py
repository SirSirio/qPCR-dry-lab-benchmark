"""Ctrl-C in the middle of a run, and the run after it."""

import subprocess
import sys

import pytest

from src.cell.control.journal import PlateList
from tests_cell.run_bench import assert_nothing_left, command, wait_until, write  # noqa: F401
from tests_cell.test_supervisor import PRESS_CTRL_C

FOR_EVER = '''
PLATES = {"P1": "incubator", "P2": "incubator"}

async def main(lab):
    while True:
        await lab.move("P1", "sealer")
        await lab.move("P1", "tecan")
'''
NOTHING = 'PLATES = {"P1": "incubator"}\n\nasync def main(lab):\n    print("hello from the experiment")\n'


def test_ctrl_c_in_the_middle_and_then_a_new_run(command, write):
    run = command(write(FOR_EVER), "--speed", "200", "--no-page")
    journal = run.folder / "journal.jsonl"
    assert wait_until(lambda: journal.exists() and "in_hand" in journal.read_text(encoding="utf-8"), 30), run.end()
    run.press_ctrl_c()
    code, output = run.end()
    assert code == 130, output
    assert "Stopped by Ctrl-C" in output and "Traceback" not in output and "Error" not in output
    table = [line.split()[:2] for line in output.splitlines()[-2:]]
    assert table == [["P1", PlateList(run.lines()).where("P1").split()[0]], ["P2", "incubator.slot2"]]
    assert_nothing_left(run)
    assert run.truth()                          # the world's journal is saved in this case too

    after = command(write(NOTHING, "next.py"), "--speed", "200", "--no-page")
    code, output = after.end()
    assert code == 0 and "hello from the experiment" in output, output


def test_ctrl_c_while_the_machines_start(command, write):
    run = command(write(NOTHING), "--no-page")
    run.press_ctrl_c()
    code, output = run.end()
    assert code == 130 and "Stopped" in output and "Traceback" not in output, output


# Two ways in which the workflow cannot say anything itself: it hears nothing, or Windows ends it before it listens.
DEAF = 'PLATES = {"P1": "incubator"}\n\nasync def main(lab):\n    print("now", flush=True)\n    while True:\n        pass\n'
NOT_YET = """
import asyncio, signal
PLATES = {"P1": "incubator"}

async def main(lab):
    signal.signal(signal.SIGBREAK, signal.SIG_DFL)      # as in its first moments
    print("now", flush=True)
    await asyncio.sleep(60)
"""


@pytest.mark.parametrize("experiment", [DEAF, NOT_YET])
def test_the_sentence_comes_once_even_if_the_workflow_cannot_say_it(command, write, experiment):
    run = command(write(experiment), "--no-page", "--speed", "200")
    assert "now" in run.process.stdout.readline()
    run.press_ctrl_c()
    code, output = run.end()
    assert code == 130 and output.count("Stopped by Ctrl-C.") == 1 and "Traceback" not in output, output
    assert run.truth()


def test_many_keys_are_one(command, write):
    """An impatient user: the later keys must not disturb the tidying up."""
    run = command(write(NOT_YET), "--no-page", "--speed", "200")
    assert "now" in run.process.stdout.readline()
    many = PRESS_CTRL_C + "import time\nfor _ in range(60):\n    time.sleep(0.01)\n    k.GenerateConsoleCtrlEvent(0, 0)\n"
    subprocess.run([sys.executable, "-c", many, str(run.process.pid)], check=True, timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)
    code, output = run.end()
    assert code == 130 and output.count("Stopped by Ctrl-C.") == 1 and "Traceback" not in output, output
    assert run.truth()
