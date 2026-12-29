"""What a person sees of the trough in its carrier, in PyLabRobot's own viewer: only if there is a Chrome on this computer.

The other tests look at numbers. This one looks at points of the picture, for the faults that numbers do not show: liquid that is not drawn, or in the
wrong place, or that shines through the black carrier.
"""

import json

import pytest
from pylabrobot.hamilton.star import STARlet
from pylabrobot.resources import set_volume_tracking
from pylabrobot.resources.hamilton import Trough_CAR_5R60_A00, hamilton_1_trough_60mL_Vb
from pylabrobot.visualizer3D import Viewer3D

from src.plr_collisions.front import Front
from src.plr_models.common.check import _Chrome, _free_ports, find_chrome
from src.plr_models.hamilton_carriers import dress, inside_of, vessel_liquid

# The camera stands in the direction `from_`, `far` mm from the middle of the trough. The answer: the colour of each point (mm, in the frame of the trough).
LOOK = """(async () => {
    const [r, f, d, w, T] = await Promise.all([...["renderer", "frame", "drawn", "world"].map(n => import(`${location.origin}/${n}.js`)), import("three")]);
    const box = d.worldBox(w.world.indexOfName.get("buffer"));
    plrViewer.projection("perspective");
    r.resize();
    r.frameBox(box, new r.controls.target.constructor(...%s));
    r.camera.position.sub(r.controls.target).setLength(%f).add(r.controls.target);
    r.controls.update();
    f.invalidate();
    await new Promise(done => { let n = 30; const step = () => { f.invalidate(); n-- ? requestAnimationFrame(step) : done(); }; step(); });
    const seen = document.getElementById("viewport").getBoundingClientRect();
    r.camera.updateMatrixWorld();
    return %s.map(([x, y, z]) => { const p = new T.Vector3(x, y, z).applyMatrix4(w.world.matrices[w.world.indexOfName.get("buffer")]).project(r.camera);
        return [seen.x + (p.x + 1) / 2 * seen.width, seen.y + (1 - p.y) / 2 * seen.height]; });
})()"""
COLOURS = """(async () => { const picture = new Image(); picture.src = "data:image/png;base64,%s"; await picture.decode();
    const sheet = Object.assign(document.createElement("canvas"), {width: picture.width, height: picture.height}).getContext("2d", {willReadFrequently: true});
    sheet.drawImage(picture, 0, 0);
    return %s.map(([x, y]) => [...sheet.getImageData(Math.round(x), Math.round(y), 1, 1).data].slice(0, 3)); })()"""
DECK = [-0.62, -1, 0.28]        # as somebody sees it who stands before the robot


def blue(colour):
    return colour[2] - colour[0] > 25


async def test_the_liquid_is_seen_in_the_trough_and_not_through_the_carrier():
    if not find_chrome():
        pytest.skip("no Chrome here")
    set_volume_tracking(True)
    star = STARlet(simulation=True)
    carrier = Trough_CAR_5R60_A00("carrier")
    carrier[0] = trough = hamilton_1_trough_60mL_Vb("buffer")
    star.deck.assign_child_resource(carrier, track=10)
    dress(star)
    web, line = _free_ports(2)
    front = Front(Viewer3D(star, fs_port=web, ws_port=line, open_browser=False), [vessel_liquid()])
    await front.start()
    chrome = _Chrome(1200, 700)
    try:
        await chrome.__aenter__()
        await chrome.call("Page.enable")
        await chrome.call("Page.navigate", {"url": front.url})
        await chrome.until("window.plrViewer && window.plrLiquid && ['carrier', 'buffer'].every(n => plrViewer.models().some(m => m.name === n))")
        await chrome.ask("(() => { const s = document.createElement('style'); s.textContent = '#navbar-device-tools, .toolbar { display: none }'; document.head.append(s); })()")

        async def look(volume, from_, far, points):
            trough.tracker.set_volume(volume)
            await chrome.until(f"plrLiquid.levels().buffer?.volume === {volume}")
            places = await chrome.ask(LOOK % (json.dumps(from_), far, json.dumps(points)))
            shot = await chrome.call("Page.captureScreenshot", {"format": "png"})
            return await chrome.ask(COLOURS % (shot["data"], json.dumps(places)))

        wall = [[-1.5, y, z] for y in (15, 35, 55, 75) for z in (4, 15, 30)]             # the left side of the black carrier beside the trough
        for far in (450, 900, 1600):
            for colour in await look(60_000, DECK, far, wall):
                assert max(colour) < 140 and not blue(colour), f"{colour} on the carrier, seen from {far} mm"
        side = [[9.5, -0.3, 1.58 + inside_of(trough).height(60_000) + up] for up in (-2, 6)]        # just under the level, and over it
        under, over = await look(60_000, [0, -1, 0.15], 400, side)
        assert under[2] - under[0] > over[2] - over[0] + 8, "the shade of the liquid in the milky wall"
        for volume in (10_000, 5_200):
            on_top = 1.58 + inside_of(trough).height(volume)
            from_above = await look(volume, [0, -0.12, 1], 500, [[9.5, 25, on_top], [9.5, 65, on_top]])
            assert all(map(blue, from_above)), (volume, from_above)
        assert not any(map(blue, await look(0, [0, -0.12, 1], 500, [[9.5, 25, 5], [9.5, 65, 5]])))
    finally:
        await chrome.__aexit__()
        await front.stop()
