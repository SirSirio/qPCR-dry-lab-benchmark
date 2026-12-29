"""The page with one Hamilton STAR: one call for a plain Viewer3D, the numbers of its channels, and the front window that is folded up."""

import asyncio
import json
import socket
import urllib.error
import urllib.request

import pytest
from pylabrobot.hamilton.star import STARlet
from pylabrobot.resources import Coordinate, Resource, cor_96_wellplate_360uL_Fb, set_volume_tracking
from pylabrobot.resources.hamilton import Trough_CAR_5R60_A00, hamilton_1_trough_60mL_Vb, hamilton_96_tiprack_300uL_filter, hamilton_plate_carrier_L5_ac, hamilton_tip_carrier_L5
from pylabrobot.visualizer3D import Facility, Viewer3D

from src.plr_collisions import Box, Finding
from src.plr_look import show_findings, show_star
from src.plr_look.findings import named
from src.plr_models.common.check import _Chrome, find_chrome
from src.plr_models.hamilton_frame.waste import throw
from src.twin.overlay import OverlayServer
from tests_cell.test_plr_look import in_node


def free_ports(count: int) -> list[int]:
    sockets = [socket.socket() for _ in range(count)]
    for one in sockets:
        one.bind(("127.0.0.1", 0))
    ports = [one.getsockname()[1] for one in sockets]
    for one in sockets:
        one.close()
    return ports


def robot_in_a_room():
    room, star = Facility(name="room", size_x=1800, size_y=1000, size_z=1000), STARlet(simulation=True)
    room.assign_child_resource(star, location=Coordinate(500, 100, 0))
    return room, star


def a_viewer(root) -> Viewer3D:
    files, line = free_ports(2)
    return Viewer3D(root, fs_port=files, ws_port=line, open_browser=False)


async def get(port: int, path: str = "/") -> str:
    def ask():
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as answer:
            return answer.read().decode("utf-8")
    return await asyncio.to_thread(ask)


@pytest.mark.parametrize("already_running", [False, True])
async def test_one_call_gives_a_plain_viewer_the_look(already_running, capsys):
    viewer = a_viewer(robot_in_a_room()[0])
    plain = viewer.fs_port
    if already_running:
        await viewer.start()
    assert show_star(viewer) is viewer and show_star(viewer) is viewer        # twice does no harm
    if not already_running:
        await viewer.start()
        assert viewer.url in capsys.readouterr().out, "the address that PyLabRobot prints is the one with the look"
    try:
        assert viewer.fs_port != plain and f":{viewer.fs_port}/" in viewer.url
        page = await get(viewer.fs_port)
        assert page.count('src="/plr_look/plr_look.js"') == 1
        assert "window.plrLook" in await get(viewer.fs_port, "/tools.js") and "window.plrLook" not in await get(plain, "/tools.js")
    finally:
        await viewer.stop()
    with pytest.raises(urllib.error.URLError):
        await get(viewer.fs_port)


async def test_the_panel_of_the_twin_and_the_look_share_one_page():
    """The page of an exercise: OverlayServer of src/twin reads `viewer.fs_port`."""
    viewer = show_star(a_viewer(robot_in_a_room()[0]))
    await viewer.start()
    overlay = OverlayServer(viewer, "ws://127.0.0.1:1", port=free_ports(1)[0])
    overlay.start()
    try:
        page = await get(overlay.port)
        assert '/twin/overlay.js"' in page and '/plr_look/plr_look.js"' in page and '/hamilton_liquid/hamilton_liquid.js"' in page
        assert "heightOf" in await get(overlay.port, "/hamilton_liquid/level.js")
        settings = json.loads(await get(overlay.port, "/plr_look/settings.json"))
        assert settings["numbers"] and settings["solid"] and "#twin-workflow" in settings["beside"] and not settings["menu"]
    finally:
        overlay.stop()
        await viewer.stop()


