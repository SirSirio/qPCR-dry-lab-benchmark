"""The first visit after a start shows a picture. Once it did not: the page stayed white, with all its buttons, in most first visits and in no later one.
So here everything is new each time: the program, the browser and its empty cache."""

import asyncio
import json
import os
import re
import subprocess
import sys

import pytest

from src.plr_models.common.check import _Chrome, find_chrome

LABS = {"OT-2": ["src.ot2", "run", "gel", "--viewer", "--strips", "1"], "cell": ["src.cell", "run", "tour", "--simulated", "--viewer"]}
SIZE = (1500, 900)
LEAST = 40              # different colours in the middle of the picture. A white page has 1
READY = "window.plrLook?.follow && !document.body.classList.contains('plr-preparing')"
# The graphics card refuses a picture without a word to the page. Only the device hears it.
LISTEN = """window.refused = [];
if (window.GPUAdapter) {
  const ask = GPUAdapter.prototype.requestDevice;
  GPUAdapter.prototype.requestDevice = async function (...wanted) {
    const device = await ask.apply(this, wanted);
    device.addEventListener("uncapturederror", ({ error }) => refused.push(error.message));
    return device;
  };
}"""
COLOURS = """(async () => {
  const shot = await createImageBitmap(await (await fetch("data:image/png;base64," + %s)).blob());
  const pen = new OffscreenCanvas(60, 40).getContext("2d");
  pen.drawImage(shot, shot.width * 0.42, shot.height * 0.2, shot.width * 0.43, shot.height * 0.55, 0, 0, 60, 40);
  const { data } = pen.getImageData(0, 0, 60, 40);
  const seen = new Set();
  for (let k = 0; k < data.length; k += 4) seen.add([data[k] >> 3, data[k + 1] >> 3, data[k + 2] >> 3].join());
  return seen.size;
})()"""


async def first_visit(lab: str) -> tuple[int, list[str]]:
    """How many colours the picture has, and what the graphics card refused."""
    program = await asyncio.create_subprocess_exec(sys.executable, "-u", "-m", *LABS[lab], stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
                                                   env={**os.environ, "CELL_LAB_NO_BROWSER": "1", "PYTHONIOENCODING": "utf-8"})
    try:
        address = None
        while not address:
            line = (await asyncio.wait_for(program.stdout.readline(), 90)).decode("utf-8", "replace")
            assert line, "the lab did not start"
            address = re.search(r"viewer is at (\S+)", line)

        async def read_on():                                # else the program waits when nobody takes what it prints
            while await program.stdout.readline():
                pass
        reading = asyncio.create_task(read_on())
        async with _Chrome(*SIZE) as chrome:
            await chrome.call("Page.enable")
            await chrome.call("Page.addScriptToEvaluateOnNewDocument", {"source": LISTEN})
            await chrome.call("Page.navigate", {"url": address[1]})
            await chrome.until(READY, 120)
            await asyncio.sleep(2)
            shot = (await chrome.call("Page.captureScreenshot", {"format": "png"}))["data"]
            colours, refused = await chrome.ask(COLOURS % json.dumps(shot)), await chrome.ask("refused")
        reading.cancel()
        return colours, refused
    finally:
        subprocess.run(["taskkill", "/PID", str(program.pid), "/T", "/F"], capture_output=True)


@pytest.mark.skipif(not find_chrome(), reason="no Chrome here")
@pytest.mark.parametrize("lab", LABS)
async def test_the_first_visit_shows_a_picture(lab):
    colours, refused = await first_visit(lab)
    assert not refused, refused[0]
    assert colours > LEAST, "the page is white"


@pytest.mark.slow
@pytest.mark.skipif(not find_chrome(), reason="no Chrome here")
@pytest.mark.parametrize("lab", LABS)
async def test_five_first_visits_show_a_picture(lab):
    visits = [await first_visit(lab) for _ in range(5)]
    assert all(colours > LEAST and not refused for colours, refused in visits), visits
