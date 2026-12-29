// How much is in a trough, as a small sign beside it. Nobody sees the level from the front: the liquid stands deep between milky walls, in the real robot too, and from
// above the tips hide it while they draw. The numbers are those of the picture, so they run down while the tips draw. From near the sign says more: how high the
// liquid stands, and how deep the tips are in it.

import { isVisible, stateOf, worldBox } from "/drawn.js";
import { modelOf, sizeOf, world } from "/world.js";
import { onPicture } from "./numbers.js";

const BESIDE = 16; // pixels from the rim to the sign
const ROW_OF_BUTTONS = 102; // pixels at the lower edge that belong to the buttons of the views
const LARGE = 130; // pixels that the trough is long in the picture: from there on the sign has room for more
let known = null;
let signs = []; // { index, sign, line, held: whether it ever had something in it }

/** Before each frame. `shown`: whether the numbers are switched on. */
export function showVolumes(layer, shown) {
  if (known !== world) {
    known = world;
    const held = new Set(signs.filter((one) => one.held).map((one) => one.name));
    for (const { sign, line } of signs) for (const part of [sign, line]) part.remove();
    signs = world.names.flatMap((name, index) => (modelOf(index).category === "trough" ? [{ index, name, held: held.has(name), sign: layer.appendChild(document.createElement("output")),
      line: layer.querySelector("svg").appendChild(document.createElementNS("http://www.w3.org/2000/svg", "line")) }] : []));
  }
  if (!shown) return;
  for (const one of signs) place(one, layer);
}

function place(one, layer) {
  const { index, sign, line } = one;
  const [sx, sy, sz] = sizeOf(modelOf(index));
  const volume = stateOf.get(index)?.volume ?? 0;
  one.held ||= volume > 0; // an empty trough that was full is the news; one that was never filled is not
  const [front, back] = one.held && isVisible(index) ? [onPicture(index, sx, sy * 0.2, sz), onPicture(index, sx, sy, sz)] : [null, null];
  for (const part of [sign, line]) part.style.display = front && back ? "" : "none";
  if (!front || !back) return;
  const large = Math.hypot(front.x - back.x, front.y - back.y) * 1.25 > LARGE;
  const text = `${(volume / 1000).toFixed(2)} mL${large ? more(index, one.name, sz) : ""}`;
  if (one.text !== text) {
    sign.textContent = one.text = text;
    one.wide = sign.offsetWidth;
  }
  // on the free side of the trough: to the right of its rim, or, seen from its other side, to the left of it
  const middle = onPicture(index, sx / 2, sy * 0.2, sz);
  const side = middle && front.x < middle.x ? -1 : 1;
  const x = Math.max(one.wide / 2 + 4, Math.min(layer.clientWidth - one.wide / 2 - 4, front.x + side * (BESIDE + one.wide / 2)));
  const y = Math.min(front.y + 10, layer.clientHeight - ROW_OF_BUTTONS);
  sign.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px) translate(-50%, -50%)`;
  for (const [name, value] of Object.entries({ x1: front.x, y1: front.y, x2: x - side * (one.wide / 2), y2: y })) line.setAttribute(name, Math.round(value));
}

/** The level comes from the addition that draws the liquid, src/plr_models/hamilton_carriers/static. */
function more(index, name, high) {
  const level = window.plrLiquid?.levels()[name]?.level;
  if (level === undefined) return "";
  const floor = world.models[world.modelOfInstance?.[index]]?.mesh?.liquid?.floor ?? modelOf(index).mesh?.liquid?.floor ?? 0;
  const box = worldBox(index);
  const tips = lowestTip(box, high);
  const deep = tips === null ? null : box.min.z + floor + level - tips;
  return ` \u00b7 ${level.toFixed(1)} mm high${deep !== null && deep > 0.05 ? ` \u00b7 tips ${deep.toFixed(1)} mm in` : ""}`;
}

function lowestTip(box, high) {
  let lowest = null;
  world.names.forEach((_, index) => {
    if (modelOf(index).category !== "tip" || !isVisible(index)) return;
    const { min, max } = worldBox(index);
    const [x, y] = [(min.x + max.x) / 2, (min.y + max.y) / 2];
    if (x > box.min.x && x < box.max.x && y > box.min.y && y < box.max.y && min.z < box.min.z + high) lowest = Math.min(lowest ?? Infinity, min.z);
  });
  return lowest;
}
