// The camera glides to a new place.

import * as THREE from "three";

import { invalidate, whileMoving } from "/frame.js";
import * as renderer from "/renderer.js";

const GLIDE_MS = 650;
const X = new THREE.Vector3(1, 0, 0);

let glide = null;

export const isTravelling = () => glide !== null;

/** The hand on the mouse is stronger than any camera of ours. */
export const stay = () => (glide = null);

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

/** Goes where the viewer's own rule for a box would stand. */
export const show = (box, direction, gently) => go(() => renderer.frameBox(box, direction), gently);

const FULL = 1.3; // so much wider than high is a picture in which the places of `stand` were chosen. In a narrower one the camera goes back

/** Goes to a place in the room, `eye`, and looks at `at`. */
export const stand = (eye, at, gently) => go(() => {
  const away = eye.clone().sub(at);
  renderer.frameBox(new THREE.Box3(at.clone(), at.clone()).expandByScalar(away.length() / 5), away); // it also sets how near and how far one sees
  renderer.camera.position.copy(at).add(away.multiplyScalar(Math.max(1, FULL / renderer.camera.aspect)));
  renderer.camera.lookAt(at);
}, gently);

function go(put, gently) {
  const { camera: before, controls } = renderer;
  const from = { place: before.position.clone(), target: controls.target.clone() };
  const wasFlat = renderer.projection === "orthographic";
  glide = null;
  renderer.setProjection("perspective");
  put();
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
whileMoving(move);
