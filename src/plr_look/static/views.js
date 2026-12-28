// The first view, and beside the viewer's own house button a button for it, one for each other view and each row of machines, and a menu with
// all machines of the room, and with what the camera can follow. The menu comes from the tree, so a new machine is in it at once. The camera
// glides there, to a side from which nothing stands in the way.

import * as THREE from "three";

import * as drawn from "/drawn.js";
import * as renderer from "/renderer.js";
import { world } from "/world.js";
import { readable } from "./blocks.js";
import { armsIn, followed, hasMoved, isPlate, markFollowed, onFollow, startFollowing, stopFollowing, WHICHEVER } from "./follow.js";
import { machines, whole } from "./room.js";
import { hidden, keepRow, showAll, showRow } from "./rows.js";
import { freeSight } from "./sight.js";
import { show, stand } from "./travel.js";
import { openFor } from "./window.js";

const OPENING = 30; // degrees. The viewer has 45, which bends a room at its edges
const WHOLE_PICTURE = 4;
const LEVEL = THREE.MathUtils.degToRad(88); // from above: so deep the camera may go beside one machine, and not under its deck
const FRONT = [-0.35, -1, 0.4]; // PyLabRobot: the front of a resource is its side y = 0

// In front of a name in the menu. No resource has such names.
const FOLLOW = "\n";
const NUMBERS = "\t";
const CHOSEN = "plr-look-view"; // what is chosen, for the page after a reload

export async function makeViews(settings) {
  const { views, names, sides, furniture, follow_from, look_into, rows, spare, places = [], follow: others = [], near, one_machine = false } = settings;
  while (!window.plrViewer.resources().length) await new Promise((done) => setTimeout(done, 50));
  renderer.setProjection("perspective");
  renderer.camera.fov = OPENING;
  renderer.camera.updateProjectionMatrix();
  if (one_machine) renderer.controls.maxPolarAngle = LEVEL;
  window.plrViewer.halos(false); // the rings around the pipetting channels; PyLabRobot's button on the left shows them
  const seen = (box, wanted, shown = box, firm = false) => freeSide(box, wanted, shown, furniture, firm);
  const [start] = views;
  const buttons = new Map(); // the name of a view -> its button
  const note = makeNote();

  // ---- the views

  /** Before any other view: nobody is followed, and everything is there. */
  const leave = () => {
    stopFollowing();
    showAll();
    note.hidden = true;
    for (const button of buttons.values()) button.removeAttribute("aria-pressed");
  };
  const lookFrom = ({ box, from, open = null, whole, eye, at }, gently = true) => {
    leave();
    if (eye) return stand(new THREE.Vector3(...eye), new THREE.Vector3(...at), gently);
    if (box && open !== null) openBefore(new THREE.Box3(new THREE.Vector3(...box[0]), new THREE.Vector3(...box[1])), new THREE.Vector3(...from), open, false, whole);
    show(box ? new THREE.Box3(new THREE.Vector3(...box[0]), new THREE.Vector3(...box[1])) : drawn.worldBox(0), new THREE.Vector3(...from), gently);
  };
  const lookAtRow = (row) => {
    leave();
    const from = new THREE.Vector3(...row.from);
    show(showRow(from, furniture), from, true);
    note.textContent = row.note;
    note.hidden = false;
    buttons.get(row.name).setAttribute("aria-pressed", "true");
  };
  const lookAtMachine = (name) => {
    leave();
    lookAt(world.indexOfName.get(name), sides[name], look_into[name], seen);
  };
  /** A place in the menu: what stands before it is cut open. */
  const lookAtPlace = (place) => {
    if (place.eye) return lookFrom(place);
    leave();
    const { box: [low, high], from, open, whole } = place;
    const [box, direction] = [new THREE.Box3(new THREE.Vector3(...low), new THREE.Vector3(...high)), new THREE.Vector3(...from)];
    openBefore(box, direction, open ?? undefined, true, whole);
    show(box, direction, true);
  };
  const lookHow = new Map([...views.map((view) => [view.name, () => lookFrom(view)]), ...places.map((place) => [place.name, () => lookAtPlace(place)]), ...rows.map((row) => [row.name, () => lookAtRow(row)])]);

  const thingOf = (name) => others.find((one) => one.name === name || one.also?.includes(name));

  // ---- what the owner chooses: the name of a view or of a machine, or FOLLOW and the name of what the camera shall follow

  const choose = (choice) => {
    if (choice.startsWith(FOLLOW)) {
      const name = choice.slice(FOLLOW.length);
      sessionStorage.setItem(CHOSEN, JSON.stringify([...chosen().filter((one) => lookHow.has(one)), choice])); // in the view that is there
      const other = thingOf(name);
      return startFollowing(other?.name ?? name, new THREE.Vector3(...(other?.from ?? follow_from)), furniture, other);
    }
    sessionStorage.setItem(CHOSEN, JSON.stringify([choice]));
    (lookHow.get(choice) ?? (() => lookAtMachine(choice)))();
  };
  const letGo = () => {
    sessionStorage.setItem(CHOSEN, JSON.stringify(chosen().filter((one) => lookHow.has(one))));
    stopFollowing();
  };

  for (const name of lookHow.keys()) {
    if (places.some((place) => place.name === name)) continue; // it stands in the menu
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = name;
    button.addEventListener("click", () => choose(name));
    buttons.set(name, button);
  }
  const house = document.getElementById("home-button");
  house.title = start.name;
  // The viewer's own start view is a plan from above. The house now leads to the view that the page has begun with.
  house.addEventListener("click", (event) => {
    event.stopImmediatePropagation();
    choose(start.name);
  }, true);

  const menu = document.createElement("select");
  menu.setAttribute("aria-label", "Go to a machine, or follow something");
  menu.addEventListener("change", () => {
    if (menu.value === NUMBERS) document.body.classList.toggle("plr-look-numbers");
    else if (menu.value) choose(menu.value);
    else letGo();
    fill(); // it also sets the menu back, so the same machine can be chosen again
  });
  const isSpare = (name) => spare.some((beginning) => name.startsWith(beginning));
  const canFollow = (name) => {
    const index = world.indexOfName.get(name);
    return index !== undefined && (thingOf(name) || (isPlate(index) && !isSpare(name)) || armsIn(furniture).includes(index));
  };
  const entries = (indices, value = "") => indices.map((index) => [readable(world.names[index], names), value + world.names[index]])
    .sort(([a], [b]) => a.localeCompare(b, undefined, { numeric: true }));
  const fill = () => {
    const arms = armsIn(furniture);
    const plates = world.names.flatMap((name, index) => (isPlate(index) && canFollow(name) ? [index] : []));
    const follows = [
      ...others.filter(({ name }) => world.indexOfName.has(name)).map(({ name, label }) => [`Follow ${label}`, FOLLOW + name]),
      ...((places.length && !plates.length) || one_machine ? [] : [[hasMoved() || followed() !== WHICHEVER ? "Follow the plate" : "Follow the plate (from its first move)", FOLLOW + WHICHEVER]]), // so nobody wonders why nothing happens before Play
      ...entries(arms, FOLLOW).map(([text, value]) => [arms.length > 1 ? `Follow ${text}` : "Follow the arm", value]),
      ...entries(plates, FOLLOW).map(([text, value]) => [`Follow ${text}`, value]),
    ];
    const options = (list) => list.map(([text, value]) => new Option(text, value));
    const line = () => document.createElement("hr");
    menu.replaceChildren(new Option("Go to or follow \u2026", ""), ...options(follows), line(), ...options(places.length ? places.map(({ name }) => [name, name]) : entries(machines(furniture))), ...(one_machine ? [] : [line(), new Option("Numbers for developers", NUMBERS)]));
    menu.value = followed() === null ? "" : FOLLOW + followed();
  };
  onFollow(() => world && fill());

  // For other additions to the page. `follow` takes the name of a plate or of the arm, and null to let it go; `followed` tells it.
  const follow = (name) => (name === null ? letGo() : choose(FOLLOW + name));
  // `go` takes the name of a view, `stand` a place in the room. `near`: see look.py.
  const followedAs = (name) => (followed() !== null && thingOf(name)?.name === followed() ? name : followed());
  window.plrLook = { ...window.plrLook, seen, stopFollowing: leave, openFor, hidden, canFollow, follow, followed: followedAs, go: choose, stand, near };

  const bar = document.createElement("div");
  bar.id = "plr-look-views";
  bar.append(...buttons.values(), menu);
  document.querySelector("main").append(bar, note);
  lookFrom(start, false);

  let known = null;
  let again = performance.getEntriesByType("navigation")[0]?.type === "reload" ? chosen() : [];
  return () => { // before each frame
    keepRow();
    markFollowed();
    if (known === drawn.meshes) return;
    known = drawn.meshes; // a new scene may have other machines and plates
    fill();
    const there = (choice) => buttons.has(choice) || [...menu.options].some(({ value }) => value && value === choice);
    const choices = again.filter(there); // another room may not have them
    again = [];
    choices.forEach(choose);
  };
}

