// How the camera comes after something that moves. Only arithmetic: follow.js uses it for the camera, and a test looks whether it is right.

import * as THREE from "three";

/** One picture later: `place` goes on its way to `goal`. It starts and ends softly and never shoots over it; `seconds` is how far it stays behind
 * a goal that moves. Changes `place` and `speed`. */
export function comeSoftly(place, goal, speed, seconds, delta) {
  const stiff = 2 / seconds;
  const x = stiff * delta;
  const left = 1 / (1 + x + 0.48 * x * x + 0.235 * x * x * x); // nearly e^-x, and safe for a long delta
  const away = place.clone().sub(goal);
  const push = speed.clone().addScaledVector(away, stiff).multiplyScalar(delta);
  speed.addScaledVector(push, -stiff).multiplyScalar(left);
  place.copy(goal).add(away.add(push).multiplyScalar(left));
}

const NEAREST = 100; // mm before the camera

/** How far a camera at `eye` must move sideways, up or down, so that `point` lies in the middle part of its picture; `share` is 1 for the whole
 * picture. Nothing, if it lies there already. */
export function shiftToSee(point, eye, { quaternion, fov, aspect }, share) {
  const [right, up, ahead] = [[1, 0, 0], [0, 1, 0], [0, 0, -1]].map((axis) => new THREE.Vector3(...axis).applyQuaternion(quaternion));
  const way = point.clone().sub(eye);
  const high = Math.tan((fov * Math.PI) / 360) * Math.max(way.dot(ahead), NEAREST) * share;
  const over = (far, limit) => far - THREE.MathUtils.clamp(far, -limit, limit);
  return right.multiplyScalar(over(way.dot(right), high * aspect)).addScaledVector(up, over(way.dot(up), high));
}

/** So many pixels wide is a thing of `mm` in the middle of a picture that is `height` pixels high. */
export const pixelsWide = (mm, distance, { fov }, height) => (mm * height) / (2 * distance * Math.tan((fov * Math.PI) / 360));

/** Of a way, only what lies in the plane of a wall: `along` is the level direction of the wall. */
export const inTheWall = (way, along) => new THREE.Vector3(0, 0, way.z).addScaledVector(along, way.dot(along));
