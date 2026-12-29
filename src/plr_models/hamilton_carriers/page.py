"""The part of the 3D page that draws the liquid. It goes into any page that takes additions, see src/plr_collisions/front.py:

    front = Front(Viewer3D(tree, open_browser=False), [vessel_liquid()])

Without it the viewer hides the trough behind a full coloured box, as it does with every vessel.
"""

from pathlib import Path

from src.plr_collisions.front import Addon

NAME = "hamilton_liquid"
STATIC = Path(__file__).parent / "static"

# What the script uses of PyLabRobot's page: file -> texts. A test looks whether all of it is still there.
LANDMARKS = {
    "app.js": ["plrViewer"],
    "frame.js": ["export function beforeDraw", "export function invalidate"],
    "drawn.js": ["stateOf", "export function isVisible", "export let meshes"],
    "appearance.js": ["entry.modelDrawn = true", "entry.standsIn = fills"],
    "boxes.js": ["entry.modelIndex = ", "entry.instances = ", "entry.overlays.push"],
    "world.js": ["matrices", "names", "modelOf"],
    "live.js": ["stateOf.set(index, states[slot])"],
}


def vessel_liquid() -> Addon:
    return Addon(NAME, STATIC)
