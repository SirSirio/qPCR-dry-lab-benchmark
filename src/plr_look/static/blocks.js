// What has no 3D model yet is a calm, solid block with a soft edge and its name on it. What has a model shows only the model: no box
// around it and no lines.

import * as THREE from "three";

import * as drawn from "/drawn.js";
import * as panel from "/panel.js";
import { RESOURCE_COLORS, MOVING_PARTS } from "/constants.js";
import { own } from "/drawn.js";
import { invalidate } from "/frame.js";
import { view, renderer } from "/renderer.js";
import { onChange } from "/live.js";
import * as marks from "/marks.js";
import { shareProgram } from "./merge.js";
import { isShaped } from "./pick.js";
import { cutToo } from "./window.js";
import { modelOf, sizeOf, world } from "/world.js";

const BLOCK = 0xe6e9ec; // a machine that waits for its model
const FRAME = 0xb4bcc3; // racks, shelves, tables: thinner than SLIM
const CHANNEL = 0x24272b; // a pipetting channel that waits for its model: the real one is a black tube
const SLIM = 60; // mm
const NAMED_FROM = 150; // mm: a thing that is smaller to any side gets no name
const LOOK_INTO = 0.3; // how solid a selected block with something inside it is
const WAIT_MS = 20000; // so long nothing is shown for a thing whose model is on its way; then its box, because the file may be missing
const INK = "#5b6670";
const DARK = "#26323a"; // the numbers of the rails
const LIGHT = "#f4f6f8";
const LETTERS = 90; // mm, the largest height of a name

const SOLID = { transparent: false, depthWrite: true, depthTest: true, side: THREE.FrontSide };
let solid = false; // see `solid` in look.py
const byKind = new Map(); // a size -> its shape
const looks = []; // for each model of the scene: "block", "bare" or "own", see `prepare`

export function makeBlocks(settings) {
  solid = settings.solid;
  let known = null;
  let names = [];
  let opened = -1; // the block that is seen through
  let stale = true; // something has come, gone or changed its place in the tree
  const glass = makeGlass();
  onChange(({ kind }) => (stale ||= kind === "moves"));
  return () => {
    if (known !== drawn.meshes) {
      known = drawn.meshes;
      stale = true;
      opened = -1; // a new scene has new numbers for everything
      for (const entry of known) prepare(entry);
      // Thin coloured lines at the reference points of moving parts: for who programs them, and in the way of who looks at the lab.
      for (const { plane } of marks.referenceMarks) plane.visible = false;
      for (const { line, frame, outline, index } of marks.arms) {
        line.visible = false;
        if (modelOf(index).mesh?.url) frame.visible = outline.visible = false; // a grey see-through frame, for the moment until the model is here
      }
      drawRailNumbers();
      if (known.some(isWaiting)) setTimeout(invalidate, WAIT_MS + 100); // nothing may move then, and the viewer draws only when something does
      for (const name of names) name.leave();
      names = known.filter((entry) => entry.look === "block" && Math.min(...sizeOf(entry.model)) >= NAMED_FROM).flatMap((entry) => entry.instances.map((index) => nameOn(index, settings.names)));
    }
    const wanted = blockOf(panel.selected);
    if (stale || opened !== wanted) {
      stale = false;
      if (opened !== wanted) glass.move(opened, wanted);
      opened = wanted;
      for (const entry of known) entry.shutIn = entry.instances.every((index) => isInside(index, opened));
    }
    for (const entry of known) keep(entry);
    for (const name of names) name.follow();
  };
}

/** A canvas whose letters are drawn by the processor. Drawn by the graphics card, as Chrome does by itself, letters came out with pieces missing in
 * most loads of the page (Intel UHD, Chrome 2026): "15" was "1:", "20" was "-0". */
function pencil(width, height) {
  const canvas = Object.assign(document.createElement("canvas"), { width, height });
  return canvas.getContext("2d", { willReadFrequently: true });
}

