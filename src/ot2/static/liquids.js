// The liquids in tubes, wells and tips, with their colours and at their true height. PyLabRobot's viewer only paints a well more or less blue.
// The program says ten times a second what is where (`levels` in show.py); in between the page lets it rise and fall. The shape of each inside
// comes once, from shapes.json. It also tells the panel which things have something to say when they are clicked, see PICK_THING in show.py.

import * as THREE from "three";
import { mergeGeometries } from "three/addons/BufferGeometryUtils.js";
import { putShadows } from "./shadows.js";

const ASK_MS = 100;
const SOFT_SECONDS = 0.09; // so softly a level follows what the program said
const AROUND = 20; // corners of a round liquid
const LESS = 0.94; // of the width of the inside: the liquid must not flicker with the wall

while (!window.plrViewer?.resources().length || !window.plrLook?.follow) await new Promise((done) => setTimeout(done, 50));
const { view } = await import("/renderer.js");
const { beforeDraw, invalidate, whileMoving } = await import("/frame.js");
const { isVisible } = await import("/drawn.js");
const { world } = await import("/world.js");

const { shapes, of, gels, marks, stands, things, at_the_end } = await (await fetch("/liquids/shapes.json")).json(); // of: name -> the key of its shape; gels: a well in a gel -> how high the gel is there
window.ot2Things = new Set(things);
putShadows(stands, view);
// The run was made for this: at its end one sees what is in the gels. run.js says so once, and not again after a reload.
window.addEventListener("lab-run-over", ({ detail }) => detail.run === "finished" && window.plrLook.go(at_the_end));

const held = new Map(); // name -> { layers: [[uL, colour or null]], mesh, drawn }
// Drawn after the plastic around it, which would make it pale: so one sees the thin column in a tip. What is opaque still hides it.
const material = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.25, metalness: 0, transparent: true, opacity: 0.92, depthWrite: true });
// A gel is clear, but it is drawn solid, because clear things in clear things are sorted wrongly. So what is in its wells is drawn as if it lay just
// over the gel: each point comes nearer to the eye, on its own line of sight, until it is out of the gel. It stays at the same place in the picture, the
// gel does not hide it, and a tip or a wall in front of it still does.
const inGel = new THREE.MeshBasicNodeMaterial({ vertexColors: true, transparent: true, depthWrite: true });
{
  const { attribute, cameraPosition, cameraProjectionMatrix, cameraViewMatrix, positionLocal, vec4 } = THREE.TSL;
  const way = cameraPosition.sub(positionLocal);
  const out = attribute("under", "float").div(way.z.max(1)).clamp(0, 0.2); // of the way to the eye
  inGel.vertexNode = cameraProjectionMatrix.mul(cameraViewMatrix).mul(vec4(positionLocal.add(way.mul(out)), 1));
}
const OVER = 0.6; // mm
const ORDER = 50; // after all plastic, and before the glass of see-through (100, see src/plr_look/static/glass.js)

/** How wide the inside is at a height, and how high so many uL stand in it. A profile is a list of [height, half width in x, in y] in mm. */
const across = (shape) => (shape.kind === "box" ? 4 : Math.PI);
function widthAt({ profile }, z) {
  let k = 1;
  while (k < profile.length - 1 && profile[k][0] < z) k++;
  const [a, b] = [profile[k - 1], profile[k]];
  const share = THREE.MathUtils.clamp((z - a[0]) / (b[0] - a[0] || 1), 0, 1);
  return [a[1] + (b[1] - a[1]) * share, a[2] + (b[2] - a[2]) * share];
}
function heightOf(shape, volume) {
  const { profile } = shape;
  const [low, high] = [profile[0][0], profile.at(-1)[0]];
  let filled = 0;
  const step = (high - low) / 60;
  for (let z = low; z < high; z += step) {
    const [x, y] = widthAt(shape, z + step / 2);
    const more = across(shape) * x * y * step;
    if (filled + more >= volume) return z + (step * (volume - filled)) / more;
    filled += more;
  }
  return high;
}

