// Fewer things to draw. A model from a drawing program has one mesh for each colour, and a graphics card gets each of them as an order of
// its own: a lab with ten machines has more than 700. Here all meshes of one model become one, and the colours go into its corners.
// The viewer goes on as if the file had been like that: it moves, hides and forgets the new mesh as its own.

import * as THREE from "three";

import { meshRoots, modelMeshes, own, remember } from "/drawn.js";
import { GLAZED_MAX_OPACITY } from "/constants.js";
import { invalidate } from "/frame.js";
import { renderer, view } from "/renderer.js";
import { world } from "/world.js";
import { notCut, withRim } from "./window.js";

const { attribute, color, float, mix, normalView, positionView, positionViewDirection, smoothstep } = THREE.TSL;
const PLAIN = ["map", "normalMap", "roughnessMap", "metalnessMap", "emissiveMap", "alphaMap", "aoMap", "bumpMap", "displacementMap", "lightMap"];
// Up to 1000 places three writes a program for each single mesh, with its own buffer in it. From 1001 on, all meshes share one program: with
// 130 models that is the difference between seconds and a moment before the first picture. Only the memory is for 1001; `count` is drawn.
export const SHARED_FROM = 1001;
const ITSELF = new THREE.Matrix4();
const shapes = new Map(); // the shapes of the old meshes -> the new one: the same file is merged once, for however many scenes

// With so many places three sends a changed place to the graphics card only with the NEXT picture (it looks for changes after it has sent them). Then the tips
// hung one picture behind their channels: 60 mm at 8x. "Dynamic" sends all places with every picture. That is 64 kB for each mesh, so only what a robot carries has it.
const CARRIED = new Set(["tip", "plate", "well", "lid"]);
function inTime(mesh, { category }) {
  if (CARRIED.has(category)) mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
}

/** The same for a mesh that the viewer has made: room for 1001 places, before it is drawn for the first time. */
export function shareProgram(mesh, model) {
  if (mesh.instanceMatrix.count >= SHARED_FROM) return inTime(mesh, model);
  const places = new THREE.InstancedBufferAttribute(new Float32Array(16 * SHARED_FROM), 16);
  places.array.set(mesh.instanceMatrix.array);
  mesh.instanceMatrix = places;
  inTime(mesh, model);
}

/**
 * A model that stands in the room once, as most machines do. For the viewer it behaves like an InstancedMesh with one place. For three it is an
 * ordinary mesh, and those with the same material share all that is prepared for them; each InstancedMesh is prepared for itself.
 */
class OnlyOne extends THREE.Mesh {
  constructor(shape, material) {
    super(shape, material);
    this.matrixAutoUpdate = false;
    this.instanceMatrix = { version: 0, count: 1, set needsUpdate(_) { this.version++; } };
  }
  set boundingSphere(_) {} // the viewer writes it after a move. It stays undefined, so three takes the one of the shape
  setMatrixAt(_, matrix) {
    this.matrix.copy(matrix);
    this.matrixWorldNeedsUpdate = true;
  }
  getMatrixAt(_, matrix) {
    matrix.copy(this.matrix);
  }
  dispose() {} // the shape is kept for the next scene
}

/** Looks at the models that have come since the last call. Before each frame; without new models it costs nothing. */
export function makeMerged({ solid = false } = {}) {
  clearPanes = solid;
  const seen = new WeakSet();
  return () => {
    for (const built of modelMeshes) {
      if (seen.has(built)) continue;
      seen.add(built);
      merge(built);
    }
    for (const root of meshRoots) {
      if (seen.has(root)) continue;
      seen.add(root);
      if (!root.userData.joints?.size) mergeCarried(root); // joints move single meshes of the file
    }
  };
}

/** What rides on something that moves (an arm, its channels, their tips) is for the viewer a copy of the file for each resource. Eight channels
 * with 16 colours were 128 things to draw. The copies share their shapes, and here also one material, which no thing that stands still has: from
 * straight above the viewer makes what rides half transparent. */
