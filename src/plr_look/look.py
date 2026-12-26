"""A calmer, clearer look for PyLabRobot's 3D viewer: light, floor, solid blocks with names, and buttons for good views.

    view = CollisionView(Viewer3D(tree, open_browser=False))        # or any other Front, see src/plr_collisions/front.py
    view.add(better_look([View("Whole lab"), View("Centrifuge", ["centrifuge"])], names={"cytation5 (box)": "Cytation 5"}))
    await view.start()

It knows nothing about our lab. What is shown how:

    a resource with a 3D model          only the model, without its box and lines
    a resource without one              a solid grey block with a soft edge; the name stands on it when it is 150 mm or more to all sides
    a block with something inside       is seen through while it is selected
    plates, racks of tips, carriers     as PyLabRobot draws them

No file of PyLabRobot is changed: the script works on the scene that the page has built, before each frame. Only one line of its page gets
an addition on the way to the browser, so that a click takes the solid machine and not what stands behind it (PICK).
"""

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from src.plr_collisions.front import Addon

STATIC = Path(__file__).parent / "static"
# The viewer lets a click pass through everything that holds something, because it draws that see-through. Our machines are solid.
PICK = "world.childrenOf[index].length === 0 ||"
PICK_SOLID = f"window.plrLook?.stopsClick?.(index, hits) || {PICK}"
Point = Tuple[float, float, float]


@dataclass(frozen=True)
class View:
    """A button. It shows the resources `look_at`, or a `box` (two corners in mm), or everything. `from_` is the direction of the camera."""
    name: str
    look_at: Sequence[str] = ()
    box: Optional[Tuple[Point, Point]] = None
    from_: Point = (-0.45, -1, 0.7)


def better_look(views: Sequence[View] = (), names: Optional[Dict[str, str]] = None) -> Addon:
    """The page begins with the first of the `views`. `names`: a resource -> the name that stands on its block."""
    settings = {"views": [_as_data(view) for view in views], "names": dict(names or {})}
    return Addon("plr_look", STATIC, {"settings.json": lambda: settings}, changes={"/tools.js": (PICK, PICK_SOLID)})


def _as_data(view: View) -> dict:
    data = asdict(view)
    data["from"] = data.pop("from_")
    return data


# What our scripts use of PyLabRobot's page, besides the names that they import: file -> texts. A test looks whether all of it is still there.
LANDMARKS: Dict[str, List[str]] = {
    "/": ['id="home-button"', "<main>", '"three"'],
    "/app.js": ["plrViewer", "resources: () =>"],
    "/appearance.js": ["entry.detailVisible = ", "userData.planOnly", "entry.modelDrawn"],
    "/boxes.js": ["entry.modelIndex = ", "entry.instances = ", "edges: ", "overlays: "],
    "/frame.js": ["view.userData.roomEnvironment", "for (const prepare of preparers) prepare();"],
    "/live.js": ['kind: "moves"'],
    "/marks.js": ["floorLines.renderOrder = -2", "line.renderOrder = -1", "RingGeometry"],
    "/renderer.js": ["HemisphereLight", "DirectionalLight", "PerspectiveCamera(45", "camera.updateProjectionMatrix()"],
    "/vendor/three.webgpu.min.js": ["NeutralToneMapping", "MeshStandardNodeMaterial", "TSL"]}
