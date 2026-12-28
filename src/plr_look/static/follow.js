// The camera goes along with something: with a plate that the owner has picked, with the arm, or with whichever plate moves. The owner's angle
// and distance stay, also when they turn or zoom while it moves; only what the camera looks at goes along.

import * as THREE from "three";

import { worldBox } from "/drawn.js";
import { invalidate, whileMoving } from "/frame.js";
import * as renderer from "/renderer.js";
import { modelOf, treeDepth, world } from "/world.js";
import { comeSoftly, inTheWall, pixelsWide, shiftToSee } from "./chase.js";
import { markOn } from "./mark.js";
import { isOnRail, middleOf, partsOf, rails, ridersOf } from "./room.js";
import { alongRow } from "./rows.js";
import { distanceFor, isTravelling, show, stand, stay } from "./travel.js";
import { openFor, shut } from "./window.js";

const PLATE_AROUND = 440; // mm shown around the plate, when we begin to follow it
const ARM_AROUND = 650; // around the hand of an arm: with both links
const PLATE_WIDE = 127; // mm
const WIDE_ENOUGH = 60; // pixels for a plate: when it would be smaller, the camera goes nearer once
const TINY = 24; // the same in the view of one row, which the owner has chosen to see all of it
const PLATE = { radius: 170, keep: 75 }; // mm: the window around it, and what stays in front of its middle: the place where it stands
const HAND_KEEP = 90; // mm: the plate in the hand
const ARM_SPARE = 60; // mm more than the arm needs
const AT_WORK = 500; // mm: when the hand is nearer to the plate, the arm is at work with it
const BEHIND_SECONDS = 0.45; // so softly the camera comes after it
const IN_A_MACHINE = 300; // mm: so far a plate may move in a machine before the camera goes after it. A rotor and a tray must not make the picture sway
const HANDS_OFF_MS = 1500; // after the owner has moved the view aside, the camera waits
const HAND_IN = 0.5; // the camera goes with the carriage of the arm, as long as the hand is in this part of the picture
const NEAR_BY = 0.3; // the same for a small thing seen from near: its tips would hang at the upper edge while it travels
const ALWAYS_IN = 0.8;

/** Not a name in the tree: whichever plate moves. */
export const WHICHEVER = "\t";

let follow = null; // { name, at: () => where the camera shall look, see: () => what must be in the picture, around, direction, furniture, begins }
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

/** The ends of an arm are the deepest parts of its tree. */
function endsOf(arm) {
  const parts = partsOf(arm);
  const deepest = Math.max(...parts.map(treeDepth));
  return parts.filter((index) => treeDepth(index) === deepest);
}

/** The middle between them. */
function handOf(arm) {
  const ends = endsOf(arm).map(middleOf);
  return ends.reduce((sum, end) => sum.add(end), new THREE.Vector3()).divideScalar(ends.length);
}

/** The window for an arm holds its hand and its links. It is as deep as the hand, so what stands in front of the hand is cut, and what the hand
 * works at is not. */
function windowForArm(arm) {
  const ball = new THREE.Sphere();
  const lookAgain = () => {
    const box = new THREE.Box3();
    for (const index of [...endsOf(arm()), ...partsOf(arm()).filter((part) => modelOf(part).category === "link_body")]) box.union(worldBox(index));
    box.getBoundingSphere(ball);
  };
  return {
    middle: () => {
      if (arm() === undefined) return null;
      lookAgain();
      const { position } = renderer.camera;
      const way = ball.center.clone().sub(position);
      const deep = handOf(arm()).sub(position).dot(way) / way.lengthSq();
      return way.multiplyScalar(deep).add(position);
    },
    get radius() {
      return ball.radius + ARM_SPARE;
    },
    keep: HAND_KEEP,
    isWhole: isOnRail,
  };
}

const isLink = (index) => index >= 0 && (modelOf(index).category === "link_body" || isLink(world.parentOf[index]));

/** An arm that carries the plate, or is about to, is not cut. When it only stands in front of the plate, its column is, but never its links. */
function windowForPlate(at) {
  let whole = false;
  return {
    ...PLATE,
    middle: () => {
      const place = at();
      whole = place !== null && armsIn(follow.furniture).some((arm) => handOf(arm).distanceTo(place) < AT_WORK);
      return place;
    },
    isWhole: (index) => isOnRail(index) && (whole || isLink(index)),
  };
}

/** Any other thing that moves, for example a pipette. It stays whole, with all that hangs on it. */
function windowForThing(whole, at, around) {
  const isInIt = (part) => part >= 0 && (whole.includes(world.names[part]) || isInIt(world.parentOf[part]));
  return { middle: at, radius: around * 0.7, keep: around * 0.3, isWhole: isInIt };
}

/** It goes up and down all the time, so the camera goes along with it only sideways, as long as it stays in the middle part of the picture. */
function besideTheThing(point) {
  const { camera, controls } = renderer;
  const place = point.clone().setZ(controls.target.z);
  const eye = camera.position.clone().sub(controls.target).add(place);
  return place.add(shiftToSee(point, eye, camera, follow.eye ? NEAR_BY : HAND_IN));
}

/** The links of an arm turn to and fro, so the camera does not go after the hand itself, but along the rail with the arm. Only when that would
 * bring the hand to the edge of the picture, it goes nearer to the hand. */
function besideTheArm(arm, hand) {
  const { camera, controls } = renderer;
  const place = middleOf(arm).setZ(hand.z);
  const eye = camera.position.clone().sub(controls.target).add(place);
  return place.add(shiftToSee(hand, eye, camera, HAND_IN));
}

/** `name`: a plate, an arm, or WHICHEVER. `direction`: where the camera shall stand when it must go nearer. `other`: another thing than these,
 * see Follow in look.py. */
