// See-through: housings, racks and shelves are glass, and what works in them stays solid. Much glass behind glass would add up to fog. So each
// machine is drawn by itself, from the farthest to the nearest: first only its depth, then only that surface of it which is nearest to the eye,
// and then its edges. All that is solid is drawn before, so nothing of it is lost.

import * as THREE from "three";

import { isVisible, modelMeshes } from "/drawn.js";
import { invalidate } from "/frame.js";
import { camera, controls, mmPerPixel, view } from "/renderer.js";
import { modelOf, sizeOf, world } from "/world.js";
import { howMany } from "./edges.js";
import { glassOf, housingOf } from "./solid.js";

const { attribute, color, float, mix, normalView, normalWorld, positionView, positionViewDirection, positionWorld, smoothstep, uniform } = THREE.TSL;

const FIRST = 100; // of the order of drawing: after all that is solid, and before the viewer's marks
const EDGE_ANGLE = 35; // degrees between two faces from which on there is a line
const STYLES = {
  // `face`, `rim`: how solid a surface is that one looks at straight, and one that turns away. `line`: how solid an edge is.
  machine: { face: 0.1, rim: 0.45, line: 0.5 },
  cover: { face: 0.3, rim: 0.6, line: 0.8 },
  furniture: { face: 0.03, rim: 0.1, line: 0.16 },
};
const PRINT = 0.5; // how solid the pictures on a housing are: names, screens
const INK = 0x33475c;

let on = false;
let FURNITURE = new Set(); // categories
const coats = new Map(); // a mesh of glass -> what is drawn for it beside itself
const edges = new WeakMap(); // a shape -> { shape: its edges, widths: see edges.js }

const REACH = 0.3; // of the distance between the eye and what it looks at
// Where one looks, all is clear; what is far from there is fainter. Else the lines of the whole room would lie over the one machine that one looks at.
const target = uniform(new THREE.Vector3());
const reach = uniform(1);
const FAINT = 0.3;
const FAR = 2.5; // times the reach: from there on glass is faint, and edges are not drawn, because they cost more than all the rest together
const away = smoothstep(1, FAR, positionWorld.sub(target).length().div(reach));
// And what is much nearer to the eye than the thing one looks at vanishes: a shelf right before the eye would be a milky band over the picture.
const near = smoothstep(0.35, 0.7, positionView.length().div(reach).mul(REACH));
const NARROWEST = 5; // pixels: the edges of narrower things (screws, letters, slots) would only make dark spots
const SMALL = 15; // mm: the same from near. Of a name only the wide letters would be left

const depthOnly = new THREE.MeshBasicNodeMaterial({ transparent: true, colorWrite: false, depthWrite: true, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 });

const glassFor = Object.fromEntries(Object.entries(STYLES).map(([name, { face, rim }]) => {
  const material = new THREE.MeshBasicNodeMaterial({ transparent: true, opacity: 0.3, depthWrite: false });
  const turned = float(1).sub(normalView.dot(positionViewDirection).abs()).pow(2.5);
  const light = normalWorld.z.mul(0.15).add(0.85);
  material.colorNode = mix(attribute("paint", "vec4").xyz.mul(light), color(INK), turned.mul(0.6));
  material.opacityNode = mix(float(face), float(rim), turned).mul(mix(1, FAINT, away)).mul(near);
  return [name, material];
}));
const inkFor = Object.fromEntries(Object.entries(STYLES).map(([name, { line }]) => {
  const material = new THREE.LineBasicNodeMaterial({ color: INK, transparent: true, opacity: line, depthWrite: false });
  material.opacityNode = float(line).mul(away.oneMinus()).mul(near);
  return [name, material];
}));

const worker = new Worker(new URL("./edges_worker.js", import.meta.url), { type: "module" });
const asked = []; // the shapes in the order in which their edges were asked for
const nothing = { shape: new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(new Array(6).fill(0), 3)), widths: [] };
worker.onmessage = ({ data: { id, points, widths } }) => {
  Object.assign(asked[id], { shape: new THREE.BufferGeometry().setAttribute("position", new THREE.BufferAttribute(points, 3)), widths });
  invalidate();
};

/** The edges of a shape: none at first, and some moments later all. */
function edgesFor(shape) {
  if (!edges.has(shape)) {
    const found = { ...nothing };
    edges.set(shape, found);
    worker.postMessage({ id: asked.push(found) - 1, places: shape.attributes.position.array, corners: shape.index.array, angle: EDGE_ANGLE });
  }
  return edges.get(shape);
}

/** A second thing of the same shape at the same place: it goes wherever the mesh goes. */
function beside(mesh, thing) {
  thing.matrixAutoUpdate = false;
  thing.matrix = mesh.matrix;
  thing.matrixWorld = mesh.matrixWorld;
  thing.raycast = () => {};
  view.add(thing);
  return thing;
}

/** What is drawn for a mesh of glass: its depth, its edges, and the material for its surface. */
function coatOf(mesh, kind) {
  if (coats.has(mesh)) return coats.get(mesh);
  const coat = { kind };
  if (mesh.isInstancedMesh) {
    // It has a picture on it, or something else that kept it alone, see merge.js. It lies on a housing, so it needs no depth of its own.
    coat.surface = mesh.userData.twins?.plain.clone() ?? mesh.material;
    if (mesh.userData.twins) {
      const opacity = (coat.surface.map ? PRINT : STYLES[kind].face) * coat.surface.opacity;
      Object.assign(coat.surface, { transparent: true, opacity, opacityNode: float(opacity).mul(near), depthWrite: false });
    }
  } else {
    const shape = mesh.geometry;
    coat.edges = edgesFor(shape);
    coat.surface = glassFor[kind];
    coat.veil = beside(mesh, new THREE.Mesh(shape, depthOnly));
    coat.lines = beside(mesh, new THREE.LineSegments(nothing.shape, inkFor[kind]));
  }
  mesh.userData.thin = kind === "furniture"; // for the mouse, see pick.js
  coats.set(mesh, coat);
  return coat;
}

