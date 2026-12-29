"""From Start on the page to the end of the run in the 3D lab, and back: with the real program and its real processes, without a browser."""

import asyncio
import ctypes
import json
import os
import pathlib
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

import pytest

from src.ot2.desk import robot as robot_module
from src.ot2.desk.robot import Robot, first_trouble
from src.ot2.gels import load, table
from src.ot2.gels.in_lab import Gels, page_colours
from src.ot2.gels.plan import Choices
from src.ot2.gels.tips import Tips
from src.ot2.lab import rehearse
from src.ot2.protocol.pipetting import Pipetting
from src.ot2.protocol.setup_check import NotReady
from src.ot2.show import _hex

ROOT = pathlib.Path(__file__).resolve().parents[1]
LIMIT = 60          # real seconds
CTRL_C = """
import ctypes, sys
console = ctypes.windll.kernel32
console.FreeConsole()
assert console.AttachConsole(int(sys.argv[1]))
console.SetConsoleCtrlHandler(None, True)
console.GenerateConsoleCtrlEvent(0, 0)
"""                 # goes into the console of another program and presses Ctrl-C there


class Program:
    def __init__(self, folder: pathlib.Path):
        self.folder = folder
        if sys.platform == "win32":
            ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)       # who starts the tests may ignore Ctrl-C, and a child inherits that
        self.process = subprocess.Popen([sys.executable, "-u", "-m", "src.ot2"], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        encoding="utf-8", errors="replace", creationflags=subprocess.CREATE_NO_WINDOW,
                                        env={**os.environ, "CELL_LAB_NO_BROWSER": "1", "PYTHONIOENCODING": "utf-8", "OT2_DESK_FOLDER": str(folder)})
        self.said = []
        while not (found := re.search(r"gel run is at (\S+)/\?key=(\S+)", "".join(self.said))):
            line = self.process.stdout.readline()
            assert line, "".join(self.said)
            self.said.append(line)
        self.url, self.key = found.groups()

    def ask(self, what: str, order: dict | None = None, url: str = "") -> dict:
        """`url`: of the 3D lab, and otherwise the page."""
        at = url or self.url
        cookie = f"gel_{self.url.rsplit(':', 1)[1]}={self.key}"
        request = urllib.request.Request(f"{at}/{what}", None if order is None else json.dumps(order).encode(), {"Origin": at, "Cookie": cookie})
        with urllib.request.urlopen(request, timeout=30) as answer:
            return json.loads(answer.read())

    def until(self, state: str) -> dict:
        end = time.monotonic() + LIMIT
        while (run := self.ask("run.json"))["state"] != state:
            assert time.monotonic() < end and (run["state"] != "failed"), run
            time.sleep(0.05)
        return run

    def start(self, **choices) -> str:
        """Until the 3D lab is open. Its address."""
        assert self.ask("start", choices)["ok"]
        return self.until("ready")["viewer"].split("/#")[0]

    def tips(self) -> Tips:
        return Tips.load(self.folder / "tips.json")

    def end(self) -> None:
        subprocess.run(["taskkill", "/PID", str(self.process.pid), "/T", "/F"], capture_output=True)
        self.process.wait()
        self.process.stdout.close()


def is_there(url: str) -> bool:
    try:
        urllib.request.urlopen(f"{url}/run/state.json", timeout=5).close()
        return True
    except urllib.error.URLError:
        return False


@pytest.fixture
def program(tmp_path):
    one = Program(tmp_path)
    yield one
    one.end()


