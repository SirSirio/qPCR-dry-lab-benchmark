"""The page of an exercise in a real browser: nothing of the upper bar leaves the window, and a problem gets a card that can be read."""

import asyncio
import json

import pytest

from src.plr_look import show_star
from src.plr_models.common.check import _Chrome, find_chrome
from src.twin.gate import Gate
from src.twin.overlay import OverlayServer
from src.twin.server import TwinServer
from src.twin.workflow import RunContext, Runner, Step, Workflow
from tests_cell.test_plr_look_star import a_viewer, free_ports, robot_in_a_room

LONG = "Give 8 x 100 uL into a_plate_with_quite_a_long_name A1 to H1 and wait until all of it is out"
PROBLEM = {"key": "dry", "level": "error", "title": "The liquid in buffer runs out", "text": "8 tips want 100 uL each.", "help": "Put more in.", "small": "", "step_index": 0, "place": None}
BAR = """JSON.stringify({right: Math.max(...[...document.querySelectorAll('nav.navbar *')].filter((e) => !e.closest('#navbar-device-tools')).map((e) => e.getBoundingClientRect().right)),
  wide: innerWidth, sign: document.getElementById('twin-conn').getBoundingClientRect().width, says: document.getElementById('twin-conn-text').textContent,
  size: getComputedStyle(document.getElementById('twin-conn')).fontSize, step: document.getElementById('twin-current').getBoundingClientRect().width})"""
CARD = """JSON.stringify((() => { const card = document.getElementById('twin-card'), list = document.getElementById('twin-workflow').getBoundingClientRect(), at = card.getBoundingClientRect();
  return { hidden: card.hidden, beside: at.left >= list.right, text: card.innerText, drawer: document.getElementById('twin-drawer').getBoundingClientRect().height,
           onTop: card.contains(document.elementFromPoint(at.left + 40, at.top + 20)) }; })())"""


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
