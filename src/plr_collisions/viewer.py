"""The findings in PyLabRobot's own 3D viewer: red and orange boxes, and the text of the report.

    view = CollisionView(Viewer3D(tree, open_browser=False))
    await view.start()              # open `view.url` in a browser, not the address of the viewer itself
    view.found = findings           # the page shows them within half a second
    await view.stop()

How this gets into PyLabRobot's page: front.py.
"""

from pathlib import Path
from typing import Callable, List, Optional

from pylabrobot.visualizer3D import Viewer3D

from .boxes import Box
from .check import Finding
from .front import Addon, Front

STATIC = Path(__file__).parent / "static"
# What our script uses of PyLabRobot's page: file -> names. A test looks whether they are still there.
LANDMARKS = {
    "/": ['id="viewport"', '"three"'],
    "/app.js": ["plrViewer"],
    "/renderer.js": ["export const view", "export function frameBox", "export function setProjection"],
    "/frame.js": ["export function invalidate"]}


class CollisionView(Front):
    """`say` makes the text of a finding; normally it is the finding's own. `step_of` may give the number of a step in a list that another
    addition shows: then the report has a button for it. `add` more additions before `start`."""

    mover = "arm"               # what stops before a collision, for the title of the report

    def __init__(self, viewer: Viewer3D, port: int = 0, say: Callable[[Finding], str] = str):
        super().__init__(viewer, [Addon("collisions", STATIC, {"findings.json": self.as_data})], port)
        self.found, self.say = [], say
        self.step_of: Callable[[Finding], Optional[int]] = lambda finding: None
        self.numbers_of: Callable[[Finding], List[str]] = lambda finding: []        # lines that a report may show folded, if its text has none

    def add(self, addon: Addon) -> None:
        self.addons.append(addon)

    def as_data(self) -> List[dict]:
        """What the page asks for, again and again."""
        return [{"kind": finding.kind, "text": self.say(finding), "part": finding.part, "thing": finding.thing, "at": finding.at,
                 "step": self.step_of(finding), "mover": self.mover, "numbers": self.numbers_of(finding), "boxes": [_box(box) for box in finding.boxes]} for finding in list(self.found)]


def _box(box: Box) -> dict:
    return {"middle": [box.x, box.y, box.z], "size": list(box.size), "turn": box.turn}
