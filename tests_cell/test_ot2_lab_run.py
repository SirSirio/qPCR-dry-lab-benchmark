"""The gel protocol in the lab: the list of steps, what is where at the end, and the run panel with a real process, without a browser."""

import asyncio
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

import pytest

from src.ot2.__main__ import read_arguments
from src.ot2.lab import rehearse
from src.ot2.protocols import Gel
from tests_cell.conftest import ROOT

LIMIT = 90      # real seconds
FINE = ("done",)        # a light touch is no warning


@pytest.fixture(scope="module")
def whole():
    """The run that the owner makes: 6 strips with loading buffer."""
    protocol = Gel()
    return asyncio.run(rehearse(protocol, protocol.Choices()))


def test_the_steps_have_the_owners_words(whole):
    assert not whole.broken
    texts = [step.text for step in whole.steps]
    assert texts[:3] == ["Switch on: the robot finds its zero", "Fill the loading buffer strip", "Load ladder 1 into gel 1, left row"]
    assert texts[6] == "Mix strip 1 with buffer, load it into gel 1, left row" and len(texts) == 12
    assert texts[-1] == "Mix strip 6 with buffer, load it into gel 1, right row, front half and back half"
    commands = whole.commands[6]
    assert commands[0] == "Take 8 tips from slot 10, column 1" and commands[2] == "Draw 1 \u00b5L of air"
    assert "Draw 5 \u00b5L from strip 1" in commands and "Give 6 \u00b5L slowly into gel 1, left row, lane 1" in commands
    assert "Lift slowly (5 mm/s)" in commands and commands[-2:] == ["Push off 8 tips", "Lift"]


def test_what_is_where_at_the_end(whole):
    world = whole.lab.world
    gel = {name: vessel for name, vessel in world.vessels.items() if name.startswith("gel1") and vessel.volume > 0}
    assert len(gel) == 48 + 2, "six strips and two ladders"
    samples = [vessel for name, vessel in gel.items() if "ladder" not in name]
    for vessel in samples:
        assert vessel.volume == pytest.approx(5.01, abs=0.02)
        assert vessel.liquids["buffer"] / vessel.volume == pytest.approx(1 / 11, abs=0.01), "1 uL of buffer in 10 uL of sample"
    assert sum("ladder" in name for name in gel) == 2
    assert not whole.wrong
    assert len([child for child in world.trash.children]) == 1 + 4 + 6 * 8, "every tip that was used"
    left = sum(spot.tip is not None for rack in world.racks for spot in rack.get_all_items())
    assert left == 2 * 96 - (1 + 4 + 6 * 8)
    assert 4 * 60 < whole.seconds < 10 * 60


def test_without_buffer_and_with_fewer_strips():
    protocol = Gel()
    done = asyncio.run(rehearse(protocol, protocol.Choices(num_PCR_strips=2, Loading_Buffer=False, use_ladder_1=False)))
    assert [step.text for step in done.steps][1:] == ["Load strip 1 into gel 1, left row", "Load strip 2 into gel 1, left row"]
    assert not done.lab.world.deck.has_resource("PCR_strip_3") and done.lab.world.deck.has_resource("PCR_strip_2"), "what nobody uses is not shown"
    without = protocol.Choices(ladder_1_left_gel2=False, ladder_1_right_gel2=False)
    assert protocol.deck(without).slots[1] is None and protocol.deck(protocol.Choices()).slots[1] is not None


def test_the_choices_of_the_command_line():
    protocol = Gel()
    wanted = read_arguments(["run", "gel", "--strips", "3", "--no-loading-buffer", "--volume", "4", "--viewer"], {"gel": protocol})
    choices = protocol.choose(wanted)
    assert (choices.num_PCR_strips, choices.Loading_Buffer, choices.sample_volume) == (3, False, 4.0) and wanted.viewer and wanted.speed == "auto"
    with pytest.raises(ValueError, match="^--strips must be from 1 to 18, not 30"):
        protocol.choose(read_arguments(["run", "gel", "--strips", "30"], {"gel": protocol}))
    with pytest.raises(ValueError, match="^--volume must be"):
        protocol.choose(read_arguments(["run", "gel", "--volume", "30"], {"gel": protocol}))


def test_a_typing_mistake_gets_a_hint(capsys):
    with pytest.raises(SystemExit):
        read_arguments(["run", "gel", "--stripes", "3"], {"gel": Gel()})
    assert "Did you mean --strips?" in capsys.readouterr().err


def test_the_notes_before_the_run_use_the_words_that_one_types():
    protocol = Gel()
    [note] = protocol.notes(protocol.Choices())
    assert note == ("Gel 2 gets ladders and no sample, as in your original with up to 6 strips. "
                    "Without them: --no-ladder-1-left-gel2 --no-ladder-1-right-gel2")
    notes = protocol.notes(protocol.Choices(num_PCR_strips=12, sample_volume=10.0))
    assert notes[-1] == "With 10 \u00b5L per sample take at most 8 strips."
    assert protocol.Choices(num_PCR_strips=8, sample_volume=10.0).lb_stops_at() is None