/** The numbers of the rails, drawn once more, sharper, and whole. The viewer has made them in this order. */
function drawRailNumbers() {
  const texts = world.names.flatMap((_, index) => {
    const { grid } = modelOf(index);
    const onSteel = modelOf(index).category === "deck" && !String(modelOf(index).model).includes("belt"); // with a loader its black belt is there
    const [ink, edge] = onSteel ? [DARK, LIGHT] : [LIGHT, DARK];
    return Array.from({ length: grid?.count ?? 0 }, (_, k) => k + 1).filter((k) => k === 1 || k % grid.label_every === 0).map((k) => ({ text: String(k), ink, edge }));
  });
  if (texts.length !== marks.gridLabels.length) return; // another version of the viewer: then its own stay
  marks.gridLabels.forEach(({ material }, k) => {
    const pen = pencil(256, 128);
    Object.assign(pen, { font: "bold 76px ui-monospace, Menlo, monospace", fillStyle: texts[k].ink, textAlign: "center", textBaseline: "middle" });
    // The steel under them is white or black, as the light falls on it: so dark figures have a light edge, and light ones a dark one.
    Object.assign(pen, { lineWidth: 12, lineJoin: "round", strokeStyle: texts[k].edge });
    pen.strokeText(texts[k].text, 128, 68);
    pen.fillText(texts[k].text, 128, 68);
    const map = new THREE.CanvasTexture(pen.canvas);
    map.colorSpace = THREE.SRGBColorSpace;
    map.anisotropy = renderer.getMaxAnisotropy?.() ?? 8; // they lie flat, and one sees them from low down
    material.map.dispose();
    material.map = map;
    own(marks.buildGridMarks, map); // the viewer lets it go with its label
  });
}

const isWaiting = (entry) => !!entry.model.mesh?.url && !entry.modelDrawn && performance.now() - entry.since < WAIT_MS;
const hasModel = (index) => !!world.models[world.modelOf[index]].mesh?.url || world.childrenOf[index].some(hasModel);

/** Decides once for each scene how a box is shown: "block", "bare" (as the viewer draws it, but without lines) or "own" (as the viewer draws it). */
function prepare(entry) {
  const { model, mesh, instances, isVessel } = entry;
  const ground = drawn.GROUND.has(model.category);
  const known = model.category in RESOURCE_COLORS || MOVING_PARTS.has(model.category);
  const flat = Math.min(...sizeOf(model)) < 1; // only a place, not a thing
  const channel = model.category === "pipette_channel" && !model.mesh?.url; // the tip on it has a model, and it must not lose its own shape for that
  if (channel) entry.look = "block";
  else if (ground || instances.some(hasModel)) entry.look = "bare";
  else if (known || isVessel) entry.look = flat && !isVessel ? "bare" : "own";
  else entry.look = flat ? "bare" : "block";
  looks[entry.modelIndex] = entry.look;
  entry.since ??= performance.now();
  entry.onlyAPlace = solid && flat && !isVessel && !model.mesh?.url; // such as where tips are thrown away: there is nothing that a person could see
  for (const part of [mesh, ...entry.overlays]) shareProgram(part, model);
  if (!ground && !MOVING_PARTS.has(model.category)) cutToo(entry); // what the pipetting robot moves stays whole: it is what one looks at
  // Also for the box of a model that is still on its way, or that is too small in the picture to be drawn as a model.
  if (!known && !ground && !isVessel && model.appearance?.color === undefined) mesh.material.color.setHex(channel ? CHANNEL : Math.min(...sizeOf(model)) < SLIM ? FRAME : BLOCK);
  if (entry.look !== "block") return;
  mesh.material.roughness = 0.62;
  mesh.geometry = shapeFor(sizeOf(model));
}

/** The viewer sets these again at every change between the views, so they are looked at before each frame. */
function keep(entry) {
  const { edges, mesh, overlays, look } = entry;
  const shutIn = entry.shutIn || entry.onlyAPlace || isWaiting(entry);
  const lines = look === "own" && !shutIn && !solid;
  if (edges && edges.visible !== lines) edges.visible = lines;
  if (edges?.material.transparent) {
    // A see-through line of this kind makes three copy the whole picture in each frame, to mix the colours itself: some ms for one line.
    edges.material.transparent = false;
    edges.material.needsUpdate = true;
  }
  if (shutIn) for (const part of [mesh, ...overlays]) part.visible = false;
  else if (!mesh.visible && entry.detailVisible) for (const part of [mesh, ...overlays]) part.visible = !part.userData.planOnly && (part === mesh || !entry.model.mesh?.whole); // `whole`: see src/plr_models/hamilton_carriers
  // A model that is too small in the picture is drawn as its box. In a new scene, and from straight above, the viewer hides that box again: then
  // neither is there, and a full rack of tips looks empty from the first plate that is brought in.
  if (entry.modelDrawn && entry.standsIn && !mesh.material.visible) mesh.material.visible = true;
  if (look !== "block") return;
  const { material } = mesh;
  let changed = false;
  for (const [flag, value] of Object.entries(SOLID))
    if (material[flag] !== value) {
      material[flag] = value;
      changed = true;
    }
  if (changed) material.needsUpdate = true;
  material.opacity = 1;
  material.visible = true;
}

