// A window through what stands in the way. While the camera looks at one thing (the plate that it follows, a machine, the place of a
// collision), all that stands between the camera and that thing is cut open in a round window. So a shelf, a post or the column of the arm
// hides nothing, from whatever side one looks, and the camera need not jump to and fro in search of a free side.
// The same rule is there twice: here for the graphics card, point by point of the picture, and in cut.js for the mouse.

import * as THREE from "three";

import { whileMoving } from "/frame.js";
import * as renderer from "/renderer.js";
import { opening } from "./cut.js";

const { all, color, dot, length, mix, positionWorld, select, uniform } = THREE.TSL;

const OPEN_SECONDS = 0.35;
const RIM = 0x1a4b8c; // the blue of the page
const RIM_WIDE = 1.025;

// The vectors are those of cut.js, so both sides always have the same.
const [eye, goal, low, high] = [opening.eye, opening.goal, opening.low, opening.high].map((point) => uniform(point));
const radius = uniform(0);
const keep = uniform(0);

const way = goal.sub(eye);
const far = length(way);
const axis = way.div(far.max(1));
const here = positionWorld.sub(eye);
const along = dot(here, axis);
const aside = length(here.sub(axis.mul(along)));
const edge = radius.mul(along).div(far.max(1)); // as wide as the thing, seen from the camera
const inBox = all(positionWorld.greaterThan(low)).and(all(positionWorld.lessThan(high)));
const inFront = along.lessThan(far.sub(keep)).and(radius.greaterThan(1)).and(inBox.not());

/** For a material: true where a point of it is drawn. */
export const notCut = inFront.and(aside.lessThan(edge)).not();

/** For a material: its colour, with a thin line around the window, so that nobody takes it for a hole in the machine. */
export const withRim = (colour) => mix(colour, color(RIM), select(inFront.and(aside.lessThan(edge.mul(RIM_WIDE))), 1, 0));

let wanted = null; // { middle: () => Vector3 or null, radius, keep, box: a Box3 that stays whole }

/** Open it for a thing. `middle` is asked before each frame, so it may move. */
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

/** Before each frame, when the camera stands where it will stand. */
export const followCamera = () => opening.eye.copy(renderer.camera.position);
