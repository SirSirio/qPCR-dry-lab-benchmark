// Which points are cut away so that one sees what lies behind them: the rule of window.js, for the mouse and for rays.

import * as THREE from "three";

/** `goal` is what the camera at `eye` looks at. Around the line between them everything is open, up to `keep` mm before the goal. The opening is
 * `radius` mm wide at the goal and narrower towards the camera, so it is a round window in the picture. Inside the box `low`, `high` nothing is cut. */
export const opening = { eye: new THREE.Vector3(), goal: new THREE.Vector3(), low: new THREE.Vector3(), high: new THREE.Vector3(), radius: 0, keep: 0 };

const whole = new THREE.Box3();

export function isCut(point) {
  const { eye, goal, low, high, radius, keep } = opening;
  if (radius < 1 || whole.set(low, high).containsPoint(point)) return false;
  const way = goal.clone().sub(eye);
  const far = way.length();
  const here = point.clone().sub(eye);
  const along = here.dot(way.normalize());
  return along > 0 && along < far - keep && here.addScaledVector(way, -along).length() < (radius * along) / far;
}
