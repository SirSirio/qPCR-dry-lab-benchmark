"""What the user sees when a machine fails: here the line to the arm breaks while it holds a plate."""

from src.cell.control.journal import PlateList
from tests_cell.run_bench import assert_nothing_left, command, write  # noqa: F401

OPTIONS = ("--speed", "200", "--no-page")

LOST_ARM = '''
PLATES = {"P1": "incubator"}

async def main(lab):
    """The line to the arm breaks when it is about to put the plate down."""
    def cut(line):
        if line["kind"] == "planned" and line["from"] == "arm":
            lab.arm.device.driver.io._writer.close()
    lab.changed.append(cut)
    await lab.move("P1", "tecan")
'''


IN_THE_JAWS = LOST_ARM.replace('line["kind"] == "planned" and line["from"] == "arm"', 'line["kind"] == "in_hand"')

# This experiment hides the error and goes on. What follows from it must not hide the first error.
GOES_ON = LOST_ARM.replace('    await lab.move("P1", "tecan")', """    try:
        await lab.move("P1", "tecan")
    except Exception:
        await lab.move("P1", "sealer")""")


def test_an_error_of_a_machine(command, write):
    path = write(LOST_ARM)
    run = command(path, *OPTIONS)
    code, output = run.end()
    assert code == 1, output
    first_error = next(line["error"] for line in run.lines() if line["kind"] == "error")
    assert first_error in output and "Traceback" not in output
    assert first_error.startswith("the arm, putting P1 to turn.middle: the connection is lost")
    assert "P1 is at arm or turn.middle" in output and f'File "{path}", line 10' in output
    assert PlateList(run.lines()).where("P1") == "uncertain: arm or turn.middle"
    assert_nothing_left(run)


def test_the_first_error_is_shown_if_the_experiment_goes_on(command, write):
    run = command(write(GOES_ON), *OPTIONS)
    code, output = run.end()
    assert code == 1, output
    first_error = next(line["error"] for line in run.lines() if line["kind"] == "error")
    assert f"A machine failed: {first_error}\nBecause of that: P1 cannot go to sealer: it is not certain" in output
    assert "Traceback" not in output


def test_a_plate_that_hangs_in_the_jaws(command, write):
    run = command(write(IN_THE_JAWS), *OPTIONS)
    code, output = run.end()
    assert code == 1, output
    assert "A machine failed: the arm, taking P1 from incubator: the connection is lost" in output
    assert "P1 hangs in the jaws of the arm. Somebody has to take it out." in output and "Not certain" not in output
