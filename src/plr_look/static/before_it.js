// Whether the arm of a robot stands before a point, seen from the camera. The arm is one shape of some thousand triangles, and few points are asked for.

import * as THREE from "three";

import { MOVING_PARTS } from "/constants.js";
import { meshRoots } from "/drawn.js";
import { camera } from "/renderer.js";
import { modelOf } from "/world.js";

const back = new THREE.Matrix4();
const eye = new THREE.Vector3();
const way = new THREE.Vector3();
const flat = new WeakMap(); // a shape -> its triangles as one list of numbers: corner a, then b - a, then c - a

function trianglesOf(shape) {
  if (flat.has(shape)) return flat.get(shape);
  const { index, attributes: { position } } = shape;
  const count = index?.count ?? position.count;
  const list = new Float32Array(3 * count);
  const at = (k) => (index ? index.getX(k) : k);
  for (let i = 0; i < count; i += 3) {
    const [a, b, c] = [at(i), at(i + 1), at(i + 2)];
    for (let k = 0; k < 3; k++) {
      const start = position.getComponent(a, k);
      list[3 * i + k] = start;
      list[3 * i + 3 + k] = position.getComponent(b, k) - start;
      list[3 * i + 6 + k] = position.getComponent(c, k) - start;
    }
  }
  flat.set(shape, list);
  return list;
}

/** Moeller and Trumbore: does the line from `eye` along `way` (0 to 1) meet a triangle? */
function meets(list) {
  const [ox, oy, oz, dx, dy, dz] = [eye.x, eye.y, eye.z, way.x, way.y, way.z];
  for (let i = 0; i < list.length; i += 9) {
    const [e1x, e1y, e1z, e2x, e2y, e2z] = [list[i + 3], list[i + 4], list[i + 5], list[i + 6], list[i + 7], list[i + 8]];
    const px = dy * e2z - dz * e2y;
    const py = dz * e2x - dx * e2z;
    const pz = dx * e2y - dy * e2x;
    const det = e1x * px + e1y * py + e1z * pz;
    if (det > -1e-12 && det < 1e-12) continue;
    const [tx, ty, tz] = [ox - list[i], oy - list[i + 1], oz - list[i + 2]];
    const u = (tx * px + ty * py + tz * pz) / det;
    if (u < 0 || u > 1) continue;
    const qx = ty * e1z - tz * e1y;
    const qy = tz * e1x - tx * e1z;
    const qz = tx * e1y - ty * e1x;
    const v = (dx * qx + dy * qy + dz * qz) / det;
    if (v < 0 || u + v > 1) continue;
    const t = (e2x * qx + e2y * qy + e2z * qz) / det;
    if (t > 0 && t < 0.999) return true;
  }
  return false;
}

/** `point` in the room. Only a solid arm hides something: PyLabRobot's own one is half transparent. */
export function isBehindTheArm(point) {
  return meshRoots.some((root) => {
    if (!MOVING_PARTS.has(modelOf(root.userData.index).category)) return false;
    let hidden = false;
    root.traverse((mesh) => {
      if (hidden || !mesh.isMesh || mesh.material.transparent) return;
      back.copy(root.matrix);
      for (let at = mesh, chain = []; at !== root; at = at.parent) {
        chain.push(at.matrix);
        if (at.parent === root) for (const one of chain.reverse()) back.multiply(one);
      }
      back.invert();
      eye.copy(camera.position).applyMatrix4(back);
      way.copy(point).applyMatrix4(back).sub(eye);
      hidden = meets(trianglesOf(mesh.geometry));
    });
    return hidden;
  });
}
