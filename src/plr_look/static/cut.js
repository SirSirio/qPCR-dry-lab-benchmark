// Which points are cut away so that one sees what lies behind them: the rule of window.js, for the mouse and for rays.

import * as THREE from "three";

/** `goal` is what the camera at `eye` looks at. Around the line between them everything is open, up to `keep` mm before the goal. The opening is
 * `radius` mm wide at the goal and narrower towards the camera, so it is a round window in the picture. Inside the box `low`, `high` nothing is cut.
 * `isWhole` tells for a number in the tree whether this thing is never cut, wherever it stands. */
export const opening = { eye: new THREE.Vector3(), goal: new THREE.Vector3(), low: new THREE.Vector3(), high: new THREE.Vector3(), radius: 0, keep: 0, isWhole: () => false };

const whole = new THREE.Box3();
const RIM_TOO = 1.03; // the line around the window is a little outside of it

const inside = new THREE.Matrix4();
const way = new THREE.Ray();
const end = new THREE.Vector3();
const wide = new THREE.Box3();
const hit = new THREE.Vector3();

/** Whether anything in one of these `boxes` may be cut now; `matrix` puts them into the room. It may say yes too often, but never no by mistake: a
 * box that is so much larger as the window is wide must meet the line from the eye to the goal. */
export function mayBeCut(boxes, matrix) {
  const { eye, goal, radius, keep } = opening;
  if (radius < 1) return false;
  inside.copy(matrix).invert();
  way.origin.copy(eye).applyMatrix4(inside);
  end.copy(goal).applyMatrix4(inside).sub(way.origin); // things are only turned and moved, so lengths stay mm
  const far = end.length() - keep;
  way.direction.copy(end).normalize();
  return boxes.some((box) => {
    wide.copy(box).expandByScalar(radius * RIM_TOO);
    return wide.containsPoint(way.origin) || (way.intersectBox(wide, hit) !== null && hit.distanceTo(way.origin) < far);
  });
}

export function isCut(point) {
  const { eye, goal, low, high, radius, keep } = opening;
  if (radius < 1 || whole.set(low, high).containsPoint(point)) return false;
  const way = goal.clone().sub(eye);
  const far = way.length();
  const here = point.clone().sub(eye);
  const along = here.dot(way.normalize());
  return along > 0 && along < far - keep && here.addScaledVector(way, -along).length() < (radius * along) / far;
}
