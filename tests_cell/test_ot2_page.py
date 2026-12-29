"""The page that prepares a gel run (src/ot2/desk/page), in a real headless Chrome, with the real plan and a pretended run (ot2_page_server.py)."""

import asyncio
import base64
import json
import re
import threading

import pytest

from src.plr_models.common.check import _Chrome, find_chrome
from tests_cell.ot2_page_server import PAGE, Desk, serve

pytestmark = pytest.mark.skipif(not find_chrome(), reason="Chrome is not here")
OWNER = (1536, 700)          # the owner's screen, 1920x1080 at 125 %, in a full-size Chrome
READY = "document.body?.dataset.view !== 'loading' && !!document.querySelector('#picture .gel')"


class Browser:
    """One Chrome for all tests, in a thread with a loop of its own."""

    def __init__(self):
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        self.chrome = _Chrome(1600, 1000)
        self.do(self.chrome.__aenter__())
        self.do(self.chrome.call("Emulation.setFocusEmulationEnabled", {"enabled": True}))

    def do(self, work):
        return asyncio.run_coroutine_threadsafe(work, self.loop).result(90)

    def ask(self, script: str):
        return self.do(self.chrome.ask(script))

    def until(self, script: str, limit: float = 8):
        return self.do(self.chrome.until(f"!!({script})", limit))       # an element itself does not come over the line

    def size(self, width: int, height: int, scale: float = 1) -> None:
        self.do(self.chrome.call("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": scale, "mobile": False}))

    def open(self, server, ready: str = READY) -> None:
        self.do(self.chrome.call("Page.navigate", {"url": f"http://127.0.0.1:{server.server_port}/"}))
        self.until(ready)

    def click(self, what: str) -> None:
        self.ask(f"document.querySelector({what!r}).click()")

    def key(self, key: str, code: int) -> None:
        for kind in ("rawKeyDown", "keyUp"):
            self.do(self.chrome.call("Input.dispatchKeyEvent", {"type": kind, "key": key, "code": key, "windowsVirtualKeyCode": code}))

    def write(self, field: str, text: str) -> None:
        self.ask(f"(() => {{ const e = document.getElementById({field!r}); e.value = {text!r}; e.dispatchEvent(new Event('input', {{ bubbles: true }})); }})()")

    def filled(self, more: str = "") -> list[int]:
        return sorted(self.ask(f"[...document.querySelectorAll('#picture .well.there{more}')].map((e) => +e.dataset.sample)"))


@pytest.fixture(scope="module")
def browser():
    one = Browser()
    yield one
    one.do(one.chrome.__aexit__())
    one.loop.call_soon_threadsafe(one.loop.stop)


@pytest.fixture
def desk():
    desk = Desk()
    desk.server = serve(desk)
    yield desk
    desk.server.shutdown()
    desk.server.server_close()


@pytest.fixture
def page(browser, desk):
    browser.size(*OWNER)
    browser.open(desk.server)
    browser.ask("sessionStorage.clear(); localStorage.clear()")
    browser.open(desk.server)
    return browser


def test_nothing_comes_from_the_net_and_the_words_are_plain():
    for file in PAGE.iterdir():
        text = file.read_text(encoding="utf-8")
        assert not re.findall(r"(?:https?:)?//(?!www\.w3\.org)[a-z0-9-]+\.[a-z]{2,}", text), file.name
        assert not re.search("[\u2013\u2014]", text), file.name


@pytest.mark.parametrize("strips, wells", [(2, range(1, 17)), (3, [*range(1, 17), *range(17, 32, 2)]), (6, range(1, 49)), (12, range(1, 97))])
def test_the_gel_shows_the_samples_of_the_plan(page, desk, strips, wells):
    desk.choices["strips"] = str(strips)
    page.open(desk.server)
    assert page.filled() == list(wells)
    assert page.ask("[...document.querySelectorAll('#picture .tube')].filter((e) => e.dataset.sample && e.closest('.there')).length") == 8 * strips
    assert ("stands alone" in page.ask("document.getElementById('line').textContent")) == (strips % 2 == 1)
    assert page.ask("document.getElementById('title').textContent") == f"{8 * strips} samples on {'one gel' if strips < 7 else 'two gels'}"