export function startFollowing(name, direction, furniture, other) {
  if (other) return followThing(name, direction, furniture, other);
  const index = () => world.indexOfName.get(name);
  const isArm = name !== WHICHEVER && !isPlate(index());
  const see = name === WHICHEVER ? () => places.get(last) ?? null : isArm ? () => (index() === undefined ? null : handOf(index())) : () => places.get(name) ?? null;
  if (!follow) clearSight(); // not when only the thing changes: the owner may have switched it off meanwhile
  follow = { name, see, furniture, direction, begins: true, around: isArm ? ARM_AROUND : PLATE_AROUND, plate: isArm || name === WHICHEVER ? null : name,
    at: isArm ? (hand) => besideTheArm(index(), hand) : (place) => place.clone() };
  openFor(isArm ? windowForArm(index) : windowForPlate(see));
  arrive();
  changed();
  invalidate();
}

function followThing(name, direction, furniture, { around, whole, below, eye, hands = [], alone }) {
  const index = () => world.indexOfName.get(name);
  const holding = () => hands.map((hand) => world.indexOfName.get(hand)).filter((hand) => hand !== undefined && world.childrenOf[hand].length);
  const see = () => {
    if (index() === undefined) return null;
    const full = holding().map(middleOf);
    const middle = full.length ? full.reduce((sum, one) => sum.add(one), new THREE.Vector3()).divideScalar(full.length) : middleOf(index());
    return middle.sub(new THREE.Vector3(0, 0, below));
  };
  if (!follow && !eye) clearSight();
  follow = { name, see, furniture, direction, begins: true, around, thing: true, plate: null, at: besideTheThing, eye: eye && new THREE.Vector3(...eye) };
  if (alone) Object.assign(follow, { holding, sides: { alone: new THREE.Vector3(...alone), many: follow.eye } });
  if (alone && holding().length === 1) follow.eye = follow.sides.alone;
  turn = null;
  ownAngle = false;
  if (eye) shut();
  else openFor(windowForThing(whole, see, around));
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
window.addEventListener("plr-look-see-through", ({ detail }) => (switchedOn &&= detail)); // what the owner does counts more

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

const looksAlong = () => renderer.camera.position.clone().sub(renderer.controls.target).normalize();
let before = null;
renderer.controls.addEventListener("start", () => {
  stay();
  held = true;
  turn = null;
  before = looksAlong();
});
renderer.controls.addEventListener("end", () => {
  held = false;
  ownAngle ||= before !== null && before.angleTo(looksAlong()) > 0.02;
  invalidate();
});

// One tip hangs at the back of a pipette, and from the front the pipette hides it. So the camera goes round to the side, and back for all tips. Who has
// turned the picture by hand has chosen, and keeps that angle.
const TURN_SECONDS = 1.6;
let turn = null; // { from, to, share }: from one direction to the other
let ownAngle = false;

function turnRound(delta) {
  const many = follow.holding?.().length ?? 0;
  const side = many ? follow.sides[many === 1 ? "alone" : "many"] : follow.eye;
  if (side !== follow.eye) {
    follow.eye = side;
    turn = ownAngle ? null : { from: looksAlong(), to: side.clone().normalize(), share: 0 };
  }
  if (!turn) return false;
  turn.share = Math.min(1, turn.share + Math.min(delta, 0.1) / TURN_SECONDS);
  const eased = turn.share * turn.share * (3 - 2 * turn.share);
  const [a, b] = [turn.from, turn.to].map((way) => [Math.atan2(way.y, way.x), Math.asin(way.z)]);
  const [round, up] = [a[0] + (THREE.MathUtils.euclideanModulo(b[0] - a[0] + Math.PI, 2 * Math.PI) - Math.PI) * eased, a[1] + (b[1] - a[1]) * eased];
  const { camera, controls } = renderer;
  const far = camera.position.distanceTo(controls.target);
  camera.position.set(Math.cos(up) * Math.cos(round), Math.cos(up) * Math.sin(round), Math.sin(up)).multiplyScalar(far).add(controls.target);
  camera.lookAt(controls.target);
  if (turn.share === 1) turn = null;
  return true;
}

function comeAfter(delta) {
  if (!world) return false;
  watchPlates();
  const point = follow?.see();
  if (!point) return false;
  if (isTravelling()) {
    arrive();
    return false;
  }
  if (follow.begins) {
    follow.begins = false;
    changed();
    if (comeNear(point)) return true;
  }
  const { camera, controls } = renderer;
  if (left && left.distanceTo(controls.target) > 0.01) {
    arrive();
    aside = performance.now();
  }
  left = controls.target.clone();
  const turns = follow.sides ? turnRound(delta) : false;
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
    return turns;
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

/** Once, in the beginning: the owner need not zoom. What is near enough stays as it is, and in the view of one row the direction stays. */
function comeNear(point) {
  if (follow.eye) {
    stand(point.clone().add(follow.eye), point, true);
    return true;
  }
  const { camera, controls, viewportEl } = renderer;
  const away = camera.position.clone().sub(controls.target);
  const row = alongRow();
  const direction = row ? away : follow.direction;
  const box = new THREE.Box3(point.clone(), point.clone()).expandByScalar(follow.around);
  const wide = pixelsWide(PLATE_WIDE, away.length(), camera, viewportEl.clientHeight);
  const isNear = !follow.thing && (away.length() < distanceFor(box, direction) * 1.05 || wide > (row ? TINY : (WIDE_ENOUGH * PLATE_AROUND) / follow.around));
  // Another thing, such as a pipette, works under a bridge: from any other side the camera could begin inside of something.
  if (isNear && (follow.name !== WHICHEVER || row)) return false;
  show(box, direction, true);
  return true;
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