def test_two_runs_one_after_the_other(program, tmp_path):
    Tips.load(tmp_path / "tips.json").used(10, *(f"{row}1" for row in "ABCDEFGH"))
    choices = {"strips": 2, "buffer": "in_samples", "ladders": "ladder_1,none,none,none"}
    plan = program.ask("plan?strips=2&buffer=in_samples&ladders=ladder_1,none,none,none")
    lab = program.start(**choices)
    state = program.ask("run/state.json", url=lab)
    assert state["begins"] and state["home"] == f"{program.url}/?key={program.key}" and state["words"]["home"] == "New gel run"
    assert [step["text"] for step in state["steps"][1:]] == [step["short"] for step in plan["steps"]], "the 3D lab does what the page has shown"
    there = json.loads(urllib.request.urlopen(f"{lab}/run/about.json", timeout=10).read())
    titles = [one["title"] for one in there.values()]
    assert "Gel 1, line 1, well 2: sample 2" in titles and "Strip 2, sample 16" in titles, "a click on a tube or a well says whose it is"
    assert ["Tips left", "88 of 96"] in there["tiprack_20_main"]["facts"], "the used tips are not in the picture"
    assert program.tips().gone(11) == [], "the trial run takes no real tips"
    program.ask("run/order", {"type": "speed", "value": 200}, url=lab)
    program.ask("run/order", {"type": "start"}, url=lab)            # what the 3D page does by itself, as soon as one sees something
    run = program.until("finished")
    assert run["step"] == run["of"] == len(plan["steps"]) and run["seconds_left"] == 0 and is_there(lab)
    rows = {row["thing"]: row for row in program.ask("run/state.json", url=lab)["table"]}
    assert (rows["gel 1, line 1, samples"]["count"], rows["gel 1, line 1, samples"]["volume"]) == (16, "6")
    for slot, names in plan["tips"].items():
        assert set(program.tips().gone(int(slot))) == {*names["used"], *names["now"]}
    second = program.start(**choices)
    assert not is_there(lab) and second != lab, "the old picture has gone, with its process"
    assert set(program.ask("plan")["tips"]["10"]["now"]) == {f"{row}{n}" for row in "ABCDEFGH" for n in (4, 5)}


def test_a_run_that_is_left_in_the_middle(program):
    lab = program.start(strips=2)
    program.ask("run/order", {"type": "speed", "value": 10}, url=lab)
    program.ask("run/order", {"type": "start"}, url=lab)
    end = time.monotonic() + LIMIT
    while program.ask("run.json")["step"] < 1 or not program.tips().gone(11):
        assert time.monotonic() < end
        time.sleep(0.05)
    try:
        assert program.ask("run/order", {"type": "leave"}, url=lab) == {"problem": ""}
    except (urllib.error.URLError, ConnectionError):
        pass                                                        # its process may be gone before the answer
    run = program.ask("run.json")
    assert run["state"] == "stopped" and "stopped in step 1" in run["text"], "who comes back sees it at once"
    assert run["gel"]["text"] == "" and (run["done"], run["unsure"]) == (0, 1) and run["simulated"]
    assert run["plan"]["choices"]["strips"] == 2 and run["ended"]
    assert program.tips().gone(11) == ["H12"] and program.tips().gone(10) == []
    assert program.start(strips=2)


def test_what_the_trial_run_finds_comes_before_anything_opens(tmp_path, monkeypatch):
    monkeypatch.setattr(table, "GEL_HEIGHT", table.GEL_HEIGHT - 6)

    async def go() -> dict:
        robot = Robot({"token": "t", "tips": str(tmp_path / "tips.json"), "home": ""})
        with pytest.raises(PermissionError):
            await robot.handle({"op": "how", "token": "x"}, {})
        said = await robot.handle({"op": "go", "token": "t", "choices": vars(Choices(strips=2))}, {})
        while said["state"] == "starting":
            await asyncio.sleep(0.05)
            said = await robot.handle({"op": "how", "token": "t"}, {})
        return said
    said = asyncio.run(go())
    assert said["state"] == "failed" and said["viewer"] is None and "has not begun" in said["text"] and "into gel 1" in said["text"], said
    assert not (tmp_path / "tips.json").exists()


