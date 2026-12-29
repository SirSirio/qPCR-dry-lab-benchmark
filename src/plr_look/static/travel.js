// The camera glides to a new place.

import * as THREE from "three";

import { invalidate, whileMoving } from "/frame.js";
import * as renderer from "/renderer.js";
import { aim, fillsTheFreePart, freeArea } from "./free_area.js";

const GLIDE_MS = 650;
const SPARE = 1.04; // the box fills this part less of the picture than it could
const X = new THREE.Vector3(1, 0, 0);

let glide = null;
let shown = null; // the last view: { again: () => shows it once more, place }
const OPENING = 30; // degrees. The viewer has 45, which bends a room at its edges

export const isTravelling = () => glide !== null;

/** The hand on the mouse is stronger than any camera of ours. */
export const stay = () => (glide = null);

/** Whether the camera still stands where the last view has put it. */
export const isUntouched = () => !glide && shown !== null && renderer.camera.position.distanceTo(shown.place) < 1;

/** All of it goes along x: the camera, what it looks at, and the way that it is on. */
export function carry(mm) {
  for (const place of [renderer.camera.position, renderer.controls.target, ...(glide ? [glide.from.place, glide.from.target, glide.to.place, glide.to.target] : []), ...(shown ? [shown.place] : [])])
    place.x += mm;
  renderer.camera.updateMatrixWorld();
}

/** From how far the camera would show this box. */
export function distanceFor(box, direction) {
  const { camera, controls } = renderer;
  const [place, target] = [camera.position.clone(), controls.target.clone()];
  renderer.frameBox(box, direction);
  const distance = camera.position.distanceTo(controls.target);
  camera.position.copy(place);
  controls.target.copy(target);
  return distance;
}

export function show(box, direction, gently) {
  go(gently, () => show(box, direction, false), () => {
    open(OPENING);
    renderer.frameBox(box, direction);
    fit(box);
  });
}

/** The camera stands at a place of its own, such as close under the arm of a robot, where no box could put it. `opening` in degrees. */
export function stand(place, gently) {
  const { eye, at, opening } = place;
  go(gently, () => stand(place, false), () => {
    open(opening);
    renderer.controls.target.set(...at);
    renderer.camera.position.set(...eye);
    aim();
    renderer.camera.updateMatrixWorld();
  });
}

function open(degrees) {
  renderer.camera.fov = degrees;
  renderer.camera.updateProjectionMatrix();
}

/** `put` places the camera; from where it is now it glides there. */
function go(gently, again, put) {
  const { camera: before, controls } = renderer;
  const from = { place: before.position.clone(), target: controls.target.clone(), opening: before.fov };
  const wasFlat = renderer.projection === "orthographic";
  glide = null;
  renderer.setProjection("perspective");
  put();
  shown = { again, place: renderer.camera.position.clone() };
  invalidate();
  if (!gently || wasFlat || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const { camera } = renderer;
  const to = { place: camera.position.clone(), target: controls.target.clone(), opening: camera.fov };
  const [a, b] = [from, to].map(({ place, target }) => place.clone().sub(target));
  glide = { from, to, ms: GLIDE_MS * (1 + a.angleTo(b)), began: performance.now() }; // longer for a large turn
  move();
}

/** The picture has another size now, or a panel was opened or closed: the same view again, unless somebody has moved the camera since. */
export function showAgain() {
  if (glide || !shown || renderer.camera.position.distanceTo(shown.place) > 1) return;
  shown.again();
}

const corner = new THREE.Vector3();

/** The viewer places the camera for the whole picture, and only roughly. If panels cover a part of the picture, the box fills what is left. */
function fit(box) {
  const { camera, controls, viewportEl } = renderer;
  const { clientWidth: wide, clientHeight: high } = viewportEl;
  const free = freeArea();
  if (!fillsTheFreePart()) return;
  aim();
  for (let k = 0; k < 6; k++) { // from nearer the front of the box is larger, so it takes some steps
    camera.updateMatrixWorld();
    const [low, top] = [new THREE.Vector2(Infinity, Infinity), new THREE.Vector2(-Infinity, -Infinity)];
    for (let i = 0; i < 8; i++) {
      corner.set(i & 1 ? box.max.x : box.min.x, i & 2 ? box.max.y : box.min.y, i & 4 ? box.max.z : box.min.z).project(camera);
      const at = new THREE.Vector2(((corner.x + 1) / 2) * wide, ((1 - corner.y) / 2) * high);
      low.min(at);
      top.max(at);
    }
    const away = camera.position.distanceTo(controls.target);
    const mm = renderer.mmPerPixel();
    const [right, up] = [0, 1].map((column) => new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, column));
    const aside = right.multiplyScalar(((low.x + top.x - free.left - free.right) / 2) * mm).addScaledVector(up, (-(low.y + top.y - free.top - free.bottom) / 2) * mm);
    const times = Math.max((top.x - low.x) / (free.right - free.left), (top.y - low.y) / (free.bottom - free.top)) * SPARE;
    const back = camera.position.clone().sub(controls.target).normalize();
    controls.target.add(aside);
    camera.position.copy(controls.target).addScaledVector(back, away * times);
  }
  camera.updateMatrixWorld();
}

/** On an arc around what one looks at: on a straight line the camera would shoot over it, and turn round in one moment. */
function move() {
  if (!glide) return false;
  const { from, to, ms, began } = glide;
  const share = Math.min(1, (performance.now() - began) / ms);
  const eased = share * share * (3 - 2 * share);
  const { camera, controls } = renderer;
  controls.target.lerpVectors(from.target, to.target, eased);
  if (from.opening && from.opening !== to.opening) open(from.opening + (to.opening - from.opening) * eased);
  const [a, b] = [from, to].map(({ place, target }) => new THREE.Spherical().setFromVector3(place.clone().sub(target).applyAxisAngle(X, -Math.PI / 2))); // its up is y
  const round = THREE.MathUtils.euclideanModulo(b.theta - a.theta + Math.PI, 2 * Math.PI) - Math.PI;
  const now = new THREE.Spherical(a.radius * (b.radius / a.radius) ** eased, a.phi + (b.phi - a.phi) * eased, a.theta + round * eased);
  camera.position.setFromSpherical(now).applyAxisAngle(X, Math.PI / 2).add(controls.target);
  if (share === 1) glide = null;
  return true;
}
whileMoving(move);