def test_every_well_stands_where_the_plan_says(page, desk):
    """From the front to the back in the order of the numbers, line 2 to the right of line 1."""
    places = page.ask("[...document.querySelectorAll('#picture .well')].map((e) => { const b = e.querySelector('.dye').getBoundingClientRect(); return [+e.dataset.sample, b.x, b.y]; })")
    for number, x, y in places:
        first = places[0] if number <= 24 else places[24]
        assert abs(x - first[1]) < 0.5
        assert y == pytest.approx(first[2] - ((number - 1) % 24) * (places[0][2] - places[1][2]), abs=0.6)
    assert places[24][1] > places[0][1] + 100


def test_the_parts_are_drawn_where_they_are_measured(page):
    spec = json.loads((PAGE.parents[2] / "plr_models" / "gel_parts" / "spec.json").read_text(encoding="utf-8"))
    said = {one["what"]: one["value"] for one in (spec if isinstance(spec, list) else next(v for v in spec.values() if isinstance(v, list)))}
    ask = lambda words: page.ask(f"import('/page/draw.js').then((d) => {words})")
    left, right = said["rack holes, front one of each strip"]
    assert ask("[d.RACK.left, d.RACK.right]") == [left, right]
    x, (buffer, ladder_1, ladder_2) = said["buffer rack tubes, x"], said["buffer rack tubes, from the back"]
    assert ask("['buffer', 'ladder_1', 'ladder_2'].map(d.bigTubeAt)") == [[x, buffer], [x, ladder_1], [x, ladder_2]]
    gel = [a + b for a, b in zip(said["gel tray in the stand"][:2], said["gel in the tray"][:2])]
    first = [gel[0] + said["combs in the gel, x"][0], gel[1] + said["front tooth of the comb in the gel"]]
    assert ask("d.wellAt(1, 1)") == pytest.approx(first, abs=0.05)
    assert ask("d.ladderAt(2)") == pytest.approx([gel[0] + said["combs in the gel, x"][1], first[1] + 23 * 4.5 + said["ladder tooth behind the last one"]], abs=0.05)


def test_strips_are_chosen_by_button_and_the_deck_follows(page):
    page.click("[data-field=strips] [data-by='1']")
    page.until("document.body.dataset.gels === '2'")
    assert page.filled() == [*range(1, 49), *range(49, 64, 2)]
    assert "Gel 2" in page.ask("document.getElementById('things').textContent")
    for _ in range(12):
        page.click("[data-field=strips] [data-by='-1']")
    page.until("document.querySelectorAll('#picture .well.there').length === 16")
    assert page.ask("document.getElementById('strips').textContent") == "2"


def test_a_wrong_number_is_said_at_its_field_and_stops(page):
    page.write("to_load", "14")
    page.until("document.querySelector('#says-to_load .says-stop')")
    box, column = page.ask("(() => { const b = document.querySelector('#says-to_load .says-stop').getBoundingClientRect(), c = document.getElementById('go').getBoundingClientRect(); return [b.bottom, c.top]; })()")
    assert box <= column
    assert page.ask("document.getElementById('start').disabled") and page.ask("document.getElementById('to_load').getAttribute('aria-invalid')") == "true"
    page.write("to_load", "abc")
    page.until("document.querySelector('#says-to_load').textContent.includes('number')")
    page.write("to_load", "6,5")
    page.until("!document.querySelector('#says-to_load .says-stop') && !document.getElementById('start').disabled")