def test_a_choice_changed_while_the_files_are_read_does_not_stop_the_start(tmp_path, monkeypatch):
    """Each new choice ends the trial run before it. All of them wait for the same reading of files, and that one must go on."""
    read = threading.Event()
    monkeypatch.setattr(robot_module, "_read_files", lambda: read.wait(LIMIT))
    monkeypatch.setattr(table, "GEL_HEIGHT", table.GEL_HEIGHT - 6)     # so the start ends with a word, before a 3D page opens

    async def go() -> dict:
        robot = Robot({"token": "t", "tips": str(tmp_path / "tips.json"), "home": ""})
        for op in ("try", "try", "go"):
            await robot.handle({"op": op, "token": "t", "choices": vars(Choices(strips=2))}, {})
            await asyncio.sleep(0.05)
        read.set()
        await asyncio.wait([robot._run], timeout=LIMIT)
        return robot.as_data()
    said = asyncio.run(go())
    assert said["state"] == "failed" and "has not begun" in said["text"], said


def test_a_well_that_runs_over_was_warned_of_and_does_not_stop_the_start():
    """12 uL into a well: the plan warns, the person starts all the same. Anything else that the trial run finds still stops it."""
    protocol, choices = Gels(), Choices(strips=2, in_tube=20, to_load=12)
    assert protocol.plan(choices).ready
    done = asyncio.run(rehearse(protocol, choices))
    assert "the rest runs over the gel" in done.wrong[0]
    assert first_trouble(protocol, choices, done) == ""
    assert "runs over" in first_trouble(protocol, Choices(strips=2), done), "nobody was warned of it"
    done.wrong.append("The liquid of 8 tips is lost")
    assert first_trouble(protocol, choices, done) == "The liquid of 8 tips is lost."
    done.broken, done.error = "KeyError: 'x'", KeyError("x")
    assert first_trouble(protocol, choices, done) == "", "words of Python are no answer for a person: see the next test"
    done.broken, done.error = "Put strip 2 into slot 7.", NotReady("Put strip 2 into slot 7.")
    assert first_trouble(protocol, choices, done) == "Put strip 2 into slot 7."


def until(robot: Robot, *states: str):
    async def look() -> dict:
        end = time.monotonic() + LIMIT
        while (said := await robot.handle({"op": "how", "token": "t"}, {}))["state"] not in states:
            assert time.monotonic() < end, said
            await asyncio.sleep(0.05)
        return said
    return look()


@pytest.mark.parametrize("column, slot", [(1, "10"), (5, None)])
def test_an_error_without_words_of_ours_says_whether_a_new_rack_helps(tmp_path, monkeypatch, column, slot):
    """With `column` 1 the run only works with a new rack, with 5 never."""
    plain = Pipetting.pick_up_tip

    async def pick_up_tip(pipetting, spots, nozzle=1):
        if spots[0].parent.name == "tiprack_20_main" and spots[0].get_identifier() != f"A{column}":
            raise RuntimeError("Eight-channel pickup footprint overlaps resource 'eppendorf_LB'")
        await plain(pipetting, spots, nozzle)
    monkeypatch.setattr(Pipetting, "pick_up_tip", pick_up_tip)
    monkeypatch.setattr(load, "load_samples", one_strip_only(load.load_samples))
    Tips.load(tmp_path / "tips.json").used(10, "A1", "B1")

    async def go() -> dict:
        robot = Robot({"token": "t", "tips": str(tmp_path / "tips.json"), "home": ""})
        await robot.handle({"op": "go", "token": "t", "choices": vars(Choices(strips=2))}, {})
        return await until(robot, "failed", "ready")
    said = asyncio.run(go())
    assert said["state"] == "failed" and "footprint" not in said["text"] and "footprint" in said["details"] and said["slot"] == slot
    assert ("Put a new rack into slot 10." in said["text"]) == (slot == "10")
    assert Tips.load(tmp_path / "tips.json").gone(10) == ["A1", "B1"], "it was only tried"


