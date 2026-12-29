"""A calmer, clearer look for PyLabRobot's 3D viewer: light, floor, solid blocks with names, and a menu that leads to every machine.

    view = CollisionView(Viewer3D(tree, open_browser=False))        # or any other Front, see src/plr_collisions/front.py
    view.add(better_look(View("Whole lab"), names={"camera_reader": "Cytation 5"}))
    await view.start()

It knows nothing about our lab. What is shown how:

    a resource with a 3D model          only the model, without its box and lines
    a resource without one              a solid grey block with a soft edge; the name stands on it when it is 150 mm or more to all sides
    a block with something inside       is seen through while it is selected
    plates, racks of tips, carriers     as PyLabRobot draws them

No file of PyLabRobot is changed: the script works on the scene that the page has built, before each frame. Only two lines of its page get
an addition on the way to the browser, so that a click takes what one sees under the mouse (PICK and HITS).
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from src.plr_collisions.front import Addon

STATIC = Path(__file__).parent / "static"
# The viewer looks for what is under the mouse among boxes, and a click passes through every box that holds something. Our things are solid, and
# a rack is mostly air: so the drawn shape counts, see static/pick.js. Each change is a text of PyLabRobot's tools.js, and the new one.
HITS = "raycaster.intersectObjects(candidates, false).filter("
HITS_BY_SIGHT = f"(window.plrLook?.hits?.(raycaster, candidates) ?? {HITS[:-len('.filter(')]}).filter("
# The viewer keeps the files of models that it has read. Ours may lie there before their machine comes, see static/soon.js.
READ = "const parsedByUrl = new Map();"
PICK = "world.childrenOf[index].length === 0 ||"
PICK_SOLID = f"window.plrLook?.stopsClick?.(index) || {PICK}"
# PyLabRobot selects with a double click. One click is enough here, see `click` in static/click.js; a double click takes the part under the mouse.
CLICK = "if (performance.now() - panelOpenedAt > PANEL_GUARD_MS) clearSelection();"
ONE_CLICK = f"if (window.plrLook?.click) window.plrLook.click(event, pick, select, clearSelection);\n  else {CLICK}"
# PyLabRobot 1.0.0b1 turns a thing in the program first about x, then y, then z (rotation.py: Rz * Ry * Rx), and in its picture the other way round. For
# one turn it is the same. A tip that lies in the waste has two: tilted, then turned. In the picture all tips pointed the same way.
TURNS = "local.makeRotationFromEuler(euler);"
TURNS_LATER = "_localMatrix.makeRotationFromEuler(_localEuler);"
AS_IN_PYTHON = ((TURNS, 'euler.order = "ZYX"; ' + TURNS), (TURNS_LATER, '_localEuler.order = "ZYX"; ' + TURNS_LATER))
TWICE = "if (selected === hit.index && infoPanel?.isConnected) {"
TWICE_STAYS = "if (selected === hit.index && infoPanel?.isConnected && !window.plrLook?.click) {"
Point = Tuple[float, float, float]


@dataclass(frozen=True)
class View:
    """A `box` (two corners in mm), or everything. `from_` is the direction in which the camera stands."""
    name: str
    box: Optional[Tuple[Point, Point]] = None
    from_: Point = (-0.45, -1, 0.7)


@dataclass(frozen=True)
class Row:
    """One of two rows of machines, with a rail between them. The camera stands in the direction `from_`, seen from the rail, and looks at the
    machines on the other side of it. Those on its own side are not shown; `note` is the line on the page that says so."""
    name: str
    from_: Point
    note: str


@dataclass(frozen=True)
class LookInto:
    """The menu shows not the machine from outside, but these `parts` of it and what moves `above` them (mm), as on the deck of a pipetting
    robot. Everything that is more than `keep` mm nearer to the camera than their middle is cut open: a hood, a rack in front."""
    parts: Sequence[str]
    from_: Point
    above: float = 0
    keep: float = 300


def better_look(start: View = View("Everything"), names: Optional[Dict[str, str]] = None, sides: Optional[Dict[str, Point]] = None,
                furniture: Sequence[str] = ("stand", "rail"),
                follow_from: Point = (0.55, 0.1, 1),
                look_into: Optional[Dict[str, LookInto]] = None,
                more: Sequence[View] = (), rows: Sequence[Row] = (), spare: Sequence[str] = (),
                numbers: bool = False, menu: bool = True, closed_panels: bool = False, beside: Sequence[str] = (), solid: bool = False,
                hood: Optional[dict] = None) -> Addon:
    """The page begins with the view `start`. All machines of the tree are in a menu beside it.

    `names`: a resource -> the name for its block and for the menu. `sides`: a machine -> the direction in which the camera shall stand;
    without it, in front of the machine. The camera goes a little further round when something stands in the way.
    `furniture`: categories of resources that stand in the room and are no machines.
    `follow_from`: the direction of the camera when it begins to follow the plate; what stands in the way is cut open.
    `look_into`: a machine -> what to show in it.
    `more`, `rows`: each of them gets a button beside the one for `start`.
    The camera can follow each plate that is in the menu. `spare`: beginnings of names of plates that are not, such as a pile of new ones.
    `numbers`: the numbers of the pipetting channels are there from the start, and not only after a click on PyLabRobot's button for them.
    `menu`: the menu of the machines and the button for see-through. A page with one robot needs neither.
    `closed_panels`: PyLabRobot's panels with tips and gripper, which cover the picture, start closed; their buttons in the upper bar open them.
    `beside`: CSS selectors of panels that lie over the picture at its left or lower edge. The views are placed in what they leave free.
    `solid`: an arm that its model shows half transparent is solid, and window panes are clear glass instead of grey sheets.
    `hood`: the front window of a robot is folded up, see static/hood.js.
    """
    views = [{"name": view.name, "box": view.box, "from": view.from_} for view in (start, *more)]
    settings = {"views": views, "rows": [{"name": row.name, "from": row.from_, "note": row.note} for row in rows], "spare": list(spare),
                "names": dict(names or {}),
                "sides": dict(sides or {}), "furniture": list(furniture), "follow_from": follow_from,
                "numbers": numbers, "menu": menu, "closed_panels": closed_panels, "beside": list(beside), "solid": solid, "hood": hood,
                "look_into": {name: {"parts": list(one.parts), "from": one.from_, "above": one.above, "keep": one.keep}
                              for name, one in (look_into or {}).items()}}
    return Addon("plr_look", STATIC, {"settings.json": lambda: settings}, changes={"/models.js": ((READ, f"export {READ}"),), "/tools.js": ((PICK, PICK_SOLID), (HITS, HITS_BY_SIGHT), (CLICK, ONE_CLICK), (TWICE, TWICE_STAYS)), "/world.js": AS_IN_PYTHON})


# What our scripts use of PyLabRobot's page, besides the names that they import: file -> texts. A test looks whether all of it is still there.
LANDMARKS: Dict[str, List[str]] = {
    "/": ['id="home-button"', 'id="toolbar-halos-btn"', 'id="navbar-device-tools"', "<main>", '"three"', 'id="sidepanel"', 'id="toolbar-tree-btn"', 'id="toolbar-search-btn"', 'id="toolbar-right-toggle"'],
    "/app.js": ["plrViewer", "resources: () =>", "for (const name of [...hiddenNames]) setHidden(name, true)"],
    "/appearance.js": ["entry.detailVisible = ", "userData.planOnly", "entry.modelDrawn", "entry.standsIn = fills"],
    "/models.js": ["for (const mesh of built.meshes) {", "remember(index, mesh, slot, mesh.userData.at)", "mesh.userData.asModelled = "],
    "/boxes.js": ["entry.modelIndex = ", "entry.instances = ", "edges: ", "overlays: "],
    "/panel.js": ["export const hoverBox", "export function showHoverBox", "helper.renderOrder = OVERLAY_ORDER + 30"],
    "/tools.js": ['document.getElementById("hover-readout")', '[world.names[hit.index], model.type, model.model,', '"pointerleave"'],
    "/drawn.js": ["export function boxMatrix(matrix, sx, sy, sz, ox, oy, oz)"],
    "/frame.js": ["view.userData.roomEnvironment", "for (const prepare of preparers) prepare();", "renderer.render(view, cameraNow())"],
    "/live.js": ['kind: "moves"', "hiddenNames.add(name)"],
    "/device_tools.js": ['"dt-btn"', "`dt-panel mt-panel-"],
    "/marks.js": ["export let halos", "export let showHalos", "export let gridLabels", "export function buildGridMarks", "position % grid.label_every === 0", "arms.push({ group, frame, outline, line, index", "floorLines.renderOrder = -2", "line.renderOrder = -1", "RingGeometry"],
    "/renderer.js": ["HemisphereLight", "DirectionalLight", "PerspectiveCamera(45", "camera.updateProjectionMatrix()"],
    "/tree.js": ['sidepanel.classList.toggle("collapsed", showing)'],
    "/vendor/three.webgpu.min.js": ["NeutralToneMapping", "MeshStandardNodeMaterial", "TSL", "_getFrameBufferTarget()", "async compileAsync(", "maskNode", "fromMaterial(", "instanceStart", "renderGroup"]}
