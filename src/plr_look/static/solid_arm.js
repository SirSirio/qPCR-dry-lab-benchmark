// Things as a person sees them. PyLabRobot draws the arm half transparent, so that the deck can be read through it, and a window pane as a grey
// sheet. Here the arm is solid, and a pane is clear: one sees it by its rim and by what it mirrors, and not as a veil over all that is behind it.

import { meshRoots } from "/drawn.js";
import { MOVING_PARTS } from "/constants.js";
import { modelOf } from "/world.js";

const LIKE_THE_REAL_ONE = 0.3; // the file has a lighter grey, for a thing that one looks through. The real arm is nearly black
const seen = new WeakSet();

/** Before each frame. The model of an arm comes some moments after its scene; without new ones this costs nothing. */
export function keepSolid() {
  for (const root of meshRoots) {
    if (seen.has(root)) continue;
    seen.add(root);
    if (!MOVING_PARTS.has(modelOf(root.userData.index).category)) continue;
    root.traverse((part) => part.isMesh && makeSolid(part));
  }
}

function makeSolid({ material, userData }) {
  const solid = { transparent: false, opacity: 1, depthWrite: true };
  if (!material.transparent) return; // a model that is solid already is right as it is
  Object.assign(material, solid, { needsUpdate: true });
  material.color.multiplyScalar(LIKE_THE_REAL_ONE);
  Object.assign(userData.asModelled, solid, { glazed: false }); // the viewer puts this back at each change of the view
}