function leave(mesh) {
  const { veil, lines } = coats.get(mesh);
  for (const thing of [veil, lines]) if (thing) view.remove(thing);
  coats.delete(mesh);
}

/** The material that a mesh wears while one sees through, or null for what stays solid. */
export const surfaceOf = (mesh) => (on ? coats.get(mesh)?.surface ?? null : null);

const middle = new THREE.Vector3();
const ball = new THREE.Sphere();
const back = new THREE.Matrix4();
const AT_THE_EYE = 50; // mm
const distances = new Map(); // a housing -> how far it is from the eye

/** At each change between a free view and a plan, and when a model arrives, the viewer gives a material the flags that the file had: solid. */
function staysGlass(surface) {
  if (surface.transparent && !surface.depthWrite && surface.visible) return;
  Object.assign(surface, { transparent: true, depthWrite: false, visible: true, needsUpdate: true });
}

/** Before each frame. */
export function makeSeeThrough({ furniture }) {
  FURNITURE = new Set(furniture);
  let was = false;
  return () => {
    if (!on && !was) return;
    if (on) prepareGlass();
    if (on) for (const { surface } of coats.values()) staysGlass(surface);
    for (const [mesh, { veil, lines, index }] of coats) {
      if (!mesh.parent) leave(mesh); // the scene that it belonged to is gone
      else for (const thing of [veil, lines]) if (thing) thing.visible = on && mesh.visible && isVisible(index);
      if (!on) mesh.renderOrder = 0;
    }
    was = on;
    if (on) sort();
  };
}

/** For prepare.js: a picture with glass, before anybody has asked for it, so that all its programs are built. Gives back how to undo it. */
export function tryOut() {
  const was = on; // after a reload something may be followed already
  on = true;
  prepareGlass();
  const show = (yes) => coats.forEach(({ veil, lines }) => [veil, lines].forEach((thing) => thing && Object.assign(thing, { visible: yes, frustumCulled: !yes })));
  show(true);
  return () => {
    show(false);
    on = was;
  };
}

/** Finds what is glass in the present scene. New things only, so it costs nothing in most frames. */
export function prepareGlass() {
  for (const { instances, meshes } of modelMeshes)
    for (const mesh of meshes) {
      if (coats.has(mesh) || mesh.userData.staysSolid) continue;
      const [kind, ...others] = instances.map((index) => glassOf(index, FURNITURE));
      if (kind && others.every((other) => other === kind)) coatOf(mesh, kind).index = housingOf(instances[0]);
      else mesh.userData.staysSolid = true;
    }
}

/** Whether the camera stands in this thing, as in a rack. Lines right before the eye show nothing, and one table of them cost 25 ms. */
function isAtTheEye({ geometry, matrixWorld }) {
  if (!geometry.boundingBox) geometry.computeBoundingBox();
  return geometry.boundingBox.distanceToPoint(middle.copy(camera.position).applyMatrix4(back.copy(matrixWorld).invert())) < AT_THE_EYE;
}

/** The farthest machine first, furniture after all machines: a rack in front of a machine then hides nothing of it. */
function sort() {
  target.value.copy(controls.target);
  reach.value = REACH * camera.position.distanceTo(controls.target);
  const least = Math.max(SMALL, NARROWEST * mmPerPixel());
  for (const { veil, lines, edges: found } of coats.values()) {
    if (!lines) continue;
    lines.geometry = found.shape;
    lines.geometry.setDrawRange(0, 2 * howMany(found.widths, least));
    if (!veil.geometry.boundingSphere) veil.geometry.computeBoundingSphere();
    ball.copy(veil.geometry.boundingSphere).applyMatrix4(veil.matrixWorld);
    if (ball.distanceToPoint(controls.target) > FAR * reach.value || isAtTheEye(veil)) lines.visible = false;
  }
  distances.clear();
  for (const { index, kind } of coats.values()) {
    if (distances.has(index)) continue;
    middle.set(...sizeOf(modelOf(index))).multiplyScalar(0.5).applyMatrix4(world.matrices[index]);
    distances.set(index, middle.distanceTo(camera.position) - (kind === "furniture" ? 1e6 : 0));
  }
  const order = [...distances.keys()].sort((a, b) => distances.get(b) - distances.get(a));
  for (const [mesh, { index, veil, lines }] of coats) {
    const place = FIRST + 3 * order.indexOf(index);
    if (veil) veil.renderOrder = place;
    mesh.renderOrder = place + 1;
    if (lines) lines.renderOrder = place + 2;
  }
}

/** Switches it on or off, and says how it is now. Without a value it only says it. */
export function seeThrough(wanted) {
  if (wanted === undefined || !!wanted === on) return on;
  on = !!wanted;
  invalidate();
  window.dispatchEvent(new CustomEvent("plr-look-see-through", { detail: on }));
  return on;
}

/** The button beside the menu of the machines. */
export function addButton(bar) {
  const button = document.createElement("button");
  button.type = "button";
  button.id = "plr-look-see-through";
  button.textContent = "See-through";
  button.title = "Housings, racks and shelves become glass. What moves stays solid.";
  const show = () => button.setAttribute("aria-pressed", String(on));
  button.addEventListener("click", () => seeThrough(!on));
  window.addEventListener("plr-look-see-through", show);
  show();
  bar.append(button);
}
