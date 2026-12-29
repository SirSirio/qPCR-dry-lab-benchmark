"""The part of the 3D page that draws the liquid in the wells. It goes into any page that takes additions, see src/plr_collisions/front.py,
and it goes together with `vessel_liquid()` of hamilton_carriers, which draws it in Hamilton's troughs."""

from pathlib import Path

from src.plr_collisions.front import Addon

NAME = "well_liquid"
STATIC = Path(__file__).parent / "static"

# What the script uses of PyLabRobot's page: file -> texts. A test looks whether all of it is still there.
LANDMARKS = {
    "app.js": ["plrViewer"],
    "frame.js": ["export function beforeDraw", "export function invalidate"],
    "drawn.js": ["stateOf", "export function isVisible", "export let meshes"],
    "appearance.js": ["entry.modelDrawn = true", "setPipelineFlags(overlay.material, { depthTest: !plan"],
    "boxes.js": ["entry.modelIndex = ", "entry.instances = ", "entry.overlays.push"],
    "world.js": ["matrices", "names", "modelOf", "parentOf"],
    "live.js": ["stateOf.set(index, states[slot])"],
}


def well_liquid() -> Addon:
    return Addon(NAME, STATIC)
