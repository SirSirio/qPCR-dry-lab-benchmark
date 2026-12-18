import asyncio
import urllib.error
import urllib.request

import pytest
from pylabrobot.resources.coordinate import Coordinate
from pylabrobot.resources.resource_holder import ResourceHolder
from pylabrobot.visualizer3D.facility import Facility
from pylabrobot.visualizer3D.server import STATIC_DIR, Viewer3D

from src.twin.overlay import ANCHORS, OverlayError, OverlayServer, inject


def test_the_installed_viewer_page_still_has_every_landmark_we_attach_to():
    """The update tripwire: if PyLabRobot moves one of these, this fails before a user notices."""
    page = (open(f"{STATIC_DIR}/index.html", encoding="utf-8")).read()
    missing = [name for name, marker in ANCHORS.items() if marker not in page]
    assert missing == [], f"PyLabRobot's viewer page no longer has: {missing}"


def test_inject_adds_our_style_in_the_head_and_our_script_at_the_end():
    page = "<html><head><title>x</title></head><body><p>v</p></body></html>"
    out = inject(page, "ws://127.0.0.1:8766")
    assert out.index('href="/twin/overlay.css"') < out.index("</head>")
    assert out.index('src="/twin/overlay.js"') < out.rindex("</body>")
    assert '"ws": "ws://127.0.0.1:8766"' in out
    assert "<p>v</p>" in out


def test_inject_refuses_a_page_without_head_or_body():
    with pytest.raises(OverlayError):
        inject("<html>no structure</html>", None)


def _get(url, host="127.0.0.1"):
    request = urllib.request.Request(url, headers={"Host": host})
    with urllib.request.urlopen(request, timeout=10) as response:
        return response.status, response.read().decode("utf-8", "replace")


def test_the_overlay_serves_the_viewer_with_the_panel_added():
    async def go():
        root = Facility(name="facility", size_x=500, size_y=500, size_z=500)
        root.assign_child_resource(ResourceHolder(name="h", size_x=10, size_y=10, size_z=10),
                                   location=Coordinate(0, 0, 0))
        viewer = Viewer3D(root, open_browser=False, fs_port=18338, ws_port=18122)
        await viewer.start()
        overlay = OverlayServer(viewer, "ws://127.0.0.1:18766", port=18765)
        overlay.start()
        base = f"http://127.0.0.1:{overlay.port}"
        try:
            loop = asyncio.get_running_loop()
            page = await loop.run_in_executor(None, _get, base + "/")
            script = await loop.run_in_executor(None, _get, base + "/twin/overlay.js")
            theirs = await loop.run_in_executor(None, _get, base + "/main.css")

            def escape_attempt():
                try:
                    return _get(base + "/twin/../overlay.py")[0]
                except urllib.error.HTTPError as error:
                    return error.code

            def foreign_host():
                try:
                    return _get(base + "/", host="evil.example")[0]
                except urllib.error.HTTPError as error:
                    return error.code
            escaped = await loop.run_in_executor(None, escape_attempt)
            foreign = await loop.run_in_executor(None, foreign_host)
            return page, script, theirs, escaped, foreign
        finally:
            overlay.stop()
            await viewer.stop()

    page, script, theirs, escaped, foreign = asyncio.run(go())
    assert page[0] == 200 and 'class="navbar"' in page[1] and "/twin/overlay.js" in page[1]
    assert "{{ ws_port }}" not in page[1]            # the viewer filled in its own port
    assert script[0] == 200 and "TWIN_CONFIG" in script[1]
    assert theirs[0] == 200                           # everything else passes through
    assert escaped == 404
    assert foreign == 403
