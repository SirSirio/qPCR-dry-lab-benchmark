// A shape as a list of triangles, and a cut through it at one height.

import * as THREE from "three";

/** The triangles of a shape, each as three { point, normal, uv }, moved by `matrix`. */
export function corners({ index, attributes: { position, normal, uv } }, matrix) {
  const turned = new THREE.Matrix3().getNormalMatrix(matrix);
  const corner = (k) => {
    const i = index ? index.getX(k) : k;
    return {
      point: new THREE.Vector3().fromBufferAttribute(position, i).applyMatrix4(matrix),
      normal: new THREE.Vector3().fromBufferAttribute(normal, i).applyMatrix3(turned).normalize(),
      uv: uv ? new THREE.Vector2().fromBufferAttribute(uv, i) : new THREE.Vector2(),
    };
  };
  const count = index?.count ?? position.count;
  return Array.from({ length: count / 3 }, (_, face) => [0, 1, 2].map((k) => corner(3 * face + k)));
}

const between = (a, b, share) => ({ point: a.point.clone().lerp(b.point, share), normal: a.normal.clone().lerp(b.normal, share), uv: a.uv.clone().lerp(b.uv, share) });
const copy = ({ point, normal, uv }) => ({ point: point.clone(), normal: normal.clone(), uv: uv.clone() });

/** One triangle, cut at the height `z`: the triangles below it and those above it. They share no corner object, so one side can be moved alone. */
export function cutAt(triangle, z) {
  const part = (keeps) => {
    const kept = triangle.flatMap((a, k) => {
      const b = triangle[(k + 1) % 3];
      const crosses = keeps(a.point.z) !== keeps(b.point.z);
      return [...(keeps(a.point.z) ? [copy(a)] : []), ...(crosses ? [between(a, b, (z - a.point.z) / (b.point.z - a.point.z))] : [])];
    });
    return Array.from({ length: Math.max(0, kept.length - 2) }, (_, k) => [copy(kept[0]), copy(kept[k + 1]), copy(kept[k + 2])]);
  };
  return { low: part((at) => at < z), high: part((at) => at >= z) };
}
