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
PICK = "world.childrenOf[index].length === 0 ||"
PICK_SOLID = f"window.plrLook?.stopsClick?.(index) || {PICK}"
# PyLabRobot selects with a double click. One click is enough here, see `click` in static/click.js; a double click takes the part under the mouse.
CLICK = "if (performance.now() - panelOpenedAt > PANEL_GUARD_MS) clearSelection();"
ONE_CLICK = f"if (window.plrLook?.click) window.plrLook.click(event, pick, select, clearSelection);\n  else {CLICK}"
TWICE = "if (selected === hit.index && infoPanel?.isConnected) {"
TWICE_STAYS = "if (selected === hit.index && infoPanel?.isConnected && !window.plrLook?.click) {"
# The page needs no samples of its own: the picture that comes onto it has soft edges already, see static/surface.js.
SAMPLES = "antialias: true,"
ONE_SAMPLE = "antialias: false,"
Point = Tuple[float, float, float]


@dataclass(frozen=True)
class View:
    """A `box` (two corners in mm), or everything. `from_` is the direction in which the camera stands. `open_`: what is more than so many mm
    nearer to the camera than the middle of the box is cut open: a roof, a bridge over a deck. `whole`: a resource that is never cut, with all that
    stands in it.

    With `eye` and `at` it is a place where a person could stand: the camera is at `eye` and looks at `at` (mm in the room; it sees 30 degrees up
    and down). Then nothing is cut open."""
    name: str
    box: Optional[Tuple[Point, Point]] = None
    from_: Point = (-0.45, -1, 0.7)
    open_: Optional[float] = None
    whole: Optional[str] = None
    eye: Optional[Point] = None
    at: Optional[Point] = None


@dataclass(frozen=True)
class Row:
    """One of two rows of machines, with a rail between them. The camera stands in the direction `from_`, seen from the rail, and looks at the
    machines on the other side of it. Those on its own side are not shown; `note` is the line on the page that says so."""
    name: str
    from_: Point
    note: str


