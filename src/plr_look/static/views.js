// The first view, and beside the viewer's own house button a button for it and a menu with all machines of the room. The menu comes from the
// tree, so a new machine is in it at once. The camera glides there, to a side from which nothing stands in the way.

import * as THREE from "three";

import * as drawn from "/drawn.js";
import { invalidate, whileMoving } from "/frame.js";
import * as renderer from "/renderer.js";
import { modelOf, sizeOf, world } from "/world.js";
import { readable } from "./blocks.js";
import { freeSight } from "./sight.js";

const OPENING = 30; // degrees. The viewer has 45, which bends a room at its edges
const GLIDE_MS = 650;
const FRONT = [-0.35, -1, 0.4]; // PyLabRobot: the front of a resource is its side y = 0
const LARGE = 150; // mm to every side: what is smaller is no machine

const FOLLOW_AROUND = 550; // mm shown around the plate
const FOLLOW_SECONDS = 0.35; // so softly the camera comes after it
const HANDS_OFF_MS = 1500; // after the owner has turned the view, the camera waits

let glide = null;
let follow = null; // while the camera follows the plates: which one, and where it was
let touched = -Infinity; // when the owner turned the view last; Infinity while the mouse is down

export async function makeViews({ start, names, sides, furniture }) {
  while (!window.plrViewer.resources().length) await new Promise((done) => setTimeout(done, 50));
  renderer.setProjection("perspective");
  renderer.camera.fov = OPENING;
  renderer.camera.updateProjectionMatrix();
  whileMoving(move);
  whileMoving(comeAfter);
  const seen = (box, wanted, shown = box) => freeSide(box, wanted, shown, furniture);
  window.plrLook = { ...window.plrLook, seen, stopFollowing }; // for other additions to the page
  // The hand on the mouse is stronger than any camera of ours.
  renderer.controls.addEventListener("start", () => {
    glide = null;
    touched = Infinity;
  });
  renderer.controls.addEventListener("end", () => (touched = performance.now()));

  const everything = (gently) => {
    stopFollowing();
    const box = start.box ? new THREE.Box3(new THREE.Vector3(...start.box[0]), new THREE.Vector3(...start.box[1])) : drawn.worldBox(0);
    show(box, new THREE.Vector3(...start.from), gently);
  };
  everything(false);
  const house = document.getElementById("home-button");
  house.title = start.name;
  // The viewer's own start view is a plan from above. The house now leads to the view that the page has begun with.
  house.addEventListener("click", (event) => { event.stopImmediatePropagation(); everything(true); }, true);

  const bar = document.createElement("div");
  bar.id = "plr-look-views";
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = start.name;
  button.addEventListener("click", () => everything(true));
  const menu = document.createElement("select");
  menu.setAttribute("aria-label", "Look at a machine");
  const FOLLOW = "\n"; // no resource has such a name
  stopped = () => (menu.value = "");
  menu.addEventListener("change", () => {
    const index = world.indexOfName.get(menu.value);
    if (menu.value === FOLLOW) return startFollowing(new THREE.Vector3(...start.from));
    stopFollowing(); // it also sets the menu back, so the same machine can be chosen again
    if (index !== undefined) lookAt(index, sides[world.names[index]], seen);
  });
  bar.append(button, menu);
  document.querySelector("main").append(bar);

  let known = null;
  return () => { // before each frame: a new scene may have other machines
    if (known === drawn.meshes) return;
    known = drawn.meshes;
    const found = machines(furniture).map((index) => [readable(world.names[index], names), world.names[index]]);
    found.sort(([a], [b]) => a.localeCompare(b));
    menu.replaceChildren(new Option("Go to a machine …", ""), new Option("Follow the plate", FOLLOW), document.createElement("hr"), ...found.map(([text, name]) => new Option(text, name)));
    if (follow) menu.value = FOLLOW;
  };
}

// ---- follow the plate that was moved last. The owner's direction and distance stay; only what the camera looks at goes along.

let stopped = () => {};

function plates() {
  return world.names.flatMap((_, index) => (modelOf(index).category === "plate" ? [index] : []));
}
const middleOf = (index) => drawn.worldBox(index).getCenter(new THREE.Vector3());