export function mergeCarried(root) {
  root.updateMatrixWorld(true);
  const back = root.matrixWorld.clone().invert();
  const groups = new Map();
  root.traverse((mesh) => {
    // From straight above, as each page begins, the viewer has already made it half transparent. Without this it would stay so in every other view.
    const { transparent, opacity, depthWrite } = mesh.userData.asModelled ?? {};
    if (mesh.isMesh && opacity !== undefined) Object.assign(mesh.material, { transparent, opacity, depthWrite });
    const kind = mesh.isMesh && kindOf(mesh);
    if (kind) groups.set(kind, [...(groups.get(kind) ?? []), mesh]);
  });
  for (const [kind, meshes] of groups) {
    const { side, transparent, opacity, depthWrite } = meshes[0].material;
    const { plain } = materialFor(`${kind} carried`, meshes[0].material);
    const parts = meshes.map((mesh) => ({ geometry: mesh.geometry, material: mesh.material, userData: { at: [back.clone().multiply(mesh.matrixWorld)] } }));
    const key = parts.map(({ geometry, material, userData }) => `${geometry.uuid} ${material.color.getHex()} ${userData.at[0].elements.map((x) => x.toFixed(3))}`).join();
    if (!shapes.has(key)) shapes.set(key, shapeOf(parts));
    const mesh = new THREE.Mesh(shapes.get(key), plain);
    Object.assign(mesh.userData, { declaredBy: root.userData.index, lit: plain, asModelled: { ...meshes[0].userData.asModelled, transparent, opacity, depthWrite, color: 0xffffff } });
    for (const old of meshes) old.removeFromParent();
    root.add(mesh);
  }
}

const PANE = /glaz|glass|acrylic/i; // names of materials
let clearPanes = false; // see `solid` in look.py
const isPane = ({ transparent, opacity, name }) => clearPanes && transparent && opacity <= GLAZED_MAX_OPACITY && PANE.test(name);

const TINTED = /^(clear|smoked.*)$/; // the panes of a housing: what somebody sees who stands before the robot, and what would be a veil over the picture for who looks in through it
const isTinted = ({ transparent, name }) => clearPanes && transparent && TINTED.test(name);

/** What may share one mesh: "" for a mesh that must stay alone. */
function kindOf({ material, geometry }) {
  const shiny = material.isMeshPhysicalMaterial && (material.clearcoat > 0 || material.transmission > 0 || material.sheen > 0 || material.iridescence > 0);
  if (!material.isMeshStandardMaterial || shiny || material.flatShading || material.alphaTest > 0 || PLAIN.some((map) => material[map])) return "";
  if (geometry.attributes.color || !geometry.attributes.normal || Object.keys(geometry.morphAttributes).length) return "";
  return `${material.side} ${isPane(material) ? "pane" : material.transparent ? material.opacity : "solid"} ${material.depthWrite}${isTinted(material) ? " tinted" : ""}`;
}

const materials = new Map();

/** Two materials for all models of a kind, without and with the window of window.js: each new one costs the graphics card some 100 ms before the first picture. */
function materialFor(kind, { side, transparent, opacity, depthWrite }) {
  if (!materials.has(kind)) {
    const [plain, cut] = [0, 1].map(() => {
      const material = new THREE.MeshStandardNodeMaterial({ side, transparent, opacity, depthWrite });
      material.colorNode = attribute("paint", "vec4").xyz;
      material.roughnessNode = attribute("paint", "vec4").w;
      material.emissiveNode = attribute("glow", "vec4").xyz;
      material.metalnessNode = attribute("glow", "vec4").w;
      if (kind.includes("pane")) makeClear(material);
      if (kind.includes("tinted")) clearFromNear(material, opacity);
      return material;
    });
    cut.colorNode = withRim(plain.colorNode);
    cut.maskNode = notCut;
    materials.set(kind, { plain, cut });
  }
  return materials.get(kind);
}

const PANE_COLOR = 0xdfeaf0;

/** Clear glass: looked at straight, there is almost nothing to see; the flatter one looks at it, the more it mirrors of the bright room. */
function makeClear(material) {
  const flat = float(1).sub(normalView.dot(positionViewDirection).abs());
  Object.assign(material, { depthWrite: false, forceSinglePass: true });
  material.colorNode = color(PANE_COLOR);
  material.opacityNode = mix(float(0.035), float(0.5), flat.pow(4));
}

/** With the eye close to a pane one looks through it and not at it. */
function clearFromNear(material, opacity) {
  Object.assign(material, { depthWrite: false, forceSinglePass: true });
  material.opacityNode = float(opacity).mul(mix(float(0.12), float(1), smoothstep(500, 1500, positionView.length())));
}

/** A mesh with a picture on it stays alone, and gets the window, too: else a label would hang in the air where its machine is cut open. */
function withWindow(mesh) {
  const [plain, cut] = [0, 1].map(() => renderer.library.fromMaterial(mesh.material.clone()));
  if (!plain) return;
  cut.maskNode = notCut;
  mesh.userData.twins = { plain, cut };
  mesh.material = mesh.userData.lit = plain;
}