def test_the_ladder_is_chosen_at_its_well_with_the_keyboard(page, desk):
    page.ask("document.querySelector('[name=\"ladder-1-2\"]:checked').focus()")
    page.key("ArrowRight", 39)
    page.until("!!document.querySelector('[data-ladder=\"1-2\"].ladder_2')")
    assert desk.choices["ladders"] == "ladder_1,ladder_2,ladder_1,ladder_1"
    assert page.ask("document.activeElement.name + document.activeElement.value") == "ladder-1-2ladder_2"
    assert page.ask("document.querySelectorAll('[name=ladder]:checked').length") == 0       # the lines differ


def test_a_ladder_at_the_left_end_takes_the_place_of_the_first_sample(page, desk):
    assert page.ask("[...document.querySelectorAll('.at-well.first label')].map((e) => e.textContent).join()") == "sample,L1,L2,sample,L1,L2"
    page.click("[name=ladder-1-2-start][value=ladder_2]")
    page.until("document.getElementById('title').textContent === '47 samples on one gel'")
    assert desk.choices["ladders_start"] == "none,ladder_2,none,none"
    assert page.filled() == [n for n in range(1, 49) if n != 25]
    assert page.ask("document.querySelector('[data-ladder=\"1-2-start\"]').classList.contains('ladder_2')")
    assert page.ask("[...document.querySelectorAll('#picture .not-used')].map((e) => e.dataset.sample).join()") == "25"
    assert "Tube 25 is not used" in page.ask("document.getElementById('picture').textContent") and "tube 25 is not used" in page.ask("document.getElementById('things').textContent")
    page.click("[name=ladder_start][value=ladder_1]")                    # all left ends at once
    page.until("document.getElementById('title').textContent === '46 samples on one gel'")
    page.click(".map")
    words = page.ask("document.getElementById('sheets').textContent")
    assert "Ladder 1 in place of sample 1" in words and "Ladder 1 in place of sample 25" in words


def test_the_small_gel_keeps_what_the_map_in_the_3d_page_looks_for(page, desk):
    desk.choices["ladders_start"] = "ladder_1,none,none,none"
    page.open(desk.server)                          # the deck map draws it small, too
    assert page.ask("document.querySelectorAll('#deck-map .well[data-sample]').length") == 48
    assert page.ask("document.querySelector('#deck-map .well[data-sample=\"1\"]').classList.contains('ladder_1')")
    assert page.ask("[...document.querySelectorAll('#deck-map .ladder-well')].map((e) => e.dataset.ladder).join()") == "1-1,1-2"


def test_the_ladder_at_a_left_end_comes_after_its_strip_straight_from_its_tube(page, desk):
    desk.choices["ladders_start"] = "ladder_1,ladder_2,none,none"
    page.open(desk.server)
    tips, places = [], {}
    for step in desk.plan({})["steps"]:
        page.click("#step")
        tips.append(page.ask("document.querySelectorAll('#pipette .tip-end').length"))
        places[step["n"]] = page.ask("document.querySelector('#pipette').getBoundingClientRect().toJSON()")
        loaded = page.ask("[...document.querySelectorAll('#picture .ladder-well.in')].map((e) => e.dataset.ladder)")
        assert ("1-1-start" in loaded) == (len(tips) > 4) and ("1-2-start" in loaded) == (len(tips) > 9), step["short"]
        if step["at"] == "start":                                           # its one tip stands over the first well
            key = "-".join(map(str, step["line_of_ladder"])) + "-start"
            well = page.ask(f"document.querySelector('[data-ladder=\"{key}\"] .dye').getBoundingClientRect().toJSON()")
            tip = page.ask("document.querySelector('#pipette .tip-end').getBoundingClientRect().toJSON()")
            assert tip["left"] < well["right"] and tip["right"] > well["left"] and tip["top"] < well["bottom"] and tip["bottom"] > well["top"]
    assert tips == [1, 1, 1, 7, 1, 8, 4, 4, 3, 1, 4, 8, 8]                  # 7 and 3 tips leave the first well free, then one tip with the ladder
    assert page.filled(".in") == [n for n in range(1, 49) if n not in (1, 25)]
    assert page.ask("document.querySelectorAll('#picture .ladder-well.in').length") == 4