function startFollowing(direction) {
  const all = plates();
  follow = { name: null, places: new Map(all.map((index) => [world.names[index], middleOf(index)])) };
  const first = follow.places.get(world.names[all[0]]);
  if (!first) return;
  follow.name = world.names[all[0]];
  show(new THREE.Box3(first.clone(), first.clone()).expandByScalar(FOLLOW_AROUND), direction, true);
}

function stopFollowing() {
  follow = null;
  stopped();
}

function comeAfter(delta) {
  if (!follow) return false;
  let moved = null;
  for (const index of plates()) {
    const name = world.names[index];
    const place = middleOf(index);
    if (!follow.places.has(name) || follow.places.get(name).distanceTo(place) > 1) if (moved !== follow.name) moved = name; // of two, the one we have
    follow.places.set(name, place);
  }
  follow.name = moved ?? follow.name;
  const goal = follow.places.get(follow.name);
  if (!goal || glide) return false;
  const { camera, controls } = renderer;
  const way = goal.clone().sub(controls.target);
  if (way.length() < 1) return false;
  if (performance.now() - touched < HANDS_OFF_MS) return touched !== Infinity; // keep the frames coming until we may go on
  way.multiplyScalar(1 - Math.exp(-Math.min(delta, 0.1) / FOLLOW_SECONDS));
  controls.target.add(way);
  camera.position.add(way);
  return true;
}

/** All that stands in the room and is no furniture. A machine that rides on a piece of furniture counts, too: an arm on its rail. */
function machines(furniture) {
  const isDevice = (index) => modelOf(index).category === "device";
  const devicesIn = (index) => world.childrenOf[index].flatMap((child) => (isDevice(child) ? [child] : devicesIn(child)));
  const roots = world.parentOf.flatMap((parent, index) => (parent < 0 ? [index] : []));
  return roots.flatMap((root) => world.childrenOf[root]).flatMap((index) => {
    if (furniture.includes(modelOf(index).category)) return devicesIn(index);
    return isDevice(index) || Math.min(...sizeOf(modelOf(index))) >= LARGE ? [index] : [];
  });
}

/** Its box, with all its parts: the box of an arm is only its foot. */
function whole(index) {
  const all = drawn.worldBox(index);
  const add = (at) => world.childrenOf[at].forEach((child) => {
    if (modelOf(child).mesh?.url) all.union(drawn.worldBox(child));
    add(child);
  });
  add(index);
  return all;
}

function lookAt(index, side, seen) {
  const box = whole(index);
  // The side y = 0 of what is really drawn: a machine may be turned inside its own box.
  const isDrawn = (at) => drawn.modelMeshes.some(({ instances, meshes }) => meshes.length && instances.includes(at));
  const body = [index, ...world.childrenOf[index]].find(isDrawn) ?? index;
  const front = side ? new THREE.Vector3(...side) : new THREE.Vector3(...FRONT).transformDirection(world.matrices[body]);
  show(box, seen(box, front), true);
}

/** `wanted`, or the nearest direction from which nothing stands before the box. `shown` is what the picture will hold: the box, or more. */
function freeSide(box, wanted, shown, furniture) {
  const [size, middle] = [box.getSize(new THREE.Vector3()), box.getCenter(new THREE.Vector3())];
  const points = [middle];
  for (const x of [-0.4, 0, 0.4]) for (const y of [-0.4, 0, 0.4]) for (const z of [-0.4, 0, 0.4]) points.push(new THREE.Vector3(x, y, z).multiply(size).add(middle));
  // The viewer itself works out where the camera stands, so we let it do that for each direction, and put the camera back.
  renderer.setProjection("perspective");
  const { camera, controls } = renderer;
  const [place, target] = [camera.position.clone(), controls.target.clone()];
  const eyeOf = (direction) => {
    renderer.frameBox(shown, direction);
    return camera.position.clone();
  };
  const free = freeSight(points, wanted, eyeOf, furniture);
  camera.position.copy(place);
  controls.target.copy(target);
  return free;
}

function show(box, direction, gently) {
  const { camera: before, controls } = renderer;
  const from = { place: before.position.clone(), target: controls.target.clone() };
  const wasFlat = renderer.projection === "orthographic";
  renderer.setProjection("perspective");
  renderer.frameBox(box, direction);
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