/** What the owner has chosen last, also before a reload of the page: a view or a machine, and what is followed in it. */
function chosen() {
  try {
    return JSON.parse(sessionStorage.getItem(CHOSEN)) ?? [];
  } catch {
    return [];
  }
}

/** A line that says what a view does not show. */
function makeNote() {
  const note = document.createElement("p");
  note.id = "plr-look-note";
  note.setAttribute("role", "status");
  note.hidden = true;
  return note;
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

/** All that stands between the camera and a box goes away, in the whole picture: a round window as large as a machine would only be in the way.
 * `boxStays`: what is in the box is not cut. `whole`: the name of a thing that is not cut either, with all that hangs on it. */
function openBefore(box, direction, keep, boxStays = true, whole = null) {
  const [half, middle] = [box.getSize(new THREE.Vector3()).multiplyScalar(0.5), box.getCenter(new THREE.Vector3())];
  const axis = direction.clone().normalize();
  const deep = Math.abs(half.x * axis.x) + Math.abs(half.y * axis.y) + Math.abs(half.z * axis.z);
  openFor({ middle: () => middle, radius: half.length() * WHOLE_PICTURE, keep: keep ?? deep * 0.6, box: boxStays ? box.clone().expandByScalar(25) : undefined, isWhole: whole ? (index) => isIn(index, whole) : undefined });
}

const isIn = (index, whole) => index >= 0 && (world.names[index] === whole || isIn(world.parentOf[index], whole));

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
