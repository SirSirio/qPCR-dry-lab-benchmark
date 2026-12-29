// The liquid in a vessel whose inside is known, with its true shape and level, in PyLabRobot's 3D viewer.
//
// The viewer itself draws a vessel as a full box in a colour that says how much is in it. That box hides the model of the vessel and shows no
// level. Here the box is left out for every model that has `mesh.whole`, and with `mesh.liquid` the liquid stands inside the walls (../dress.py).
// The volume is what the viewer gets with every message, also in the middle of a draught. No file of PyLabRobot is changed.
//
// All vessels of one kind are one thing to draw, so a plate with 96 wells costs as much as one trough. Only what has changed is worked out again.

import { bodyOf, heightOf, lengthOf, skinLengthOf, skinOf } from "./level.js";

while (!window.plrViewer) await new Promise((done) => setTimeout(done, 5)); // the page first finds out how it can draw
const THREE = await import("three");
const { view } = await import("/renderer.js");
const frames = await import("/frame.js");
const drawn = await import("/drawn.js");
const scene = await import("/world.js");

const WATER = 0x5a8ea6; // a buffer has no colour; this pale blue is only there so that one sees it
const LIQUID = new THREE.MeshStandardMaterial({ color: WATER, roughness: 0.08, metalness: 0, flatShading: true });
const THROUGH_THE_WALL = new THREE.MeshStandardMaterial({ color: WATER, roughness: 0.35, metalness: 0, flatShading: true, transparent: true, opacity: 0.34, depthWrite: false });
THROUGH_THE_WALL.polygonOffset = true;
THROUGH_THE_WALL.polygonOffsetFactor = THROUGH_THE_WALL.polygonOffsetUnits = -2;
const corner = new THREE.Vector3();
let kinds = new Map(); // names of the vessels that are drawn together -> what is drawn

/** One mesh with room for `count` pieces of `size` numbers each. */
function many(material, count, size, order) {
  const shape = new THREE.BufferGeometry();
  for (const name of ["position", "normal"]) shape.setAttribute(name, new THREE.BufferAttribute(new Float32Array(count * size), 3));
  const mesh = new THREE.Mesh(shape, material);
  mesh.frustumCulled = false; // its size changes all the time
  mesh.matrixAutoUpdate = false;
  mesh.renderOrder = order;
  view.add(mesh);
  return {
    mesh,
    put(slot, points, matrix) {
      const { array } = shape.attributes.position;
      for (let i = 0; i < size; i += 3) corner.fromArray(points, i).applyMatrix4(matrix).toArray(array, slot * size + i);
      shape.attributes.position.needsUpdate = true;
    },
    leave() {
      view.remove(mesh);
      shape.dispose();
    },
  };
}

function makeKind(shape, names) {
  const body = many(LIQUID, names.length, lengthOf(shape), 0);
  const skin = shape.skin ? many(THROUGH_THE_WALL, names.length, skinLengthOf(shape), 3) : null;
  const seen = names.map(() => ({ volume: null, matrix: new THREE.Matrix4() }));
  return {
    names,
    shape,
    seen,
    follow(entry) {
      let any = false;
      entry.instances.forEach((index, slot) => {
        const there = entry.modelDrawn && entry.detailVisible !== false && drawn.isVisible(index);
        const volume = there ? (drawn.stateOf.get(index)?.volume ?? 0) : 0;
        const matrix = scene.world.matrices[index];
        any ||= volume > 0;
        const last = seen[slot];
        if (last.volume === volume && last.matrix.equals(matrix)) return;
        last.volume = volume;
        last.matrix.copy(matrix);
        body.put(slot, bodyOf(shape, volume), matrix);
        skin?.put(slot, skinOf(shape, volume), matrix);
      });
      body.mesh.visible = any;
      if (skin) skin.mesh.visible = any;
    },
    leave() {
      body.leave();
      skin?.leave();
    },
  };
}

function draw() {
  const { world } = scene;
  if (!world) return; // there are frames before the first scene has come
  const here = new Set();
  for (const entry of drawn.meshes) {
    const mesh = world.models[entry.modelIndex]?.mesh;
    if (mesh?.whole) for (const part of [...entry.overlays, entry.edges]) if (part) part.visible = false; // the full box, the coloured floor of a carrier, lines
    if (!mesh?.liquid) continue;
    if (entry.modelDrawn) entry.mesh.material.visible = false; // for a small thing, such as a well seen from afar, the viewer takes out its box again
    const names = entry.instances.map((index) => world.names[index]);
    const key = `${mesh.url}\n${names.join("\n")}`;
    here.add(key);
    if (!kinds.has(key)) kinds.set(key, makeKind(mesh.liquid, names));
    kinds.get(key).follow(entry);
  }
  for (const [key, kind] of kinds)
    if (!here.has(key)) {
      kind.leave();
      kinds.delete(key);
    }
}

frames.beforeDraw(draw);
frames.invalidate();
/** For tests and for other scripts: what stands in each vessel in the picture. `level`: mm above the lowest point of its inside. */
window.plrLiquid = {
  levels: () => Object.fromEntries([...kinds.values()].flatMap(({ names, shape, seen }) => names.map((name, k) => [name, { volume: seen[k].volume, level: heightOf(shape, seen[k].volume) }]))),
};