/** A selected block with something inside it is taken out of the picture, and a block of glass stands in its place. The viewer draws all
 * blocks of one kind with one material, so the block itself cannot become clear alone. A click now reaches what is inside. */
function makeGlass() {
  const material = new THREE.MeshStandardMaterial({ color: BLOCK, roughness: 0.3, transparent: true, opacity: LOOK_INTO, depthWrite: false });
  const pane = new THREE.Mesh(undefined, material);
  pane.visible = pane.matrixAutoUpdate = false;
  view.add(pane);
  const put = (index, there) => {
    const { mesh, slot } = drawn.placementOf[index];
    mesh.setMatrixAt(slot, there ? drawn.boxMatrix(world.matrices[index], ...sizeOf(modelOf(index))) : drawn.ZERO);
    mesh.instanceMatrix.needsUpdate = true;
  };
  return {
    move(from, to) {
      if (pane.visible && from >= 0 && drawn.isVisible(from)) put(from, true);
      pane.visible = to >= 0 && world.childrenOf[to].length > 0 && drawn.isVisible(to);
      if (!pane.visible) return;
      put(to, false);
      pane.geometry = shapeFor(sizeOf(modelOf(to)));
      pane.matrix.copy(drawn.boxMatrix(world.matrices[to], ...sizeOf(modelOf(to))));
      pane.matrixWorldNeedsUpdate = true;
    },
  };
}

/** For the viewer's `pick`, see PICK in look.py. The hits come in the order in which one sees them, so the first thing that is drawn takes the click. */
export const stopsClick = (index) => looks[world.modelOf[index]] !== "bare" || isShaped(drawn.meshes.find((entry) => entry.modelIndex === world.modelOf[index]));
export const isBare = (entry) => entry.look === "bare";

/** The outermost block that holds this resource, or the resource itself; -1 for none. */
function blockOf(index) {
  let found = -1;
  for (let at = index; at >= 0; at = world.parentOf[at]) if (looks[world.modelOf[at]] === "block") found = at;
  return found;
}

/** Whether nobody can see this resource, because it stands in a block that is shut. A plate on the tray in front of it is outside. */
function isInside(index, opened) {
  const block = blockOf(index);
  if (block < 0 || block === index || block === opened) return false;
  return drawn.worldBox(block).containsPoint(drawn.worldBox(index).getCenter(new THREE.Vector3()));
}

/** A box of size 1 whose edges are round once it is stretched to `size`: the light on them shows the form without any lines. */
function shapeFor(size) {
  const key = size.join(" ");
  if (byKind.has(key)) return byKind.get(key);
  const r = Math.min(9, Math.min(...size) * 0.12);
  const points = [];
  const normals = [];
  const corners = [];
  const along = (half) => [-half, -half + r * 0.414, -half + r, half - r, half - r * 0.414, half]; // the round part in two steps
  for (let axis = 0; axis < 3; axis++)
    for (const side of [-1, 1]) {
      const [u, v] = [(axis + 1) % 3, (axis + 2) % 3];
      const start = points.length / 3;
      for (const b of along(size[v] / 2))
        for (const a of along(size[u] / 2)) {
          const outside = [];
          outside[axis] = (side * size[axis]) / 2;
          outside[u] = a;
          outside[v] = b;
          const inner = outside.map((x, k) => THREE.MathUtils.clamp(x, -size[k] / 2 + r, size[k] / 2 - r));
          const normal = new THREE.Vector3(...outside.map((x, k) => x - inner[k])).normalize();
          points.push(...inner.map((x, k) => (x + r * normal.getComponent(k)) / size[k]));
          normals.push(...normal.toArray().map((x, k) => x * size[k])); // three turns it back for the stretched shape
        }
      for (let j = 0; j < 5; j++)
        for (let i = 0; i < 5; i++) {
          const a = start + 6 * j + i;
          corners.push(...(side > 0 ? [a, a + 1, a + 7, a, a + 7, a + 6] : [a, a + 7, a + 1, a, a + 6, a + 7]));
        }
    }
  const shape = new THREE.BufferGeometry();
  shape.setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
  shape.setAttribute("normal", new THREE.Float32BufferAttribute(normals, 3));
  shape.setIndex(corners);
  byKind.set(key, shape);
  return shape;
}

