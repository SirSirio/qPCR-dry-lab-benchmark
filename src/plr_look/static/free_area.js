// The part of the picture that no panel covers. A list at the left edge or a drawer below lies over the 3D view: without this, the middle of a view
// would be under it. The settings name such panels, as CSS selectors; without them the whole picture is free.

import { invalidate } from "/frame.js";
import * as renderer from "/renderer.js";

let panels = [];
let watching = false; // a page whose views fill what is free, also while no panel is there
export const fillsTheFreePart = () => watching;
let area = null;
const listeners = [];

/** { left, right, top, bottom } in pixels of the picture. */
export function freeArea() {
  area ??= measure();
  return area;
}

function measure() {
  const all = renderer.viewportEl.getBoundingClientRect();
  const free = { left: 0, right: all.width, top: 0, bottom: all.height };
  for (const panel of panels) {
    const box = panel.getBoundingClientRect();
    if (!box.width || !box.height) continue; // it is closed
    if (box.width > all.width / 2) free.bottom = Math.min(free.bottom, box.top - all.top);
    else if (box.left <= all.left + 1) free.left = Math.max(free.left, box.right - all.left);
  }
  return free;
}

/** `selectors` of the panels. `moved` is called when the free part has changed. */
export function watchPanels(selectors, moved) {
  panels = selectors.map((one) => document.querySelector(one)).filter(Boolean);
  watching = true;
  listeners.push(moved);
  const again = () => {
    const [before, now] = [area, measure()];
    area = now;
    if (before && Object.keys(now).every((side) => now[side] === before[side])) return;
    document.querySelector("main").style.setProperty("--plr-look-left", `${now.left}px`);
    aim();
    listeners.forEach((listener) => listener());
    invalidate();
  };
  const watch = new ResizeObserver(again);
  for (const one of [renderer.viewportEl, ...panels]) watch.observe(one);
  again();
}

/** What the camera looks at stands in the middle of the free part, and not of the whole picture. */
export function aim() {
  if (!watching || renderer.projection !== "perspective") return;
  const { clientWidth: wide, clientHeight: high } = renderer.viewportEl;
  const { left, right, top, bottom } = freeArea();
  renderer.camera.setViewOffset(wide, high, (wide - left - right) / 2, (high - top - bottom) / 2, wide, high);
}
