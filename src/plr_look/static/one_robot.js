// The camera on a page with one robot. Three things that it does by itself:
//   - in the view of the arm it goes along with the arm;
//   - in the view into a vessel it stands where one sees the tips go in while channels work there, and where one sees the liquid while they are away;
//   - it never comes behind the closed wall of the robot, where the picture would only be a grey sheet: it slides along the wall inside.
// And it never looks exactly straight down: there PyLabRobot changes to a plan, with an arm of glass. A few degrees beside it one sees the same, and all is solid.

import * as THREE from "three";

import { worldBox } from "/drawn.js";
import { invalidate } from "/frame.js";
import * as renderer from "/renderer.js";
import { modelOf, world } from "/world.js";
import { carry, isTravelling, isUntouched, stand } from "./travel.js";

const NEARLY_DOWN = (3.2 * Math.PI) / 180; // the plan begins at 2.6 degrees
const OVER = 14; // mm beside a vessel that still belong to it
const LOW = 130; // mm over its rim: so low the lower ends are on their way in or out
const REST_MS = 3500; // so long the camera stays at one of its two places. At 8x it does not change at all, that would be a rocking chair
const FROM_THE_WALL = 30; // mm
const OVER_THE_DECK = 40; // mm: lower than this the camera would stand in the carriers, or under the deck
const FAR_OFF = 1400; // mm: from there on it stands outside of the robot, and may go down to the bench
const NEAREST = 220; // mm: nearer to what one looks at the wall does not push the camera

let view = null; // the view that is on: { along, work, over, ... }, as in views_of of plain_viewer.py
let armX = null;
let atWork = false;
let changed = 0;

const armIndex = () => world.names.findIndex((_, index) => modelOf(index).category === "x_arm");
export const hasArm = () => Boolean(world) && armIndex() >= 0;
const xOf = (index) => world.matrices[index].elements[12];

/** Where the camera of this view stands now. A getter: the arm may have moved when it is asked again. */
export function placeOf(one) {
  if (one.along) {
    const place = (point) => [point[0] + xOf(armIndex()), point[1], point[2]];
    return { get eye() { return place(one.eye); }, get at() { return place(one.at); }, opening: one.opening };
  }
  return one.work && atWork ? one.work : one;
}

/** `one`: the view that begins, or null for another one. */
export function begin(one) {
  view = one;
  armX = one?.along && hasArm() ? xOf(armIndex()) : null;
  atWork = Boolean(one?.work) && isWorkedAt(one.over);
  changed = -Infinity;
}

/** `over`: a box, two corners. */
function isWorkedAt([low, high]) {
  return world.names.some((_, index) => {
    if (modelOf(index).category !== "pipette_channel") return false;
    const { min, max } = worldBox(index);
    const [x, y] = [(min.x + max.x) / 2, (min.y + max.y) / 2];
    return x > low[0] - OVER && x < high[0] + OVER && y > low[1] - OVER && y < high[1] + OVER && min.z < high[2] + LOW;
  });
}

const way = new THREE.Vector3();
const there = new THREE.Vector3();
const line = new THREE.Ray();
let far = null; // how far the hand wants the camera away
let put = null; // how far we have set it

function stayInside(walls) {
  const { camera, controls } = renderer;
  if (isTravelling() || renderer.projection !== "perspective") return (far = put = null);
  way.copy(camera.position).sub(controls.target);
  const now = way.length();
  far = far === null || put === null ? now : far * (now / put); // the wheel changes it
  line.set(controls.target, way.normalize());
  let free = Infinity;
  for (const wall of walls) if (!wall.containsPoint(controls.target) && line.intersectBox(wall, there)) free = Math.min(free, there.distanceTo(controls.target) - FROM_THE_WALL);
  put = Math.min(far, Math.max(free, NEAREST));
  if (Math.abs(put - now) < 0.01) return null;
  camera.position.copy(controls.target).addScaledVector(line.direction, put);
  camera.updateMatrixWorld();
  return invalidate();
}

/** How far one can turn the camera down. */
function stayAbove([deck, bench]) {
  const { camera, controls } = renderer;
  const away = camera.position.distanceTo(controls.target);
  const lowest = away > FAR_OFF ? bench + 10 : deck + OVER_THE_DECK;
  controls.maxPolarAngle = isTravelling() ? Math.PI : Math.acos(THREE.MathUtils.clamp((lowest - controls.target.z) / away, -1, 0.95));
}

/** Before each frame. `walls`: boxes of what is closed, two corners each. `levels`: heights of the deck and of the bench. */
export function makeCamera({ walls = [], levels = null }) {
  renderer.controls.minPolarAngle = NEARLY_DOWN;
  const boxes = walls.map(([low, high]) => new THREE.Box3(new THREE.Vector3(...low), new THREE.Vector3(...high)));
  return () => {
    if (armX !== null && hasArm()) {
      const x = xOf(armIndex());
      if (Math.abs(x - armX) > 0.01) carry(x - armX);
      armX = x;
    }
    if (view?.work && isUntouched() && performance.now() - changed > REST_MS && isWorkedAt(view.over) !== atWork) {
      atWork = !atWork;
      changed = performance.now();
      stand(placeOf(view), true);
    }
    if (boxes.length) stayInside(boxes);
    if (levels) stayAbove(levels);
  };
}
