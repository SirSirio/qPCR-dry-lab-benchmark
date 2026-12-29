"""The better look of PyLabRobot's 3D viewer. How it looks was judged by eye in a real browser; here only what the page gets, and
whether everything is still there that our scripts use."""

import asyncio
import json
import pathlib
import re
import shutil
import subprocess
import urllib.request

import pytest
from pylabrobot.resources import Resource
from pylabrobot.visualizer3D import Viewer3D

from src.cell.screen.lab_look import lab_look
from src.plr_collisions.front import Front
from src.plr_look import LookInto, Row, View, better_look
from src.plr_look.look import HITS_BY_SIGHT, LANDMARKS, ONE_CLICK, PICK_SOLID, STATIC, TWICE_STAYS
from tests_cell.test_machines_stand import make

IMPORT = re.compile(r'^import (?:\* as \w+|\{([^}]*)\}) from "(/[^"]+|\./[^"]+)";', re.MULTILINE)


@pytest.fixture
async def front(capsys):
    look = better_look(View("All", from_=(0, -1, 0.5)), names={"post": "The post"}, sides={"post": (1, 0, 0)}, furniture=["rack"],
                       look_into={"post": LookInto(["foot"], (0, -1, 1), above=20, keep=50)},
                       more=[View("Top", from_=(0, 0, 1))], rows=[Row("Left", (1, 0, 0), "No right")], spare=["new"])
    front = Front(Viewer3D(Resource("room", 2000, 1000, 1000), fs_port=18348, ws_port=18132, open_browser=False), [look])
    await front.start()
    yield front
    await front.stop()


async def get(front, path) -> str:
    def ask():
        with urllib.request.urlopen(front.url.split("/#")[0] + path, timeout=5) as answer:
            return answer.read().decode("utf-8").replace("\r\n", "\n")          # Git may have written Windows line ends
    return await asyncio.to_thread(ask)


async def test_the_page_gets_the_scripts_and_the_settings(front):
    page = await get(front, "/")
    assert 'src="/plr_look/plr_look.js"' in page and 'href="/plr_look/plr_look.css"' in page
    for script in STATIC.glob("*.js"):
        assert await get(front, f"/plr_look/{script.name}") == script.read_text(encoding="utf-8")
    settings = json.loads(await get(front, "/plr_look/settings.json"))
    assert settings == {"views": [{"name": "All", "box": None, "from": [0, -1, 0.5]}, {"name": "Top", "box": None, "from": [0, 0, 1]}],
                        "rows": [{"name": "Left", "from": [1, 0, 0], "note": "No right"}], "spare": ["new"], "names": {"post": "The post"},
                        "sides": {"post": [1, 0, 0]}, "furniture": ["rack"], "follow_from": [0.55, 0.1, 1],
                        "numbers": False, "menu": True, "closed_panels": False, "beside": [], "solid": False, "hood": None,
                        "look_into": {"post": {"parts": ["foot"], "from": [0, -1, 1], "above": 20, "keep": 50}}}


async def test_pylabrobots_page_still_has_what_the_scripts_use(front):
    """If an update of PyLabRobot changes one of these names, this fails and not the page."""
    for path, texts in LANDMARKS.items():
        page = await get(front, path)
        for text in texts:
            assert text in page, (path, text)
    tools = await get(front, "/tools.js")
    assert PICK_SOLID in tools and HITS_BY_SIGHT in tools
    # A tip in the waste is tilted and turned. The picture has to do both in the order of `Rotation` of PyLabRobot, and it has two places for that.
    assert (await get(front, "/world.js")).count('order = "ZYX"') == 2
    imported = 0
    for script in STATIC.glob("*.js"):
        for names, path in IMPORT.findall(script.read_text(encoding="utf-8")):
            theirs = await get(front, path if path.startswith("/") else f"/plr_look/{path[2:]}")
            for name in filter(None, (name.strip() for name in names.split(","))):
                assert re.search(rf"export (?:let|const|(?:async )?function|class) {name}\b", theirs), (script.name, path, name)
                imported += 1
    assert imported > 15


def test_every_machine_has_a_name_for_the_menu():
    names = lab_look("g").data["settings.json"]()["names"]
    assert "camera_reader" in lab_look("f").data["settings.json"]()["sides"], "there its front is not to be seen from the arm"
    machines = {thing.name for thing in make("g").tree.children if thing.category not in ("stand", "rail")}
    assert machines <= set(names) and set(names) - machines == {"arm"}, "the arm comes when the lab starts"


