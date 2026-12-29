// The liquid in the wells of the plates that ../dress.py knows, with its true shape and level, in PyLabRobot's 3D viewer.
//
// The viewer itself draws a well as a full cylinder in a colour that says how much is in it. Here that cylinder is left out, and the liquid
// stands inside the walls of the plate. All wells of a plate are ONE thing to draw: 96 of them cost as much as one, and only the wells whose
// volume has changed are written again. No file of PyLabRobot is changed.

import { block, fill, plan } from "./well_shape.js";

while (!window.plrViewer) await new Promise((done) => setTimeout(done, 5)); // the page first finds out how it can draw
const THREE = await import("three");
const { view } = await import("/renderer.js");
const frames = await import("/frame.js");
const drawn = await import("/drawn.js");
const scene = await import("/world.js");

const WATER = 0x5a8ea6; // as in ../../hamilton_carriers: a buffer has no colour; this pale blue is only there so that one sees it
const round = new THREE.MeshStandardMaterial({ color: WATER, roughness: 0.3, metalness: 0 }); // duller than in the trough: the lamp made whole wells white, as if they were empty
const flat = new THREE.MeshStandardMaterial({ color: WATER, roughness: 0.08, metalness: 0, flatShading: true });
// In a plan from above the viewer paints without asking what is nearer: the coloured floor of a carrier would lie over the wells that stand in it.
const inPlan = new THREE.MeshStandardMaterial({ color: WATER, roughness: 0.6, metalness: 0, transparent: true, depthTest: false, depthWrite: false });
const IN_PLAN = 1.5; // over what stands on the deck, under what moves above it (CARRIED_LAYER in drawn.js is 2)
const plans = new WeakMap(); // the shape of a kind of well -> plan()
const plates = new Map(); // name of the plate -> its liquid
const _place = new THREE.Vector3();

let known = { meshes: null, plates: new Map() }; // what the present scene has: worked out once, for it is asked in every frame

/** The full cylinders of the viewer, the lines and the coloured sheets, beside everything that has a model of ours. The viewer switches them on again. */
function hideStandIns() {
  for (const entry of drawn.meshes)
    if (scene.world.models[entry.modelIndex]?.mesh?.whole) for (const part of [...entry.overlays, entry.edges]) if (part) part.visible = false;
}

/** The wells of each plate that is there. A kind of well may stand in several plates. */
function wellsByPlate() {
  if (known.meshes === drawn.meshes) return known.plates;
  const { world } = scene;
  const found = new Map();
  for (const entry of drawn.meshes) {
    const mesh = world.models[entry.modelIndex]?.mesh;
    if (!mesh?.wells) continue;
    for (const index of entry.instances) {
      const plate = world.parentOf[index];
      if (!found.has(plate)) found.set(plate, { shape: mesh.wells, wells: [], standIn: entry.overlays[0] });
      found.get(plate).wells.push(index);
    }
  }
  for (const it of found.values()) it.names = it.wells.map((index) => world.names[index]).join("\n");
  known = { meshes: drawn.meshes, plates: found };
  return found;
}

function make(name, { shape, wells, names }, plate) {
  const { world } = scene;
  const back = world.matrices[plate].clone().invert();
  const body = new THREE.Mesh(new THREE.BufferGeometry(), shape.pieces[0].x ? flat : round);
  body.matrixAutoUpdate = false;
  body.userData.liquidIn = name;
  const it = {
    body, shape, names,
    places: wells.map((index) => back.clone().multiply(world.matrices[index])), // of the wells in the plate: they never move there
    volumes: new Float64Array(wells.length).fill(-1),
  };
  if (!shape.pieces[0].x) {
    if (!plans.has(shape)) plans.set(shape, plan(shape));
    it.plan = plans.get(shape);
    const { points, triangles } = it.plan;
    const index = new Uint32Array(triangles.length * wells.length);
    wells.forEach((_, slot) => triangles.forEach((point, k) => (index[slot * triangles.length + k] = slot * points + point)));
    body.geometry.setIndex(new THREE.BufferAttribute(index, 1));
    for (const what of ["position", "normal"]) body.geometry.setAttribute(what, new THREE.BufferAttribute(new Float32Array(points * wells.length * 3), 3));
  }
  // all of the plate, whatever is in the wells
  const box = new THREE.Box3().setFromPoints(it.places.map((at) => new THREE.Vector3().setFromMatrixPosition(at))).expandByScalar(shape.pieces[0].x ? 140 : 45);
  it.sphere = box.getBoundingSphere(new THREE.Sphere());
  body.geometry.boundingSphere = it.sphere;
  view.add(body);
  plates.set(name, it);
  return it;
}

function drop(name) {
  const { body } = plates.get(name);
  view.remove(body);
  body.geometry.dispose();
  plates.delete(name);
}

/** The volumes that have changed since the last frame, into the drawing. */
function pour(it, wells) {
  let changed = false;
  wells.forEach((index, slot) => {
    const volume = drawn.stateOf.get(index)?.volume ?? 0;
    if (it.volumes[slot] === volume) return;
    it.volumes[slot] = volume;
    changed = true;
    const at = it.places[slot];
    if (!it.plan) {
      it.body.geometry.dispose();
      it.body.geometry = new THREE.BufferGeometry();
      it.body.geometry.setAttribute("position", new THREE.BufferAttribute(block(it.shape, volume), 3).applyMatrix4(at));
      it.body.geometry.computeVertexNormals();
      it.body.geometry.boundingSphere = it.sphere;
      return;
    }
    const { position, normal } = it.body.geometry.attributes;
    const { points } = it.plan;
    fill(it.shape, it.plan, volume, position.array, normal.array, slot * points, (x, y, z) => _place.set(x, y, z).applyMatrix4(at).toArray());
    for (const attribute of [position, normal]) {
      attribute.addUpdateRange(slot * points * 3, points * 3);
      attribute.needsUpdate = true;
    }
  });
  if (changed) it.filled = it.volumes.some((volume) => volume > 0);
}

function draw() {
  const { world } = scene;
  if (!world) return; // there are frames before the first scene has come
  hideStandIns();
  const here = new Set();
  for (const [plate, found] of wellsByPlate()) {
    const name = world.names[plate];
    here.add(name);
    let it = plates.get(name);
    if (it && it.names !== found.names) {
      drop(name);
      it = null;
    }
    it ??= make(name, found, plate);
    pour(it, found.wells);
    it.body.visible = it.filled && drawn.isVisible(plate);
    const plan = found.standIn?.material.depthTest === false; // the viewer tells it to its own cylinders, see setRenderMode in appearance.js
    it.body.material = plan ? inPlan : it.plan ? round : flat;
    it.body.renderOrder = plan ? IN_PLAN : 0;
    if (!it.body.matrix.equals(world.matrices[plate])) {
      it.body.matrix.copy(world.matrices[plate]);
      it.body.matrixWorldNeedsUpdate = true;
    }
  }
  for (const name of [...plates.keys()]) if (!here.has(name)) drop(name);
}

frames.beforeDraw(draw);
frames.invalidate();
window.plrWells = { plates: () => plates }; // for tests