def test_the_racks_show_the_tips_of_the_left_ladders_in_slot_10(page, desk):
    desk.choices["ladders_start"] = "ladder_1,ladder_2,none,none"
    page.open(desk.server)
    count = "document.querySelectorAll('#deck-map [data-thing=\"tips_{}\"] .tip.now').length"
    assert page.ask(count.format(10)) == 48 and page.ask(count.format(11)) == 3     # whole columns; slot 11 only for the buffer and the right ends


def test_a_ladder_in_place_of_a_sample_and_its_step_belong_together(page, desk):
    desk.choices["ladders_start"] = "none,ladder_2,none,none"
    page.open(desk.server)
    over = "document.querySelector({!r}).dispatchEvent(new PointerEvent('pointerover', {{ bubbles: true }}))"
    hot = "[...document.querySelectorAll('#list .hot')].map((e) => +e.dataset.i + 1).join() + ' ' + [...document.querySelectorAll('#picture .ladder-well.hot')].map((e) => e.dataset.ladder).join()"
    n = next(step["n"] for step in desk.plan({})["steps"] if step["at"] == "start")
    for what in ('[data-ladder="1-2-start"] .hand', f'#list [data-i="{n - 1}"] span', '#picture .not-used .rim'):
        page.ask(over.format(what))
        assert page.ask(hot) == f"{n} 1-2-start", what
        assert page.ask("document.getElementById('line').textContent") == "Ladder 2 goes straight into well 25, in place of sample 25. Tube 25 is not used."
        assert page.ask("!!document.getElementById('link')")
        page.ask("document.querySelector('#picture').dispatchEvent(new PointerEvent('pointerleave'))")
        assert page.ask(hot) == " "


def test_a_tube_and_its_well_belong_together(page):
    page.ask("document.querySelector('.tube[data-sample=\"1\"]').focus()")
    for _ in range(2):
        page.key("ArrowUp", 38)
    assert page.ask("[...document.querySelectorAll('#picture .hot[data-sample]')].map((e) => e.classList[0] + e.dataset.sample).sort().join()") == "tube3,well3"
    assert "Sample 3: strip 1, tube 2" in page.ask("document.getElementById('line').textContent")


def test_too_few_tips_stop_until_a_new_rack_is_in(page, desk):
    desk.choices["strips"] = "12"
    page.open(desk.server)
    assert page.ask("document.getElementById('start').disabled")
    assert "new tips are needed" in page.ask("document.getElementById('time').textContent")
    page.click("#things .few [data-new]")
    page.until("!document.getElementById('start').disabled")
    page.click("#things [data-old='10']")
    page.until("document.getElementById('start').disabled")


def test_the_order_of_loading_follows_the_plan_step_by_step(page, desk):
    seen, strip_seen = set(), []
    for step in desk.plan({})["steps"]:
        page.click("#step")
        seen |= {(line - 1) * 24 + well for _, line, well in step["wells"]}
        assert page.filled(".in") == sorted(seen), step["text"]
        strip_seen.append(page.ask("document.querySelectorAll('#pipette .tip-end').length"))
        assert page.ask("document.querySelector('#list .now').textContent") == step["short"]
        assert step["short"] in page.ask("document.getElementById('line').textContent")
    assert strip_seen == [1, 1, 1, 8, 8, 4, 4, 4, 4, 8, 8]
    page.click("#all")
    assert page.ask("document.querySelector('#pipette').innerHTML") == "" and not page.ask("document.querySelector('#picture').classList.contains('playing')")


def test_the_order_plays_and_can_be_paused(page):
    page.click("#play")
    page.until("+document.querySelector('#list .now').dataset.i >= 1")
    page.click("#play")
    before = page.ask("document.querySelector('#pipette').getAttribute('transform')")
    assert page.ask(f"new Promise((ok) => setTimeout(() => ok(document.querySelector('#pipette').getAttribute('transform') === {before!r}), 300))")


