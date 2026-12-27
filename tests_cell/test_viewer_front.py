"""Our additions in front of PyLabRobot's viewer: who may steer, what a click takes, and that a page can be opened again."""

import asyncio
import json
import re
import select
import shutil
import socket
import subprocess
import urllib.error
import urllib.request

import pytest
from pylabrobot.resources import Coordinate, Resource
from pylabrobot.visualizer3D import Viewer3D

from src.cell.control.simulated import _free_port as free_port       # two tests at once must not have the same port
from src.cell.screen.run_panel import LOOK, PICK, PICK_WHOLE, STATIC
from src.plr_collisions.front import Addon, Front, SteadyViewer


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


async def test_a_refused_order_is_read_first_so_that_the_answer_arrives(front):
    """Closing with an unread order makes Windows cut the connection: the page would see that instead of the reason."""
    host = front.url.split("/#")[0].removeprefix("http://")

    def refused() -> bytes:
        with socket.create_connection(tuple(host.split(":")), timeout=5) as line:
            line.sendall(f"POST /order HTTP/1.1\r\nHost: {host}\r\nOrigin: http://{host}\r\nContent-Length: 2\r\n\r\n".encode())
            assert not select.select([line], [], [], 0.3)[0], "answered before the order was read"
            line.sendall(b"{}")
            return line.recv(100)
    assert b" 404 " in await asyncio.to_thread(refused)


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


def names_we_use() -> tuple[set[str], dict[str, set[str]]]:
    """Read from our own files: the ids and classes of PyLabRobot's page, and what we import from its scripts."""
    css = re.sub(r"/\*.*?\*/", "", (STATIC / "run.css").read_text(encoding="utf-8"), flags=re.DOTALL)
    names = {name for selector in re.findall(r"([^{}]+)\{", css) for name in re.findall(r"[#.]([a-zA-Z][\w-]*)", selector)}
    imports: dict[str, set[str]] = {}
    for file in ("run.js", "look.js"):
        script = (STATIC / file).read_text(encoding="utf-8")
        names |= set(re.findall(r'getElementById\("([\w-]+)"\)', script))
        for selector in re.findall(r'(?:querySelector(?:All)?|closest)(?:\?\.)?\("([^"]+)"\)', script):
            names |= set(re.findall(r"[#.]([a-zA-Z][\w-]*)", selector))
        names |= {name for classes in re.findall(r'class="([\w -]+)"', script) for name in classes.split()}
        for wanted, source in re.findall(r'const \{ ([\w, ]+) \} = await import\("(/\w+\.js)"\)', script):
            imports.setdefault(source, set()).update(wanted.split(", "))
    return {name for name in names if not name.startswith("lab-") and name not in ("collisions", "active")}, imports


async def test_all_names_that_we_use_are_still_in_pylabrobots_page(front):
    """If an update of PyLabRobot changes one of these names, this fails and not the page."""
    names, imports = names_we_use()
    assert {"navbar-device-tools", "toolbar-left", "toolbar-btn", "sidepanel", "dt-panel", "navbar-brand", "source-filename"} <= names
    assert imports == {"/live.js": {"setGlideSeconds"}}
    front.addons.clear()                        # its own files, as they are
    page = "".join([(await ask(front, path))[1] for path in ("/", "/main.css", "/app.js", "/device_tools.js", "/tree.js", "/tools.js")])
    for name in names:
        assert re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", page), name
    for path, wanted in imports.items():
        script = (await ask(front, path))[1]
        for name in wanted:
            assert re.search(rf"export (function|const|let) {name}\b", script), (path, name)
    assert "plrViewer" in page and "resources: () =>" in page and '"three"' in page
    for text in (PICK, "selected, showHoverBox", "modelOf, treeDepth, world }"):        # what the changed `pick` needs
        assert text in (await ask(front, "/tools.js"))[1], text


async def test_no_other_page_may_show_ours_inside_itself(front):
    def headers(path):
        with urllib.request.urlopen(front.url.split("/#")[0] + path, timeout=5) as answer:
            return answer.headers
    for path in ("/", "/app.js", "/mine/now.json"):
        found = await asyncio.to_thread(headers, path)
        assert found["X-Frame-Options"] == "DENY" and found["Content-Security-Policy"] == "frame-ancestors 'none'", path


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


@pytest.mark.parametrize("kind, together", [(SteadyViewer, True), (Viewer3D, False)])
async def test_what_turns_stays_on_its_axis_while_a_plate_changes_its_carrier(kind, together, capsys):
    """The place and the turn of a rotor must reach the page together. If the second case fails, PyLabRobot has corrected it: then take SteadyViewer out."""
    room = Resource("room", 1000, 1000, 1000)
    room.location = Coordinate.zero()
    for k, name in enumerate(("shelf", "gripper", "rotor")):
        room.assign_child_resource(Resource(name, 100, 100, 10), Coordinate(300 * k, 0, 0))
    plate = Resource("plate", 50, 50, 10)
    room.children[0].assign_child_resource(plate, Coordinate(0, 0, 10))
    viewer, told = kind(room, fs_port=free_port(), ws_port=free_port(), open_browser=False), []
    await viewer.start()
    try:
        viewer._scene_message()
        viewer._clients = {object()}                            # somebody looks

        async def broadcast(event, data):
            told.append((event, data))
        pack, viewer._broadcast = viewer._delta_message, broadcast
        viewer._delta_message = lambda states: (told.append(("states", {name: set(state) for name, (state, _) in states.items()})), pack(states))[1]
        rotor = room.get_resource("rotor")
        for degrees in range(10, 100, 10):
            if degrees == 30:
                plate.unassign()
                room.get_resource("gripper").assign_child_resource(plate, Coordinate(0, 0, 10))
            rotor.rotate_to(z=degrees)
            rotor.location = Coordinate(600 + degrees, degrees, 0)
            await asyncio.sleep(0.015)
        await asyncio.sleep(0.15)
    finally:
        viewer._clients = set()
        await viewer.stop()
    alone = [states for event, states in told if event == "states" and "rotation" in states.get("rotor", ()) and "location" not in states["rotor"]]
    assert ("moves" in {event for event, _ in told}) and (not alone) == together
    last = [states["rotor"] for event, states in told if event == "states" and "rotor" in states][-1]
    assert not together or last >= {"rotation", "location"}, "what waited has come afterwards"


async def test_a_viewer_that_is_busy_for_a_moment_does_not_empty_the_page(front, monkeypatch):
    """PyLabRobot's own server may drop a connection while the computer is busy. Then we ask again, and do not give up at once."""
    door = socket.create_server(("127.0.0.1", 0))
    door.settimeout(8)                          # so that a failed test ends

    def busy():
        for k in range(3):
            line, _ = door.accept()
            with line:
                if k == 2:                      # the first two are cut off without an answer
                    line.recv(1000)
                    line.sendall(b"HTTP/1.0 200 OK\r\nContent-Type: text/javascript\r\n\r\n// here")
    answering = asyncio.create_task(asyncio.to_thread(busy))
    with monkeypatch.context() as patch:
        patch.setattr(front.viewer, "fs_port", door.getsockname()[1])
        assert await ask(front, "/some.js") == (200, "// here")
        await answering
        door.close()
        patch.setattr("src.plr_collisions.front.PATIENCE", 0.3)
        assert (await ask(front, "/some.js"))[0] == 502, "a viewer that is gone is said so in the end"
