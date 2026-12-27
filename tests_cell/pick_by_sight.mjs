// Run by test_plr_look.py in a folder with PyLabRobot's own world.js and drawn.js and our pick.js. A room, seen from the front (y = 0):
// a rack with a post at x 0 to 50 and nothing else in front, a machine deep in it, a glass pane before the machine, a plain block, a wall.
import * as THREE from "./three.js";
import * as drawn from "./drawn.js";
import { mayBeCut, opening } from "./cut.js";
import { hitsBySight } from "./pick.js";
import { buildWorld, setWorld } from "./world.js";

const url = (name) => ({ mesh: { url: name } });
const models = [
  { category: "facility", size_x: 5000, size_y: 5000, size_z: 5000, ...url("room") },
  { category: "stand", size_x: 1000, size_y: 700, size_z: 2000, ...url("rack") },
  { category: "machine", size_x: 400, size_y: 300, size_z: 400, ...url("machine") },
  { category: undefined, size_x: 300, size_y: 300, size_z: 300 },
];
const instances = [["room", 0, -1, 0, 0, 0], ["rack", 1, 0, 1000, 1000, 0], ["machine", 2, 0, 1300, 1300, 500], ["block", 3, 0, 3000, 1000, 500]];
const numbers = new Float32Array(instances.flatMap(([, , , x, y, z]) => [x, y, z, 0, 0, 0]));
setWorld(buildWorld({ models, instances: { names: instances.map(([name]) => name), model: instances.map((one) => one[1]), parent: instances.map((one) => one[2]), transforms: Buffer.from(numbers.buffer).toString("base64") } }));

const { world } = await import("./world.js");
const box = (w, d, h, x, y, z, opacity = 1) => {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, d, h).translate(x + w / 2, y + d / 2, z + h / 2), new THREE.MeshBasicMaterial({ side: THREE.DoubleSide, transparent: opacity < 1, opacity }));
  mesh.userData.at = [new THREE.Matrix4()];
  return mesh;
};
const shapes = [[box(5000, 10, 5000, 0, 4990, 0)], [box(50, 50, 2000, 0, 0, 0), box(1000, 700, 40, 0, 0, 460)], [box(400, 300, 400, 0, 0, 0), box(400, 5, 400, 0, -200, 0, 0.2)], []];
drawn.clearDrawn();
models.forEach((model, k) => {
  const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshBasicMaterial(), 1);
  drawn.placeInstance(mesh, 0, world.matrices[k], model.size_x, model.size_y, model.size_z);
  mesh.userData.instances = [k];
  drawn.placementOf[k] = { mesh, slot: 0 };
  drawn.meshes.push({ mesh, model, modelIndex: k, instances: [k], modelDrawn: shapes[k].length > 0, look: k < 3 ? "bare" : "block" });
  drawn.modelMeshes.push({ modelIndex: k, instances: [k], meshes: shapes[k] });
});

const at = (x, z, from = -1000) => {
  const caster = new THREE.Raycaster(new THREE.Vector3(x, from, z), new THREE.Vector3(0, from < 0 ? 1 : -1, 0));
  const [hit] = hitsBySight(caster, drawn.meshes.map((entry) => entry.mesh), (entry) => entry.look === "bare");
  return hit ? [world.names[hit.object.userData.instances[hit.instanceId]], Math.round(hit.point.y)] : null;
};
const seen = { machine: at(1500, 700), post: at(1025, 700), shelf: at(1800, 480), block: at(3100, 600), behind: at(1500, 700, 4000), wall: at(2500, 3000) };
// The camera looks at the middle of the machine, and the shelf (x 1000 to 2000, height 460 to 500) lies in its way.
opening.eye.set(1500, -1000, 0);
opening.goal.set(1500, 1450, 700);
Object.assign(opening, { radius: 150, keep: 200 });
const look = (x, z) => {
  const caster = new THREE.Raycaster(opening.eye.clone(), new THREE.Vector3(x, 1300, z).sub(opening.eye).normalize());
  const [hit] = hitsBySight(caster, [], () => false);
  return hit ? [world.names[hit.object.userData.instances[hit.instanceId]], Math.round(hit.point.y)] : null;
};
seen.throughThePost = look(1500, 560);
seen.besideTheWindow = look(1690, 560);
opening.isWhole = (index) => world.names[index] === "rack";
seen.staysWhole = look(1500, 560);
opening.isWhole = () => false;
// Which things wear the material with the window: in the middle, half in it, far beside it, behind the goal, behind the camera, the floor.
const cube = (x, y, z, r) => mayBeCut([new THREE.Box3(new THREE.Vector3(x, y, z), new THREE.Vector3(x, y, z)).expandByScalar(r)], new THREE.Matrix4());
seen.wearsTheWindow = [cube(1500, 1000, 560, 50), cube(1800, 1000, 560, 250), cube(2500, 1000, 560, 250), cube(1500, 2000, 900, 250), cube(1500, -1500, 0, 100), cube(1500, 1500, -6000, 5800)];
opening.radius = 0;
seen.windowIsShut = look(1500, 560);
seen.nobodyWearsIt = cube(1500, 1000, 560, 50);
Object.assign(opening, { radius: 900, keep: 0 });
opening.low.set(1300, 1300, 500);
opening.high.set(1700, 1600, 900);
seen.neverTheThingItself = look(1500, 560);
opening.radius = 0;
// See-through: the machine and the rack are glass. What is solid behind them is meant, else the machine, and the rack last of all.
const parts = [...shapes[1], shapes[2][0]];
const solid = parts.map((mesh) => mesh.material);
for (const mesh of parts) mesh.material = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide, transparent: true, opacity: 0.3 });
for (const mesh of shapes[1]) mesh.userData.thin = true;
seen.glassMachine = at(1500, 480 + 100);
seen.glassRack = at(1025, 700);
seen.machineBeforeRack = at(1500, 700, 4000);
parts.forEach((mesh, k) => (mesh.material = solid[k]));
drawn.hiddenNames.add("rack");
console.log(JSON.stringify({ ...seen, withoutRack: at(1025, 700) }));
