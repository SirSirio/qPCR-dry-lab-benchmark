"""What our lab adds to PyLabRobot's 3D viewer: the run panel, and a better look at the room.

    view.add(run_panel(page, steps))
    view.add(LOOK)

The panel has the same place and the same look as the one of the older qPCR model: Play, Step and Speed in the top bar, the list of steps
beside the tools on the left. It only shows what the program says, and sends what the player presses. Everything is decided in
server.py (the clock) and in workflow/steps.py (a stop between two steps), so a page that sleeps or is closed changes nothing.
"""

from pathlib import Path

from src.plr_collisions.front import Addon

from .about import about

STATIC = Path(__file__).parent / "viewer"

# A click takes a whole machine, or a plate. The arm is a machine (PyLabRobot: a "device"), although it rides on the rail. When the machine is selected already, the next click takes the part under the mouse.
PICK = "export function pick(event) {"
PICK_WHOLE = """export function pick(event) {
  const hit = pickPart(event);
  if (!hit) return hit;
  let whole = hit.index;
  for (let at = whole; world.parentOf[at] >= 0; at = world.parentOf[at]) {
    if (at === selected && modelOf(at).category !== "plate") return hit;
    whole = at;
    if (["plate", "device"].includes(modelOf(at).category)) break;
  }
  return { index: whole };
}

function pickPart(event) {"""
# When PyLabRobot has filled its window about a thing, viewer/info.js puts the words for lab people in front.
INFO = """  panel.querySelector(".uml-close-btn").addEventListener("click", clearSelection);"""
INFO_FOR_PEOPLE = INFO + """
  const names = [];
  for (let at = index; at >= 0; at = world.parentOf[at]) names.push(world.names[at]);
  window.labInfo?.(panel, names);"""
LOOK = Addon("look", STATIC, changes={"/tools.js": (PICK, PICK_WHOLE)})


def run_panel(page, steps, again, about=about, words: dict | None = None) -> Addon:
    """`page` is the PageServer of this run: it already knows how to start, pause and change the speed. `again(speed)` starts the
    same command once more after the end, or says why not.

    For another lab than this one: `about(state)` says what the info window shows, and `words` are its own sentences in place of those in
    run.js (WORDS there). Such a `page` needs only `short_state`, `order_from_a_thread`, `last_state` and `viewer_url`."""
    def state() -> dict:
        now = page.short_state()
        if now["run"] == "running":
            now["run"] = "paused" if now["paused"] else "stepping" if steps.stopping else "running"
        return {**now, "steps": steps.as_data(), "note": steps.note, "ending": steps.ending, "message": steps.message or now["message"], "address": page.viewer_url,
                **({"words": words} if words else {})}

    def order(wanted: dict) -> dict:
        return {"problem": again(page.short_state()["speed"]) if wanted.get("type") == "again" else page.order_from_a_thread(wanted)}
    return Addon("run", STATIC, {"state.json": state, "about.json": lambda: about(page.last_state)}, order, changes={"/panel.js": (INFO, INFO_FOR_PEOPLE)})