def one_strip_only(plain):
    async def load_samples(work, step) -> None:
        if step.strip == 1:
            await plain(work, step)
    return load_samples


def test_the_3d_page_of_a_gel_run(tmp_path, monkeypatch):
    """Nobody opens it, so the robot begins by itself after a while. Its page has the title, the colours and the gel map of the page before."""
    monkeypatch.setattr(robot_module, "ALONE", 0.3)

    async def go() -> None:
        robot = Robot({"token": "t", "tips": str(tmp_path / "tips.json"), "home": "http://127.0.0.1:1/?key=x"})
        await robot.handle({"op": "go", "token": "t", "choices": vars(Choices(strips=2)), "theme": "dark"}, {})
        said = await until(robot, "running")
        lab = said["viewer"].split("/#")[0]

        def get(what: str):
            text = urllib.request.urlopen(f"{lab}/{what}", timeout=20).read().decode()
            return json.loads(text) if what.endswith(".json") else text
        page = await asyncio.to_thread(get, "")
        assert "<title>Gel run, simulated</title>" in page and 'class="gel-run" data-theme="dark"' in page
        assert (await asyncio.to_thread(get, "gelrun/plan.json"))["choices"]["strips"] == 2
        assert "export function gel(" in await asyncio.to_thread(get, "gelrun/draw.js")
        colours = dict((name, layers[0][1]) for name, layers in await asyncio.to_thread(get, "liquids/now.json"))
        assert colours["PCR_strip_1_A1"] == _hex(page_colours()["s1"]) != colours["PCR_strip_2_A1"], "as on the page"
        robot._show.clock.set_speed(200)
        while not (await until(robot, "running"))["gel"]["sure"]["ladders"]:
            await asyncio.sleep(0.05)
        said = await robot.handle({"op": "stop", "token": "t"}, {})
        assert said["state"] == "stopped" and said["viewer"] is None and said["gel"]["text"].startswith("In the gel: ")
    asyncio.run(go())


def test_racks_that_the_run_does_not_need_do_not_stand_there():
    assert not Gels().deck(Choices(buffer="in_samples")).has_resource("PCR_strip_LB") and Gels().deck(Choices()).has_resource("PCR_strip_LB")
    assert Gels().deck(Choices(strips=6)).slots[7] is None and Gels().deck(Choices(strips=7)).slots[7] is not None


@pytest.mark.skipif(sys.platform != "win32", reason="consoles and jobs of Windows")
@pytest.mark.parametrize("how", ["Ctrl-C", "killed"])
def test_when_the_program_ends_nothing_is_left(program, how):
    lab = program.start(strips=2, buffer="in_samples")
    program.ask("run/order", {"type": "speed", "value": 10}, url=lab)
    program.ask("run/order", {"type": "start"}, url=lab)
    end = time.monotonic() + LIMIT
    while not program.tips().gone(11):
        assert time.monotonic() < end
        time.sleep(0.05)
    if how == "Ctrl-C":
        subprocess.run([sys.executable, "-c", CTRL_C, str(program.process.pid)], check=True, timeout=20)
        assert program.process.wait(10) == 130 and "Stopped by Ctrl-C." in program.process.stdout.read()
    else:
        program.process.kill()
        program.process.wait(10)
    time.sleep(0.5)
    assert not is_there(lab) and program.tips().gone(11) == ["H12"], "the tip was written down when it was taken"


def test_a_second_start_shows_the_page_that_is_open(program, tmp_path):
    second = subprocess.run([sys.executable, "-m", "src.ot2"], cwd=ROOT, capture_output=True, text=True, timeout=30,
                            env={**os.environ, "CELL_LAB_NO_BROWSER": "1", "OT2_DESK_FOLDER": str(tmp_path)})
    assert second.returncode == 0 and f"{program.url}/?key={program.key}" in second.stdout and "runs already" in second.stdout