@dataclass(frozen=True)
class Follow:
    """Something besides plates and arms that the camera can go along with: the resource `name`, for example a pipette. It appears as "Follow
    LABEL" in the menu. `around`: mm that are shown around it; `below`: the camera looks at a point so many mm under its middle. `from_`: where the
    camera stands when it must go nearer. The camera goes along sideways; up and down only when the thing would leave the picture: a pipette goes up
    and down all the time. What stands before it is cut open, but not `whole`: names of resources that the thing is a part of, or that it works at.

    With `eye` the camera begins so many mm (x, y, z) beside the thing, near enough that nothing stands between them. Then nothing is cut open and
    nothing becomes glass. `also`: things whose info window has the button "Follow", too. `hands`: parts of the thing that can hold something, such as
    the places for tips: the camera looks at those that do. `alone`: as `eye`, for when only one of them holds something; the camera turns there softly."""
    name: str
    label: str
    around: float = 300
    below: float = 0
    from_: Point = (-0.5, -1, 0.5)
    whole: Sequence[str] = ()
    eye: Optional[Point] = None
    also: Sequence[str] = ()
    hands: Sequence[str] = ()
    alone: Optional[Point] = None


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
                places: Sequence[View] = (), follow: Sequence[Follow] = (), near: Optional[Point] = None, one_machine: bool = False) -> Addon:
    """The page begins with the view `start`. All machines of the tree are in a menu beside it.

    `names`: a resource -> the name for its block and for the menu. `sides`: a machine -> the direction in which the camera shall stand;
    without it, in front of the machine. The camera goes a little further round when something stands in the way.
    `furniture`: categories of resources that stand in the room and are no machines.
    `follow_from`: the direction of the camera when it begins to follow the plate; what stands in the way is cut open.
    `look_into`: a machine -> what to show in it.
    `more`, `rows`: each of them gets a button beside the one for `start`.
    `places`: views that stand in the menu, for a lab with one large machine: the menu then has them in place of the machines. What stands before
    the box of such a view is cut open. `follow`: what the camera can follow besides plates and arms.
    `near`: how far the camera stands from the place of a collision or a remark (mm: x, y, z). Without it, it looks for a free side from farther
    away, and cuts open what is in between.
    `one_machine`: a small lab, in which one looks at small things. Tips and tubes stay models also from far away, the camera does not go below what
    it looks at, and the menu has no entry for programmers.
    The camera can follow each plate that is in the menu. `spare`: beginnings of names of plates that are not, such as a pile of new ones.
    """
    def sent(view: View) -> dict:
        """What the page gets. The two that few views have are left out when they are not used."""
        more = {name: value for name, value in (("open", view.open_), ("whole", view.whole), ("eye", view.eye), ("at", view.at)) if value is not None}
        return {"name": view.name, "box": view.box, "from": view.from_, **more}
    views = [sent(view) for view in (start, *more)]
    settings = {"views": views, "rows": [{"name": row.name, "from": row.from_, "note": row.note} for row in rows], "spare": list(spare),
                "names": dict(names or {}),
                "sides": dict(sides or {}), "furniture": list(furniture), "follow_from": follow_from,
                "look_into": {name: {"parts": list(one.parts), "from": one.from_, "above": one.above, "keep": one.keep}
                              for name, one in (look_into or {}).items()}}
    if places:
        settings["places"] = [sent(view) for view in places]
    if follow:
        settings["follow"] = [{"name": one.name, "label": one.label, "around": one.around, "from": one.from_, "whole": [*one.whole, one.name],
                               "below": one.below, "eye": one.eye, "also": list(one.also), "hands": list(one.hands),
                               "alone": one.alone} for one in follow]
    if near:
        settings["near"] = near
    if one_machine:
        settings["one_machine"] = True
    return Addon("plr_look", STATIC, {"settings.json": lambda: settings}, changes={"/renderer.js": (SAMPLES, ONE_SAMPLE), "/tools.js": ((PICK, PICK_SOLID), (HITS, HITS_BY_SIGHT), (CLICK, ONE_CLICK), (TWICE, TWICE_STAYS))})


# What our scripts use of PyLabRobot's page, besides the names that they import: file -> texts. A test looks whether all of it is still there.
LANDMARKS: Dict[str, List[str]] = {
    "/": ['id="home-button"', "<main>", '"three"', 'id="sidepanel"', 'id="toolbar-tree-btn"', 'id="toolbar-search-btn"', 'id="toolbar-right-toggle"'],
    "/app.js": ["plrViewer", "resources: () =>", "for (const name of [...hiddenNames]) setHidden(name, true)"],
    "/appearance.js": ["entry.detailVisible = ", "userData.planOnly", "entry.modelDrawn", "entry.standsIn = fills"],
    "/models.js": ["for (const mesh of built.meshes) {", "remember(index, mesh, slot, mesh.userData.at)", "mesh.userData.asModelled = "],
    "/boxes.js": ["entry.modelIndex = ", "entry.instances = ", "edges: ", "overlays: "],
    "/frame.js": ["view.userData.roomEnvironment", "for (const prepare of preparers) prepare();", "renderer.render(view, cameraNow())"],
    "/live.js": ['kind: "moves"', "hiddenNames.add(name)"],
    "/marks.js": ["floorLines.renderOrder = -2", "line.renderOrder = -1", "RingGeometry"],
    "/renderer.js": ["HemisphereLight", "DirectionalLight", "PerspectiveCamera(45", "camera.updateProjectionMatrix()"],
    "/vendor/ViewHelper.js": ["const dim = 128;", "renderer.render( this, orthoCamera );"],
    "/tree.js": ['sidepanel.classList.toggle("collapsed", showing)'],
    "/vendor/three.webgpu.min.js": ["NeutralToneMapping", "MeshStandardNodeMaterial", "TSL", "_getFrameBufferTarget()", "this._frameBufferTarget=null", "async compileAsync(", "maskNode", "fromMaterial(", "instanceStart", "renderGroup"]}
