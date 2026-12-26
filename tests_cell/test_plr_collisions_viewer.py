"""The page of PyLabRobot's 3D viewer with our red boxes and text. A real browser was used by hand; here only what is served."""

import asyncio
import json
import urllib.error
import urllib.request

import pytest
from pylabrobot.resources import Coordinate, Resource
from pylabrobot.visualizer3D import Viewer3D

from src.cell.control.simulated import _free_port as free_port       # two tests at once must not have the same port
from src.plr_collisions import Checker, Move
from src.plr_collisions.viewer import LANDMARKS, STATIC, CollisionView


@pytest.fixture
async def view(capsys):
    tree = Resource("room", 2000, 1000, 1000)
    tree.location = Coordinate.zero()
    cart = Resource("cart", 100, 100, 100)
    tree.assign_child_resource(cart, Coordinate(0, 0, 0))
    tree.assign_child_resource(Resource("<b>post</b>", 50, 100, 100), Coordinate(500, 0, 0))
    view = CollisionView(Viewer3D(tree, fs_port=free_port(), ws_port=free_port(), open_browser=False))
    await view.start()
    view.found = Checker(tree).check([Move(cart, shift=(1000, 0, 0))])
    yield view
    await view.stop()


async def get(view, path, **headers) -> tuple[int, str, str]:
    def ask():
        request = urllib.request.Request(view.url.split("/#")[0] + path, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=5) as answer:
                return answer.status, answer.headers["Content-Type"], answer.read().decode("utf-8")
        except urllib.error.HTTPError as error:
            return error.code, "", ""
    return await asyncio.to_thread(ask)


async def test_the_page_is_pylabrobots_own_with_two_lines_more(view):
    status, _, page = await get(view, "/")
    assert status == 200 and '<script type="module" src="/collisions/collisions.js"></script>' in page
    plain = page.replace('<script type="module" src="/collisions/collisions.js"></script>\n', "").replace(
        '<link rel="stylesheet" href="/collisions/collisions.css">\n', "")
    assert "collisions" not in plain and "{{ ws_port }}" not in plain
    assert view.url.endswith(f"#token={view.viewer.token}") and str(view.viewer.fs_port) not in view.url
    for path in ("/app.js", "/collisions/collisions.js", "/collisions/collisions.css"):
        assert (await get(view, path))[0] == 200, path


async def test_the_findings_are_told_as_data(view):
    status, kind, text = await get(view, "/collisions/findings.json")
    [found] = json.loads(text)
    assert status == 200 and kind.startswith("application/json")
    assert found["kind"] == "collision" and found["text"].startswith("cart would hit <b>post</b> at x ")
    part, thing = found["boxes"]
    assert part["middle"][0] == pytest.approx(451, abs=1) and thing["middle"] == [525, 50, 50] and thing["size"] == [50, 100, 100]
    view.say = lambda finding: "in our words"
    assert json.loads((await get(view, "/collisions/findings.json"))[2])[0]["text"] == "in our words"


async def test_a_finding_can_name_a_step(view):
    assert view.as_data()[0]["step"] is None
    view.step_of = lambda finding: 7
    assert view.as_data()[0]["step"] == 7


async def test_foreign_names_and_other_files_are_refused(view):
    assert (await get(view, "/", Host="evil.example"))[0] == 403
    assert (await get(view, "/collisions/../viewer.py"))[0] == 404
    assert (await get(view, "/no_such_file.js"))[0] == 404


async def test_the_landmarks_are_still_in_pylabrobots_page(view):
    """Our script uses these names of PyLabRobot's page. If an update changes them, this fails and not the page."""
    script = (STATIC / "collisions.js").read_text(encoding="utf-8")
    for path, names in LANDMARKS.items():
        text = (await get(view, path))[2]
        for name in names:
            assert name in text, (path, name)
            assert name.split()[-1].strip('"=') in script or path == "/", name
