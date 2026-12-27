// See-through: what becomes glass, and what stays solid. A housing or a rack is the outermost thing of the tree that has a model. What the tree has
// below it moves or lies in it (a shovel, a rotor, a tray, a plate), and that is what one wants to see. So the tree itself knows it.

import { modelOf, sizeOf, world } from "/world.js";

const COVERS = 0.65; // a part that is so wide and so high as its machine is a wall of it: the large door in front of an incubator

const COVER = /(door|lid|flap|gate|hatch)(_\w+)?$/;

const hasModel = (index) => !!modelOf(index).mesh?.url;
const carriesDevice = (index) => world.childrenOf[index].some((child) => modelOf(child).category === "device" || carriesDevice(child));

/** The outermost thing with a model that this one belongs to, or -1. The room itself does not count. */
export function housingOf(index) {
  let found = -1;
  for (let at = index; at >= 0 && modelOf(at).category !== "facility"; at = world.parentOf[at]) if (hasModel(at)) found = at;
  return found;
}

function isWallOf(housing, index) {
  const [mine, all] = [index, housing].map((at) => sizeOf(modelOf(at)));
  return modelOf(index).category !== "deck" && mine.filter((length, axis) => length >= COVERS * all[axis]).length >= 2;
}

/**
 * What this thing is while one sees through: "machine" and "furniture" are glass, a "cover" (a door, a lid) is darker glass, so that one sees it move
 * and also what is behind it, and "" stays solid. The track of an arm stays solid with it: else the arm would ride on air.
 */
export function glassOf(index, furniture) {
  const housing = housingOf(index);
  if (housing < 0 || carriesDevice(housing)) return "";
  if (index === housing || isWallOf(housing, index)) return furniture.has(modelOf(housing).category) ? "furniture" : "machine";
  return COVER.test(world.names[index]) ? "cover" : "";
}
