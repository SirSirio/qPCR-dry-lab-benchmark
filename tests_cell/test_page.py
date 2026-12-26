"""The 3D page: the tour in docs/ stays as it is, the live page knows the places of a run and needs no internet."""
import json
import math
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from websockets.asyncio.client import connect

from src.cell.screen.page import build
from tests_cell.fake_lab_server import FakeRun, FakeServer

SOURCES = Path(build.R) / "src"
PLACES = ["incubator", "cold", "centrifuge.bucket1", "centrifuge.bucket2", "robot.in", "robot.out", "camera_reader", "tecan", "sealer",
          "capper", "freezer", "stacker", "waste", "rescue", "turn.left", "turn.middle", "turn.right"]      # the table of plan 14


@pytest.fixture(scope="module")
def tour():
    return build.html()


@pytest.fixture(scope="module", params="gf")
def live(request):
    return build.html(live={"room": request.param, "ws": "/ws"})


def own_code(page: str) -> str:
    """The page without the drawing library three.js, which has network code of its own that nobody calls."""
    library = (SOURCES / "three.bundle.js").read_text(encoding="utf8").strip()
    assert library in page
    return page.replace(library, "")


def block(page: str, name: str) -> dict:
    return json.loads(re.search(rf'<script type="application/json" id="{name}">(.*?)</script>', page, re.S)[1])


# ---------- the tour ----------
def test_docs_page_is_the_build_of_these_sources(tour):
    assert Path(build.DOCS_PAGE).read_text(encoding="utf8") == tour


def test_tour_cannot_connect(tour):
    code = own_code(tour)
    assert "@@" not in code
    for word in ("WebSocket", "fetch(", "XMLHttpRequest", "EventSource", "live-data", "LiveCore", "labLive"):
        assert word not in code


def test_both_modes_show_the_same_lab_with_the_same_program(tour, live):
    assert block(live, "lab-data") == block(tour, "lab-data")
    for source in ("facts.js", "app.js", "shell.js", "three.bundle.js"):
        text = (SOURCES / source).read_text(encoding="utf8").strip()
        assert text in tour and text in live


# ---------- the live page ----------
def test_live_page_carries_its_settings(live):
    settings = block(live, "live-data")
    assert settings["ws"] == "/ws" and settings["room"] in "gf"
    assert re.search(r'name="version" value="(.)" checked', live)[1] == settings["room"]
    assert live.count("new WebSocket(") == 1 and "@@" not in own_code(live)


def test_live_page_loads_nothing_from_the_internet(live):
    code = own_code(live)
    assert not re.search(r"""(src|href|action)\s*=\s*["']?\s*(https?:)?//""", code)
    assert not re.search(r"@import|url\(|import\s*\(|importScripts|fetch\(|XMLHttpRequest|<link[^>]+stylesheet|<script[^>]+src", code)


@pytest.mark.parametrize("room", "gf")
def test_every_place_of_the_plan_has_a_station(room):
    layout, places = build.layout(room), build.live_places(room)
    stations = {s["station"]: s for s in layout["stations"]}
    boxes = {b["id"] for b in layout["boxes"]}
    facts = (SOURCES / "facts.js").read_text(encoding="utf8")
    parts = set(re.findall(r"id: '(\w+)'", facts)) | {"turnL", "turnM", "turnR"}
    assert list(sorted(places)) == sorted(PLACES)
    for name, place in places.items():
        assert place["machine"] in parts, name
        if "station" in place:
            assert place["point"][:2] == stations[place["station"]]["plate_centre"], name
        else:
            assert (room, name) == ("f", "camera_reader") and place["tray"] in boxes      # only the pipetting robot reaches it


def test_robot_spots():
    g, f = (build.live_places(r) for r in "gf")
    assert g["robot.in"]["station"].endswith("spot A") and g["robot.out"]["station"].endswith("spot B")
    assert f["robot.in"]["station"] == f["robot.out"]["station"] == "STARlet nest"


# ---------- the scripted server: it shows alarms, stand-ins and uncertain plates without a real run ----------
@pytest.mark.parametrize("room", "gf")
def test_scripted_arm_is_at_the_station_at_every_hand_over(room):
    run = FakeRun(room)
    run.order({"type": "start"})
    while run.state["run"] == "running":
        run.advance(0.05)
    layout = build.layout(room)
    l1, l2, tool = (layout["arm"][k] for k in ("L1", "L2", "tool"))
    seen = [m for m in run.moments if m[0] in ("taken", "placed")]
    assert [m[0] for m in seen] == ["taken", "placed", "taken", "placed"]
    for _, station, grip, arm in seen:
        place = next(s for s in layout["stations"] if s["station"] == station and s["grip"] == grip)
        a, b = math.radians(arm["shoulder"]), math.radians(arm["shoulder"] + arm["elbow"])
        c = b + math.radians(arm["wrist"])
        x = arm["rail"] + 1452 + l1 * math.cos(a) + l2 * math.cos(b) + tool * math.cos(c)
        y = layout["rail"]["y"] + l1 * math.sin(a) + l2 * math.sin(b) + tool * math.sin(c)
        assert (x, y, arm["z"] + 152.52 - 20) == pytest.approx((*place["plate_centre"], place["seat_height"]), abs=0.1)
        assert -1000 <= arm["rail"] <= 1000


