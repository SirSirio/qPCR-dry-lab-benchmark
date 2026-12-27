// From which side can one see a thing? Solid machines and racks hide what stands behind them, so a view turns until the sight is free.

import * as THREE from "three";

import { isVisible, meshes, modelMeshes } from "/drawn.js";
import { sizeOf, world } from "/world.js";
import { firstTriangle } from "./pick.js";

const TURNS = [0, 15, -15, 30, -30, 45, -45, 60, -60, 80, -80, 100, -100, 120, -120, 140, -140, 160, -160, 180]; // degrees around the thing
const HEIGHTS = [null, 8, 20, 35, 50, 65]; // degrees above the floor; null: as wanted
const SMALL = 100; // mm: what is smaller does not hide much
const ELBOW_ROOM = 60; // mm around the camera
const ENOUGH_HIDDEN = 0.4;
const FINALISTS = 60; // so many directions are looked at closely

/**
 * The direction nearest to `wanted` from which `points` can be seen. `eyeOf` tells where the camera stands for a direction.
 * `firm`: somebody has chosen this side, so a turn away from it must be worth more.
 * Machines are looked at as boxes. A rack is mostly air, so for `furniture` (categories) the real shape counts, for the best directions only.
 */
export function freeSight(points, wanted, eyeOf, furniture = [], firm = false) {
  const things = obstacles(points, furniture);
  const around = Math.atan2(wanted.y, wanted.x);
  const above = Math.asin(wanted.clone().normalize().z);
  const found = [];
  for (const height of HEIGHTS)
    for (const turn of TURNS) {
      const up = height === null ? above : height * THREE.MathUtils.DEG2RAD;
      const side = around + turn * THREE.MathUtils.DEG2RAD;
      const direction = new THREE.Vector3(Math.cos(up) * Math.cos(side), Math.cos(up) * Math.sin(side), Math.sin(up));
      const eye = eyeOf(direction);
      const inside = things.some(({ box, inverse }) => box.distanceToPoint(eye.clone().applyMatrix4(inverse)) < ELBOW_ROOM);
      const hidden = points.filter((point) => things.some((thing) => isBetween(thing, point, eye))).length / points.length;
      found.push({ direction, eye, hidden, cost: (inside ? 5 : 0) + hidden + Math.abs(turn) / (firm ? 130 : 300) + Math.abs(up - above) / 4 }); // a little hidden is better than a view from behind
    }
  found.sort((a, b) => a.cost - b.cost);
  const racks = modelMeshes.filter(({ modelIndex }) => furniture.includes(world.models[modelIndex].category)).flatMap(({ instances, meshes: parts }) => instances.flatMap((index) => parts.map((mesh) => [mesh, world.matrices[index].clone().multiply(mesh.userData.at[0])])));
  const some = points.filter((_, k) => k % 3 === 0);
  for (const one of found.slice(0, FINALISTS)) {
    const byRacks = some.filter((point) => isBehind(racks, point, one.eye)).length / some.length;
    one.cost += byRacks + 2 * Math.max(0, one.hidden + byRacks - ENOUGH_HIDDEN); // a post in the picture is nothing, half a machine is much
  }
  return found.slice(0, FINALISTS).reduce((a, b) => (b.cost < a.cost ? b : a)).direction;
}

const look = new THREE.Ray();

function isBehind(racks, point, eye) {
  look.set(eye, point.clone().sub(eye).normalize()); // from the camera on, as one sees it
  return racks.some(([mesh, matrix]) => {
    const hit = firstTriangle(look, mesh.geometry, matrix);
    return hit !== null && hit.distanceTo(eye) < point.distanceTo(eye) - 1;
  });
}

/** The boxes of all that is solid. What a point lies in is no obstacle: it is the thing itself, or the room around it. */
function obstacles(points, furniture) {
  const found = [];
  for (const { look, model, instances } of meshes) {
    if ((look !== "block" && !model.mesh?.url) || furniture.includes(model.category)) continue;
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