async def test_the_first_view_shows_what_stands_on_the_deck_when_the_page_is_opened():
    room, star = robot_in_a_room()
    viewer = show_star(a_viewer(room))
    await viewer.start()
    try:
        async def first() -> list:
            return json.loads(await get(viewer.fs_port, "/plr_look/settings.json"))["views"][0]["box"]
        empty = await first()
        assert empty[1][0] - empty[0][0] > 900, "without a carrier the whole deck"
        carrier = hamilton_plate_carrier_L5_ac(name="carrier")
        carrier[0] = cor_96_wellplate_360uL_Fb(name="plate")
        star.deck.assign_child_resource(carrier, track=15)
        low, high = await first()
        at = carrier.get_absolute_location()
        assert low == pytest.approx([at.x, at.y, at.z]) and high[0] - low[0] == pytest.approx(carrier.get_size_x())
        assert high[2] - low[2] >= 300, "with the tips above it"
        troughs = Trough_CAR_5R60_A00(name="troughs")
        troughs[0] = hamilton_1_trough_60mL_Vb(name="buffer")
        star.deck.assign_child_resource(troughs, track=10)
        views = json.loads(await get(viewer.fs_port, "/plr_look/settings.json"))["views"]
        assert [view["name"] for view in views] == ["At the deck", "Near", "Into the trough", "Into the plate", "Channels and arm", "Waste", "Whole robot"]
    finally:
        await viewer.stop()


def test_every_robot_gets_its_better_shapes_once():
    room, star = robot_in_a_room()
    dressed = []
    show_star(a_viewer(room), dress=dressed.append)
    assert len(dressed) == 1 and dressed[0] is star
    star.unassign()
    room.assign_child_resource(star, location=Coordinate(500, 100, 0))
    assert len(dressed) == 1, "once, also when it is taken out and put back"
    star.unassign()
    again = STARlet(simulation=True)                  # Restart on the page of an exercise reads the script again
    room.assign_child_resource(again, location=Coordinate(500, 100, 0))
    assert len(dressed) == 2 and dressed[1] is again


async def test_a_star_that_stands_in_no_room_has_the_look_too():
    star = STARlet(simulation=True)
    star.deck.assign_child_resource(Trough_CAR_5R60_A00(name="troughs"), track=10)
    viewer = show_star(a_viewer(star))
    await viewer.start()
    try:
        views = json.loads(await get(viewer.fs_port, "/plr_look/settings.json"))["views"]
        assert views[0]["name"] == "At the deck" and views[0]["box"][0][0] == pytest.approx(star.deck.location.x + star.deck.children[-1].location.x)
    finally:
        await viewer.stop()


async def test_the_files_of_the_arm_can_be_read_before_the_setup():
    """PyLabRobot makes the arm and the channels in setup(). Then the page must ask for the same addresses that it has read before."""
    room, star = robot_in_a_room()
    viewer = show_star(a_viewer(room))
    await viewer.start()
    try:
        soon = set(json.loads(await get(viewer.fs_port, "/plr_look/settings.json"))["soon"])
        before = {model["mesh"]["url"] for model in viewer._scene_message()["models"] if model.get("mesh")}
        await star.setup()
        after = {model["mesh"]["url"] for model in viewer._scene_message(rebuild=True)["models"] if model.get("mesh")}
        assert len(after - before) > 10 and after - before <= soon
        models = {model.get("model") for model in viewer._scene_message()["models"]}
        assert star.deck.model == "starlet_autoload_tray_belt_frame" and star.deck.model in models, "the belt of the loader, and no longer the cover over it"
    finally:
        await viewer.stop()


async def test_a_room_without_a_star_can_be_shown():
    viewer = show_star(a_viewer(Resource("room", 1000, 1000, 500)))
    await viewer.start()
    try:
        assert [one["box"] for one in json.loads(await get(viewer.fs_port, "/plr_look/settings.json"))["views"]] == [None]
    finally:
        await viewer.stop()


@pytest.fixture
async def front():
    """For `in_node`, which wants something with a `url`."""
    viewer = show_star(a_viewer(robot_in_a_room()[0]))
    await viewer.start()
    yield viewer
    await viewer.stop()


SPREAD = """
import { inside, spread, wayOf } from "./spread.js";
const seen = {};
seen.roomForAll = spread([0, 40, 90], 20);
seen.over_the_plate = spread([100, 104, 108, 112, 116, 120, 124, 128], 20); // 9 mm between the channels are 4 pixels here
seen.over_the_trough = spread([0, 25, 50, 75, 127, 152, 177, 202], 20);
// The channels come together from wide to narrow, as on the way from the arm's rest to a plate, and one of them runs ahead.
let [closest, jump, before] = [Infinity, 0, null];
for (let step = 0; step <= 400; step++) {
  const share = step / 400;
  const wanted = Array.from({ length: 8 }, (_, k) => 300 * share + k * (30 - 26 * share) + (k === 4 ? 14 * Math.sin(3 * share) : 0));
  const now = spread(wanted, 20);
  now.slice(1).forEach((at, k) => (closest = Math.min(closest, at - now[k])));
  if (before) jump = Math.max(jump, ...now.map((at, k) => Math.abs(at - before[k])));
  before = now;
}
Object.assign(seen, { closest, jump });
seen.leftEdge = inside([-30, -10, 10], 5, 500);
seen.rightEdge = inside([470, 490, 510], 5, 500);
seen.free = inside([100, 120], 5, 500);
seen.ways = [wayOf(100, 20, "x"), wayOf(10, 100, "x"), wayOf(60, 70, "x"), wayOf(60, 70, "y"), wayOf(100, 20, "y")];
console.log(JSON.stringify(seen));
"""


