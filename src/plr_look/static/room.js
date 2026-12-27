// What stands in the room, by its place in the tree and not by its name.

import * as THREE from "three";

import * as drawn from "/drawn.js";
import { modelOf, sizeOf, world } from "/world.js";

const LARGE = 150; // mm to every side: what is smaller is no machine

const isDevice = (index) => modelOf(index).category === "device";

/** All that stands in the room itself, furniture too. */
export const standing = () => world.parentOf.flatMap((parent, index) => (parent < 0 ? world.childrenOf[index] : []));

/** The machines that ride on a thing: an arm on its rail. */
export const ridersOf = (index) => world.childrenOf[index].flatMap((child) => (isDevice(child) ? [child] : ridersOf(child)));

/** Whether this rides on a rail now: a part of an arm, or what it has in its hand. The rail itself counts, too. */
export function isOnRail(index) {
  let at = index;
  while (world.parentOf[world.parentOf[at]] >= 0) at = world.parentOf[at];
  if (known !== world) [known, withRider] = [world, new Set(standing().filter((one) => ridersOf(one).length))]; // asked for each model in each frame
  return withRider.has(at);
}
let known = null;
let withRider = new Set();

/** This and all below it in the tree, without what an arm carries. */
export const partsOf = (index) => [index, ...world.childrenOf[index].filter((child) => modelOf(child).category !== "plate").flatMap(partsOf)];

/** All that stands in the room and is no furniture. A machine that rides on a piece of furniture counts, too. */
export function machines(furniture) {
  return standing().flatMap((index) => {
    if (furniture.includes(modelOf(index).category)) return ridersOf(index);
    return isDevice(index) || Math.min(...sizeOf(modelOf(index))) >= LARGE ? [index] : [];
  });
}

/** The pieces of furniture on which a machine rides. */
export const rails = (furniture) => standing().filter((index) => furniture.includes(modelOf(index).category) && ridersOf(index).length);

/** Its box, with all its parts: the box of an arm is only its foot. */
export function whole(index) {
  const all = drawn.worldBox(index);
  const add = (at) => world.childrenOf[at].forEach((child) => {
    if (modelOf(child).mesh?.url) all.union(drawn.worldBox(child));
    add(child);
  });
  add(index);
  return all;
}

export const middleOf = (index) => drawn.worldBox(index).getCenter(new THREE.Vector3());
