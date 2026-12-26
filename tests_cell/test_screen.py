"""The server of the live page, with a made-up lab: what it sends, when it sends it, and who may ask."""

import asyncio
import copy
import http.client
import json
import logging
import subprocess
import types

import pytest
from websockets.asyncio.client import connect
from websockets.exceptions import InvalidStatus

from src.cell.net import RemoteError
from src.cell.rooms.room import Room
from src.cell.screen import server
from src.cell.screen.page import build
from src.cell.screen.server import News, PageServer, open_in_browser

LIMIT = 10      # real seconds; only a mistake ever needs this long


class FakeClock:
    def __init__(self, state: dict):
        self._state = state

    async def set_speed(self, speed):
        if not 1 <= speed <= 200:
            raise RemoteError(f"speed must be a number from 1 to 200, not {speed}")
        self._state["speed"] = speed

    async def pause(self):
        self._state.update(paused=True, rate=0)

    async def resume(self):
        self._state.update(paused=False, rate=1)


class FakeLab:
    """What the page server uses of a lab. `now` is what the lab would answer."""

    def __init__(self):
        self.now = {
            "time": 12.5, "speed": 20, "paused": True, "rate": 0, "room": "g", "alarms": [], "step": "P1: incubator to tecan",
            "arm": {"rail": 0.0, "z": 800.0, "shoulder": -36.0, "elbow": 186.0, "wrist": 210.0, "jaws": {"width": 91.5, "holds": None}},
            "plates": {"P1": {"place": "incubator", "certain": True, "minutes_outside": 1.2}},
            "machines": {"centrifuge": {"stand_in": False, "state": "ready", "last_messages": ["> status"], "door": "closed"}}}
        self.room = types.SimpleNamespace(version="g")
        self.clock = FakeClock(self.now)
        self.changed = []
        self.looks = 0
        self.broken = False

    async def state(self):
        self.looks += 1
        if self.broken:
            raise ConnectionError("the connection is closed")
        return copy.deepcopy(self.now)

    async def looked_at(self, times: int):
        until = self.looks + times
        while self.looks < until:
            await asyncio.sleep(0.005)

    def tell(self):
        for tell in self.changed:
            tell({"kind": "in_hand"})


@pytest.fixture
def lab():
    return FakeLab()


@pytest.fixture
async def page(lab):
    page = await PageServer.start(lab)
    yield page
    await asyncio.wait_for(page.close(), LIMIT)


def open_page(page, **options):
    return connect(page.url.replace("http", "ws") + "ws", **options)


async def hear(client) -> dict:
    return json.loads(await asyncio.wait_for(client.recv(), LIMIT))


async def hear_until(client, **wanted) -> dict:
    """Read messages until one has these values, and return that one."""
    while True:
        message = await hear(client)
        if wanted.items() <= message.items():
            return message


# ---------- what is sent ----------
async def test_a_new_page_gets_everything_that_the_lab_says_and_nothing_else(lab, page):
    async with open_page(page) as client:
        first = await hear(client)
    assert first.pop("type") == "state"
    assert (first.pop("run"), first.pop("message")) == ("waiting", "The lab is ready.")
    assert first == lab.now


async def test_then_only_what_changed_and_nothing_when_nothing_changes(lab, page):
    async with open_page(page) as client:
        await hear(client)
        await lab.looked_at(10)
        lab.now["step"] = "P2: incubator to tecan"
        assert await hear(client) == {"type": "change", "step": "P2: incubator to tecan"}     # nothing came before it


async def test_a_line_in_the_journal_brings_arm_and_plate_together_at_once(lab, page, monkeypatch):
    monkeypatch.setattr(server, "BEAT", 3600)           # so only the journal can be the reason
    async with open_page(page) as client:
        await hear(client)
        lab.now["arm"]["jaws"]["holds"] = "P1"
        lab.now["plates"]["P1"]["place"] = "arm"
        lab.tell()
        assert await hear(client) == {"type": "change", "arm": lab.now["arm"], "plates": lab.now["plates"]}


async def test_two_pages_see_the_same_also_the_one_that_comes_late(lab, page):
    async with open_page(page) as one:
        await hear(one)
        lab.now["step"] = "later"
        await hear_until(one, step="later")
        async with open_page(page) as two:
            assert (await hear(two))["step"] == "later"
            lab.now["alarms"] = ["Centrifuge: door"]
            assert await hear(one) == await hear(two) == {"type": "change", "alarms": ["Centrifuge: door"]}


# ---------- when it is sent ----------
def state(time=0.0, rate=20, minutes=0.0, **more) -> dict:
    return {"time": time, "rate": rate, "plates": {"P1": {"place": "tecan", "minutes_outside": minutes}}, **more}


def test_time_goes_out_four_times_a_second_or_when_the_page_would_guess_it_wrong():
    news = News()
    assert news.pick(state(), 0) == state()
    assert news.pick(state(time=2), 0.1) == {}                      # the page counts on by itself
    assert news.pick(state(time=5), 0.25) == {"time": 5}
    assert news.pick(state(time=6, rate=1), 0.3) == {"time": 6, "rate": 1}
    assert news.pick(state(time=6.1, rate=1), 0.4) == {}
    assert news.pick(state(time=900, rate=1), 0.41) == {"time": 900}    # a jump
    assert news.pick(state(time=900, rate=1), 9) == {}              # it stands still


