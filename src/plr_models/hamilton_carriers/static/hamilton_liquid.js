// The liquid in a vessel whose inside is known, with its true shape and level, in PyLabRobot's 3D viewer.
//
// The viewer itself draws a vessel as a full box in a colour that says how much is in it. That box hides the model of the vessel and shows no
// level. Here the box is left out for every model that has `mesh.whole`, and with `mesh.liquid` the liquid stands inside the walls (../dress.py).
// The volume is what the viewer gets with every message, also in the middle of a draught. No file of PyLabRobot is changed.

import { bodyOf } from "./level.js";

while (!window.plrViewer) await new Promise((done) => setTimeout(done, 5)); // the page first finds out how it can draw
const THREE = await import("three");
const { view } = await import("/renderer.js");
const frames = await import("/frame.js");
const drawn = await import("/drawn.js");
const scene = await import("/world.js");

const WATER = 0x5a8ea6; // a buffer has no colour; this pale blue is only there so that one sees it
const material = new THREE.MeshStandardMaterial({ color: WATER, roughness: 0.08, metalness: 0, flatShading: true });
let bodies = new Map(); // name of the vessel -> its liquid

function bodyFor(name) {
  if (!bodies.has(name)) {
    const body = new THREE.Mesh(new THREE.BufferGeometry(), material);
    body.matrixAutoUpdate = false;
    body.frustumCulled = false; // its size changes all the time
    body.userData.liquidOf = name;
    view.add(body);
    bodies.set(name, body);
  }
  return bodies.get(name);
}

function draw() {
  const { world } = scene;
  if (!world) return; // there are frames before the first scene has come
  const here = new Set();
  for (const entry of drawn.meshes) {
    const mesh = world.models[entry.modelIndex]?.mesh;
    if (mesh?.whole) for (const part of [...entry.overlays, entry.edges]) if (part) part.visible = false; // the full box, the coloured floor of a carrier, lines
    const shape = mesh?.liquid;
    if (!shape) continue;
    for (const index of entry.instances) {
      const name = world.names[index];
      const body = bodyFor(name);
      here.add(name);
      const volume = drawn.stateOf.get(index)?.volume ?? 0;
      if (body.userData.volume !== volume) {
        body.userData.volume = volume;
        body.geometry.dispose();
        body.geometry = new THREE.BufferGeometry();
        body.geometry.setAttribute("position", new THREE.BufferAttribute(bodyOf(shape, volume), 3));
        body.geometry.computeVertexNormals();
      }
      body.visible = volume > 0 && entry.modelDrawn && !entry.standsIn && drawn.isVisible(index);
      if (!body.matrix.equals(world.matrices[index])) {
        body.matrix.copy(world.matrices[index]);
        body.matrixWorldNeedsUpdate = true;
      }
    }
  }
  for (const [name, body] of bodies)
    if (!here.has(name)) {
      view.remove(body);
      body.geometry.dispose();
      bodies.delete(name);
    }
}

frames.beforeDraw(draw);
frames.invalidate();
window.plrLiquid = { bodies: () => bodies }; // for tests
