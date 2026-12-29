// Run by test_hamilton_carriers.py in a folder with our two scripts of the page, PyLabRobot's three.js, and a small stand-in for the page itself:
// one plate with 96 wells and a trough in a holder. What does the script write again when something changes?
import { Matrix4, Mesh, Scene } from "./three.js";
import { page } from "./page.js";
import { trough, well } from "./shape.js";

globalThis.window = { plrViewer: {} };
const at = (x, y, z) => new Matrix4().makeTranslation(x, y, z);
const wellsAt = [...Array(96)].map((_, k) => [9 * Math.floor(k / 8), 9 * (k % 8), 3]);

/** The plate at `x`; the numbers of the things begin with `first`, as they are other ones in every new scene. */
function scene(x, first = 0) {
  const names = [...Array(first).fill("other"), "plate", ...wellsAt.map((_, k) => `well ${k}`), "place", "trough"];
  const [plate, place] = [first, first + 97];
  page.world = {
    names,
    parentOf: names.map((name, i) => (name.startsWith("well") ? plate : name === "trough" ? place : -1)),
    matrices: names.map((name) => (name.startsWith("well") ? at(x, 0, 0).multiply(at(...wellsAt[name.split(" ")[1]])) : at(name === "plate" ? x : 0, 0, 0))),
    models: [{ mesh: { whole: true, liquid: well } }, { mesh: { whole: true, liquid: trough } }],
  };
  const entry = (modelIndex, instances) => ({ modelIndex, instances, overlays: [{ visible: true }], edges: null, mesh: { material: {} }, modelDrawn: true });
  page.meshes = [entry(0, wellsAt.map((_, k) => plate + 1 + k)), entry(1, [place + 1])];
}
const pour = (name, volume) => page.stateOf.set(page.world.names.indexOf(name), { volume });
const frame = () => {
  const before = window.plrLiquid.written();
  page.draw();
  return window.plrLiquid.written() - before;
};
const things = () => page.view.children.filter((thing) => thing instanceof Mesh);

scene(0);
await import("./hamilton_liquid.js");
const seen = { first: frame(), nothing: frame(), things: things().length };
for (let k = 0; k < 8; k++) pour(`well ${k}`, 50);
const liquid = things()[0];
liquid.geometry.attributes.position.clearUpdateRanges();
seen.eight = frame();
seen.pieces = liquid.geometry.attributes.position.updateRanges.length;
seen.share = liquid.geometry.attributes.position.updateRanges.reduce((sum, { count }) => sum + count, 0) / liquid.geometry.attributes.position.array.length;
seen.roughness = things().map(({ material }) => material.roughness);
seen.visible = things().map(({ visible }) => visible);
const band = things()[2].material;
seen.offset = [band.polygonOffsetFactor, band.polygonOffsetUnits];
// where the liquid of the well number 3 is drawn: it stands 27 mm further back than the first one
const { array } = liquid.geometry.attributes.position;
const size = array.length / 96;
const mine = array.slice(3 * size, 4 * size);
const axis = (k) => [...mine].filter((_, i) => i % 3 === k);
seen.one = [0, 1, 2].map((k) => [Math.min(...axis(k)), Math.max(...axis(k))]);

scene(250); // the plate has moved
const kept = page.meshes; // PyLabRobot moves a thing in the scene that is there
seen.moved = frame();
seen.at = liquid.matrix.elements[12];
seen.box = kept.every(({ overlays }) => !overlays[0].visible);

for (const [index, state] of [...page.stateOf]) page.stateOf.set(index + 5, state); // a new scene: other numbers, the same names
for (let i = 0; i < 6; i++) page.stateOf.delete(i);
scene(250, 5);
seen.newScene = frame();
seen.sameThing = things()[0] === liquid;
seen.level = window.plrLiquid.levels()["well 3"];
seen.empty = window.plrLiquid.levels()["well 9"].level;

page.meshes = page.meshes.slice(1); // the plate is taken away
frame();
seen.left = things().length;
console.log(JSON.stringify(seen));