def test_the_minutes_of_the_plates_go_out_when_a_full_minute_is_over():
    news = News()
    news.pick(state(minutes=1.2), 0)
    assert "plates" not in news.pick(state(time=6, minutes=1.9), 0.3)
    assert news.pick(state(time=12, minutes=2.1), 0.6)["plates"]["P1"]["minutes_outside"] == 2.1
    assert "plates" not in news.pick(state(time=72, minutes=3.1), 0.7)      # at speed 200: not more than 4 a second
    assert "plates" in news.pick(state(time=90, minutes=3.4), 0.9)


# ---------- pages that make trouble ----------
async def test_a_page_that_vanishes_disturbs_nobody(lab, page):
    async with open_page(page) as stays:
        await hear(stays)
        for _ in range(3):
            gone = await open_page(page)
            await hear(gone)
            gone.transport.abort()
        lab.now["step"] = "goes on"
        assert await hear_until(stays, step="goes on")
        await page.status("running")
        assert await hear_until(stays, run="running")


async def test_a_slow_page_holds_nobody_up_and_misses_only_old_positions(lab, page):
    ballast = "x" * 200_000                                          # fills the buffers of the network quickly
    async with open_page(page, max_queue=1, max_size=None) as slow, open_page(page, max_size=None) as quick:
        await hear(quick)
        for rail in range(1, 101):
            lab.now["arm"] = {**lab.now["arm"], "rail": rail, "ballast": ballast}
            lab.tell()
            assert (await hear(quick))["arm"]["rail"] == rail       # the quick page misses nothing
        seen = []
        while not seen or seen[-1] != 100:
            seen.append((await hear(slow))["arm"]["rail"])
        assert seen == sorted(seen) and len(seen) < 60


async def test_close_does_not_wait_for_a_page_that_is_stuck(lab):
    page = await PageServer.start(lab)
    async with open_page(page, max_queue=1, max_size=None) as stuck:
        for rail in range(100):
            lab.now["arm"] = {**lab.now["arm"], "rail": rail, "ballast": "x" * 200_000}
            lab.tell()
            await lab.looked_at(1)
        await asyncio.wait_for(page.close(), 6)
        stuck.transport.abort()
    assert lab.changed == []
    await asyncio.wait_for(page.close(), 1)


@pytest.mark.parametrize("text", [
    "not json", "[]", "null", '{"type": "fly"}', '{"type": ["speed"]}', '{"type": "speed"}', '{"type": "speed", "value": "20"}',
    '{"type": "speed", "value": true}', '{"type": "speed", "value": NaN}', '{"type": "speed", "value": 5000}', '{"type": "resume"}', b"\xff\x00"])
async def test_wrong_messages_are_noted_and_ignored(lab, page, text, caplog):
    before = copy.deepcopy(lab.now)
    async with open_page(page) as client:
        await hear(client)
        with caplog.at_level(logging.WARNING):
            await client.send(text)
            await client.send('{"type": "speed", "value": 5}')      # the same page is still heard
            assert await hear(client) == {"type": "change", "speed": 5}
    assert lab.now == {**before, "speed": 5}
    assert "ignored" in caplog.text


# ---------- what the player may do ----------
async def test_start_lets_the_run_go_on(lab, page):
    lab.now.update(paused=False, rate=1)
    waiting = asyncio.create_task(page.wait_for_start())
    async with open_page(page) as one, open_page(page) as two:
        await hear_until(one, paused=True)                           # the lab stands still until then
        await hear(two)
        assert not waiting.done()
        await two.send('{"type": "start"}')
        await one.send('{"type": "start"}')                          # both press it
        await asyncio.wait_for(waiting, LIMIT)
        for client in (one, two):
            assert (await hear_until(client, run="running"))["message"] == ""
        assert not lab.now["paused"]


async def test_everybody_sees_speed_and_pause(lab, page):
    await page.status("running")
    async with open_page(page) as one, open_page(page) as two:
        await hear(one), await hear(two)
        await one.send('{"type": "speed", "value": 60}')
        assert (await hear(one))["speed"] == (await hear(two))["speed"] == 60
        for kind in ("resume", "pause"):
            await two.send(json.dumps({"type": kind}))
            assert (await hear_until(one, paused=kind == "pause")).keys() >= {"rate"}
            await hear_until(two, paused=kind == "pause")


# ---------- the end of a run ----------
async def test_the_last_state_stays_when_the_lab_is_gone(lab, page):
    async with open_page(page) as client:
        await hear(client)
        lab.now["plates"]["P1"]["place"] = "tecan"
        await page.status("failed", "The arm does not answer.")
        assert (await hear(client))["plates"]["P1"]["place"] == "tecan"      # the last news of the lab are not lost
        lab.broken = True
        async with open_page(page) as late:
            last = await hear(late)
        assert (last["run"], last["message"], last["plates"]) == ("failed", "The arm does not answer.", lab.now["plates"])
        looks = lab.looks
        await client.send('{"type": "speed", "value": 5}')
        assert await (await client.ping()) >= 0
        assert lab.looks == looks and lab.now["speed"] == 20         # after the end nothing is asked and nothing changed