async def test_the_numbers_never_cover_each_other_and_keep_their_order(front, tmp_path):
    seen = await in_node(front, tmp_path, SPREAD, {"spread.js": "/plr_look/spread.js"})
    assert seen["roomForAll"] == [0, 40, 90], "with room enough each stands right over its channel"
    assert seen["over_the_plate"] == [44, 64, 84, 104, 124, 144, 164, 184], "a row around the middle of the channels"
    assert seen["over_the_trough"] == [0, 25, 50, 75, 127, 152, 177, 202], "the gap over the wall of the trough stays a gap"
    assert seen["closest"] >= 20 - 1e-9
    assert seen["jump"] < 2, "small steps of the channels are small steps of the numbers"
    assert seen["leftEdge"] == [5, 25, 45] and seen["rightEdge"] == [460, 480, 500] and seen["free"] == [100, 120]
    assert seen["ways"] == ["x", "y", "x", "y", "x"], "between the two ways nothing changes, so it does not flicker"


CUT = """
import * as THREE from "./three.js";
import { corners, cutAt } from "./cut_shape.js";
const box = new THREE.BoxGeometry(100, 10, 200).translate(0, 0, 100);
const all = corners(box, new THREE.Matrix4().makeTranslation(0, 0, 50)); // from 50 to 250
const area = (triangles) => triangles.reduce((sum, [a, b, c]) => sum + b.point.clone().sub(a.point).cross(c.point.clone().sub(a.point)).length() / 2, 0);
const parts = all.map((one) => cutAt(one, 110));
const [low, high] = [parts.flatMap((one) => one.low), parts.flatMap((one) => one.high)];
const heights = (triangles) => triangles.flat().map(({ point }) => point.z);
low.flat().forEach(({ point }) => point.setZ(0)); // moving the one side leaves the other alone
console.log(JSON.stringify({ whole: area(all), high: area(high), from: Math.min(...heights(high)), to: Math.max(...heights(high)), sharp: high.flat().every(({ normal }) => Math.abs(normal.length() - 1) < 1e-6) }));
"""


async def test_the_window_is_cut_at_its_hinge_and_nothing_is_lost(front, tmp_path):
    seen = await in_node(front, tmp_path, CUT, {"three.js": "/vendor/three.core.min.js", "cut_shape.js": "/plr_look/cut_shape.js"})
    assert seen["whole"] == pytest.approx(2 * (100 * 200 + 10 * 200 + 100 * 10))
    assert seen["high"] == pytest.approx(2 * (100 * 140 + 10 * 140) + 100 * 10) and [seen["from"], seen["to"]] == [110, 250] and seen["sharp"]


# What a person would read off the page: the numbers from left to right, the smallest step between two, and how far each number (when it is printed on
# its tube) or the end of its line (when all stand in a row) is from its own channel.
READ = """(async () => {
  const [T, r, w] = await Promise.all(["three", "/renderer.js", "/world.js"].map((name) => import(name.startsWith("/") ? location.origin + name : name)));
  await new Promise((done) => { let n = 6; const step = () => (n-- ? requestAnimationFrame(step) : done()); step(); });
  const tags = [...document.querySelectorAll("#plr-look-channels > span")].filter((tag) => tag.style.display !== "none");
  const ends = [...document.querySelectorAll("#plr-look-channels circle")];
  const printed = tags.map((tag) => tag.classList.contains("printed"));
  const picture = r.viewportEl.getBoundingClientRect();
  const off = tags.map((tag, k) => {
    if (tag.classList.contains("all")) return 0; // one tag for all of them, from far away
    const at = new T.Vector3(4.5, 4.5, printed[k] ? 22 : 0).applyMatrix4(w.world.matrices[w.world.names.findIndex((name) => name.endsWith(`pipette_channel_${tag.textContent}`))]).project(r.camera);
    const [x, y] = [((at.x + 1) / 2) * picture.width, ((1 - at.y) / 2) * picture.height];
    const own = tag.getBoundingClientRect();
    if (printed[k]) return Math.hypot(own.left + own.width / 2 - picture.left - x, own.top + own.height / 2 - picture.top - y);
    return Math.hypot(((at.x + 1) / 2) * picture.width - ends[k].getAttribute("cx"), ((1 - at.y) / 2) * picture.height - ends[k].getAttribute("cy"));
  });
  const boxes = tags.map((tag) => tag.getBoundingClientRect());
  const order = tags.map((_, k) => k).sort((a, b) => boxes[a].left - boxes[b].left);
  return {
    read: order.map((k) => tags[k].textContent).join(""),
    apart: Math.min(...order.slice(1).map((k, n) => boxes[k].left - boxes[order[n]].right)),
    off: Math.max(...off),
    onTop: tags.every((tag, k) => boxes[k].top >= picture.top && boxes[k].left >= picture.left && boxes[k].right <= picture.right),
    printed: printed.every(Boolean),
    signs: [...document.querySelectorAll("#plr-look-channels > output")].filter((sign) => sign.style.display !== "none").map((sign) => sign.textContent),
    balls: (await import(location.origin + "/marks.js")).halos?.visible ?? false,
  };
})()"""


