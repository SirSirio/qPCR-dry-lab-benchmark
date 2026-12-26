"""The better look of PyLabRobot's 3D viewer. How it looks was judged by eye in a real browser; here only what the page gets, and
whether everything is still there that our scripts use."""

import asyncio
import json
import re
import urllib.request

import pytest
from pylabrobot.resources import Resource
from pylabrobot.visualizer3D import Viewer3D

from src.cell.control.incubator import SIZE
from src.cell.rooms.room import Room
from src.cell.screen.lab_look import LAB_LOOK
from src.plr_collisions.front import Front
from src.plr_look import View, better_look
from src.plr_look.look import LANDMARKS, PICK_SOLID, STATIC

IMPORT = re.compile(r'^import (?:\* as \w+|\{([^}]*)\}) from "(/[^"]+|\./[^"]+)";', re.MULTILINE)


@pytest.fixture
async def front(capsys):
    look = better_look(View("All", from_=(0, -1, 0.5)), names={"post": "The post"}, sides={"post": (1, 0, 0)}, furniture=["rack"])
    front = Front(Viewer3D(Resource("room", 2000, 1000, 1000), fs_port=18348, ws_port=18132, open_browser=False), [look])
    await front.start()
    yield front
    await front.stop()


async def get(front, path) -> str:
    def ask():
        with urllib.request.urlopen(front.url.split("/#")[0] + path, timeout=5) as answer:
            return answer.read().decode("utf-8")
    return await asyncio.to_thread(ask)


async def test_the_page_gets_the_scripts_and_the_settings(front):
    page = await get(front, "/")
    assert 'src="/plr_look/plr_look.js"' in page and 'href="/plr_look/plr_look.css"' in page
    for script in STATIC.glob("*.js"):
        assert await get(front, f"/plr_look/{script.name}") == script.read_text(encoding="utf-8")
    settings = json.loads(await get(front, "/plr_look/settings.json"))
    assert settings == {"start": {"name": "All", "box": None, "from": [0, -1, 0.5]}, "names": {"post": "The post"},
                        "sides": {"post": [1, 0, 0]}, "furniture": ["rack"]}


async def test_pylabrobots_page_still_has_what_the_scripts_use(front):
    """If an update of PyLabRobot changes one of these names, this fails and not the page."""
    for path, texts in LANDMARKS.items():
        page = await get(front, path)
        for text in texts:
            assert text in page, (path, text)
    assert PICK_SOLID in await get(front, "/tools.js")
    imported = 0
    for script in STATIC.glob("*.js"):
        for names, path in IMPORT.findall(script.read_text(encoding="utf-8")):
            theirs = await get(front, path if path.startswith("/") else f"/plr_look/{path[2:]}")
            for name in filter(None, (name.strip() for name in names.split(","))):
                assert re.search(rf"export (?:let|const|function|class) {name}\b", theirs), (script.name, path, name)
                imported += 1
    assert imported > 15


def test_a_machine_that_waits_for_its_model_has_a_good_name():
    """The boxes of our room that are large enough to get a name (NAMED_FROM in blocks.js). A new one should not be called "xy (box)"."""
    names = LAB_LOOK.data["settings.json"]()["names"]
    furniture = ("microspin", "starlet", "cytomat", "freezer", "power_cabinet")        # have another name in the tree, or a plain one
    large = {name for name, box in Room.load("g").boxes.items() if min(box[3:]) >= 150 and not name.startswith(furniture)}
    assert {f"{name} (box)" for name in large - {"sealer"}} <= set(names)
    assert min(SIZE) >= 150
