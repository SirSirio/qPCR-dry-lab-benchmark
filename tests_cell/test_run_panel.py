"""The run panel with a whole run: what the page of PyLabRobot's viewer asks and sends, without a browser."""

import json
import time
import urllib.request

import pytest

from src.cell.__main__ import read_arguments
from tests_cell.run_bench import command, write        # noqa: F401

THREE = '''PLATES = {"P1": "tecan"}

async def main(lab):
    await lab.tecan.measure("P1")
    await lab.sleep(600)
    await lab.move("P1", "sealer")
'''
LIMIT = 40      # real seconds


class Panel:
    def __init__(self, run):
        self.run, said = run, ""
        while not said.startswith("Press Play"):
            said = run.process.stdout.readline()
            assert said, run.end()[1]
            if "PyLabRobot's own viewer is at " in said:
                self.address = said.split(" is at ")[1].split("/#")[0]

    def state(self) -> dict:
        with urllib.request.urlopen(f"{self.address}/run/state.json", timeout=10) as answer:
            return json.loads(answer.read())

    def send(self, **order) -> str:
        """Why it was not done, or nothing."""
        request = urllib.request.Request(f"{self.address}/run/order", json.dumps(order).encode(), {"Origin": self.address})
        with urllib.request.urlopen(request, timeout=10) as answer:
            return json.loads(answer.read())["problem"]

    def until(self, run: str) -> dict:
        end = time.monotonic() + LIMIT
        while (state := self.state())["run"] != run:
            assert time.monotonic() < end, state
            time.sleep(0.02)
        return state

    @staticmethod
    def status(state: dict) -> list[str]:
        return [step["status"] for step in state["steps"]]


def test_step_run_to_here_and_play(command, write):
    run = command(write(THREE), "--simulated", "--viewer", "--speed", "200")
    panel = Panel(run)
    state = panel.until("waiting")
    assert [step["text"] for step in state["steps"]] == ["Measure P1", "Wait 10 min", "Move P1 to the sealer"] and state["note"] == ""
    assert panel.status(state) == ["waiting"] * 3 and state["speed"] == 200

    assert panel.send(type="step") == ""
    state = panel.until("paused")
    assert panel.status(state) == ["done", "waiting", "waiting"] and state["steps"][1]["next"]
    time.sleep(0.4)
    assert panel.state()["time"] == state["time"], "the lab stands still"

    third = state["steps"][2]["id"]
    assert panel.send(type="run_to", step=third) == ""
    while panel.status(state) != ["done", "done", "waiting"] or state["run"] != "paused":
        state = panel.state()
    assert state["message"] == "" and not any(step["target"] for step in state["steps"])
    assert "stands in front of this step" in panel.send(type="run_to", step=third)
    assert "only a later step" in panel.send(type="run_to", step=state["steps"][0]["id"])
    assert panel.send(type="speed", value=100) == "" and panel.send(type="speed", value=1000) != "" and panel.send(type="dance") != ""

    assert panel.send(type="resume") == ""
    state = panel.until("finished")
    assert panel.status(state) == ["done"] * 3 and state["speed"] == 100
    assert state["steps"][1]["end"] - state["steps"][1]["begin"] == pytest.approx(600, abs=1)
    assert "does not fit now" in panel.send(type="step")
    run.press_ctrl_c()
    code, output = run.end()
    assert code == 0 or "Traceback" not in output, output
    assert run.nothing_left()


def test_a_mistake_in_the_middle_is_shown_before_and_after(command, write):
    path = write(THREE.replace("    await lab.sleep(600)", "    1 / 0"))
    run = command(path, "--simulated", "--viewer", "--speed", "200")
    panel = Panel(run)
    state = panel.until("waiting")
    assert [step["text"] for step in state["steps"]] == ["Measure P1"]
    assert state["ending"] == "Your file was tried out before the run, and it stopped here: division by zero (mine.py, line 5: 1 / 0)"
    panel.send(type="start")
    state = panel.until("failed")
    assert panel.status(state) == ["done"] and "ZeroDivisionError" in state["message"] and "line 5" in state["message"]
    run.press_ctrl_c()
    assert "ZeroDivisionError" in run.end()[1]


