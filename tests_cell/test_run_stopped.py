"""Ctrl-C in the middle of a run, and the run after it."""

from src.cell.control.journal import PlateList
from tests_cell.run_bench import assert_nothing_left, command, wait_until, write  # noqa: F401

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
