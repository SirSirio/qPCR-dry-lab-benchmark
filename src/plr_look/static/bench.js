// A bench under the robot, as in a lab: a white top on white cupboards, a grey base. It is only a picture: no resource, nothing that one can click, and
// nothing that a robot or a check of collisions knows of. The floor of floor.js then lies a bench lower.

import * as THREE from "three";

import { view } from "/renderer.js";
import * as drawn from "/drawn.js";
import { world } from "/world.js";

const HIGH = 900; // mm: a usual lab bench to stand at
const TOP = 38; // its thickness
const OVER = { left: 330, right: 420, front: 330, back: 190 }; // mm on each side of what stands on it
const BACK_IN = 45; // the cupboards stand back under the top
const BASE = 105; // high
const DOOR = 520; // about so wide
const GAP = 4;
const [WHITE, DOORS, DARK, GREY] = [0xacaeb0, 0xa8abad, 0x4c5155, 0x5f6468]; // in this light the first two are white with something left for the shadows

/** `device`: the category of the thing that stands on the bench. Returns the part for each frame; `floor()` tells how far the floor lies under the things. */
export function makeBench({ device = "device" } = {}) {
  const group = new THREE.Group();
  view.add(group);
  let known = null;
  let place = "";
  const update = () => {
    if (known === drawn.meshes) return;
    known = drawn.meshes;
    const all = new THREE.Box3();
    world.names.forEach((_, index) => {
      if (world.models[world.modelOf[index]].category === device) for (const part of [index, ...world.childrenOf[index]]) if (part === index || /housing/.test(world.models[world.modelOf[part]].category)) all.union(drawn.worldBox(part));
    });
    const now = all.isEmpty() ? "" : [all.min, all.max].flatMap((corner) => corner.toArray().map(Math.round)).join();
    if (now === place) return;
    place = now;
    for (const old of [...group.children]) {
      group.remove(old);
      old.geometry.dispose();
      old.material.dispose();
    }
    if (now) build(group, all);
  };
  update.height = () => (group.children.length ? HIGH : 0);
  return update;
}

function build(group, { min, max }) {
  const [x0, x1, y0, y1, z] = [min.x - OVER.left, max.x + OVER.right, min.y - OVER.front, max.y + OVER.back, min.z];
  const parts = [];
  const box = (a, b, c, d, e, f, color) => {
    const shape = new THREE.BoxGeometry(d - a, e - b, f - c).translate((a + d) / 2, (b + e) / 2, (c + f) / 2);
    const paint = new THREE.Color(color);
    shape.setAttribute("color", new THREE.BufferAttribute(new Float32Array(shape.attributes.position.count * 3).map((_, k) => paint.toArray()[k % 3]), 3));
    parts.push(shape);
  };
  box(x0, y0, z - TOP, x1, y1, z - 0.6, WHITE);
  const [cx0, cx1, cy0, cy1, low, high] = [x0 + BACK_IN, x1 - BACK_IN, y0 + BACK_IN, y1 - BACK_IN, z - HIGH + BASE, z - TOP - 8];
  box(cx0 + 20, cy0 + 20, low, cx1 - 20, cy1 - 20, z - TOP, DARK); // what one sees in the gaps
  box(cx0 + 40, cy0 + 40, z - HIGH, cx1 - 40, cy1 - 40, low, GREY);
  const doors = (from, to, put) => {
    const count = Math.max(1, Math.round((to - from) / DOOR));
    const wide = (to - from) / count;
    for (let k = 0; k < count; k++) put(from + k * wide + GAP / 2, from + (k + 1) * wide - GAP / 2);
  };
  doors(cx0, cx1, (a, b) => {
    box(a, cy0, low, b, cy0 + 20, high, DOORS);
    box(a, cy1 - 20, low, b, cy1, high, DOORS);
  });
  doors(cy0 + 20 + GAP, cy1 - 20 - GAP, (a, b) => {
    box(cx0, a, low, cx0 + 20, b, high, DOORS);
    box(cx1 - 20, a, low, cx1, b, high, DOORS);
  });
  group.add(joined(parts));
}

function joined(parts) {
  const all = new THREE.BufferGeometry();
  for (const name of ["position", "normal", "color"]) {
    const data = parts.flatMap((part) => [...part.toNonIndexed().attributes[name].array]);
    all.setAttribute(name, new THREE.BufferAttribute(new Float32Array(data), 3));
  }
  for (const part of parts) part.dispose();
  const mesh = new THREE.Mesh(all, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.55, metalness: 0 }));
  mesh.receiveShadow = true;
  mesh.userData.bench = true;
  return mesh;
}