def test_without_a_rehearsal_the_steps_appear_as_they_happen(command, write):
    """A file that needs more than 3 s to compute. While it does that, the program cannot answer, and the page says so."""
    path = write(THREE.replace('    await lab.tecan', '    import time; time.sleep(5)\n    await lab.tecan'))
    run = command(path, "--simulated", "--viewer", "--speed", "200")
    panel = Panel(run)
    state = panel.until("waiting")
    assert state["steps"] == [] and "took longer than 3 seconds" in state["note"]
    panel.send(type="start")
    panel.until("silent")
    state = panel.until("finished")
    assert panel.status(state) == ["done"] * 3 and state["message"] == ""
    run.press_ctrl_c()
    assert run.end()[0] in (0, 130)


def test_run_again_takes_the_file_as_it_is_now(command, write):
    path = write(THREE)
    run = command(path, "--simulated", "--viewer", "--speed", "200")
    panel = Panel(run)
    assert "not over yet" in panel.send(type="again")
    panel.send(type="speed", value=100)
    panel.send(type="start")
    panel.until("finished")
    path.write_text("async def main(lab) oh no", encoding="utf-8")
    assert "not correct Python" in panel.send(type="again") and panel.state()["run"] == "finished"
    path.write_text(THREE.replace("600", "1200"), encoding="utf-8")
    old = panel.state()["address"]
    assert panel.send(type="again") == ""
    second = Panel(run)
    state = second.until("waiting")
    assert second.address == panel.address and state["steps"][1]["text"] == "Wait 20 min"       # so the page that is open shows it ...
    assert state["address"].startswith(second.address) and state["address"] != old              # ... and sees that it must load itself anew
    assert state["speed"] == 100
    run.press_ctrl_c()
    assert "Traceback" not in run.end()[1] and run.nothing_left()


def test_a_forgotten_await_is_still_explained_once(command, write):
    """The rehearsal meets it first. That must not reach the terminal."""
    path = write(THREE.replace("    await lab.sleep(600)", "    lab.sleep(600)"))
    run = command(path, "--simulated", "--viewer", "--speed", "200")
    panel = Panel(run)
    panel.send(type="start")
    state = panel.until("failed")
    assert [step["text"] for step in state["steps"]] == ["Measure P1", "Move P1 to the sealer"]
    run.press_ctrl_c()
    output = run.end()[1]
    assert output.count("`await` is missing") == 1 and f'File "{path}", line 5' in output and "never awaited" not in output, output


SPIN = '''PLATES = {"P1": "centrifuge.bucket1"}

async def main(lab):
    await lab.centrifuge.spin(g=300, duration=60)
'''


def test_the_viewer_begins_with_auto_and_a_spin_alone_gets_a_remark(command, write):
    """About 200 lab seconds with nothing to see behind the shut lid. "Run again" keeps the speed that was chosen on the page."""
    run = command(write(SPIN), "--simulated", "--viewer")
    panel = Panel(run)
    assert panel.until("waiting")["speed"] == "auto"
    begin = time.monotonic()
    assert panel.send(type="start") == ""
    state = panel.until("finished")
    assert time.monotonic() - begin < 20
    [step] = state["steps"]
    assert step["status"] == "warning" and "only P1 is in it" in step["problems"][0]
    assert panel.send(type="speed", value=50) != "", "the run is over"
    run.press_ctrl_c()
    code, output = run.end()
    assert "Remark: The centrifuge is out of balance: only P1 is in it." in output and run.nothing_left()


@pytest.mark.parametrize("options, says", [(("--speed", "auto"), "only for --viewer"), (("--speed", "quick"), "from 1 to 200, or auto")])
def test_auto_without_a_viewer_is_refused(options, says, capsys):
    with pytest.raises(SystemExit):
        read_arguments(["run", "tour", *options])
    assert says in capsys.readouterr().err


@pytest.mark.parametrize("options, speed", [((), 20), (("--simulated", "--viewer"), "auto"), (("--simulated", "--viewer", "--speed", "5"), 5)])
def test_the_normal_speed(options, speed):
    assert read_arguments(["run", "tour", *options]).speed == speed