// ---- names

const pictures = new Map(); // a text -> its picture and how wide it is for its height

function picture(text) {
  if (pictures.has(text)) return pictures.get(text);
  const pen = pencil(1, 1);
  const { canvas } = pen;
  const font = "600 88px 'Segoe UI', system-ui, sans-serif";
  pen.font = font;
  canvas.width = Math.ceil(pen.measureText(text).width) + 16;
  canvas.height = 128;
  pen.font = font;
  pen.fillStyle = INK;
  pen.textBaseline = "middle";
  pen.fillText(text, 8, 66);
  const map = new THREE.CanvasTexture(canvas);
  map.colorSpace = THREE.SRGBColorSpace;
  map.anisotropy = renderer.getMaxAnisotropy?.() ?? 8;
  const material = new THREE.MeshBasicMaterial({ map, transparent: true, depthWrite: false });
  const made = { material, wide: canvas.width / canvas.height };
  pictures.set(text, made);
  return made;
}

/** "tube_rack (box)" -> "Tube rack", unless the settings know a better name. */
export function readable(name, names = {}) {
  if (names[name]) return names[name];
  const plain = name.replace(/\s*\(.*\)$/, "").replaceAll("_", " ").trim();
  return plain.charAt(0).toUpperCase() + plain.slice(1);
}

/** The name on the four sides and on the top, like a sign on the machine: what stands in front of it also covers its name. */
function nameOn(index, names) {
  const [sx, sy, sz] = sizeOf(world.models[world.modelOf[index]]);
  const { material, wide } = picture(readable(world.names[index], names));
  const points = [];
  const corners = [];
  /** One side: its middle at the bottom (or the middle of the top), the way its text runs, and the way its text stands. */
  const add = (width, height, middle, along, up) => {
    const h = Math.min(LETTERS / 0.7, height * 0.3, (width * 0.8) / wide);
    if (up.z) middle.z = sz - Math.max(h * 0.9, Math.min(sz * 0.25, 140));
    const start = points.length;
    for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) points.push(middle.clone().addScaledVector(along, (a * h * wide) / 2).addScaledVector(up, (b * h) / 2));
    corners.push(start, start + 1, start + 2, start, start + 2, start + 3);
  };
  const v = (x, y, z) => new THREE.Vector3(x, y, z);
  const off = 1; // mm in front of the wall
  const up = v(0, 0, 1);
  add(sx, sz, v(sx / 2, -off, 0), v(1, 0, 0), up);
  add(sx, sz, v(sx / 2, sy + off, 0), v(-1, 0, 0), up);
  add(sy, sz, v(-off, sy / 2, 0), v(0, -1, 0), up);
  add(sy, sz, v(sx + off, sy / 2, 0), v(0, 1, 0), up);
  add(sx, sy, v(sx / 2, sy / 2, sz + off), v(1, 0, 0), v(0, 1, 0));
  const shape = new THREE.BufferGeometry().setFromPoints(points);
  shape.setAttribute("uv", new THREE.Float32BufferAttribute(points.flatMap((_, k) => [[0, 0], [1, 0], [1, 1], [0, 1]][k % 4]), 2));
  shape.setIndex(corners);
  shape.computeVertexNormals();
  const sign = new THREE.Mesh(shape, material);
  sign.renderOrder = 1;
  sign.matrixAutoUpdate = false;
  view.add(sign);
  return {
    follow() {
      sign.visible = drawn.isVisible(index);
      if (sign.matrix.equals(world.matrices[index])) return;
      sign.matrix.copy(world.matrices[index]);
      sign.matrixWorldNeedsUpdate = true;
    },
    leave() {
      view.remove(sign);
      shape.dispose();
    },
  };
}
