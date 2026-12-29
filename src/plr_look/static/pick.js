// What is under the mouse, by what one sees. The viewer looks at boxes only, and the box of a rack is mostly air: whoever clicked on a machine
// in it got the rack. Here a thing with a 3D model is hit by its drawn surface, a plain block by its box, and glass by nothing.

import * as THREE from "three";

import { isVisible, meshes, meshRoots, modelMeshes, placementOf } from "/drawn.js";
import { modelOf, sizeOf, world } from "/world.js";
import { isCut, opening } from "./cut.js";

const STICKS_OUT = 60; // mm: so far a handle or a cable may stand out of the box of its machine

/**
 * In place of `raycaster.intersectObjects` in the viewer's `pick`: the hits in the same form, the nearest first.
 * `isBare`: whether nothing is drawn for the box of a model; such a box counts only when there is nothing else on the way.
 * `intoWells`: who points into a well means the well. It is a hole, and its clear floor is glass: else the carrier under the plate was meant.
 */
export function hitsBySight(raycaster, candidates, isBare, intoWells = false) {
  let surfaces = hitSurfaces(raycaster.ray);
  const boxes = candidates.filter((mesh) => !isShaped(entryOf(mesh)));
  const hits = raycaster.intersectObjects(boxes, false);
  const bare = hits.filter(({ object }) => isBare(entryOf(object)));
  // The mouse goes through glass. Only where nothing is behind it, the glass itself is meant, and a rack of glass last of all.
  for (const glass of ["machine", "all"]) if (!surfaces.length && bare.length === hits.length) surfaces = hitSurfaces(raycaster.ray, glass);
  if (intoWells) {
    const nearest = Math.min(...surfaces.map(({ distance }) => distance));
    const wells = meshes.filter((entry) => modelOf(entry.instances[0]).category === "well" && entry.detailVisible !== false).map(({ mesh }) => mesh);
    const [well] = raycaster.intersectObjects(wells, false);
    if (well && well.distance < nearest) return [well, ...surfaces];
  }
  return [...[...surfaces, ...hits.filter((hit) => !bare.includes(hit))].sort((a, b) => a.distance - b.distance), ...bare];
}

/** Whether this kind of thing is seen as its model now, and not as its box. */
export const isShaped = (entry) => entry.modelDrawn && !entry.standsIn;

const entryOf = (mesh) => meshes.find((entry) => entry.mesh === mesh);

function hitSurfaces(ray, glass = "") {
  const inFront = [];
  for (const entry of meshes) {
    if (!isShaped(entry) || modelOf(entry.instances[0]).category === "facility") continue; // the walls of the room are never meant
    for (const index of entry.instances) {
      const far = isVisible(index) ? toBox(ray, index) : null;
      if (far !== null) inFront.push([far, index, entry]);
    }
  }
  inFront.sort(([a], [b]) => a - b);
  const hits = [];
  let nearest = Infinity;
  for (const [far, index, entry] of inFront) {
    if (far > nearest) break; // all that follows is behind what we have
    const point = onSurface(ray, index, entry.modelIndex, glass);
    if (!point) continue;
    const distance = point.distanceTo(ray.origin);
    hits.push({ object: entry.mesh, instanceId: placementOf[index].slot, distance, point });
    nearest = Math.min(nearest, distance);
  }
  return hits;
}

const box = new THREE.Box3();
const local = new THREE.Ray();
const back = new THREE.Matrix4();

function toBox(ray, index) {
  box.min.set(0, 0, 0).subScalar(STICKS_OUT);
  box.max.set(...sizeOf(modelOf(index))).addScalar(STICKS_OUT);
  local.copy(ray).applyMatrix4(back.copy(world.matrices[index]).invert());
  if (box.containsPoint(local.origin)) return 0;
  const point = local.intersectBox(box, new THREE.Vector3());
  return point && point.distanceTo(local.origin); // resources are only turned and moved, so this is in mm of the room
}

/** The first point of the drawn model on the ray, or null. */
function onSurface(ray, index, modelIndex, glass) {
  let best = null;
  const open = opening.isWhole(index) ? undefined : isCut;
  const look = (mesh, matrix) => {
    if (!mesh.visible || !mesh.material.visible || (isGlass(mesh.material) && (!glass || (glass === "machine" && mesh.userData.thin)))) return;
    const point = firstTriangle(ray, mesh.geometry, matrix, open);
    if (point && (!best || point.distanceTo(ray.origin) < best.distanceTo(ray.origin))) best = point;
  };
  for (const built of modelMeshes)
    if (built.modelIndex === modelIndex && built.instances.includes(index)) for (const mesh of built.meshes) look(mesh, world.matrices[index].clone().multiply(mesh.userData.at[0]));
  for (const root of meshRoots) if (root.userData.index === index) root.traverse((part) => part.isMesh && look(part, part.matrixWorld));
  return best;
}

const isGlass = (material) => material.transparent && material.opacity < 0.6;

const inRoom = new THREE.Vector3();
const corners = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()];

/** Where a ray meets a shape that stands at `matrix`, or null. `open`: points through which it goes on, see window.js. */
export function firstTriangle(ray, geometry, matrix, open = () => false) {
  local.copy(ray).applyMatrix4(back.copy(matrix).invert());
  geometry.boundingBox ?? geometry.computeBoundingBox();
  if (!local.intersectsBox(geometry.boundingBox)) return null;
  const { position } = geometry.attributes;
  const order = geometry.index;
  const point = new THREE.Vector3();
  let best = null;
  let least = Infinity;
  for (const { start, count, bounds } of geometry.userData.pieces ?? [{ start: 0, count: (order ?? position).count }]) {
    if (bounds && !local.intersectsBox(bounds)) continue;
    for (let i = start; i < start + count; i += 3) {
      for (let k = 0; k < 3; k++) corners[k].fromBufferAttribute(position, order ? order.getX(i + k) : i + k);
      if (!local.intersectTriangle(...corners, false, point)) continue;
      const far = point.distanceToSquared(local.origin);
      if (far < least && !open(inRoom.copy(point).applyMatrix4(matrix))) [least, best] = [far, point.clone()];
    }
  }
  return best?.applyMatrix4(matrix) ?? null;
}
