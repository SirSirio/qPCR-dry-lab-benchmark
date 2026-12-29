// The liquid in a vessel whose inside is known, with its true shape and level, in PyLabRobot's 3D viewer.
//
// The viewer itself draws a vessel as a full box in a colour that says how much is in it. That box hides the model of the vessel and shows no
// level. Here the box is left out for every model that has `mesh.whole`, and with `mesh.liquid` the liquid stands inside the walls (../dress.py).
// The volume is what the viewer gets with every message, also in the middle of a draught. No file of PyLabRobot is changed.
//
// All vessels of one kind in one plate are one thing to draw. A plate that moves only gets another matrix, and of the wells only those are
// written again whose volume has changed.

import { heightOf, planOf, pour, skinLengthOf, skinOf } from "./level.js";

while (!window.plrViewer) await new Promise((done) => setTimeout(done, 5)); // the page first finds out how it can draw
const THREE = await import("three");
const { view } = await import("/renderer.js");
const frames = await import("/frame.js");
const drawn = await import("/drawn.js");
const scene = await import("/world.js");

const WATER = 0x5a8ea6; // a buffer has no colour; this pale blue is only there so that one sees it
const THROUGH_THE_WALL = new THREE.MeshStandardMaterial({ color: WATER, roughness: 0.35, metalness: 0, flatShading: true, transparent: true, opacity: 0.34, depthWrite: false });
// A hair nearer to the eye than the wall that it lies on. Only the fixed part of this offset: the other one grows with the slant of the wall, and from
// afar the band then shone through the black wall of the carrier before it.
THROUGH_THE_WALL.polygonOffset = true;
THROUGH_THE_WALL.polygonOffsetFactor = 0;
THROUGH_THE_WALL.polygonOffsetUnits = -2;
const materials = new Map(); // roughness and form of the wall -> the liquid
let groups = new Map(); // which vessels are drawn together -> what is drawn
let found = []; // the same for the present scene, in the order of the scene
let scenery = null; // the scene for which `found` is right
let written = 0; // how many vessels were written so far, for tests

function materialOf({ roughness = 0.08, smooth = false }) {
  const key = `${roughness} ${smooth}`;
  if (!materials.has(key)) materials.set(key, new THREE.MeshStandardMaterial({ color: WATER, roughness, metalness: 0, flatShading: !smooth, vertexColors: true }));
  return materials.get(key);
}

function show(geometry, material, order) {
  const mesh = new THREE.Mesh(geometry, material);
  mesh.matrixAutoUpdate = false;
  mesh.renderOrder = order;
  view.add(mesh);
  return mesh;
}

const dynamic = (numbers) => new THREE.BufferAttribute(new Float32Array(numbers), 3).setUsage(THREE.DynamicDrawUsage);

/** `count` vessels of one kind that stand in the same thing. `shifts`: where each of them stands in it. */
function makeGroup(shape, shifts) {
  const { points, index, normals, shades } = planOf(shape);
  const count = shifts.length;
  const geometry = new THREE.BufferGeometry();
  const triangles = new Uint32Array(count * index.length);
  const looks = new Float32Array(count * normals.length);
  const colours = new Float32Array(count * shades.length);
  shifts.forEach((_, slot) => {
    for (let k = 0; k < index.length; k++) triangles[slot * index.length + k] = slot * points + index[k];
    looks.set(normals, slot * normals.length);
    colours.set(shades, slot * shades.length);
  });
  geometry.setIndex(new THREE.BufferAttribute(triangles, 1));
  geometry.setAttribute("position", dynamic(count * points * 3));
  geometry.setAttribute("normal", new THREE.BufferAttribute(looks, 3)); // they stay: a wall looks the same way at every level
  geometry.setAttribute("color", new THREE.BufferAttribute(colours, 3));
  const body = show(geometry, materialOf(shape), 0);
  const parts = [body];
  let skin = null;
  if (shape.skin) {
    const band = new THREE.BufferGeometry();
    for (const name of ["position", "normal"]) band.setAttribute(name, dynamic(count * skinLengthOf(shape)));
    skin = show(band, THROUGH_THE_WALL, 3);
    parts.push(skin);
  }
  // a ball around all that they can hold, so that the picture can leave out what is behind the camera
  const box = new THREE.Box3();
  for (const [x, y, z] of shifts)
    for (const [height, line] of shape.rings)
      for (const [along, half] of line) for (const side of [-1, 1]) box.expandByPoint(new THREE.Vector3(x + shape.middle + side * half, y + along, z + shape.floor + height));
  for (const part of parts) part.geometry.boundingSphere = box.expandByScalar(1).getBoundingSphere(new THREE.Sphere());
  const volumes = new Float64Array(count).fill(-1);
  const write = (attribute, slot, size) => {
    attribute.addUpdateRange(slot * size, size); // only this piece goes to the graphics card
    attribute.needsUpdate = true;
  };
  return {
    shape,
    volumes,
    follow(entry, instances, holder) {
      let any = false;
      const there = entry.modelDrawn && entry.detailVisible !== false;
      for (let slot = 0; slot < count; slot++) {
        const index = instances[slot];
        const volume = there && drawn.isVisible(index) ? (drawn.stateOf.get(index)?.volume ?? 0) : 0;
        any ||= volume > 0;
        if (volumes[slot] === volume) continue;
        volumes[slot] = volume;
        written++;
        const { position } = geometry.attributes;
        pour(shape, volume, position.array, slot * points, shifts[slot]);
        write(position, slot, points * 3);
        if (!skin) continue;
        const band = skinOf(shape, volume);
        for (let i = 0; i < band.length; i += 3) for (let k = 0; k < 3; k++) band[i + k] += shifts[slot][k];
        skin.geometry.attributes.position.array.set(band, slot * band.length);
        write(skin.geometry.attributes.position, slot, band.length);
      }
      const matrix = scene.world.matrices[holder];
      for (const part of parts) {
        part.visible = any;
        if (part.matrix.equals(matrix)) continue;
        part.matrix.copy(matrix);
        part.matrixWorldNeedsUpdate = true;
      }
    },
    leave() {
      for (const part of parts) {
        view.remove(part);
        part.geometry.dispose();
      }
    },
  };
}