@pytest.mark.asyncio
async def test_server_sends_everything_first_and_then_only_news():
    async with FakeServer("g", speed=20) as server:
        async with connect(f"ws://127.0.0.1:{server.port}/ws") as page:
            first = json.loads(await page.recv())
            assert first.pop("type") == "state"
            assert set(first) == {"room", "run", "message", "alarms", "time", "speed", "paused", "rate", "arm", "plates", "machines", "step"}
            assert first["run"] == "waiting"
            await page.send('{"type": "start"}')
            news = json.loads(await page.recv())
            assert news["type"] == "change" and news["run"] == "running" and "room" not in news


# ---------- the numbers of the live page, only where Node is installed ----------
CHECKS = """
const near = (a, b) => { if (Math.abs(a - b) > 1e-6) throw new Error(a + ' is not ' + b); };
const same = (a, b) => { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(JSON.stringify(a) + ' is not ' + JSON.stringify(b)); };
const { toPose, Track, LabClock, clockText, locate, placeText, isCertain, inHand, outside } = LiveCore, deg = Math.PI / 180;
{ const p = toPose({ rail: -100, z: 847.48, shoulder: -36, elbow: 186, wrist: -150, jaws: { width: 85.5, holds: null } });
  near(p.s, 1352); near(p.z, 1000); near(p.j2, -36 * deg); near(p.j3, 186 * deg); near(p.yaw, 0); near(p.jaw, 85.5); }
{ const t = new Track(200), A = {}, B = {};                       // stands still for a second, then a report 100 mm further
  t.push(0, { s: 0 }, A); t.push(1000, { s: 100 }, B);
  near(t.at(1000).pose.s, 0); near(t.at(1100).pose.s, 50); near(t.at(1200).pose.s, 100); near(t.at(9000).pose.s, 100);
  const d = new Track(200); d.push(0, {}, A, 'closed'); d.push(100, {}, A, 'open');
  same([d.at(299).door, d.at(300).door], ['closed', 'open']);                                          // the door keeps time with the arm
  if (t.at(1199).plates !== A || t.at(1200).plates !== B || t.at(1200).moving) throw new Error('plates change with the arm');
  for (let i = 0; i < 5000; i++) t.push(2000 + i * 50, { s: i }, B); if (t.reports.length > 10) throw new Error('old reports stay'); }
{ const c = new LabClock(200); near(c.read(0), 0); c.set(0, 100, 20); near(c.read(0), 100); near(c.read(1200), 120);       // 0.2 s behind, like the picture
  c.set(1200, 122, 1); near(c.read(1300), 122); near(c.read(1400), 122); near(c.read(2400), 123);              // slower now: it was never ahead
  c.set(2400, 900, 1); near(c.read(2500), 123.1); near(c.read(2600), 900); near(c.read(2800), 900.2);          // a jump
  c.set(2800, 900.4, 0); near(c.read(3000), 900.4); near(c.read(9000), 900.4);                                 // a pause
  c.set(9000, 900.4, 20); c.stop(9500); near(c.read(9100), 900.4); near(c.read(99000), 900.4);                 // the connection is lost
  let last = 0; for (let t = 0; t < 400; t++) { c.set(1e5 + t * 50, 1000 + t * 0.7, t % 3 ? 1 : 200); for (const u of [0, 25]) { const x = c.read(1e5 + t * 50 + u); if (x < last) throw new Error('backwards'); last = x; } }
  if (c.reports.length > 10) throw new Error('old times stay'); c.restart(); c.set(0, 5, 0); near(c.read(0), 5); same(clockText(3661.9), '1:01:01'); }
for (const room of ['g', 'f']) { const P = PLACES[room];
  same(placeText('incubator.slot12', P), 'Incubator, slot 12'); same(placeText('cold.slot1', P), 'Cold store, slot 1'); same(locate('incubator.slot12', P).at, 'inside');
  same(placeText('uncertain: arm or centrifuge.bucket1', P), 'in the gripper or Centrifuge, bucket 1'); same(locate('gone', P).at, 'gone'); same(locate('moon', P).at, 'unknown');
  same(locate('robot.deck', P).machine, 'starlet'); for (const n in P) same(locate(n, P).at, 'spot'); }
same([isCertain({ place: 'arm', certain: true }), isCertain({ place: 'arm', certain: false }), isCertain({ place: 'uncertain: a or b', certain: true })], [true, false, false]);
{ const plates = { P1: { place: 'incubator', certain: true } }; same(inHand(plates, 'P1').P1.place, 'arm'); if (inHand(plates, null) !== plates) throw new Error('nothing held'); }
same(outside(12.4), { minutes: '12 min', left: '17 min', late: false }); same(outside(33.5), { minutes: '33 min', left: '4 min late', late: true }); same(outside(null).left, '–');
"""


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
def test_numbers_of_the_live_page():
    places = json.dumps({room: build.live_places(room) for room in "gf"})
    program = (SOURCES / "live_core.js").read_text(encoding="utf8") + f"const PLACES = {places};\n" + CHECKS
    done = subprocess.run([shutil.which("node"), "-"], input=program, text=True, encoding="utf8", capture_output=True, timeout=20)
    assert done.returncode == 0, done.stderr