function merge(built) {
  const groups = new Map();
  for (const mesh of built.meshes) {
    const kind = kindOf(mesh);
    if (!kind) withWindow(mesh);
    if (kind) groups.set(kind, [...(groups.get(kind) ?? []), mesh]);
  }
  for (const [kind, meshes] of groups) {
    const first = meshes[0];
    const { side, transparent, opacity, depthWrite } = first.material;
    const twins = materialFor(kind, first.material);
    const material = twins.plain;
    const key = meshes.map(({ geometry, material }) => `${geometry.uuid} ${material.color.getHex()}`).join();
    if (!shapes.has(key)) shapes.set(key, shapeOf(meshes));
    const mesh = first.count === 1 ? new OnlyOne(shapes.get(key), material) : new THREE.InstancedMesh(shapes.get(key), material, Math.max(first.count, SHARED_FROM));
    mesh.count = first.count;
    if (mesh.isInstancedMesh) inTime(mesh, world.models[built.modelIndex]);
    mesh.visible = first.visible;
    Object.assign(mesh.userData, {
      at: [ITSELF], // its corners already stand where the file has them
      instances: first.userData.instances,
      lit: material,
      twins,
      asModelled: { transparent, opacity, depthWrite, color: 0xffffff, glazed: transparent && opacity <= GLAZED_MAX_OPACITY },
    });
    own(built, mesh); // not the material: it serves all models
    place(mesh, first);
    view.add(mesh);
    built.meshes = built.meshes.filter((old) => !meshes.includes(old));
    built.meshes.push(mesh);
    for (const old of meshes) {
      view.remove(old);
      old.count = 0; // the viewer still writes places into it, and nobody reads them
    }
  }
  invalidate();
}

/** Each instance where the first of the old meshes has it, without that mesh's own place in the file. */
function place(mesh, old) {
  const back = old.userData.at[0].clone().invert();
  const matrix = new THREE.Matrix4();
  old.userData.instances.forEach((index, slot) => {
    old.getMatrixAt(slot, matrix);
    mesh.setMatrixAt(slot, matrix.multiply(back));
    remember(index, mesh, slot, mesh.userData.at); // now it goes with its resource
  });
  mesh.instanceMatrix.needsUpdate = true;
}

/** One shape from many. Every corner keeps the colour, the roughness, the metal and the light of its old mesh. */
function shapeOf(meshes) {
  const [places, normals, paint, glow, corners] = [[], [], [], [], []];
  const pieces = []; // for the mouse: a piece that the ray does not meet need not be looked at
  const point = new THREE.Vector3();
  for (const { geometry, material, userData } of meshes) {
    const { position, normal } = geometry.attributes;
    const matrix = userData.at[0];
    const turn = new THREE.Matrix3().getNormalMatrix(matrix);
    const start = places.length / 3;
    const bounds = new THREE.Box3();
    const light = material.emissive.clone().multiplyScalar(material.emissiveIntensity);
    for (let i = 0; i < position.count; i++) {
      places.push(...point.fromBufferAttribute(position, i).applyMatrix4(matrix));
      bounds.expandByPoint(point);
      normals.push(...point.fromBufferAttribute(normal, i).applyMatrix3(turn).normalize());
      paint.push(material.color.r, material.color.g, material.color.b, material.roughness);
      glow.push(light.r, light.g, light.b, material.metalness);
    }
    const count = geometry.index?.count ?? position.count;
    pieces.push({ start: corners.length, count, bounds });
    const mirrored = matrix.determinant() < 0; // then the front would be the back
    for (let i = 0; i < count; i += 3)
      for (const k of mirrored ? [0, 2, 1] : [0, 1, 2]) corners.push(start + (geometry.index?.getX(i + k) ?? i + k));
  }
  const shape = new THREE.BufferGeometry();
  shape.setAttribute("position", new THREE.Float32BufferAttribute(places, 3));
  shape.setAttribute("normal", new THREE.Float32BufferAttribute(normals, 3));
  shape.setAttribute("paint", new THREE.Float32BufferAttribute(paint, 4));
  shape.setAttribute("glow", new THREE.Float32BufferAttribute(glow, 4));
  shape.setIndex(corners);
  shape.userData.pieces = pieces;
  return shape;
}