@pytest.mark.slow
async def test_in_a_real_browser_each_number_belongs_to_its_channel_on_the_whole_way():
    if not find_chrome():
        pytest.skip("no Chrome here")
    room, star = robot_in_a_room()
    troughs = Trough_CAR_5R60_A00(name="troughs")
    troughs[0] = hamilton_1_trough_60mL_Vb(name="buffer")
    star.deck.assign_child_resource(troughs, track=10)
    set_volume_tracking(True)
    troughs[0].resource.tracker.set_volume(12_340)
    await star.setup()
    viewer = show_star(a_viewer(room))
    await viewer.start()
    try:
        async with _Chrome(1536, 700) as chrome:
            await chrome.call("Page.enable")
            await chrome.call("Page.navigate", {"url": viewer.url})
            await chrome.until("window.plrLook?.seen && !document.body.classList.contains('plr-preparing')", 90)
            channels = star.driver.pipettes.resources
            starts = [channel.location for channel in channels]
            ends = [Coordinate(at.x, 330 - 9 * k - (9.6 if k > 3 else 0), at.z - 100) for k, at in enumerate(starts)]    # over the wall of a trough
            for step in range(6):
                for channel, a, b in zip(channels, starts, ends):
                    channel.location = Coordinate(*(getattr(a, k) + (getattr(b, k) - getattr(a, k)) * step / 5 for k in "xyz"))
                seen = await chrome.ask(READ)
                if step < 5 and seen["read"] == "":
                    continue                # up there the arm stands before the channels, and what one does not see has no number
                assert seen["read"] == "01234567" and seen["signs"] == ["12.34 mL"], (step, seen)
                assert seen["apart"] >= (-1 if seen["printed"] else 0) and seen["off"] < 1 and seen["onTop"] and not seen["balls"], (step, seen)
            assert seen["printed"], "over the trough each number stands on its own tube"
            await chrome.ask("[...document.querySelectorAll('#plr-look-views button')].find((one) => one.textContent === 'Whole robot').click()")
            await asyncio.sleep(2)
            seen = await chrome.ask(READ)               # from far away eight lines would meet in one point
            assert seen["read"] == "0\u20137" and not seen["printed"] and seen["onTop"], seen
    finally:
        await viewer.stop()


LOOKS = """(async () => {
    const at = (path) => import(location.origin + path);
    const [{ meshRoots, modelMeshes }, { world }, { view }] = await Promise.all(["/drawn.js", "/world.js", "/renderer.js"].map(at));
    const tips = meshRoots.filter((root) => world.models[world.modelOf[root.userData.index]].category === "tip");
    const held = [];
    for (const root of tips) root.traverse((mesh) => mesh.isMesh && held.push([mesh.material.transparent, mesh.material.opacity]));
    let bench = null, steel = 0;
    view.traverse((mesh) => {
        if (mesh.userData.bench) { mesh.geometry.computeBoundingBox(); bench = [mesh.geometry.boundingBox.min.z, mesh.geometry.boundingBox.max.z]; }
        if (mesh.material?.name === "steel_sheet" && mesh.material.anisotropy > 0 && mesh.material.map) steel += 1;
    });
    const lying = world.names.flatMap((name, k) => (/_trash$/.test(world.names[world.parentOf[k]] ?? "") ? [[name, ...world.matrices[k].elements.slice(8, 11)]] : []));
    return { held, bench, steel, lying };
})()"""