function build(shape, layers) {
  const [points, colours, faces] = [[], [], []];
  const round = shape.kind === "box" ? [[-1, -1], [1, -1], [1, 1], [-1, 1]] : Array.from({ length: AROUND }, (_, k) => [Math.cos((2 * Math.PI * k) / AROUND), Math.sin((2 * Math.PI * k) / AROUND)]);
  const ring = (z, colour) => {
    const [x, y] = widthAt(shape, z);
    const first = points.length / 3;
    for (const [c, s] of round) {
      points.push(shape.at[0] + c * x * LESS, shape.at[1] + s * y * LESS, z);
      colours.push(colour.r, colour.g, colour.b);
    }
    return first;
  };
  const lid = (z, colour, up) => {
    const first = ring(z, colour);
    for (let k = 1; k < round.length - 1; k++) faces.push(first, first + (up ? k : k + 1), first + (up ? k + 1 : k));
  };
  let below = 0;
  for (const [volume, name] of layers) {
    const [low, high] = [heightOf(shape, below), heightOf(shape, below + volume)];
    below += volume;
    if (!name || high - low < 0.02) continue;
    const colour = new THREE.Color(name);
    lid(low, colour, false);
    const levels = [low, ...shape.profile.map(([z]) => z).filter((z) => z > low + 0.01 && z < high - 0.01), high];
    let before = ring(levels[0], colour);
    for (const z of levels.slice(1)) {
      const next = ring(z, colour);
      round.forEach((_, k) => {
        const l = (k + 1) % round.length;
        faces.push(before + k, before + l, next + l, before + k, next + l, next + k);
      });
      before = next;
    }
    lid(high, colour, true);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
  geometry.setAttribute("color", new THREE.Float32BufferAttribute(colours, 3));
  geometry.setIndex(faces);
  geometry.computeVertexNormals();
  return geometry;
}

const shapeOf = (name) => shapes[of[name] ?? "tip"];

/** What the program said becomes what is drawn: the same layers glide, others are taken at once. */
let news = [];
function glide(delta) {
  let moving = false;
  const share = 1 - Math.exp(-Math.min(delta, 0.1) / SOFT_SECONDS);
  const there = new Set();
  for (const [name, layers] of news) {
    there.add(name);
    const one = held.get(name) ?? { layers: [], mesh: null };
    held.set(name, one);
    const same = one.layers.length === layers.length && layers.every(([, colour], k) => !colour === !one.layers[k][1]);
    let changed = !same;
    if (!same) one.layers = layers.map((layer) => [...layer]);
    else layers.forEach(([volume, colour], k) => {
      const mine = one.layers[k];
      const way = volume - mine[0];
      if (Math.abs(way) > 0.002) {
        mine[0] += Math.abs(way) < 0.01 ? way : way * share;
        changed = true;
      }
      if (mine[1] !== colour) {
        mine[1] = colour;
        changed = true;
      }
    });
    if (!changed) continue;
    moving = true;
    const shape = build(shapeOf(name), one.layers);
    if (name in of) {
      one.shape?.dispose();
      one.shape = shape;
      stale = true;
      continue;
    }
    one.mesh ??= made();
    one.mesh.geometry.dispose();
    one.mesh.geometry = shape;
  }
  for (const [name, one] of held) {
    if (there.has(name)) continue;
    if (one.mesh) {
      view.remove(one.mesh);
      one.mesh.geometry.dispose();
    }
    one.shape?.dispose();
    stale ||= !!one.shape;
    held.delete(name);
    moving = true;
  }
  return moving;
}

// What is in tubes and wells stands still. A hundred things to draw would cost more than all the rest, so they are one.
let stale = false;
let standing = null; // its mesh
let inWells = null; // the same for the wells of the gels
let drawnFor = null; // the scene that it was made for
function putTogether() {
  if (!stale && drawnFor === world) return;
  stale = false;
  drawnFor = world;
  const [inTubes, inGels] = [[], []];
  for (const [name, { shape }] of held) {
    const index = world.indexOfName.get(name);
    if (!shape || index === undefined || !isVisible(index) || !shape.index.count) continue;
    const there = shape.clone().applyMatrix4(world.matrices[index]);
    if (name in gels) {
      const { array, count } = there.attributes.position;
      there.setAttribute("under", new THREE.Float32BufferAttribute(Array.from({ length: count }, (_, k) => gels[name] + OVER - array[3 * k + 2]), 1));
    }
    (name in gels ? inGels : inTubes).push(there);
  }
  standing = drawn(standing, inTubes, material);
  inWells = drawn(inWells, inGels, inGel);
}

function drawn(mesh, shapes, look) {
  mesh ??= made(look);
  mesh.geometry.dispose();
  mesh.geometry = shapes.length ? mergeGeometries(shapes) : new THREE.BufferGeometry();
  mesh.visible = shapes.length > 0;
  return mesh;
}
whileMoving(glide);

// A coloured ring on the rim of each tube, if the protocol wants one: how much is in it is hardly seen in a rack. They stand still, so they are one thing.
const RING = { wide: 0.95, high: 0.7 }; // mm
let rings = null;
let ringsFor = null;
function putRings() {
  if (ringsFor === world || !Object.keys(marks).length) return;
  ringsFor = world;
  const found = [];
  for (const [name, colour] of Object.entries(marks)) {
    const index = world.indexOfName.get(name);
    if (index === undefined) continue;
    const { at, profile } = shapes[of[name]];
    const [top, inside] = profile.at(-1);
    const ring = new THREE.LatheGeometry([[inside, 0], [inside + RING.wide, 0], [inside + RING.wide, RING.high], [inside, RING.high], [inside, 0]].map(([x, y]) => new THREE.Vector2(x, y)), 28).toNonIndexed();
    ring.rotateX(Math.PI / 2).translate(at[0], at[1], top).applyMatrix4(world.matrices[index]);
    ring.computeVertexNormals();
    const { r, g, b } = new THREE.Color(colour);
    ring.setAttribute("color", new THREE.Float32BufferAttribute(Array.from({ length: ring.attributes.position.count }, () => [r, g, b]).flat(), 3));
    found.push(ring);
  }
  rings ??= made(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.55 }));
  rings.renderOrder = 0;
  rings.geometry.dispose();
  rings.geometry = mergeGeometries(found);
}

function made(look = material) {
  const mesh = new THREE.Mesh(new THREE.BufferGeometry(), look);
  mesh.matrixAutoUpdate = false;
  mesh.renderOrder = ORDER;
  mesh.frustumCulled = false;
  view.add(mesh);
  return mesh;
}

/** They are no children of the things: the viewer builds its scene anew now and then. */
beforeDraw(() => {
  if (world) {
    putTogether();
    putRings();
  }
  for (const [name, { mesh }] of held) {
    const index = world?.indexOfName.get(name);
    if (!mesh) continue;
    mesh.visible = index !== undefined && isVisible(index);
    if (!mesh.visible) continue;
    mesh.matrix.copy(world.matrices[index]);
    mesh.matrixWorldNeedsUpdate = true;
  }
});

let last = "";
for (;;) {
  if (!document.hidden) {
    try {
      const text = await (await fetch("/liquids/now.json")).text();
      if (text !== last) {
        last = text;
        news = JSON.parse(text);
        invalidate();
      }
    } catch {
      // The program has ended. The picture stays.
    }
  }
  await new Promise((done) => setTimeout(done, ASK_MS));
}
