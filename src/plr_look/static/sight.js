// From which side can one see a thing? Solid machines and racks hide what stands behind them, so a view turns until the sight is free.

import * as THREE from "three";

import { isVisible, meshes } from "/drawn.js";
import { sizeOf, world } from "/world.js";

const TURNS = [0, 15, -15, 30, -30, 45, -45, 60, -60, 80, -80, 100, -100, 120, -120, 140, -140, 160, -160, 180]; // degrees around the thing
const HEIGHTS = [null, 8, 20, 35, 50, 65]; // degrees above the floor; null: as wanted
const SMALL = 100; // mm: what is smaller does not hide much

/** The direction nearest to `wanted` from which `points` can be seen by a camera that is `far` away from the first of them, the middle. */
export function freeSight(points, wanted, far) {
  const things = obstacles(points);
  const around = Math.atan2(wanted.y, wanted.x);
  const above = Math.asin(wanted.clone().normalize().z);
  let best = null;
  for (const height of HEIGHTS)
    for (const turn of TURNS) {
      const up = height === null ? above : height * THREE.MathUtils.DEG2RAD;
      const side = around + turn * THREE.MathUtils.DEG2RAD;
      const direction = new THREE.Vector3(Math.cos(up) * Math.cos(side), Math.cos(up) * Math.sin(side), Math.sin(up));
      const eye = direction.clone().multiplyScalar(far).add(points[0]);
      const hidden = points.filter((point) => things.some((thing) => isBetween(thing, point, eye))).length / points.length;
      const cost = hidden + Math.abs(turn) / 300 + Math.abs(up - above) / 4; // a little hidden is better than a view from behind
      if (!best || cost < best.cost - 1e-9) best = { cost, direction };
    }
  return best.direction;
}

/** The boxes of all that is solid. What a point lies in is no obstacle: it is the thing itself, or the room around it. */
function obstacles(points) {
  const found = [];
  for (const { look, model, instances } of meshes) {
    if (look !== "block" && !model.mesh?.url) continue;
    const size = new THREE.Vector3(...sizeOf(model));
    if (Math.max(...size) < SMALL) continue;
    const box = new THREE.Box3(new THREE.Vector3(), size);
    for (const index of instances) {
      const inverse = world.matrices[index].clone().invert();
      if (isVisible(index) && !points.some((point) => box.containsPoint(point.clone().applyMatrix4(inverse)))) found.push({ box, inverse });
    }
  }
  return found;
}

const ray = new THREE.Ray();
const hit = new THREE.Vector3();

function isBetween({ box, inverse }, point, eye) {
  ray.origin.copy(point);
  ray.lookAt(eye);
  ray.applyMatrix4(inverse); // only turned and moved, so lengths stay mm
  return ray.intersectBox(box, hit) !== null && hit.distanceTo(ray.origin) < point.distanceTo(eye);
}
