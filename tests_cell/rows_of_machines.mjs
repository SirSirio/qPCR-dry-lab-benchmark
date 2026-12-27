// Run by test_plr_look.py in a folder with PyLabRobot's own world.js and drawn.js and our rows.js and room.js. A rail along x with an arm on it,
// a machine and a shelf in front of it (small y), a machine and a shelf behind it, and a stacker that stands across the line of the rail.
import * as drawn from "./drawn.js";
import { modelMeshes } from "./drawn.js";
import { switched } from "./live.js";
import { alongRow, hidden, keepRow, showAll, showRow } from "./rows.js";
import { Vector3 } from "./three.js";
import { buildWorld, setWorld } from "./world.js";

const models = ["facility", "rail", "carriage", "device", "stand", "reader"].map((category) => ({ category, size_x: 400, size_y: 400, size_z: 400 }));
const kind = (category) => models.findIndex((model) => model.category === category);
const things = [["room", "facility", -1, 0, 0], ["rail", "rail", 0, 1000, 800], ["carriage", "carriage", 1, 0, 0], ["arm", "device", 2, 0, 0],
  ["front shelf", "stand", 0, 0, 0], ["front reader", "reader", 0, 1000, 100], ["back shelf", "stand", 0, 0, 1600], ["back reader", "reader", 0, 2000, 1500],
  ["stacker", "reader", 0, 3000, 900]];

function scene(all) {
  const places = new Float32Array(all.flatMap(([, , , x, y]) => [x, y, 0, 0, 0, 0]));
  setWorld(buildWorld({ models, instances: { names: all.map(([name]) => name), model: all.map((one) => kind(one[1])), parent: all.map((one) => one[2]), transforms: Buffer.from(places.buffer).toString("base64") } }));
}

const furniture = ["stand", "rail"];
const [front, back] = [new Vector3(0, 1, 0.1), new Vector3(0, -1, 0.1)]; // where the camera stands to look at them
const seen = {};
scene(things);
drawn.hiddenNames.add("front shelf"); // by the owner, in the tree
const box = showRow(front, furniture);
seen.front = { hidden: [...hidden], from: box.min.toArray(), to: box.max.toArray(), along: Math.abs(alongRow().x) };
scene([things[0], ["new lamp", "reader", 0, 500, 1700], ...things.slice(1).map(([name, category, parent, x, y]) => [name, category, parent && parent + 1, x, y])]);
keepRow();
seen.newScene = [...hidden];
switched.length = 0;
modelMeshes.push({}); // a file has come
keepRow();
seen.lateModel = [...switched].sort();
switched.length = 0;
keepRow();
seen.nothingNew = [...switched];
drawn.hiddenNames.delete("back reader"); // the owner wants to see it
keepRow();
seen.ownerIsStronger = drawn.hiddenNames.has("back reader");
drawn.meshRoots.push({ visible: true, userData: { index: 1 } });
keepRow();
seen.partThatMoves = drawn.meshRoots[0].visible;
showRow(back, furniture);
seen.back = [...hidden];
showAll();
seen.all = [[...hidden], [...drawn.hiddenNames], alongRow()];
console.log(JSON.stringify(seen));
