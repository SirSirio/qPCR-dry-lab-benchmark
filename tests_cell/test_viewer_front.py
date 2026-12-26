"""Our additions in front of PyLabRobot's viewer: who may steer, what a click takes, and that a page can be opened again."""

import asyncio
import json
import shutil
import subprocess
import urllib.error
import urllib.request

import pytest
from pylabrobot.resources import Coordinate, Resource
from pylabrobot.visualizer3D import Viewer3D

from src.cell.control.simulated import _free_port as free_port       # two tests at once must not have the same port
from src.cell.screen.run_panel import LANDMARKS, LOOK, PICK_WHOLE, STATIC
from src.plr_collisions.front import Addon, Front


@pytest.fixture
async def front(tmp_path):
    room = Resource("room", 1000, 1000, 1000)
    room.location = Coordinate.zero()
    for k, name in enumerate(("shelf", "gripper")):
        room.assign_child_resource(Resource(name, 100, 100, 10), Coordinate(500 * k, 0, 0))
    room.children[0].assign_child_resource(Resource("plate", 50, 50, 10), Coordinate(0, 0, 10))
    (tmp_path / "mine.js").write_text("// mine", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("not for the page", encoding="utf-8")
    front = Front(Viewer3D(room, fs_port=free_port(), ws_port=free_port(), open_browser=False), [LOOK])
    front.orders = []
    front.addons.append(Addon("mine", tmp_path, {"now.json": lambda: {"n": 1}}, lambda order: front.orders.append(order) or {"problem": ""}))
    await front.start()
    yield front
    await front.stop()


async def ask(front, path: str, body: bytes | None = None, **headers) -> tuple[int, str]:
    address = front.url.split("/#")[0]
    names = {name.replace("_", "-"): value for name, value in headers.items()}

    def call():
        try:
            with urllib.request.urlopen(urllib.request.Request(address + path, body, names), timeout=5) as answer:
                return answer.status, answer.read().decode("utf-8")
        except urllib.error.HTTPError as error:
            return error.code, ""
    return await asyncio.to_thread(call)


async def test_an_addition_brings_its_script_its_data_and_nothing_else(front):
    _, page = await ask(front, "/")
    assert '<script type="module" src="/mine/mine.js"></script>' in page and "mine.css" not in page
    assert await ask(front, "/mine/now.json") == (200, '{"n": 1}')
    assert await ask(front, "/mine/mine.js") == (200, "// mine")
    for path in ("/mine/secret.txt", "/mine/../front.py", "/mine/", "/mine", "/mine/no.js"):
        assert (await ask(front, path))[0] == 404, path


async def test_only_our_own_page_may_steer(front):
    own = front.url.split("/#")[0]
    order = json.dumps({"type": "start"}).encode()
    assert await ask(front, "/mine/order", order, Origin=own) == (200, '{"problem": ""}')
    assert front.orders == [{"type": "start"}]
    port = own.rsplit(":", 1)[1]
    for headers, status in [
            ({}, 403),                                                              # not from a page of a browser at all
            ({"Origin": "http://evil.example"}, 403), ({"Origin": "null"}, 403),
            ({"Origin": f"http://localhost:{port}"}, 403),                          # another name than the one it asks
            ({"Origin": f"http://evil.example:{port}", "Host": f"evil.example:{port}"}, 403)]:
        assert (await ask(front, "/mine/order", order, **headers))[0] == status, headers
    for path, body, status in [("/look/order", order, 404), ("/order", order, 404), ("/mine/now.json", order, 404),
                               ("/mine/order", b"x" * 2000, 413), ("/mine/order", b"no json", 400), ("/mine/order", b"[1]", 400)]:
        assert (await ask(front, path, body, Origin=own))[0] == status, (path, body[:10])
    assert len(front.orders) == 1


async def test_a_page_can_be_opened_again_after_a_plate_has_moved(front):
    """PyLabRobot's page reads the scene once from front to back, so every parent must come before its children."""
    def in_order() -> bool:
        parents = viewer._scene_message()["instances"]["parent"]
        return all(parent < k for k, parent in enumerate(parents))
    viewer = front.viewer
    assert in_order()
    plate = viewer.root.get_resource("plate")
    plate.unassign()
    viewer.root.get_resource("gripper").assign_child_resource(plate, Coordinate(0, 0, 10))
    assert viewer._moves() and not in_order(), "PyLabRobot does it right now: take `fresh_scene` out"
    await ask(front, "/")
    await asyncio.sleep(0)
    assert in_order()


async def test_the_landmarks_are_still_in_pylabrobots_page(front):
    """If an update of PyLabRobot changes one of these names, this fails and not the page."""
    ours = "".join((STATIC / name).read_text(encoding="utf-8") for name in ("run.js", "look.js"))
    front.addons.clear()                        # its own files, as they are
    for path, names in LANDMARKS.items():
        text = (await ask(front, path))[1]
        for name in names:
            assert name in text, (path, name)
    for name in ("navbar-device-tools", "toolbar-left", "plrViewer", "frameBox", "setProjection", "invalidate", "setGlideSeconds"):
        assert name in ours, name


async def test_a_click_takes_a_whole_machine_then_its_part_and_always_a_plate(front):
    """The changed function runs in Node with a tree of five things, if there is Node on this computer."""
    text = (await ask(front, "/tools.js"))[1]
    assert text.count(PICK_WHOLE) == 1
    if not shutil.which("node"):
        pytest.skip("no Node here")
    # room > centrifuge > rotor > plate > well
    script = PICK_WHOLE.replace("export ", "") + """ return event === null ? null : { index: event }; }
const world = { parentOf: [-1, 0, 1, 2, 3] };
const categories = ["facility", "centrifuge", "rotor", "plate", "well"];
const modelOf = (index) => ({ category: categories[index] });
let selected = -1;
const results = [pick(null), pick(2).index, pick(1).index, pick(4).index, pick(3).index, pick(0).index];
selected = 1;
results.push(pick(2).index, pick(4).index);
selected = 3;
results.push(pick(4).index);
console.log(JSON.stringify(results));"""
    done = await asyncio.to_thread(subprocess.run, ["node", "-e", script], capture_output=True, text=True, timeout=20)
    assert json.loads(done.stdout) == [None, 1, 1, 3, 3, 0, 2, 3, 3], done.stderr
