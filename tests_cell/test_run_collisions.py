"""`python -m src.cell run ... --simulated` with something in the way: what the terminal, the run folder and the exit code say."""

import json
import re

import pytest
from websockets.sync.client import connect

from src.cell import __main__ as command_line
from src.cell.workflow.experiment import Experiment, ExperimentError
from tests_cell.run_bench import command, write        # noqa: F401
from tests_cell.test_run_page import news_until

OPTIONS = ("--speed", "200", "--no-page")
CLOSE = '''PLATES = {"P1": "incubator"}
OBSTACLES = {"near thing": (2406, 1300, 485, 30, 60, 60)}

async def main(lab):
    await lab.move("P1", "tecan")
'''


def test_the_demonstration_stops_with_a_clear_report(command):
    run = command("forgotten_box", "--simulated", *OPTIONS)
    code, output = run.end()
    assert code == 3, output
    [report] = [line for line in output.splitlines() if line.startswith("Collision: ")]
    assert "would hit forgotten box at x " in report and "while putting P1 to turn.middle (P1: incubator to centrifuge.bucket1)" in report
    assert "The arm has stopped before the contact" in output and "P1 hangs in the jaws of the arm" in output
    assert "A machine failed" not in output and "Not certain" not in output and "Traceback" not in output
    [line] = [json.loads(line) for line in (run.folder / "collisions.jsonl").read_text(encoding="utf-8").splitlines()]
    assert line["thing"] == "forgotten box" and line["text"] in report
    assert run.nothing_left()


def test_very_close_is_said_at_the_end_and_the_run_is_fine(command, write):
    run = command(write(CLOSE), "--simulated", *OPTIONS)
    code, output = run.end()
    assert code == 0, output
    [gap] = re.findall(r"^the right finger comes very close to near thing: (.*) mm, at x 2406", output.split("Very close, but no contact:\n")[1], re.M)
    # its outer side is at 2325 + 133.5 / 2 + 11.5 = 2403.25, and the arm leaves the straight line by a few tenths of a mm
    assert float(gap) == pytest.approx(2.75, abs=0.3)


def test_the_page_gets_the_collision_as_an_alarm(command):
    run = command("forgotten_box", "--simulated", "--speed", "200")
    address = [run.process.stdout.readline() for _ in range(5)][3]
    with connect("ws://" + address.split("http://")[1].split("/")[0] + "/ws", proxy=None) as page:
        news_until(page, "waiting")
        page.send(json.dumps({"type": "start"}))
        alarms = []
        while True:
            news = json.loads(page.recv(timeout=60))
            alarms = news.get("alarms") or alarms
            if news.get("run") == "failed":
                break
    assert "Collision: " in news["message"] and "would hit forgotten box" in alarms[0]
    run.press_ctrl_c()
    code, output = run.end()
    assert "Traceback" not in output and run.nothing_left()


def test_obstacles_need_the_simulated_version(capsys, tmp_path):
    assert command_line.main(["run", "forgotten_box", "--no-page"], tmp_path / "a", tmp_path / "b") == 2
    assert "OBSTACLES" in (said := capsys.readouterr().err) and "--simulated" in said


@pytest.mark.parametrize("wrong", ['{"box": (1, 2, 3)}', '["box"]', '{"box": (1, 2, 3, 4, 5, "6")}', '{"box": (1, 2, 3, 4, 5, 0)}', "make()"])
def test_a_mistake_in_obstacles_is_explained(write, wrong):
    path = write(CLOSE.replace('{"near thing": (2406, 1300, 485, 30, 60, 60)}', wrong))
    with pytest.raises(ExperimentError, match="OBSTACLES must be.*six numbers(.|\n)*line 2"):
        Experiment.read(str(path))
