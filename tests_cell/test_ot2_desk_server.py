"""The page that prepares a gel run asks for the plan, new racks, Start and Stop (src/ot2/desk). Here with a robot of paper: no process, no 3D lab."""

import http.client
import json
import threading
import time

import pytest

from src.ot2.desk.desk import Desk
from src.ot2.desk.loaded import in_words, ranges
from src.ot2.desk.runs import Gone
from src.ot2.desk.web import Web
from src.ot2.gels.tips import Tips


class Paper:
    """In the place of a RobotProcess: it says what the test tells it to say."""

    def __init__(self, name: str):
        self.name, self.log, self.is_old, self.ended, self.asked = name, "a log", False, False, []
        self.says = {"state": "none", "text": "", "viewer": None, "step": 0, "seconds_left": None, "gel": None, "done": 0,
                     "unsure": None, "remarks": [], "details": None, "slot": None}

    def ask(self, op: str, **more) -> dict:
        if self.ended:
            raise Gone("ended")
        if op == "go":
            self.now("starting", "It tries the run out.")
        if op == "stop":
            self.now("stopped", "The run was stopped.", viewer=None)
        self.asked.append((op, more))                       # last: who waits for it must not come in between
        return dict(self.says)

    def now(self, state: str, text: str = "", **more) -> None:
        self.says = {**self.says, "state": state, "text": text, **more}

    def end(self) -> None:
        self.ended = True


class Page:
    """What a browser does."""

    def __init__(self, web: Web):
        self.web, self.cookie = web, ""

    def ask(self, method: str, path: str, order=None, **headers) -> tuple[int, dict | str]:
        line = http.client.HTTPConnection("127.0.0.1", self.web.port, timeout=10)
        sent = {"Cookie": self.cookie, **({"Origin": f"http://127.0.0.1:{self.web.port}"} if method == "POST" else {}), **headers}
        line.request(method, path, None if order is None else json.dumps(order), sent)
        answer = line.getresponse()
        body, self.headers = answer.read().decode(), answer.headers
        line.close()
        return answer.status, json.loads(body) if "json" in answer.headers["Content-Type"] else body

    def open(self) -> str:
        status, page = self.ask("GET", f"/?key={self.web.key}")
        assert status == 200
        self.cookie = self.headers["Set-Cookie"].split(";")[0]
        return page

    def get(self, path: str):
        return self.ask("GET", path)

    def post(self, path: str, **order):
        return self.ask("POST", path, order)

    def until(self, state: str) -> dict:
        end = time.monotonic() + 5
        while (run := self.get("/run.json")[1])["state"] != state:
            assert time.monotonic() < end, run
            time.sleep(0.02)
        return run


@pytest.fixture
def desk(tmp_path):
    robots, said = [], []

    def make(name: str) -> Paper:
        robots.append(Paper(name))
        return robots[-1]
    one = Desk(tmp_path, make, said.append)
    one.robots, one.said = robots, said
    yield one
    one.close()


@pytest.fixture
def page(desk, tmp_path):
    (tmp_path / "page").mkdir()
    (tmp_path / "page" / "index.html").write_text("<h1>Prepare</h1>", encoding="utf-8")
    (tmp_path / "page" / "draw.js").write_text("draw()", encoding="utf-8")
    web = Web(tmp_path / "page")
    web.serve(desk)
    one = Page(web)
    one.open()
    yield one
    web.close()


def going(desk, page):
    """A run that goes on. The paper robot that does it."""
    assert page.post("/start", strips=2)[0] == 200
    end = time.monotonic() + 5
    while not (busy := [robot for robot in desk.robots if ("go" in dict(robot.asked)) and not robot.ended]):
        assert time.monotonic() < end
        time.sleep(0.01)
    busy[0].now("running", "Load ladder 1", viewer="http://there", step=2, seconds_left=100)
    page.until("running")
    return busy[0]


# ---- who may ask

def test_the_page_and_its_files(page):
    assert page.open() == "<h1>Prepare</h1>" and "HttpOnly" in page.headers["Set-Cookie"] and "SameSite=Strict" in page.headers["Set-Cookie"]
    assert page.get("/page/draw.js") == (200, "draw()") and page.headers["Content-Type"].startswith("text/javascript")
    assert [page.get(path)[0] for path in ("/page/../desk.json", "/page/%2e%2e/tips.json", "/page/nothing.js", "/other")] == [404] * 4


