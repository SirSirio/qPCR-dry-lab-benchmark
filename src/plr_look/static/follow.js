// The camera goes along with something: with a plate that the owner has picked, with the arm, or with whichever plate moves. The owner's angle
// and distance stay, also when they turn or zoom while it moves; only what the camera looks at goes along.

import * as THREE from "three";

import { invalidate, whileMoving } from "/frame.js";
import * as renderer from "/renderer.js";
import { modelOf, treeDepth, world } from "/world.js";
import { comeSoftly, inTheWall, shiftToSee } from "./chase.js";
import { markOn } from "./mark.js";
import { isOnRail, middleOf, rails, ridersOf } from "./room.js";
import { alongRow } from "./rows.js";
import { isTravelling, show, stay } from "./travel.js";
import { openFor, shut } from "./window.js";

const FIRST_AROUND = 440; // mm shown around the plate that moves, when we begin to follow it
const PLATE = { radius: 170, keep: 75 }; // mm: the window around it, and what stays in front of its middle: the fingers and the place where it stands
const HAND = { radius: 340, keep: 300 }; // its own links stay
const BEHIND_SECONDS = 0.45; // so softly the camera comes after it
const IN_A_MACHINE = 300; // mm: so far a plate may move in a machine before the camera goes after it. A rotor and a tray must not make the picture sway
const HANDS_OFF_MS = 1500; // after the owner has moved the view aside, the camera waits
const HAND_IN = 0.5; // the camera goes with the carriage of the arm, as long as the hand is in this part of the picture
const ALWAYS_IN = 0.8;

/** Not a name in the tree: whichever plate moves. */
export const WHICHEVER = "\t";

let follow = null; // { name, at: () => where the camera shall look, see: () => what must be in the picture, direction }
let changed = () => {};
let last = null; // the name of the plate that was moved last
const places = new Map(); // the name of a plate -> where it was in the last frame

export const followed = () => follow?.name ?? null;
export const hasMoved = () => last !== null;
export const isPlate = (index) => modelOf(index).category === "plate";
export const armsIn = (furniture) => rails(furniture).flatMap(ridersOf);

/** Before each frame, also when nobody follows: so we know which plate it is as soon as somebody asks. */
function watchPlates() {
  let moved = null;
  world.names.forEach((name, index) => {
    if (!isPlate(index)) return;
    const place = middleOf(index);
    if (places.has(name) && places.get(name).distanceTo(place) > 1 && (!moved || name === last)) moved = name; // of two that move, the one we have
    places.set(name, place);
  });
  last = moved ?? last;
}

/** The middle between the ends of an arm: they are the deepest parts of its tree. What it carries does not count. */
function handOf(arm) {
  const parts = (index) => [index, ...world.childrenOf[index].filter((child) => !isPlate(child)).flatMap(parts)];
  const all = parts(arm);
  const deepest = Math.max(...all.map(treeDepth));
  const ends = all.filter((index) => treeDepth(index) === deepest).map(middleOf);
  return ends.reduce((sum, end) => sum.add(end), new THREE.Vector3()).divideScalar(ends.length);
}

/** The links of an arm turn to and fro, so the camera does not go after the hand itself, but along the rail with the arm. Only when that would
 * bring the hand to the edge of the picture, it goes nearer to the hand. */
function besideTheArm(arm, hand) {
  const { camera, controls } = renderer;
  const place = middleOf(arm).setZ(hand.z);
  const eye = camera.position.clone().sub(controls.target).add(place);
  return place.add(shiftToSee(hand, eye, camera, HAND_IN));
}

/** `name`: a plate, an arm, or WHICHEVER. `direction`: where the camera shall stand in the beginning; without it, it stays as it is. */
export function startFollowing(name, direction = null) {
  const index = () => world.indexOfName.get(name);
  const isArm = name !== WHICHEVER && !isPlate(index());
  const see = name === WHICHEVER ? () => places.get(last) ?? null : isArm ? () => (index() === undefined ? null : handOf(index())) : () => places.get(name) ?? null;
  openFor({ middle: see, ...(isArm ? HAND : PLATE) });
  follow = { name, see, at: isArm ? (hand) => besideTheArm(index(), hand) : (place) => place.clone(), plate: isArm || name === WHICHEVER ? null : name, direction: alongRow() ? null : direction };
  if (name !== WHICHEVER) clearSight();
  arrive();
  changed();
  invalidate();
}

export function stopFollowing() {
  if (switchedOn) window.plrLook.seeThrough(false);
  switchedOn = false;
  follow = null;
  shut();
  changed();
  invalidate();
}

/** `listener` is called when following begins, changes or ends. */
export function onFollow(listener) {
  changed = listener;
}

let switchedOn = false; // whether we have made the machines see-through, see glass.js

function clearSight() {
  const { seeThrough } = window.plrLook;
  if (!seeThrough || seeThrough()) return;
  seeThrough(true);
  switchedOn = true;
}

// ---- the way of the camera

const speed = new THREE.Vector3();
let there = false; // it has come to the thing, and from now on it must not lose it
let rests = false; // it has come to the middle of the thing, and stands still
let left = null; // what the camera looked at when we saw it last
let held = false; // the owner has the view in the hand
let aside = -Infinity; // when the owner has moved the view aside. To turn it or to zoom does not disturb: that leaves its middle where it is

function arrive() {
  speed.set(0, 0, 0);
  there = rests = false;
  left = null;
  aside = -Infinity;
}

renderer.controls.addEventListener("start", () => {
  stay();
  held = true;
});
renderer.controls.addEventListener("end", () => {
  held = false;
  invalidate();
});

function comeAfter(delta) {
  if (!world) return false;
  watchPlates();
  const point = follow?.see();
  if (!point) return false;
  if (isTravelling()) {
    arrive();
    return false;
  }
  if (follow.direction) {
    show(new THREE.Box3(point.clone(), point.clone()).expandByScalar(FIRST_AROUND), follow.direction, true);
    follow.direction = null;
    changed();
    return true;
  }
  const { camera, controls } = renderer;
  if (left && left.distanceTo(controls.target) > 0.01) {
    arrive();
    aside = performance.now();
  }
  left = controls.target.clone();
  if (performance.now() - aside < HANDS_OFF_MS) return !held; // keep the frames coming until we may go on
  const wall = alongRow();
  const place = left.clone();
  const goal = goalOf(point, wall);
  rests &&= isInMachine() && goal.distanceTo(left) < IN_A_MACHINE;
  comeSoftly(place, rests ? left : goal, speed, BEHIND_SECONDS, Math.min(delta, 0.1));
  const shift = shiftToSee(point, camera.position.clone().sub(left).add(place), camera, ALWAYS_IN);
  there ||= shift.length() === 0;
  if (there) place.add(wall ? inTheWall(shift, wall) : shift);
  const way = place.sub(left);
  if (way.length() < 0.05) {
    rests ||= goal.distanceTo(left) < 2;
    return false;
  }
  controls.target.add(way);
  camera.position.add(way);
  left = controls.target.clone();
  return true;
}
whileMoving(comeAfter);

function isInMachine() {
  const index = world.indexOfName.get(follow.name === WHICHEVER ? last : follow.name);
  return index !== undefined && isPlate(index) && !isOnRail(index);
}

/** In the view of one row of machines the camera slides along the wall. It goes up or down only when it would lose the thing. */
function goalOf(point, wall) {
  const goal = follow.at(point);
  if (!wall) return goal;
  const { target } = renderer.controls;
  return target.clone().addScaledVector(wall, goal.sub(target).dot(wall));
}

/** Before each frame. */
export const markFollowed = () => markOn(follow?.plate ?? null);
