// The first view, and beside the viewer's own house button a button for it and a menu with all machines of the room. The menu comes from the
// tree, so a new machine is in it at once. The camera glides there, to a side from which nothing stands in the way.

import * as THREE from "three";

import * as drawn from "/drawn.js";
import { invalidate, whileMoving } from "/frame.js";
import * as renderer from "/renderer.js";
import { modelOf, sizeOf, world } from "/world.js";
import { readable } from "./blocks.js";
import { freeSight } from "./sight.js";
import { openFor, shut } from "./window.js";

const OPENING = 30; // degrees. The viewer has 45, which bends a room at its edges
const GLIDE_MS = 650;
const X = new THREE.Vector3(1, 0, 0);
const WHOLE_PICTURE = 4;
const FRONT = [-0.35, -1, 0.4]; // PyLabRobot: the front of a resource is its side y = 0
const LARGE = 150; // mm to every side: what is smaller is no machine

const FOLLOW_AROUND = 440; // mm shown around the plate
const PLATE_WINDOW = 170; // mm around the plate from which everything in front of it is taken away
const PLATE_KEEPS = 75; // mm in front of its middle that stay: the fingers and the place where it stands
const FOLLOW_SECONDS = 0.35; // so softly the camera comes after it
const FOLLOWS = "Follow the plate";
const WAITS = "Follow the plate (from its first move)"; // so nobody wonders why nothing happens before Play
const CHOSEN = "plr-look-view"; // the entry of the menu, for the page after a reload
const HANDS_OFF_MS = 1500; // after the owner has turned the view, the camera waits

let glide = null;
let follow = null; // while the camera follows the plate
let touched = -Infinity; // when the owner turned the view last; Infinity while the mouse is down

export async function makeViews({ start, names, sides, furniture, follow_from, look_into }) {
  while (!window.plrViewer.resources().length) await new Promise((done) => setTimeout(done, 50));
  renderer.setProjection("perspective");
  renderer.camera.fov = OPENING;
  renderer.camera.updateProjectionMatrix();
  whileMoving(move);
  whileMoving(comeAfter);
  const seen = (box, wanted, shown = box, firm = false) => freeSide(box, wanted, shown, furniture, firm);
  window.plrLook = { ...window.plrLook, seen, stopFollowing, openFor }; // for other additions to the page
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

  window.plrViewer.halos(false); // the rings around the pipetting channels; PyLabRobot's button on the left shows them

  const bar = document.createElement("div");
  bar.id = "plr-look-views";
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = start.name;
  button.addEventListener("click", () => {
    sessionStorage.removeItem(CHOSEN);
    everything(true);
  });
  const menu = document.createElement("select");
  menu.setAttribute("aria-label", "Look at a machine");
  const FOLLOW = "\n"; // no resource has such names
  const NUMBERS = "\t";
  stopped = () => (menu.value = "");
  const followOption = new Option(FOLLOWS, FOLLOW);
  waiting = (yes) => (followOption.textContent = yes ? WAITS : FOLLOWS);
  menu.addEventListener("change", () => {
    if (menu.value !== NUMBERS) sessionStorage.setItem(CHOSEN, menu.value);
    const index = world.indexOfName.get(menu.value);
    if (menu.value === FOLLOW) return startFollowing(new THREE.Vector3(...follow_from));
    if (menu.value === NUMBERS) {
      document.body.classList.toggle("plr-look-numbers");
      return (menu.value = follow ? FOLLOW : "");
    }
    stopFollowing(); // it also sets the menu back, so the same machine can be chosen again
    if (index !== undefined) lookAt(index, sides[world.names[index]], look_into[world.names[index]], seen);
  });
  bar.append(button, menu);
  document.querySelector("main").append(bar);

  let known = null;
  let again = performance.getEntriesByType("navigation")[0]?.type === "reload" ? sessionStorage.getItem(CHOSEN) : "";
  return () => { // before each frame: a new scene may have other machines
    if (known === drawn.meshes) return;
    known = drawn.meshes;
    const found = machines(furniture).map((index) => [readable(world.names[index], names), world.names[index]]);
    found.sort(([a], [b]) => a.localeCompare(b));
    menu.replaceChildren(new Option("Go to a machine …", ""), followOption, document.createElement("hr"), ...found.map(([text, name]) => new Option(text, name)), document.createElement("hr"), new Option("Numbers for developers", NUMBERS));
    if (follow) menu.value = FOLLOW;
    if (!again) return;
    menu.value = again; // a name that this room does not have leaves the menu empty
    again = "";
    if (menu.value) menu.dispatchEvent(new Event("change"));
  };
}

// ---- follow the plate that was moved last. The owner's direction and distance stay; only what the camera looks at goes along.

let stopped = () => {};
let waiting = () => {}; // says in the menu whether there is no plate to follow yet
let last = null; // the name of the plate that was moved last
const places = new Map(); // the name of a plate -> where it was in the last frame