@pytest.mark.slow
async def test_the_page_shows_steel_a_bench_solid_tips_and_the_tips_in_the_waste():
    """The page begins with a look from straight above, where PyLabRobot makes all that hangs on the arm half transparent: it must not stay so. And a tip
    that lies in the bag has two turns: the picture and PyLabRobot must agree on their order."""
    if not find_chrome():
        pytest.skip("no Chrome on this computer")
    room, star = robot_in_a_room()
    carrier = hamilton_tip_carrier_L5(name="racks")
    carrier[0] = rack = hamilton_96_tiprack_300uL_filter(name="rack")
    star.deck.assign_child_resource(carrier, track=3)
    await star.setup()
    viewer = show_star(a_viewer(room))
    tips = [rack.get_item(k).get_tip() for k in range(8)]
    for tip in tips:
        place = tip.get_location_wrt(star)
        tip.unassign()
        throw(star, tip, Coordinate(916, 400 + place.y / 10, 320)).at(9)
    await star.pipettes.pick_up_tips(rack["A2:H2"])
    await viewer.start()
    try:
        async with _Chrome(1000, 600) as chrome:
            await chrome.call("Page.enable")
            await chrome.call("Page.navigate", {"url": viewer.url})
            await chrome.until("window.plrLook?.seen && !document.body.classList.contains('plr-preparing')", 90)
            seen = await chrome.ask(LOOKS)
        assert len(seen["held"]) == 8 and all(one == [False, 1] for one in seen["held"])
        assert seen["bench"] == pytest.approx([-900, 0], abs=1) and seen["steel"] >= 3
        assert len(seen["lying"]) == 8
        for name, *up in seen["lying"]:
            tip = star.get_resource(name)
            assert up == pytest.approx([row[2] for row in tip.get_absolute_rotation().get_rotation_matrix()], abs=1e-3), name
    finally:
        await viewer.stop()


def a_finding(kind="collision") -> Finding:
    channel = Box("STARlet_pipette_channel_4", 1095, 300, 300, (8.6, 8.6, 60))
    return Finding(kind, "STARlet_pipette_channel_4", "plate_carrier", (1095.0, 300.0, 275.0), 11.6, 0.0 if kind == "collision" else 0.42, 0.5, 0.4,
                   (channel, Box("plate_carrier", 1095, 400, 230, (135, 497, 90))))


async def test_what_a_check_has_found_is_on_the_page_in_plain_words():
    viewer = a_viewer(robot_in_a_room()[0])
    with pytest.raises(ValueError, match="show_star"):
        show_findings(viewer, [a_finding()])
    show_star(viewer)
    show_findings(viewer, [a_finding(), a_finding("very close")])
    await viewer.start()
    try:
        assert 'src="/collisions/collisions.js"' in await get(viewer.fs_port)
        hit, near = json.loads(await get(viewer.fs_port, "/collisions/findings.json"))
        assert hit["text"] == "Channel 4 would hit plate carrier, 12 mm deep." and hit["part"] == "channel 4" and hit["at"] == [1095.0, 300.0, 275.0]
        assert near["text"] == "Channel 4 comes very close to plate carrier: 0.4 mm are left."
        show_findings(viewer, [a_finding()], say=lambda finding: "In my own words.")
        assert json.loads(await get(viewer.fs_port, "/collisions/findings.json"))[0]["text"] == "In my own words."
        show_findings(viewer, [])
        assert json.loads(await get(viewer.fs_port, "/collisions/findings.json")) == []
    finally:
        await viewer.stop()


@pytest.mark.parametrize("name, words", [("STARlet_pipette_channel_12", "channel 12"), ("tips_tipspot_A1#0", "the tip from A1 of tips"), ("STARlet_left_x_arm", "the arm"),
                                         ("STARlet_deck_waste_block", "the waste block"), ("my_plate", "my plate")])
def test_names_of_the_tree_become_words(name, words):
    assert named(name) == words


async def test_the_page_knows_what_the_camera_must_not_go_through():
    room, star = robot_in_a_room()
    viewer = show_star(a_viewer(room))
    await viewer.start()
    try:
        settings = json.loads(await get(viewer.fs_port, "/plr_look/settings.json"))
        assert settings["levels"] == [pytest.approx(star.deck.get_absolute_location().z + 100), pytest.approx(0)]
        [(low, high)] = settings["walls"]
        assert low[0] > star.deck.get_absolute_location().x + 900 and high[1] - low[1] > 600 and high[2] - low[2] > 600, "the closed sheet at the right"
        arm = next(view for view in settings["views"] if view["name"] == "Channels and arm")
        assert arm["along"], "it goes along with the arm"
    finally:
        await viewer.stop()
