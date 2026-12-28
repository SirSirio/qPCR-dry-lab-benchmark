// A soft dark seam on the deck around all that stands on it. The lamp throws a shadow to one side only. In a real room light comes from everywhere, and
// where a thing stands on a plate little of it gets between them. Without that, racks seem to float. One sheet with a little arithmetic costs nothing.

import * as THREE from "three";

const REACH = 16; // mm: so far one sees it
const DARK = 0.55; // right beside the thing
const OVER = 0.6; // mm above the deck, and above the film of light on it

/** `stands`: [x, y, x, y] of two corners, and the height of the deck, in mm of the room. */
export function putShadows(stands, view) {
  const { attribute, float, length, max } = THREE.TSL;
  const [points, places, halves, faces] = [[], [], [], []];
  for (const [x0, y0, x1, y1, z] of stands) {
    const [w, d] = [(x1 - x0) / 2, (y1 - y0) / 2];
    const first = points.length / 3;
    for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
      const [x, y] = [a * (w + REACH), b * (d + REACH)];
      points.push((x0 + x1) / 2 + x, (y0 + y1) / 2 + y, z + OVER);
      places.push(x, y);
      halves.push(w, d);
    }
    faces.push(first, first + 1, first + 2, first, first + 2, first + 3);
  }
  const shape = new THREE.BufferGeometry();
  shape.setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
  shape.setAttribute("place", new THREE.Float32BufferAttribute(places, 2));
  shape.setAttribute("half_size", new THREE.Float32BufferAttribute(halves, 2));
  shape.setIndex(faces);
  const material = new THREE.MeshBasicNodeMaterial({ color: 0x000000, transparent: true, depthWrite: false });
  const beside = length(max(attribute("place", "vec2").abs().sub(attribute("half_size", "vec2")), 0)); // mm
  material.opacityNode = float(1).sub(beside.div(REACH)).max(0).pow(2.2).mul(DARK);
  const sheet = new THREE.Mesh(shape, material);
  sheet.renderOrder = 1; // after the light on the deck
  view.add(sheet);
}