def test_the_next_thing_for_the_deck_moves_on(page):
    following = "document.querySelector('#things .next')?.dataset.thing"
    assert page.ask(following) == "tips_10" == page.ask("document.querySelector('.slot-frame').dataset.frame")
    page.click("#things input")
    assert page.ask(following) == "tips_11"
    page.ask("document.querySelectorAll('#things input').forEach((e, i) => i && document.querySelectorAll('#things input')[i].click())")
    assert "all is on the deck" in page.ask("document.getElementById('time').textContent") and page.ask(following) is None


def test_start_leads_to_the_robot(page, desk):
    page.click("#start")
    page.until("document.body.dataset.view === 'run'")
    sent = next(more for path, more in (one for one in desk.asked if isinstance(one, tuple)) if path == "/start")
    assert sent["choices"]["strips"] == 6 and sent["choices"]["ladders"] == ["ladder_1"] * 4 and sent["choices"]["ladders_start"] == ["none"] * 4 and sent["theme"] == "light"
    assert "gets ready" in page.ask("document.getElementById('run-title').textContent")
    desk.run["viewer"] = f"http://127.0.0.1:{desk.server.server_port}/?the-lab"
    page.until("location.search === '?the-lab'")


def test_who_comes_back_sees_how_far_the_run_is(page, desk):
    desk.start()
    desk.run |= {"state": "running", "step": 5, "seconds_left": 250, "viewer": "/lab", "number": 1}
    page.open(desk.server)
    page.until("document.getElementById('run-body').textContent.includes('Step 5 of 11')")
    assert page.filled(".in") == [1, 3, 5, 7, 9, 11, 13, 15] and "about 4 min left" in page.ask("document.getElementById('run-body').textContent")
    desk.run |= {"state": "finished", "step": 11, "ended": "2026-12-29T10:42"}
    page.until("document.getElementById('run').dataset.state === 'finished'")
    page.click("[data-do=map]")
    assert "Plan of 29 December 2026, tried on the simulated robot." in page.ask("document.getElementById('sheets').textContent")
    assert "simulated gel" in page.ask("document.getElementById('run-title').textContent")
    page.click("#close")
    page.click("[data-do=again]")
    page.until("document.body.dataset.view === 'choose'")


def test_a_run_that_ended_with_a_remark_is_not_green(page, desk):
    desk.start()
    desk.run |= {"state": "finished", "step": 11, "number": 1, "text": "", "remarks": ["a well of gel 1, line 1 holds 11 µL and has got 12 µL: the rest runs over the gel."]}
    page.open(desk.server)
    page.until("document.getElementById('run').dataset.state === 'finished'")
    words = page.ask("document.getElementById('run').textContent")
    assert "with a remark" in words and "runs over the gel" in words and "every sample in its well" not in words
    page.click("[data-do=map]")
    assert "holds 11 µL and has got 12" in page.ask("document.getElementById('sheets').textContent")


def test_a_warning_is_short_and_the_rest_opens(page, desk):
    desk.choices["in_tube"] = "64"
    page.open(desk.server)
    assert page.ask("document.querySelector('#says-in_tube .says-warning').getBoundingClientRect().height") < 60
    assert page.ask("(() => { const a = document.getElementById('to_load').getBoundingClientRect(), b = document.querySelector('#says-in_tube').getBoundingClientRect(); return a.bottom < b.top; })()")
    page.click("#says-in_tube summary")
    assert page.ask("document.querySelector('#says-in_tube details').open") and "bottom of the tube" in page.ask("document.getElementById('says-in_tube').innerText")


def test_a_run_that_cannot_begin_says_why_and_shows_the_way_out(page, desk):
    desk.start()
    desk.run |= {"state": "failed", "text": "The pipette would touch the rack.", "details": "footprint <overlaps>", "slot": "10", "number": 1}
    page.open(desk.server)
    page.until("document.getElementById('run-title').textContent === 'The run did not begin'")
    assert "would touch the rack" in page.ask("document.getElementById('run-body').textContent")
    assert page.ask("document.querySelector('details').open") is False and page.ask("document.querySelector('details pre').textContent") == "footprint <overlaps>"
    page.click("[data-do=rack]")
    page.until("document.body.dataset.view === 'choose' && document.querySelector('#things [data-old=\"10\"]')")
    assert desk.tips.gone(10) == []