def test_only_the_page_of_this_program_may_ask(page):
    stranger = Page(page.web)
    assert stranger.get("/plan") == (403, "This page needs its whole address, with the key at its end, as it stands in the terminal.")
    assert stranger.get("/?key=wrong")[0] == 403 and stranger.post("/start")[0] == 403
    assert page.ask("GET", "/plan", Host="evil.example")[0] == 403
    assert page.ask("POST", "/start", {}, Origin="http://127.0.0.1:1")[0] == 403, "another program of this computer has another port"
    assert page.get("/run.json")[1]["state"] == "none"


# ---- the plan

def test_the_plan_is_that_of_the_protocol(page):
    status, plan = page.get("/plan?strips=7&in_tube=20&to_load=8&buffer=in_samples&ladders=ladder_1,none,ladder_2,none")
    assert status == 200 and plan["ready"] and plan["choices"]["strips"] == 7 and plan["volumes"]["buffer_per_tube"] == 0
    assert [one["ladder"] for one in plan["ladders"] if one["at"] == "end"] == ["ladder_1", None, "ladder_2", None]
    status, plan = page.get("/plan?strips=3&ladders_start=none,ladder_2,none,none")
    assert status == 200 and [one["ladder"] for one in plan["ladders"] if one["at"] == "start"] == [None, "ladder_2"]
    assert plan["title"] == "23 samples on one gel" and plan["wells"][24]["ladder"] == "ladder_2"
    assert page.get("/plan")[1]["choices"] == plan["choices"], "without choices: the last ones"
    status, plan = page.get("/plan?strips=1")
    assert status == 200 and not plan["ready"] and plan["messages"][0]["field"] == "strips"
    assert page.get("/plan?colour=red")[0] == 400 and "colour" in page.get("/plan?colour=red")[1]["error"]


def test_a_new_rack_and_back(desk, page):
    Tips.load(desk.tips_file).used(10, "A1", "H12")
    assert page.get("/plan")[1]["tips"]["10"]["used"] == ["A1", "H12"]
    assert page.post("/new_rack", slot="10")[1]["tips"]["10"]["used"] == [] == Tips.load(desk.tips_file).gone(10)
    assert page.post("/old_rack", slot="10")[1]["tips"]["10"]["used"] == ["A1", "H12"] == Tips.load(desk.tips_file).gone(10)
    assert page.post("/old_rack", slot="10")[0] == 409 and page.post("/new_rack", slot="3")[0] == 400


def test_a_broken_memory_of_the_tips_can_be_repaired_from_the_page(desk, page):
    desk.tips_file.write_text("no", encoding="utf-8")
    status, told = page.get("/plan")
    assert status == 400 and told["field"] == "tips"
    status, plan = page.post("/new_rack", slot="10")
    assert status == 200 and plan["tips"]["10"]["used"] == [] and len(plan["tips"]["11"]["used"]) == 96, "nobody knows what is left in the other one"
    assert page.post("/new_rack", slot="11")[1]["tips"]["11"]["used"] == []


# ---- the run

