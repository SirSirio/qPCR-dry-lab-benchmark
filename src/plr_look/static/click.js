// One click selects the thing under the mouse, a click into the empty takes the selection away. PyLabRobot needs a double click for that, and
// a new user does not find it. A double click still does what it did, and takes the part under the mouse when its machine is selected.

import * as panel from "/panel.js";
import { renderer } from "/renderer.js";
import { modelOf, world } from "/world.js";

const STILL = 5; // pixels: more is a turn of the view, and not a click

let down = null;
renderer.domElement.addEventListener("pointerdown", ({ clientX, clientY }) => (down = [clientX, clientY]), true);

/** Whether this is a part of `whole`. An arm on its rail and a plate in a machine are things of their own. */
export function isPartOf(index, whole) {
  if (index === whole) return true;
  return index >= 0 && !["device", "plate"].includes(modelOf(index).category) && isPartOf(world.parentOf[index], whole);
}

/** In place of what PyLabRobot does with a click, see CLICK in look.py. */
export function click(event, pick, select, clearSelection) {
  if (event.detail > 1) return; // the second of a double click
  if (down && Math.hypot(event.clientX - down[0], event.clientY - down[1]) > STILL) return;
  const hit = pick(event);
  if (!hit || modelOf(hit.index).category === "facility") clearSelection();
  else if (panel.selected < 0 || !isPartOf(hit.index, panel.selected)) select(hit.index, true);
}
