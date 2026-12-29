// How much is in a trough, as a small sign at its front. Nobody sees the level from the front: the liquid stands deep between milky walls, in the real
// robot too. The numbers are those of the picture, so they run down while the tips draw.

import { isVisible, stateOf } from "/drawn.js";
import { modelOf, sizeOf, world } from "/world.js";
import { onPicture } from "./numbers.js";

const LOW = 0.18; // of the height of the trough: there it stands in its carrier, and the sign lies on the black front
let known = null;
let signs = []; // { index, sign }

/** Before each frame. `shown`: whether the numbers are switched on. */
export function showVolumes(layer, shown) {
  if (known !== world) {
    known = world;
    for (const { sign } of signs) sign.remove();
    signs = world.names.flatMap((_, index) => (modelOf(index).category === "trough" ? [{ index, sign: layer.appendChild(document.createElement("output")) }] : []));
  }
  if (!shown) return;
  for (const one of signs) {
    const { index, sign } = one;
    const [sx, , sz] = sizeOf(modelOf(index));
    const volume = stateOf.get(index)?.volume ?? 0;
    const at = volume > 0 && isVisible(index) ? onPicture(index, sx / 2, 0, sz * LOW) : null;
    sign.style.display = at ? "" : "none";
    if (!at) continue;
    const text = `${(volume / 1000).toFixed(2)} mL`;
    if (one.text !== text) sign.textContent = one.text = text;
    sign.style.transform = `translate(${Math.round(at.x)}px, ${Math.round(at.y)}px) translate(-50%, -50%)`;
  }
}
