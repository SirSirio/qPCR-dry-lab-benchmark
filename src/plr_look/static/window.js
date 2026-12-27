// A window through what stands in the way. While the camera looks at one thing (the plate that it follows, a machine, the place of a
// collision), all that stands between the camera and that thing is cut open in a round window. So a shelf, a post or the column of the arm
// hides nothing, from whatever side one looks, and the camera need not jump to and fro in search of a free side.
// The same rule is there twice: here for the graphics card, point by point of the picture, and in cut.js for the mouse.

import * as THREE from "three";

import { modelMeshes } from "/drawn.js";
import { whileMoving } from "/frame.js";
import * as renderer from "/renderer.js";
import { mayBeCut, opening } from "./cut.js";

const { all, attribute, color, dot, length, mix, positionGeometry, positionWorld, renderGroup, select, uniform, varying } = THREE.TSL;

const OPEN_SECONDS = 0.35;
const RIM = 0x1a4b8c; // the blue of the page
const RIM_WIDE = 1.025;

// The vectors are those of cut.js, so both sides always have the same. The group: sent once for each picture, and not again for each thing in it.
const shared = (value) => uniform(value).setGroup(renderGroup);
const [eye, goal, low, high] = [opening.eye, opening.goal, opening.low, opening.high].map(shared);
const radius = shared(0);
const keep = shared(0);

const way = goal.sub(eye);
const far = length(way);
const axis = way.div(far.max(1));

/** Whether a point of the room lies in front of the thing and inside the window, or, for the rim, a little beside it. */
function inside(point, wider = 1) {
  const here = point.sub(eye);
  const along = dot(here, axis);
  const aside = length(here.sub(axis.mul(along)));
  const edge = radius.mul(along).div(far.max(1)); // as wide as the thing, seen from the camera
  const inBox = all(point.greaterThan(low)).and(all(point.lessThan(high)));
  return along.lessThan(far.sub(keep)).and(radius.greaterThan(1)).and(inBox.not()).and(aside.lessThan(edge.mul(wider)));
}

/** For a material: true where a point of it is drawn. */
export const notCut = inside(positionWorld).not();

/** For a material: its colour, with a thin line around the window, so that nobody takes it for a hole in the machine. */
export const withRim = (colour) => mix(colour, color(RIM), select(inside(positionWorld, RIM_WIDE), 1, 0));

// The viewer's lines are drawn as thin strips, whose corners stand in the room at the two ends of the line.
const onLine = varying(mix(attribute("instanceStart", "vec3"), attribute("instanceEnd", "vec3"), positionGeometry.y.greaterThan(0.5).select(1, 0)));
const lineNotCut = inside(onLine).not();

/** The same for what the viewer draws itself: three takes the mask over when it prepares the material. Before the first picture of it. */
export function cutToo({ mesh, overlays, edges }) {
  for (const { material } of [mesh, ...overlays]) material.maskNode = notCut;
  if (edges) edges.material.maskNode = lineNotCut;
}

let wanted = null; // { middle: () => Vector3 or null, radius, keep, box: a Box3 that stays whole, isWhole: (index) => whether this thing stays whole }

/** Open it for a thing. `middle`, `radius` and `isWhole` are asked before each frame, so it may move, and grow. */
export function openFor(thing) {
  wanted = thing;
}

export function shut() {
  wanted = null;
}

whileMoving((delta) => {
  const middle = renderer.projection === "perspective" ? wanted?.middle() : null; // in a plan from above everything lies open anyway
  if (middle) {
    opening.goal.copy(middle);
    opening.keep = wanted.keep;
    opening.low.copy(wanted.box?.min ?? middle);
    opening.high.copy(wanted.box?.max ?? middle);
  }
  const aim = middle ? wanted.radius : 0;
  if (Math.abs(aim - opening.radius) < 1) opening.radius = aim;
  else opening.radius += (aim - opening.radius) * (1 - Math.exp(-Math.min(delta, 0.1) / (OPEN_SECONDS / 3)));
  radius.value = opening.radius;
  keep.value = opening.keep;
  return opening.radius !== aim;
});

// A material that can leave out points costs the graphics card much more, everywhere: it cannot know early what is hidden. So a model has two,
// and wears the one with the window only while the window reaches it.
const ball = new THREE.Sphere();

/** `cut`: put the material with the window on, or the plain one. */
export function wear(mesh, cut) {
  const { twins } = mesh.userData;
  const material = twins && (cut ? twins.cut : twins.plain);
  if (!twins || mesh.material === material) return;
  material.visible = mesh.material.visible;
  mesh.material = mesh.userData.lit = material; // the viewer puts `lit` back at a change of the view
}

function isReached(mesh) {
  if (opening.radius < 1) return false;
  if (mesh.count > 1) return true;
  if (!mesh.geometry.boundingSphere) mesh.geometry.computeBoundingSphere();
  mesh.getMatrixAt(0, place);
  return mayBeCut(ball.copy(mesh.geometry.boundingSphere).applyMatrix4(place));
}
const place = new THREE.Matrix4();

/** Before each frame, when the camera stands where it will stand. */
export function followCamera() {
  opening.eye.copy(renderer.camera.position);
  if (wanted) opening.isWhole = wanted.isWhole ?? (() => false); // it closes with what it had
  for (const { instances, meshes } of modelMeshes) {
    const whole = opening.radius >= 1 && instances.every(opening.isWhole);
    for (const mesh of meshes) wear(mesh, !whole && isReached(mesh));
  }
}