/** Before each frame, also when nobody follows: so we know which plate it is as soon as somebody asks. */
function watchPlates() {
  let moved = null;
  world.names.forEach((name, index) => {
    if (modelOf(index).category !== "plate") return;
    const place = drawn.worldBox(index).getCenter(new THREE.Vector3());
    if (places.has(name) && places.get(name).distanceTo(place) > 1 && (!moved || name === last)) moved = name; // of two that move, the one we have
    places.set(name, place);
  });
  last = moved ?? last;
}

function startFollowing(direction) {
  openFor({ middle: () => places.get(last) ?? null, radius: PLATE_WINDOW, keep: PLATE_KEEPS });
  follow = { direction }; // the camera goes there when the first plate moves, or now if one has moved already
  waiting(!places.get(last));
  invalidate();
}

function stopFollowing() {
  follow = null;
  waiting(false);
  shut();
  stopped();
}

function comeAfter(delta) {
  if (!world) return false;
  watchPlates();
  const goal = places.get(last);
  if (!follow || !goal || glide) return false;
  if (follow.direction) {
    const { direction } = follow;
    follow.direction = null;
    waiting(false);
    show(new THREE.Box3(goal.clone(), goal.clone()).expandByScalar(FOLLOW_AROUND), direction, true);
    return true;
  }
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

function lookAt(index, side, into, seen) {
  if (into) return lookInto(into);
  const box = whole(index);
  // The side y = 0 of what is really drawn: a machine may be turned inside its own box.
  const isDrawn = (at) => drawn.modelMeshes.some(({ instances, meshes }) => meshes.length && instances.includes(at));
  const body = [index, ...world.childrenOf[index]].find(isDrawn) ?? index;
  // A side that somebody has chosen is taken as it is: what stands in the way is cut open. Without one, the front, or a freer side near it.
  const direction = side ? new THREE.Vector3(...side) : seen(box, new THREE.Vector3(...FRONT).transformDirection(world.matrices[body]));
  openBefore(box, direction);
  show(box, direction, true);
}

/** Not the machine from outside, but what works in it: a hood, and all else in front, is cut open. See LookInto in look.py. */
function lookInto({ parts, above, from, keep }) {
  const box = new THREE.Box3();
  for (const name of parts) if (world.indexOfName.has(name)) box.union(drawn.worldBox(world.indexOfName.get(name)));
  if (box.isEmpty()) return;
  box.max.z += above;
  const direction = new THREE.Vector3(...from);
  openBefore(box, direction, keep);
  show(box, direction, true);
}

/** All that stands between the camera and a box goes away, in the whole picture: a round window as large as a machine would only be in the way. */
function openBefore(box, direction, keep) {
  const [half, middle] = [box.getSize(new THREE.Vector3()).multiplyScalar(0.5), box.getCenter(new THREE.Vector3())];
  const axis = direction.clone().normalize();
  const deep = Math.abs(half.x * axis.x) + Math.abs(half.y * axis.y) + Math.abs(half.z * axis.z);
  openFor({ middle: () => middle, radius: half.length() * WHOLE_PICTURE, keep: keep ?? deep * 0.6, box: box.clone().expandByScalar(25) });
}

/** `wanted`, or the nearest direction from which nothing stands before the box. `shown` is what the picture will hold: the box, or more. */
function freeSide(box, wanted, shown, furniture, firm) {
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
  const free = freeSight(points, wanted, eyeOf, furniture, firm);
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
  const to = { place: camera.position.clone(), target: controls.target.clone() };
  const [a, b] = [from, to].map(({ place, target }) => place.clone().sub(target));
  glide = { from, to, ms: GLIDE_MS * (1 + a.angleTo(b)), began: performance.now() }; // longer for a large turn
  move();
}

/** On an arc around what one looks at: on a straight line the camera would shoot over it, and turn round in one moment. */
function move() {
  if (!glide) return false;
  const { from, to, ms, began } = glide;
  const share = Math.min(1, (performance.now() - began) / ms);
  const eased = share * share * (3 - 2 * share);
  const { camera, controls } = renderer;
  controls.target.lerpVectors(from.target, to.target, eased);
  const [a, b] = [from, to].map(({ place, target }) => new THREE.Spherical().setFromVector3(place.clone().sub(target).applyAxisAngle(X, -Math.PI / 2))); // its up is y
  const round = THREE.MathUtils.euclideanModulo(b.theta - a.theta + Math.PI, 2 * Math.PI) - Math.PI;
  const now = new THREE.Spherical(a.radius * (b.radius / a.radius) ** eased, a.phi + (b.phi - a.phi) * eased, a.theta + round * eased);
  camera.position.setFromSpherical(now).applyAxisAngle(X, Math.PI / 2).add(controls.target);
  if (share === 1) glide = null;
  return true;
}
