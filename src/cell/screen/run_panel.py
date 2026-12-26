"""What our lab adds to PyLabRobot's 3D viewer: the run panel, and a better look at the room.

    view.add(run_panel(page, steps))
    view.add(LOOK)

The panel has the same place and the same look as the one of the older qPCR model: Play, Step and Speed in the top bar, the list of steps
beside the tools on the left. It only shows what the program says, and sends what the player presses. Everything is decided in
server.py (the clock) and in workflow/steps.py (a stop between two steps), so a page that sleeps or is closed changes nothing.
"""

from pathlib import Path

from src.plr_collisions.front import Addon

STATIC = Path(__file__).parent / "viewer"

# A click takes a whole machine, or a plate. When the machine is selected already, the next click takes the part under the mouse.
PICK = "export function pick(event) {"
PICK_WHOLE = """export function pick(event) {
  const hit = pickPart(event);
  if (!hit) return hit;
  let whole = hit.index;
  for (let at = whole; world.parentOf[at] >= 0; at = world.parentOf[at]) {
    if (at === selected && modelOf(at).category !== "plate") return hit;
    whole = at;
    if (modelOf(at).category === "plate") break;
  }
  return { index: whole };
}

function pickPart(event) {"""
LOOK = Addon("look", STATIC, changes={"/tools.js": (PICK, PICK_WHOLE)})

# What we use of PyLabRobot's page: file -> names. A test looks whether they are still there.
LANDMARKS = {
    "/": ['id="navbar-device-tools"', 'id="toolbar-left"', 'id="viewport"', '"three"'],
    "/app.js": ["plrViewer", "resources: () =>"],
    "/tools.js": [PICK, "selected, showHoverBox", "import { modelOf, treeDepth, world }"],
    "/renderer.js": ["export function frameBox", "export function setProjection"],
    "/frame.js": ["export function invalidate"],
    "/live.js": ["export function setGlideSeconds"]}


def run_panel(page, steps) -> Addon:
    """`page` is the PageServer of this run: it already knows how to start, pause and change the speed."""
    def state() -> dict:
        now = page.short_state()
        if now["run"] == "running":
            now["run"] = "paused" if now["paused"] else "stepping" if steps.stopping else "running"
        return {**now, "steps": steps.as_data(), "note": steps.note}
    return Addon("run", STATIC, {"state.json": state}, lambda order: {"problem": page.order_from_a_thread(order)})
