"""The page of an exercise in a real browser: nothing of the upper bar leaves the window, and a problem gets a card that can be read."""

import asyncio
import json

import pytest
from pylabrobot.resources import Coordinate, cor_96_wellplate_360uL_Fb
from pylabrobot.resources.hamilton import (Trough_CAR_5R60_A00, hamilton_1_trough_60mL_Vb, hamilton_96_tiprack_300uL_filter, hamilton_plate_carrier_L5_ac,
                                           hamilton_tip_carrier_L5)

from src.plr_look import show_star
from src.plr_models.common.check import _Chrome, find_chrome
from src.twin.gate import Gate
from src.twin.overlay import STATIC_DIR, OverlayServer
from src.twin.server import TwinServer
from src.twin.workflow import RunContext, Runner, Step, StepStatus, Workflow
from tests_cell.test_plr_look_star import a_viewer, free_ports, robot_in_a_room

LONG = "Give 8 x 100 uL into a_plate_with_quite_a_long_name A1 to H1 and wait until all of it is out"
PROBLEM = {"key": "dry", "level": "error", "title": "The liquid in buffer runs out", "text": "8 tips want 100 uL each.", "help": "Put more in.", "small": "", "step_index": 0, "place": None}
BAR = """JSON.stringify({right: Math.max(...[...document.querySelectorAll('nav.navbar *')].filter((e) => !e.closest('#navbar-device-tools')).map((e) => e.getBoundingClientRect().right)),
  wide: innerWidth, sign: document.getElementById('twin-conn').getBoundingClientRect().width, says: document.getElementById('twin-conn-text').textContent,
  size: getComputedStyle(document.getElementById('twin-conn')).fontSize, step: document.getElementById('twin-current').getBoundingClientRect().width})"""
CARD = """JSON.stringify((() => { const card = document.getElementById('twin-card'), list = document.getElementById('twin-workflow').getBoundingClientRect(), at = card.getBoundingClientRect();
  return { hidden: card.hidden, beside: at.left >= list.right, text: card.innerText, drawer: document.getElementById('twin-drawer').getBoundingClientRect().height,
           onTop: card.contains(document.elementFromPoint(at.left + 40, at.top + 20)) }; })())"""


def test_what_the_page_calls_a_step_that_somebody_has_stopped():
    """Nothing has failed then. And no key ends a run: Escape closes windows."""
    text = (STATIC_DIR / "overlay.js").read_text(encoding="utf-8")
    assert f"{StepStatus.STOPPED.value}: [\"Stopped by you\"" in text and '"Escape"' not in text


@pytest.mark.slow
async def test_the_bar_fits_and_a_problem_is_told_beside_the_list():
    if not find_chrome():
        pytest.skip("no Chrome here")

    async def make_run():
        async def action(ctx):
            ctx.emit("problems", problems=[PROBLEM], fresh="dry")
            for _ in range(2000):
                await ctx.gate.allow()
                await asyncio.sleep(0.01)
        runner = Runner(Workflow("long.py", [Step("0", "await star.pipettes.dispense(...)", "line", {}, action, say=LONG, round="column 12 of 12")]), RunContext(None, Gate(), None, None))
        return runner, runner.ctx

    viewer = a_viewer(robot_in_a_room()[0])
    viewer._source_filename = "a_script_with_a_very_long_name_that_somebody_has_given_it_on_a_monday.py"
    await viewer.start()
    show_star(viewer)
    server = TwinServer(make_run, port=0)
    await server.start()
    overlay = OverlayServer(viewer, server.url, port=free_ports(1)[0])
    overlay.start()
    server.allowed_origins.add(f"http://127.0.0.1:{overlay.port}")
    try:
        async with _Chrome(1536, 700) as chrome:
            await chrome.call("Page.enable")
            await chrome.call("Page.navigate", {"url": overlay.url})
            await chrome.until("document.getElementById('twin-conn-text')?.textContent === 'Connected'", 60)
            await chrome.ask("document.getElementById('twin-play').click()")
            await chrome.until("!document.getElementById('twin-card').hidden", 20)
            for wide in (1280, 1536, 1920):
                await chrome.call("Emulation.setDeviceMetricsOverride", {"width": wide, "height": 700, "deviceScaleFactor": 1, "mobile": False})
                await asyncio.sleep(0.5)
                bar = json.loads(await chrome.ask(BAR))
                assert bar["right"] <= bar["wide"] == wide and bar["sign"] < 90 and bar["size"] == "12px" and bar["step"] > 100, bar
            card = json.loads(await chrome.ask(CARD))
            assert not card["hidden"] and card["beside"] and card["onTop"] and "runs out" in card["text"] and card["drawer"] < 60, card
            await chrome.ask("document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))")
            await asyncio.sleep(0.3)
            assert server.ctx.gate.state.value == "running", "Escape closes windows and does not end a run"
            await server.stop()
            await chrome.until("document.getElementById('twin-conn-text').textContent === 'Connection lost'", 10)
            bar = json.loads(await chrome.ask(BAR))
            assert bar["right"] <= bar["wide"] and bar["size"] == "14px", "a lost line is said louder"
    finally:
        overlay.stop()
        await server.stop()
        await viewer.stop()