/** Where a vessel stands in what holds it; null if it is turned in there, and then it is drawn by itself. */
function shiftIn(holder, index) {
  const { elements: e } = scene.world.matrices[holder].clone().invert().multiply(scene.world.matrices[index]);
  const straight = Math.hypot(e[0] - 1, e[1], e[2], e[4], e[5] - 1, e[6], e[8], e[9], e[10] - 1) < 1e-4;
  return straight ? [e[12], e[13], e[14]] : null;
}

/** Sorts the vessels of a new scene into groups. What was drawn before and has not changed is kept. */
function lookThrough() {
  const { world } = scene;
  const before = groups;
  groups = new Map();
  found = [];
  for (const entry of drawn.meshes) {
    const mesh = world.models[entry.modelIndex]?.mesh;
    if (!mesh?.liquid) continue;
    const together = new Map();
    for (const index of entry.instances) {
      const parent = world.parentOf[index];
      const shift = parent >= 0 ? shiftIn(parent, index) : null;
      const holder = shift ? parent : index;
      if (!together.has(holder)) together.set(holder, { instances: [], shifts: [] });
      together.get(holder).instances.push(index);
      together.get(holder).shifts.push(shift ?? [0, 0, 0]);
    }
    const kind = JSON.stringify(mesh.liquid);
    for (const [holder, { instances, shifts }] of together) {
      const names = instances.map((index) => world.names[index]);
      const key = [world.names[holder], ...names, ...shifts.flat().map((x) => x.toFixed(3)), kind].join("\n");
      groups.set(key, before.get(key) ?? makeGroup(mesh.liquid, shifts));
      before.delete(key);
      found.push({ entry, instances, holder, names, group: groups.get(key) });
    }
  }
  for (const group of before.values()) group.leave();
}

function draw() {
  const { world } = scene;
  if (!world) return; // there are frames before the first scene has come
  for (const entry of drawn.meshes) {
    const mesh = world.models[entry.modelIndex]?.mesh;
    if (!mesh?.whole) continue;
    for (const part of [...entry.overlays, entry.edges]) if (part) part.visible = false; // the full box, the coloured floor of a carrier, lines
    if (mesh.liquid && entry.modelDrawn) entry.mesh.material.visible = false; // for a small thing, such as a well seen from afar, the viewer takes out its box again
  }
  if (scenery !== drawn.meshes) lookThrough();
  scenery = drawn.meshes;
  for (const { entry, instances, holder, group } of found) group.follow(entry, instances, holder);
}

frames.beforeDraw(draw);
frames.invalidate();
/** For tests and for other scripts: what stands in each vessel in the picture. `level`: mm above the lowest point of its inside. */
window.plrLiquid = {
  levels: () => Object.fromEntries(found.flatMap(({ names, group }) => names.map((name, k) => [name, { volume: group.volumes[k], level: heightOf(group.shape, group.volumes[k]) }]))),
  written: () => written,
};