async def in_node(front, folder, scene: str, files: dict[str, str]):
    """What a script prints: `scene` is its file in this folder, or its text. `files`: its other files -> their address in the page, or their text."""
    if not shutil.which("node"):
        pytest.skip("no Node here")
    for name, source in files.items():
        text = await get(front, source) if source.startswith("/") else source
        (folder / name).write_text(re.sub(r'from "/', 'from "./', text).replace('from "three"', 'from "./three.js"'), encoding="utf-8")
    (folder / "package.json").write_text('{"type": "module"}')
    text = scene if "\n" in scene else pathlib.Path(__file__).with_name(scene).read_text(encoding="utf-8")
    (folder / "scene.js").write_text(text, encoding="utf-8")
    done = await asyncio.to_thread(subprocess.run, ["node", str(folder / "scene.js")], capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


OF_THE_VIEWER = {"three.js": "/vendor/three.core.min.js", **{name: f"/{name}" for name in ("constants.js", "drawn.js", "world.js")}}


async def test_a_click_takes_what_one_sees_and_not_the_box_of_a_rack(front, tmp_path):
    """Our pick.js with PyLabRobot's own modules, in Node, if there is Node on this computer. The scene: pick_by_sight.mjs."""
    seen = await in_node(front, tmp_path, "pick_by_sight.mjs", {**OF_THE_VIEWER, "pick.js": "/plr_look/pick.js", "cut.js": "/plr_look/cut.js"})
    assert seen["machine"] == ["machine", 1300]         # through the air of the rack, and through the glass before it
    assert seen["post"] == ["rack", 1000] and seen["shelf"] == ["rack", 1000]
    assert seen["block"] == ["block", 1000]
    assert seen["behind"] == ["machine", 1600]
    assert seen["throughThePost"] == ["machine", 1300] and seen["besideTheWindow"] == ["rack", 1000]      # a window for what lies behind it
    assert seen["staysWhole"] == ["rack", 1000]                         # such as an arm that carries the plate
    assert seen["windowIsShut"] == ["rack", 1000]
    assert seen["wearsTheWindow"] == [True, True, False, False, False, False] and seen["nobodyWearsIt"] is False
    assert seen["neverTheThingItself"] == ["machine", 1300]
    assert seen["glassMachine"] == ["machine", 1100] and seen["machineBeforeRack"] == ["machine", 1600] and seen["glassRack"] == ["rack", 1000]
    assert seen["wall"] is None and seen["withoutRack"] is None        # the walls of the room are never meant


SWITCH = """
import { hiddenNames } from "./drawn.js";
export const switched = [];
export const setHidden = (name, hidden) => (switched.push(name), hidden ? hiddenNames.add(name) : hiddenNames.delete(name));
"""


async def test_a_view_of_one_row_takes_the_other_row_away(front, tmp_path):
    """Our rows.js with PyLabRobot's own modules. The scene: rows_of_machines.mjs."""
    seen = await in_node(front, tmp_path, "rows_of_machines.mjs", {**OF_THE_VIEWER, "live.js": SWITCH, "room.js": "/plr_look/room.js", "rows.js": "/plr_look/rows.js"})
    assert seen["front"] == {"hidden": ["back shelf", "back reader"], "from": [1000, 100, 0], "to": [1400, 1200, 400], "along": 1}
    assert seen["newScene"] == ["back shelf", "back reader", "new lamp"]            # the numbers in the tree have changed, the names have not
    assert seen["lateModel"] == ["back reader", "back shelf", "front shelf", "new lamp"] and seen["nothingNew"] == []
    assert seen["ownerIsStronger"] is False and seen["partThatMoves"] is False
    assert seen["back"] == ["front reader"]                 # the stacker stands across the line, and the shelf was hidden before
    assert seen["all"] == [[], ["front shelf"], None]


async def test_the_camera_comes_softly_and_does_not_lose_what_it_follows(front, tmp_path):
    seen = await in_node(front, tmp_path, "chase.mjs", {"three.js": "/vendor/three.core.min.js", "chase.js": "/plr_look/chase.js"})
    assert seen["arrives"] == [1000, 1000] and seen["beginsSoftly"]
    assert not seen["shootsOver"] and not seen["turnsBack"]
    assert 400 < seen["staysBehind"] < 500
    assert seen["inside"] == [0, 0, 0] and seen["outside"] == [100, 0, -50] and seen["deeper"] == [0, 0, 0]
    assert seen["wide"] == 80 and seen["wall"] == [30, 0, 50]


def test_what_waits_in_a_pile_is_not_in_the_menu():
    """The camera can follow P1 and N1, but the menu would be long with the new plates in the stacker and the plates on the shelves."""
    spare = tuple(lab_look("g").data["settings.json"]()["spare"])
    plates = [thing.name for thing in make("g").tree.get_all_children() if thing.category == "plate"]
    assert plates and all(name.startswith(spare) for name in plates) and not "N1".startswith(spare)


GLASS = """
import { glassOf } from "./solid.js";
import { edgesOf, howMany } from "./edges.js";
import { buildWorld, setWorld, world } from "./world.js";

const mesh = { url: "x" };
const things = { // name: [category, size, parent, has a model]
  room: ["facility", [5000, 2000, 2000], null, true], rack: ["stand", [1000, 700, 2000], "room", true], tips: ["tip_rack", [120, 80, 20], "rack", true],
  track: ["rail", [2000, 200, 100], "room", true], carriage: ["machine_part", [200, 200, 50], "track", true], arm: ["device", [200, 200, 10], "carriage", false],
  group: [undefined, [500, 500, 900], "room", false], incubator: ["incubator", [500, 500, 900], "group", true], shovel: ["machine_part", [100, 150, 50], "incubator", true],
  incubator_front: ["machine_part", [490, 100, 890], "incubator", true], incubator_gate: ["machine_part", [200, 10, 170], "incubator", true],
  plate: ["plate", [127, 85, 14], "shovel", false], robot: ["device", [1100, 700, 900], "room", true], deck: ["deck", [1000, 650, 300], "robot", true],
};
const names = Object.keys(things);
const models = names.map((name) => { const [category, [size_x, size_y, size_z], , drawn] = things[name]; return { category, size_x, size_y, size_z, ...(drawn && { mesh }) }; });
const zeros = Buffer.from(new Float32Array(6 * names.length).buffer).toString("base64");
setWorld(buildWorld({ models, instances: { names, model: names.map((_, k) => k), parent: names.map((name) => names.indexOf(things[name][2])), transforms: zeros } }));
const glass = Object.fromEntries(names.map((name, k) => [name, glassOf(k, new Set(["stand", "rail"]))]).filter(([, kind]) => kind));

// Two boxes, 100 mm and 4 mm wide, each corner given three times, as a file has it.
const places = [];
const corners = [];
for (const [at, w, d, h] of [[0, 4, 4, 50], [500, 100, 100, 100]])
  for (let axis = 0; axis < 3; axis++)
    for (const side of [0, 1]) {
      const start = places.length / 3;
      for (const [a, b] of [[0, 0], [1, 0], [1, 1], [0, 1]]) {
        const point = [];
        point[axis] = side; point[(axis + 1) % 3] = a; point[(axis + 2) % 3] = b;
        places.push(at + point[0] * w, point[1] * d, point[2] * h);
      }
      corners.push(...(side ? [0, 1, 2, 0, 2, 3] : [0, 2, 1, 0, 3, 2]).map((k) => start + k));
    }
const { points, widths } = edgesOf(places, corners, 35);
console.log(JSON.stringify({ glass, edges: points.length / 6, widths: [...new Set(widths)], first: points[0] >= 500, wide: howMany(widths, 50), all: howMany(widths, 1), none: howMany(widths, 500) }));
"""


async def test_housings_are_glass_and_what_moves_stays_solid(front, tmp_path):
    seen = await in_node(front, tmp_path, GLASS, {**OF_THE_VIEWER, "solid.js": "/plr_look/solid.js", "edges.js": "/plr_look/edges.js"})
    assert seen["glass"] == {"rack": "furniture", "incubator": "machine", "incubator_front": "machine", "incubator_gate": "cover", "robot": "machine"}
    assert seen["edges"] == 24 and seen["widths"] == [100, 4] and seen["first"], "twelve for each box, none across a face, the wide box first"
    assert [seen["wide"], seen["all"], seen["none"]] == [12, 24, 0]


CLICKS = """
import { click } from "./click.js";
import { panel } from "./panel.js";
const taken = {};
for (const [name, selected, under] of [["arm on the rail", 0, 2], ["part of the arm", 2, 3], ["plate in the hand", 2, 4], ["machine again", 2, 2], ["empty", 2, -1]]) {
  panel.selected = selected;
  taken[name] = null;
  click({ detail: 1 }, () => (under < 0 ? null : { index: under }), (index) => (taken[name] = index), () => (taken[name] = "nothing"));
}
console.log(JSON.stringify(taken));
"""
CLICK_WORLD = """
const models = ["rail", "carriage", "device", "link", "plate"].map((category) => ({ category }));
export const modelOf = (index) => models[index];
export const world = { parentOf: [-1, 0, 1, 2, 3] };
"""


async def test_a_click_takes_the_arm_although_its_rail_is_selected(front, tmp_path):
    if not shutil.which("node"):
        pytest.skip("no Node here")
    text = (await get(front, "/plr_look/click.js")).replace('import * as panel from "/panel.js"', 'import { panel } from "./panel.js"')
    files = {"click.js": re.sub(r'from "/', 'from "./', text), "world.js": CLICK_WORLD, "scene.js": CLICKS, "package.json": '{"type": "module"}',
             "panel.js": "export const panel = {};", "renderer.js": "export const renderer = { domElement: { addEventListener() {} } };"}
    for name, content in files.items():
        (tmp_path / name).write_text(content, encoding="utf-8")
    done = await asyncio.to_thread(subprocess.run, ["node", str(tmp_path / "scene.js")], capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == {"arm on the rail": 2, "part of the arm": None, "plate in the hand": 4, "machine again": None, "empty": "nothing"}


async def test_one_click_is_enough_and_the_double_click_stays(front):
    tools = await get(front, "/tools.js")
    assert ONE_CLICK in tools and TWICE_STAYS in tools
    for name in ("pick(event)", "select(hit.index, true)", "viewHelper.handleClick(event)"):
        assert name in tools, name
