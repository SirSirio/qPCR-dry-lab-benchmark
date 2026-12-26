// The first view, and a few buttons for good views beside the viewer's own house button. The camera glides there.

import * as THREE from "three";

import * as renderer from "/renderer.js";
import { invalidate, whileMoving } from "/frame.js";
import { worldBox } from "/drawn.js";
import { world } from "/world.js";
import { freeSight } from "./sight.js";

const OPENING = 30; // degrees. The viewer has 45, which bends a room at its edges
const GLIDE_MS = 650;
const FROM = [-0.45, -1, 0.7];

let glide = null;

export async function makeViews({ views }) {
  while (!window.plrViewer.resources().length) await new Promise((done) => setTimeout(done, 50));
  renderer.setProjection("perspective");
  renderer.camera.fov = OPENING;
  renderer.camera.updateProjectionMatrix();
  whileMoving(move);
  window.plrLook = { ...window.plrLook, seen }; // for other additions to the page
  renderer.controls.addEventListener("start", () => (glide = null)); // the hand on the mouse is stronger

  const start = views[0] ?? { name: "Everything" };
  show(start, false);
  const house = document.getElementById("home-button");
  house.title = start.name;
  // The viewer's own start view is a plan from above. The house now leads to the view that the page has begun with.
  house.addEventListener("click", (event) => { event.stopImmediatePropagation(); show(start); }, true);

  if (views.length < 2) return;
  const bar = document.createElement("div");
  bar.id = "plr-look-views";
  bar.setAttribute("role", "group");
  bar.setAttribute("aria-label", "Views");
  for (const wanted of views) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = wanted.name;
    button.addEventListener("click", () => show(wanted));
    bar.append(button);
  }
  document.querySelector("main").append(bar);
}

/** What a view looks at: the resources with these names, or a box in mm, or everything. */
function area({ look_at: names, box }) {
  const all = new THREE.Box3();
  if (box) return all.set(new THREE.Vector3(...box[0]), new THREE.Vector3(...box[1]));
  for (const name of names ?? []) if (world.indexOfName.has(name)) all.union(worldBox(world.indexOfName.get(name)));
  return all.isEmpty() ? worldBox(0) : all;
}

/** `wanted`, or the nearest direction from which nothing stands before the box. `shown` is what the picture will hold: the box, or more. */
function seen(box, wanted, shown = box) {
  const [size, middle] = [box.getSize(new THREE.Vector3()), box.getCenter(new THREE.Vector3())];
  const points = [middle];
  for (const x of [-0.4, 0, 0.4]) for (const y of [-0.4, 0, 0.4]) for (const z of [-0.4, 0, 0.4]) points.push(new THREE.Vector3(x, y, z).multiply(size).add(middle));
  return freeSight(points, wanted, shown.getSize(new THREE.Vector3()).length() / 2 / Math.tan((OPENING * THREE.MathUtils.DEG2RAD) / 2));
}

function show(wanted, gently = true) {
  const { camera: before, controls } = renderer;
  const from = { place: before.position.clone(), target: controls.target.clone() };
  const wasFlat = renderer.projection === "orthographic";
  renderer.setProjection("perspective");
  const what = area(wanted);
  const direction = new THREE.Vector3(...(wanted.from ?? FROM));
  renderer.frameBox(what, wanted.look_at?.length ? seen(what, direction) : direction);
  invalidate();
  if (!gently || wasFlat || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const { camera } = renderer;
  glide = { from, to: { place: camera.position.clone(), target: controls.target.clone() }, began: performance.now() };
  move();
}

function move() {
  if (!glide) return false;
  const share = Math.min(1, (performance.now() - glide.began) / GLIDE_MS);
  const eased = share * share * (3 - 2 * share);
  renderer.controls.target.lerpVectors(glide.from.target, glide.to.target, eased);
  renderer.camera.position.lerpVectors(glide.from.place, glide.to.place, eased);
  if (share === 1) glide = null;
  return true;
}
