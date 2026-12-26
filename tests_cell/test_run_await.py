"""A forgotten `await`: Python prepares the step and never does it. The user must hear of it. Simulated, because it is quicker."""

import json

from websockets.sync.client import connect

from src.cell.control.simulated import Simulation
from tests_cell.run_bench import command, write  # noqa: F401
from tests_cell.test_run_page import news_until

EXPERIMENT = '''
import asyncio
PLATES = {"P1": "incubator", "P2": "incubator"}

async def main(lab):
    print("hello")
    STEP
'''
LINE = 7
OPTIONS = ("--speed", "200", "--simulated", "--no-page")
MISSING = "The experiment has a mistake: `await` is missing"
TOO_EARLY = "The experiment has a mistake: it ended before this step was finished"


def test_a_forgotten_await_is_a_mistake(command, write):
    steps = {
        'lab.move("P1", "tecan")': MISSING,
        'lab.centrifuge.spin(g=300, duration=60)': MISSING,
        'lab.together(lab.move("P1", "tecan"), lab.move("P2", "sealer"))': MISSING,
        'later = [lab.move("P1", "tecan")]; later.append(later)': MISSING,          # only the garbage collector finds this one
        'asyncio.create_task(lab.move("P1", "tecan"))': TOO_EARLY,                  # it has not even begun
        'asyncio.create_task(lab.move("P1", "tecan")); await lab.move("P2", "sealer")': TOO_EARLY}
    runs = []
    for number, step in enumerate(steps):
        path = write(EXPERIMENT.replace("STEP", step), f"mine{number}.py")
        runs.append((command(path, *OPTIONS), path))
    for (run, path), (step, words) in zip(runs, steps.items()):
        code, output = run.end()
        assert code == 2, step + output
        assert output.count(words) == 1 and output.count("The experiment has a mistake") == 1, output
        assert output.count("File ") == 1 and f'File "{path}", line {LINE}: {step}' in output, output
        assert "RuntimeWarning" not in output and "Traceback" not in output, output
        assert output.splitlines()[-1].startswith("P2"), output                     # the table comes in this case too


def test_an_error_that_follows_from_it(command, write):
    """The error is shown as always, and the step that was never done after it."""
    helper = 'async def fetch(lab):\n    lab.move("P1", "tecan")\n'
    write(helper, "my_steps.py")
    path = write('from my_steps import fetch\nPLATES = {"P1": "incubator"}\n\nasync def main(lab):\n'
                 '    await fetch(lab)\n    await lab.tecan.measure("P1")\n')
    code, output = command(path, *OPTIONS).end()
    assert code == 2, output
    error, hint = output.index("plate P1 must be at tecan"), output.index("This step was never done. Is `await` missing?")
    assert error < output.index("line 6") < hint < output.index('my_steps.py", line 2: lab.move("P1", "tecan")')
    assert "RuntimeWarning" not in output


def test_no_hint_if_the_error_came_before_the_await(command, write):
    code, output = command(write(EXPERIMENT.replace("STEP", 'await lab.together(lab.move("P1", "tecan"), lab.mve("P2"))')), *OPTIONS).end()
    assert code == 2 and "no attribute 'mve'" in output and "never" not in output, output


def test_tasks_that_are_waited_for_are_right(command, write):
    code, output = command(write(EXPERIMENT.replace("STEP", 'task = asyncio.create_task(lab.move("P1", "tecan")); await task')), *OPTIONS).end()
    assert code == 0 and "mistake" not in output, output


def test_the_page_says_it_with_the_same_words(command, write):
    run = command(write(EXPERIMENT.replace("STEP", 'lab.move("P1", "tecan")')), "--speed", "200", "--simulated")
    said = []
    while "Press Start" not in "".join(said):
        said.append(run.process.stdout.readline())
        assert said[-1], said
    address = next(line for line in said if "http://" in line).split("http://")[1].split("/")[0]
    with connect(f"ws://{address}/ws", proxy=None) as page:
        news_until(page, "waiting")
        page.send(json.dumps({"type": "start"}))
        message = news_until(page, "failed")["message"]
    run.press_ctrl_c()
    output = "".join(said) + run.end()[1]
    assert MISSING in message and f"line {LINE}" in message
    assert message.removeprefix(f"{Simulation.NOTE} ") in output