async def test_a_lab_that_does_not_answer_does_not_stop_the_page(lab, page):
    async with open_page(page) as client:
        await hear(client)
        lab.broken = True
        await lab.looked_at(2)
        await page.status("running", "still here")
        assert await hear(client) == {"type": "change", "run": "running", "message": "still here"}
        lab.broken, lab.now["step"] = False, "again"
        assert (await hear(client))["step"] == "again"


async def test_a_word_that_the_page_does_not_know_is_a_mistake_of_ours(page):
    with pytest.raises(ValueError, match="done"):
        await page.status("done")


# ---------- who may connect ----------
def ask(page, path="/", **headers):
    port = int(page.url.rstrip("/").rsplit(":", 1)[1])
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=LIMIT)
    connection.request("GET", path, headers=headers)
    answer = connection.getresponse()
    return answer.status, answer.read().decode(), answer.headers


async def test_the_page_is_served_with_its_room(page):
    status, text, headers = await asyncio.to_thread(ask, page)
    assert status == 200 and text == build.html(live={"room": "g", "ws": "/ws"})
    assert headers.get_all("Content-Type") == ["text/html; charset=utf-8"] and headers["Cache-Control"] == "no-store"
    assert (await asyncio.to_thread(ask, page, "/secret"))[0] == 404


async def test_requests_under_a_foreign_name_are_refused(page):
    assert page.url.startswith("http://127.0.0.1:")
    port = page.url.rstrip("/").rsplit(":", 1)[1]
    for host, status in {"evil.example": 403, f"evil.example:{port}": 403, "127.0.0.1:1": 403, f"localhost:{port}": 200}.items():
        assert (await asyncio.to_thread(ask, page, Host=host))[0] == status, host


async def test_other_web_pages_cannot_listen(page):
    for origin in ("http://evil.example", "null", "http://127.0.0.1:1"):
        with pytest.raises(InvalidStatus) as refused:
            await open_page(page, origin=origin)
        assert refused.value.response.status_code == 403
    async with open_page(page, origin=page.url.rstrip("/")) as client:
        assert (await hear(client))["type"] == "state"


# ---------- the browser, and the places of the picture ----------
def test_the_address_is_printed_and_handed_to_explorer(monkeypatch, capsys):
    started = []
    monkeypatch.delenv("CELL_LAB_NO_BROWSER", raising=False)
    monkeypatch.setattr(subprocess, "Popen", lambda command, **more: started.append(command))
    monkeypatch.setattr(server.sys, "platform", "win32")
    open_in_browser("http://127.0.0.1:5/#token=a")
    assert started[0].lower().endswith('explorer.exe" "http://127.0.0.1:5/#token=a"'), "with quotes: else a \"=\" confuses Explorer"
    assert "http://127.0.0.1:5/" in capsys.readouterr().out


def test_a_browser_that_cannot_be_opened_does_not_stop_the_run(monkeypatch, capsys):
    def fail(*_, **__):
        raise OSError("no")
    monkeypatch.delenv("CELL_LAB_NO_BROWSER", raising=False)
    monkeypatch.setattr(subprocess, "Popen", fail)
    monkeypatch.setattr(server.sys, "platform", "win32")
    open_in_browser("http://127.0.0.1:5/")
    assert "http://127.0.0.1:5/" in capsys.readouterr().out


INSIDE = {"incubator.slot1": "warm", "incubator.slot32": "warm", "incubator.shovel": "warm", "cold.slot1": "cold", "cold.shovel": "cold"}


@pytest.mark.parametrize("version", "gf")
def test_the_picture_knows_every_place_of_the_room(version):
    room, shown = Room.load(version), build.live_places(version)
    for name in {*room.places(), *map(room.canonical, room.places())}:
        assert name in shown, name
    for name, machine in INSIDE.items():
        assert shown[name.split(".")[0]]["machine"] == machine       # live_core.js: "X.slot3" is inside the machine of X
    for spot in map(room.spot, room.places()):
        point = shown[spot.name]["point"]
        seat = 12 if spot.name == "waste" else spot.seat            # the arm lets go above the bin, the plate falls to its bottom
        assert point == pytest.approx([spot.x, spot.y, seat], abs=0.5), spot.name      # the room files hold full mm


def test_the_players_browser_can_be_left_alone(monkeypatch, capsys):
    opened = []
    monkeypatch.setattr("src.cell.screen.server.subprocess.Popen", lambda *a, **k: opened.append(a))
    monkeypatch.setattr("src.cell.screen.server.webbrowser.open", lambda *a, **k: opened.append(a))
    for value, count in (("1", 0), ("0", 1), ("", 2)):
        monkeypatch.setenv("CELL_LAB_NO_BROWSER", value)
        open_in_browser("http://127.0.0.1:5/")
        assert len(opened) == count and "http://127.0.0.1:5/" in capsys.readouterr().out