@pytest.mark.slow
async def test_a_click_tells_what_a_thing_is():
    if not find_chrome():
        pytest.skip("no Chrome here")
    room, star = robot_in_a_room()
    carrier = Trough_CAR_5R60_A00(name="troughs")
    carrier[0] = hamilton_1_trough_60mL_Vb(name="buffer")
    star.deck.assign_child_resource(carrier, track=10)
    carrier[0].resource.tracker.set_volume(12_340)
    viewer = show_star(a_viewer(room))
    await viewer.start()
    try:
        async with _Chrome(1536, 700) as chrome:
            await chrome.call("Page.enable")
            await chrome.call("Page.navigate", {"url": viewer.url})
            await chrome.until("window.plrLook?.seen && !document.body.classList.contains('plr-preparing')", 90)
            await chrome.ask("import('/world.js').then(({ world }) => import('/panel.js').then(({ select }) => (select(world.indexOfName.get('buffer')), 1)))")
            await chrome.until("!!document.querySelector('.plr-look-about h2')", 5)
            text = await chrome.ask("document.querySelector('.plr-look-about').innerText")
            assert "buffer" in text and "Trough for liquid" in text and "12.34 mL of 60 mL" in text and "19 × 90 × 65.5 mm" in text
            assert await chrome.ask("!document.querySelector('.plr-look-data').open && document.querySelector('.plr-look-data .uml-section') !== null"), "the rest is folded away, not gone"
    finally:
        await viewer.stop()


HOVER = """(async () => {
  const [T, r, w, d, p] = await Promise.all(["three", "/renderer.js", "/world.js", "/drawn.js", "/panel.js"].map((name) => import(name.startsWith("/") ? location.origin + name : name)));
  const sign = document.getElementById("hover-readout");
  const picture = r.viewportEl.getBoundingClientRect();
  const on = (name) => {
    const box = d.worldBox(w.world.indexOfName.get(name));
    const at = new T.Vector3((box.min.x + box.max.x) / 2, (box.min.y + box.max.y) / 2, box.max.z).project(r.camera);
    return [picture.left + ((at.x + 1) / 2) * picture.width, picture.top + ((1 - at.y) / 2) * picture.height].map(Math.round);
  };
  return JSON.stringify({ sign: getComputedStyle(sign).display !== "none" && sign.innerText, box: p.hoverBox.visible, color: p.hoverBox.material.color.getHex(), rack: on("tips"), well: on("plate_well_E7") });
})()"""


@pytest.mark.slow
async def test_the_box_and_the_name_under_the_mouse_go_when_the_picture_moves():
    """They stayed where the mouse had been: yellow lines across the wells, and a "plate carrier" over the waste."""
    if not find_chrome():
        pytest.skip("no Chrome here")
    room, star = robot_in_a_room()
    carrier = hamilton_tip_carrier_L5(name="tip_carrier")
    carrier[0] = hamilton_96_tiprack_300uL_filter(name="tips")
    star.deck.assign_child_resource(carrier, track=3)
    plates = hamilton_plate_carrier_L5_ac(name="plate_carrier")
    plates[0] = cor_96_wellplate_360uL_Fb(name="plate")
    star.deck.assign_child_resource(plates, track=15)
    await star.setup()
    viewer = show_star(a_viewer(room))
    await viewer.start()
    try:
        async with _Chrome(1536, 700) as chrome:
            async def look():
                return json.loads(await chrome.ask(HOVER))

            async def mouse(x, y):
                for dx in (6, 3, 0):
                    await chrome.call("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x + dx, "y": y})
                    await asyncio.sleep(0.2)
                await asyncio.sleep(0.3)
                return await look()

            async def press(name):
                await chrome.ask(f"[...document.querySelectorAll('#plr-look-views button')].find((one) => one.textContent === '{name}').click()")

            await chrome.call("Page.enable")
            await chrome.call("Page.navigate", {"url": viewer.url})
            await chrome.until("window.plrLook?.seen && !document.body.classList.contains('plr-preparing')", 90)
            await asyncio.sleep(1)
            place = (await look())["rack"]
            seen = await mouse(*place)
            assert seen["sign"] and "tip" in seen["sign"].lower() and seen["box"], seen
            assert seen["color"] != 0xBBCC33, "not the bright yellow of PyLabRobot"
            await press("Whole robot")
            await asyncio.sleep(0.15)
            seen = await look()
            assert not seen["sign"] and not seen["box"], ("while the camera flies", seen)
            await asyncio.sleep(2.5)
            seen = await look()
            assert not seen["sign"] and not seen["box"], ("the mouse has not moved since", seen)
            await press("At the deck")
            await asyncio.sleep(2.5)
            assert (await mouse(*place))["box"], "the mouse itself brings them back"
            await press("At the deck")                      # the camera stands there already
            await asyncio.sleep(0.4)
            seen = await look()
            assert not seen["sign"] and not seen["box"], ("a button was pressed", seen)

            await press("Into the plate")
            await asyncio.sleep(2.5)
            seen = await mouse(*(await look())["well"])
            assert seen["sign"].startswith("E7 of plate\nWell") and seen["box"], ("a well is meant, and not the carrier under its clear floor", seen)
            await chrome.ask("import('/world.js').then(({ world }) => (window.__carrier = world.indexOfName.get('plate_carrier'), 1))")
            await chrome.ask("import('/panel.js').then(({ showHoverBox }) => (document.getElementById('hover-readout').textContent = 'plate_carrier', document.getElementById('hover-readout').style.display = 'block', showHoverBox(window.__carrier), import('/frame.js').then(({ invalidate }) => (invalidate(), 1))))")
            await asyncio.sleep(0.4)
            seen = await look()
            assert seen["sign"] == "plate carrier\nCarrier for plates" and not seen["box"], ("larger than the picture: only its name", seen)

            await press("Channels and arm")
            await asyncio.sleep(2.5)
            await mouse(1000, 330)
            assert (await look())["sign"]
            arm = star.driver.pipettes.arm.resource
            arm.location = Coordinate(arm.location.x + 60, arm.location.y, arm.location.z)
            await asyncio.sleep(1)
            seen = await look()
            assert not seen["sign"] and not seen["box"], ("the view goes along with the arm", seen)
    finally:
        await viewer.stop()