def test_after_a_stop_one_sees_what_is_in_the_gel_and_what_is_not_sure(page, desk):
    desk.start()
    desk.run |= {"state": "stopped", "step": 6, "done": 5, "unsure": 6, "number": 1, "ended": "2026-12-29T10:42"}
    page.open(desk.server)
    page.until("document.body.dataset.view === 'run'")
    words = page.ask("document.getElementById('run-body').textContent")
    assert "2 ladders; samples 1 to 16" in words and "samples 17 to 23, odd numbers" in words
    assert page.filled(".in") == [*range(1, 17)] and page.filled(".unsure") == [17, 19, 21, 23]
    desk.run["gel"] = {"sure": {"wells": [[1, 1, n] for n in range(1, 18)], "ladders": [[1, 1], [1, 2]]}, "unsure": {"wells": [[1, 1, 19], [1, 1, 21], [1, 1, 23]], "ladders": []}, "text": ""}
    page.open(desk.server)          # the program knows single wells
    page.until("document.body.dataset.view === 'run'")
    assert page.filled(".in") == [*range(1, 18)] and page.filled(".unsure") == [19, 21, 23]
    page.click("[data-do=map]")
    assert "broken off in step 6 of 11" in page.ask("document.getElementById('sheets').textContent")
    said = page.ask("[...document.querySelectorAll('#sheets text')].map((e) => e.textContent)")
    assert said.count("not sure") == 3 and said.count("not loaded") == 48 - 17 - 3 and any("samples 1 to 17" in one for one in said)


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_everything_can_be_read(page, theme):
    """The colours of the small print against what lies behind them: 4.5 : 1 or more."""
    page.ask(f"document.documentElement.dataset.theme = '{theme}'")

    def light(name: str) -> float:
        word = page.ask(f"getComputedStyle(document.documentElement).getPropertyValue('--{name}').trim()")
        parts = [int((word if len(word) == 7 else "#" + "".join(2 * c for c in word[1:]))[k:k + 2], 16) / 255 for k in (1, 3, 5)]
        return sum(share * (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for share, c in zip((0.2126, 0.7152, 0.0722), parts))
    pairs = [("ink", "sheet"), ("soft", "sheet"), ("soft", "ground"), ("soft", "field"), ("label", "agar-1"), ("label", "agar-3"), ("no-label", "agar-1"), ("no-label", "agar-2"), ("running", "agar-3"),
             ("engraved", "rack-1"), ("engraved", "rack-2"), ("engraved", "slope-1"), ("stop", "stop-ground"), ("warning", "warning-ground"), ("good", "sheet"), ("on-main", "main"), ("slot-name", "slot")]
    for front, behind in pairs:
        a, b = sorted((light(front), light(behind)))
        assert (b + 0.05) / (a + 0.05) >= 4.5, (front, behind, round((b + 0.05) / (a + 0.05), 2))


def test_the_map_has_every_sample_and_becomes_a_picture(page, desk, tmp_path):
    desk.choices["strips"] = "9"
    page.open(desk.server)
    page.click(".map")
    words = page.ask("[...document.querySelectorAll('#sheets text')].map((e) => e.textContent)")
    assert [n for n in range(1, 97) if str(n) in words] == [*range(1, 65), *range(65, 80, 2)] and words.count("empty") == 24
    page.click("#save")
    page.until("document.getElementById('save').textContent === 'Saved'")
    page.do(page.chrome.call("Emulation.setEmulatedMedia", {"media": "print"}))
    try:
        tops = page.ask("[...document.querySelectorAll('#sheets svg')].map((e) => { const b = e.getBoundingClientRect(); return [b.left, b.top, b.height]; })")
        assert tops[0][:2] == [0, 0] and tops[1][1] == pytest.approx(tops[0][2], abs=1)
    finally:
        page.do(page.chrome.call("Emulation.setEmulatedMedia", {"media": ""}))
    paper = base64.b64decode(page.do(page.chrome.call("Page.printToPDF", {"preferCSSPageSize": True}))["data"])
    assert len(re.findall(rb"/Type\s*/Page\b", paper)) == 2          # one sheet for each gel, and nothing else of the page
    open(tmp_path / "map.pdf", "wb").write(paper)


def test_a_program_that_is_gone_is_said_and_found_again(page, desk):
    desk.answers = False
    page.click("[data-field=strips] [data-by='-1']")
    page.until("!document.getElementById('gone').hidden")
    assert "arrow up" in page.ask("document.getElementById('gone').textContent")
    desk.answers = True
    page.until("document.getElementById('gone').hidden && !document.getElementById('start').disabled")


def test_the_line_to_start_again_stands_there_to_copy(page, desk):
    desk.run["start_again"] = line = '& "D:\\a folder\\gel.cmd"'
    page.open(desk.server)
    desk.answers = False
    page.click("[data-field=strips] [data-by='-1']")
    page.until("!document.getElementById('gone').hidden && !document.getElementById('command').hidden")
    assert page.ask("document.querySelector('#command code').textContent") == line


@pytest.mark.parametrize("width, height, scale", [(*OWNER, 1.25), (1280, 600, 1.5), (1366, 650, 1), (1600, 1000, 1), (1920, 950, 1), (2560, 1330, 1)])
@pytest.mark.parametrize("strips", ["6", "12"])
def test_everything_fits_on_the_screen(page, desk, width, height, scale, strips):
    desk.choices |= {"strips": strips, "ladders_start": "ladder_1,ladder_2,ladder_1,none", "buffer": "in_samples"}
    desk.tips.new_rack(10)
    page.size(width, height, scale)
    page.open(desk.server)
    assert page.ask("[document.documentElement.scrollWidth - innerWidth, document.documentElement.scrollHeight - innerHeight]") == [0, 0]
    boxes = page.ask("['choose', 'stage', 'deck'].map((id) => { const b = document.getElementById(id).getBoundingClientRect(); return [b.left, b.right, b.bottom]; })")
    assert boxes[0][1] < boxes[1][0] and boxes[1][1] < boxes[2][0] and boxes[2][1] <= width and max(box[2] for box in boxes) <= height + 1
    outside = page.ask("[...document.querySelectorAll('#choose button, #choose .number, #choose .choice, #steps button, #things label')].filter((e) => { const b = e.getBoundingClientRect(), p = e.closest('section').getBoundingClientRect(); return b.width && (b.left < p.left - 9 || b.right > p.right + 9); }).map((e) => e.id || e.className)")
    assert outside == []
    # nothing of the picture lies on something else: a ladder choice stays between its own lane and the next line, and inside its gel
    covers = """[...document.querySelectorAll('.at-well')].map((e) => e.getBoundingClientRect()).flatMap((b) =>
        [...document.querySelectorAll('#picture .well .dye, #picture .ladder-well .dye, #picture .label')].map((e) => e.getBoundingClientRect())
        .filter((w) => b.left < w.right && b.right > w.left && b.top + 10 < w.bottom && b.bottom - 10 > w.top)).length"""
    assert page.ask(covers) == 0
    texts = page.ask("['samples-head', 'title', 'line', 'steps'].map((id) => { const b = document.getElementById(id).getBoundingClientRect(); return [b.top, b.bottom, b.left, b.right]; })")
    gel = page.ask("(() => { const b = document.querySelector('#picture .gel').getBoundingClientRect(); return [b.top, b.bottom, b.left, b.right]; })()")
    for top, bottom, left, right in texts:
        assert bottom <= gel[0] + 1 or top >= gel[1] - 8 or right <= gel[2] + 8 or left >= gel[3], (top, bottom, left, right, gel)
