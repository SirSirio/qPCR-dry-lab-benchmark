// Straight at one row of machines. The machines stand in two rows, and the arm rides between them. Whoever looks at one row would only see the
// backs of the other, so that one is taken away. Which thing belongs to which row follows from where it stands, seen from the rail.
// What stands across the line of the rail belongs to neither row, and stays. So do the arm and its rail.

import * as THREE from "three";

import { hiddenNames, isVisible, meshRoots, modelMeshes, worldBox } from "/drawn.js";
import { setHidden } from "/live.js";
import { world } from "/world.js";
import { machines, middleOf, rails, standing } from "./room.js";

/**
 * The names of what we have taken away; all that is below them in the tree is gone, too. Names, because a new scene gives new numbers.
 * The viewer's own switch for a resource does the work: so drawn.isVisible() is false for these things and their parts, they have no shadow
 * and cannot be clicked, and they stay away in a new scene. The page has this Set as window.plrLook.hidden.
 */
export const hidden = new Set();

let row = null; // { side, furniture }: `side` is the level direction from the rail to the camera
let seen = new Set(); // what we have decided about. The owner may show a thing again in the Facility Tree
let models = 0;

const reachOf = (box, middle, side) => { // from where to where a box reaches, mm from the line of the rail towards the camera
  const at = box.getCenter(new THREE.Vector3()).sub(middle).dot(side);
  const half = box.getSize(new THREE.Vector3()).multiplyScalar(0.5);
  const deep = Math.abs(half.x * side.x) + Math.abs(half.y * side.y);
  return { from: at - deep, at };
};

const lineOf = (furniture) => {
  const [rail] = rails(furniture);
  return rail === undefined ? null : middleOf(rail);
};

/** Takes away what stands between the camera and the rail, and returns the box of the other row, with the rail. `from`: where the camera stands. */
export function showRow(from, furniture) {
  showAll();
  row = { side: new THREE.Vector3(from.x, from.y, 0).normalize(), furniture };
  takeAway();
  const box = new THREE.Box3();
  const line = lineOf(furniture);
  if (!line) return worldBox(0);
  for (const index of rails(furniture)) box.union(worldBox(index));
  for (const index of machines(furniture)) if (reachOf(worldBox(index), line, row.side).at < 0) box.union(worldBox(index));
  return box;
}

export function showAll() {
  row = null;
  seen = new Set();
  for (const name of hidden) setHidden(name, false);
  hidden.clear();
}

/** The direction along the row, or null when all is shown. */
export const alongRow = () => row && new THREE.Vector3(-row.side.y, row.side.x, 0);

function takeAway() {
  const line = lineOf(row.furniture);
  if (!line) return;
  for (const index of standing()) {
    const name = world.names[index];
    if (seen.has(name)) continue;
    seen.add(name);
    if (hiddenNames.has(name) || reachOf(worldBox(index), line, row.side).from <= 0) continue; // the first: the owner has hidden it, so it is not ours
    hidden.add(name);
    setHidden(name, true);
  }
}

/** Before each frame: also what comes later stays away. The viewer draws a model whose file arrives now, although its resource is hidden, and
 * parts that move come back when their size in the picture changes. */
export function keepRow() {
  const now = modelMeshes.length + meshRoots.length;
  if (row) takeAway();
  if (now !== models) for (const name of hiddenNames) setHidden(name, true);
  models = now;
  if (hiddenNames.size) for (const root of meshRoots) if (root.visible && !isVisible(root.userData.index)) root.visible = false;
}