def test_start_goes_on_to_the_robot_and_back(desk, page):
    choices = {"strips": 3, "in_tube": 10, "to_load": 6, "buffer": "mix", "ladders": {"1-1": "none", "1-2": "ladder_2"},
               "ladders_start": {"1-1": "ladder_1"}}
    status, told = page.post("/start", choices=choices, theme="dark")
    assert status == 200 and told["ok"] and told["run"]["state"] == "starting"
    run, robot = page.until("starting"), desk.robots[0]
    assert run["starts_in"] >= 1 and run["ended"] is None and run["plan"]["choices"]["ladders"]["1-2"] == "ladder_2"
    assert run["of"] == len(page.get("/plan")[1]["steps"]) and run["viewer"] is None
    end = time.monotonic() + 5
    while "go" not in dict(robot.asked):
        assert time.monotonic() < end
        time.sleep(0.01)
    assert dict(robot.asked)["go"]["choices"]["ladders"]["1-2"] == "ladder_2" and dict(robot.asked)["go"]["theme"] == "dark"
    assert dict(robot.asked)["go"]["choices"]["ladders_start"]["1-1"] == "ladder_1"
    robot.now("ready", "The 3D lab is open.", viewer="http://there", seconds_left=200)
    assert page.until("ready")["viewer"] == "http://there"
    robot.now("running", "Load strip 1", step=2)
    assert page.until("running")["step"] == 2
    assert page.post("/start", strips=2) == (409, {"error": "A run goes on already.", "field": None})
    assert page.post("/new_rack", slot="10")[0] == 409, "the robot takes its tips from it"
    robot.now("finished", "Done. The gels are loaded.", step=4, remarks=["A well runs over."])
    run = page.until("finished")
    assert run["remarks"] == ["A well runs over."] and run["start_again"].startswith('& "') and run["start_again"].endswith('gel.cmd"')
    assert run["viewer"] == "http://there" and not robot.ended, "one can still look at the gels"
    assert page.get("/plan?strips=5")[1]["choices"]["strips"] == 5 and page.get("/run.json")[1]["plan"]["choices"]["strips"] == 3, "for the gel map"
    assert run["ended"].startswith("20")
    assert page.post("/start", strips=2)[0] == 200
    end = time.monotonic() + 5
    while not robot.ended or not [one for one in desk.robots[1:] if "go" in dict(one.asked)]:
        assert time.monotonic() < end, "the old picture goes when the next run begins, and that has a robot of its own"
        time.sleep(0.01)
    assert desk.said[0] == "A run begins: 3 strips." and "Done. The gels are loaded." in desk.said


def test_start_says_what_must_be_changed_first(desk, page):
    status, told = page.post("/start", strips=6, to_load=50)
    assert status == 409 and told["field"] == "to_load" and "19" in told["error"]
    Tips.load(desk.tips_file).used(10, *(f"{row}{n}" for row in "ABCDEFGH" for n in range(1, 12)))
    status, told = page.post("/start", strips=6)
    assert status == 409 and told["field"] == "tips" and page.get("/run.json")[1]["state"] == "none"


def test_what_the_trial_run_finds_is_said_and_nothing_starts(desk, page):
    robot = going(desk, page)
    robot.now("failed", "The robot cannot do this run.", viewer=None, details="KeyError: 'x'", slot="10")
    run = page.until("failed")
    assert (run["text"], run["viewer"], run["details"], run["slot"]) == ("The robot cannot do this run.", None, "KeyError: 'x'", "10")
    going(desk, page)


def test_stop_and_a_robot_that_dies(desk, page):
    robot = going(desk, page)
    status, run = page.post("/stop")
    assert status == 200 and (run["state"], run["viewer"], run["text"]) == ("stopped", None, "The run was stopped.")
    assert run["plan"]["choices"]["strips"] == 2 and run["ended"], "for the picture of what is loaded"
    robot = going(desk, page)
    robot.ended = True
    run = page.until("failed")
    assert "ended by itself" in run["text"] and "count as used" in run["text"] and run["viewer"] is None
    going(desk, page)


def test_an_old_answer_does_not_come_after_a_newer_one(desk, page):
    """The page asks how it goes, and just then the run is stopped from another page."""
    robot = going(desk, page)
    plain, slow = robot.ask, threading.Event()

    def ask(op: str, **more) -> dict:
        said = plain(op, **more)
        if op == "how" and not slow.is_set():
            slow.set()
            time.sleep(0.3)
        return said
    robot.ask = ask
    assert slow.wait(5)
    assert page.post("/stop")[1]["state"] == "stopped"
    time.sleep(0.5)
    assert page.get("/run.json")[1]["state"] == "stopped", "it would run for ever"


def test_a_new_start_at_once_gets_a_robot_of_its_own(desk, page):
    """The page sees the end of a run before the program has looked after the next robot."""
    for _ in range(12):
        robot = going(desk, page)
        robot.now("finished", "Done.")
        page.until("finished")
        assert [op for op, _ in robot.asked].count("go") == 1
    assert len([robot for robot in desk.robots if not robot.ended]) <= 2, "the last one with its picture, and the next one"


def test_a_robot_that_knows_old_files_is_not_used(desk, page):
    end = time.monotonic() + 5
    while not desk.robots:
        assert time.monotonic() < end
        time.sleep(0.01)
    desk.robots[0].is_old = True
    going(desk, page)
    assert desk.robots[0].ended and "go" not in dict(desk.robots[0].asked) and "go" in dict(desk.robots[1].asked)