class Panel:
    """What the page asks and sends."""

    def __init__(self):
        self.process = subprocess.Popen([sys.executable, "-u", "-m", "src.ot2", "run", "gel", "--viewer", "--strips", "1", "--no-loading-buffer",
                                         "--speed", "200"],
                                        cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
                                        env={**os.environ, "CELL_LAB_NO_BROWSER": "1", "PYTHONIOENCODING": "utf-8"},
                                        creationflags=subprocess.CREATE_NO_WINDOW)
        self.said = []
        while not any(line.startswith("Press Play") for line in self.said):
            line = self.process.stdout.readline()
            assert line, "".join(self.said)
            self.said.append(line)
        self.address = next(found[1] for line in self.said if (found := re.search(r"viewer is at (\S+?)/#", line)))

    def ask(self, what: str):
        with urllib.request.urlopen(f"{self.address}/{what}", timeout=20) as answer:
            return json.loads(answer.read())

    def send(self, **order) -> str:
        request = urllib.request.Request(f"{self.address}/run/order", json.dumps(order).encode(), {"Origin": self.address})
        with urllib.request.urlopen(request, timeout=20) as answer:
            return json.loads(answer.read())["problem"]

    def until(self, run: str, done: int = 0) -> dict:
        """`done`: so many steps are done, too."""
        end = time.monotonic() + LIMIT
        while (state := self.ask("run/state.json"))["run"] != run or sum(step["status"] in FINE for step in state["steps"]) < done:
            assert time.monotonic() < end and state["run"] != "failed", state["message"]
            time.sleep(0.05)
        return state


@pytest.fixture
def panel():
    one = Panel()
    yield one
    subprocess.run(["taskkill", "/PID", str(one.process.pid), "/T", "/F"], capture_output=True)
    one.process.wait()
    one.process.stdout.close()


def test_the_run_panel(panel):
    state = panel.until("waiting")
    assert [step["status"] for step in state["steps"]] == ["waiting"] * 6 and state["steps"][5]["text"] == "Load strip 1 into gel 1, left row"
    assert state["steps"][5]["commands"][0] == "Take 8 tips from slot 10, column 1" and "real robot" in state["words"]["time_title"]
    assert panel.send(type="step") == ""
    state = panel.until("paused")
    assert [step["status"] for step in state["steps"]][:2] == ["done", "waiting"]
    time.sleep(0.3)
    assert panel.ask("run/state.json")["time"] == state["time"], "the robot stands still"
    assert panel.send(type="run_to", step=state["steps"][5]["id"]) == ""
    state = panel.until("paused", done=5)
    assert "only a later step" in panel.send(type="run_to", step=state["steps"][0]["id"])
    ladders = [name for name, _ in panel.ask("liquids/now.json") if name.startswith("gel")]
    assert sorted(ladders) == ["gel1_left_ladder", "gel1_right_ladder", "gel2_left_ladder", "gel2_right_ladder"]
    about = panel.ask("run/about.json")
    assert state["tips"] == "No tips on the pipette" and about["bench"]["title"] == "Bench"
    assert about["gel1_left_ladder"]["facts"] == [["Holds", "5.00 \u00b5L DNA ladder 1"]] and about["ot2"]["title"] == "Opentrons OT-2"
    assert panel.send(type="speed", value=1000) != "" and panel.send(type="speed", value=50) == "" and panel.send(type="resume") == ""
    state = panel.until("finished")
    rows = {row["thing"]: row for row in state["table"]}
    well = "gel 1, left row, ladder well"
    assert rows[well] == {"thing": well, "count": 1, "volume": "5", "what": "ladder 1", "gel": True}
    in_gel = [row["gel"] for row in state["table"]]
    assert rows["gel 1, left row, lane 1"]["count"] == 8 and in_gel == sorted(in_gel, reverse=True)
    assert all(step["status"] in FINE for step in state["steps"]) and panel.send(type="step") != ""


@pytest.mark.skipif(sys.platform != "win32", reason="a file for Windows")
def test_the_one_command_works_from_any_folder(tmp_path):
    def start(choices: str) -> subprocess.CompletedProcess:
        """As the owner types it, in PowerShell."""
        return subprocess.run(["powershell", "-NoProfile", "-Command", f"& '{ROOT / 'gel.cmd'}' {choices}; exit $LASTEXITCODE"], cwd=tmp_path,
                              capture_output=True, text=True, timeout=60)
    assert "--strips" in start("original --help").stdout
    wrong = start("original --stripes 3")
    assert wrong.returncode == 2 and "Did you mean --strips?" in wrong.stderr, "what one types behind it goes to the protocol"
    old_habit = start("--strips 3")
    assert old_habit.returncode == 2 and str(ROOT / "gel.cmd") in old_habit.stderr, "without words it opens a page, and that has the choices"
    assert "usage" not in start("orignal").stderr and "original --strips 3" in start("orignal").stderr