def test_the_last_choices_are_remembered(desk, page, tmp_path):
    going(desk, page)
    again = Desk(tmp_path, Paper)
    assert again.plan()["choices"]["strips"] == 2
    again.close()
    (tmp_path / "last.json").write_text(json.dumps({"strips": 7, "in_tube": 12.0, "to_load": 6.0, "buffer": "mix", "ladders": {"1-1": "none"}}))
    again = Desk(tmp_path, Paper)
    chosen = again.plan()["choices"]
    assert chosen["strips"] == 7 and chosen["ladders"]["1-1"] == "none", "a file from before there were ladders at the left"
    assert set(chosen["ladders_start"].values()) == {"none"}
    again.plan({"strips": "3", "ladders_start": "ladder_1,ladder_2"})
    again._write_last()
    again.close()
    again = Desk(tmp_path, Paper)
    assert again.plan()["choices"]["ladders_start"] == {"1-1": "ladder_1", "1-2": "ladder_2", "2-1": "none", "2-2": "none"}
    again.close()
    (tmp_path / "last.json").write_text('{"strips": "x", "other": 1}', encoding="utf-8")
    again = Desk(tmp_path, Paper)
    assert again.plan()["choices"]["strips"] == 6, "a file that nobody can read is no reason to stop"
    again.close()


def test_what_the_page_shows_is_tried_out_ahead(desk, page):
    page.get("/plan?strips=4")
    end = time.monotonic() + 5
    while not [more for op, more in desk.robots[0].asked if op == "try" and more["choices"]["strips"] == 4]:
        assert time.monotonic() < end, "so Start need not wait for it"
        time.sleep(0.02)
    tried = len(desk.robots[0].asked)
    page.get("/plan?strips=1")
    time.sleep(0.8)
    assert len(desk.robots[0].asked) == tried, "nothing is tried again, and nothing that cannot run"


def test_after_a_new_start_the_old_page_finds_the_program_again(desk, tmp_path):
    first = Web(tmp_path)
    first.serve(desk)
    other = Web(tmp_path, before=first.url)
    assert other.port != first.port and other.key == first.key, "the port is taken, and never shared"
    other.close()
    first.close()
    again = Web(tmp_path, before=first.url)
    assert again.url == first.url
    again.close()
    odd = Web(tmp_path, before="http://127.0.0.1:80/?key=short")
    assert odd.key != "short"
    odd.close()


def test_a_file_that_is_held_by_another_program_changes_nothing(desk, page, monkeypatch):
    Tips.load(desk.tips_file).used(10, "A1")

    def held(self, slot):
        raise PermissionError("in use")
    monkeypatch.setattr(Tips, "new_rack", held)
    status, told = page.post("/new_rack", slot="10")
    assert status == 409 and told["field"] == "tips" and "Nothing has changed" in told["error"]
    assert page.post("/old_rack", slot="10")[0] == 409, "there is nothing to take back"


def test_what_is_in_the_gel_in_words():
    assert ranges(list(range(1, 17))) == "1 to 16" and ranges([5]) == "5" and ranges([17, 19, 21, 23]) == "17 to 23, only odd numbers"
    assert ranges([*range(1, 18), 19, 21, 23]) == "1 to 16 and 17 to 23, only odd numbers"
    assert ranges([18, 20, 22, 24, 49, 50]) == "18 to 24, only even numbers and 49 to 50"
    strip = {"wells": [[1, 1, n] for n in range(1, 17)], "ladders": [[1, 1], [1, 2]], "ladders_start": []}
    half = {"wells": [[1, 1, n] for n in (17, 19, 21, 23)], "ladders": [], "ladders_start": []}
    assert in_words(strip, half, 2) == "In the gel: all ladders and samples 1 to 16. Not sure: samples 17 to 23, only odd numbers."
    nothing = {"wells": [], "ladders": [], "ladders_start": []}
    assert in_words(nothing, nothing | {"ladders": [[1, 2]]}, 2) == "Not sure: the ladder of gel 1, line 2."
    assert in_words(nothing | {"ladders_start": [[1, 1], [1, 2]]}, nothing, 0) == (
        "In the gel: the ladder in the first well of gel 1, line 1 and of gel 1, line 2.")
    assert in_words(nothing, nothing, 2) == ""
