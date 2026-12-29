// Light like in a photo studio: a bright room to be reflected, one lamp that throws soft shadows, and a weak lamp at the camera.
// The viewer's own lights all ride on the camera and add up to more than white, so white machines lose their edges.

import * as THREE from "three";

import * as drawn from "/drawn.js";
import { view, renderer, viewportEl } from "/renderer.js";
import { invalidate, qualityNow } from "/frame.js";
import { world } from "/world.js";

const { abs, clamp, dFdx, dFdy, Fn, min, select, texture, vec2 } = THREE.TSL;

const EXPOSURE = 1.0;
const SURROUNDINGS = 0.52; // the light from all sides
const LAMP = 2.6;
const LAMP_FROM = new THREE.Vector3(-0.75, -0.5, 1.35); // over the left shoulder of somebody who stands in front of the room
const FROM_BEHIND = 0.9; // for the sides that the lamp does not reach
const BEHIND = new THREE.Vector3(0.7, 1, 0.45);
const AT_CAMERA = 1.2;
const SHADOW_PIXELS = 2048;
const FINE = 4096; // for one robot, which fills the picture
const MOST = 0.006; // of the depth that the lamp sees: some 20 mm
const STEP = 3; // points of the shadow picture from one sample to the next; the soft edge is about 11 mm wide for one robot
const STILL_POINTS = 2; // a picture of one robot that stands still gets more points than the screen has: thin black edges on steel are then clean, and not a row of dots
const LONG_STILL_MS = 1300; // so the short waits of a robot between two moves do not make the picture change to and fro
const STILL_MS = 500;
const TOO_SLOW_MS = 19.5;
const POINTS = [0.85, 0.75, 0.65]; // of one pixel of the page, for a slow computer on the viewer's three steps of quality
const SHADOW_EVERY_MS = [120, 200, 400]; // while something moves, for the three steps of quality of the viewer

/** A white room with large lamps, made in code. Up is z, as in the lab. */
function studio() {
  const room = new THREE.Scene();
  const add = (geometry, brightness, [x, y, z], [w, d, h]) => {
    const wall = new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({ color: new THREE.Color().setScalar(brightness), side: THREE.DoubleSide }));
    wall.position.set(x, y, z);
    wall.scale.set(w, d, h);
    room.add(wall);
  };
  const box = new THREE.BoxGeometry();
  add(box, 0.9, [0, 0, 2], [20, 20, 10]); // the walls
  add(box, 0.6, [0, 0, -2.9], [19.8, 19.8, 0.1]); // the floor throws less back
  add(box, 4, [-2, -2, 6.8], [9, 5, 0.1]); // the large lamp above
  add(box, 3, [5, 4, 6.8], [5, 5, 0.1]);
  add(box, 3.2, [-9.8, -1, 2.5], [0.1, 6, 5]); // a tall one on the left: the bright line on steel and glass
  add(box, 1.8, [3, -9.8, 2], [5, 0.1, 5]);
  add(box, 1.5, [9.8, 3, 2], [0.1, 4, 5]);
  return room;
}

/**
 * The soft edge of a shadow. three.js has 17 samples for it, whatever its width, and each of them sees 2 points of the shadow picture. At 6 points
 * from one to the next there are holes between them, so an edge falls into steps. On a wall that the light only grazes, like the round
 * end of a trough, each step was a slanted streak of some mm. Here the samples lie 2 points apart, so none is left out, and the outer ones count less.
 * Such a wall also goes far towards the lamp within the width of the edge, and would throw a shadow on itself: fine lines all over it. So each sample
 * is compared with the depth that the wall itself has at that place (`slope`), and with half a point of it to spare.
 */
const softEdge = (points) => Fn(({ depthTexture, shadowCoord }) => {
  const [a, b] = [dFdx(shadowCoord.xyz), dFdy(shadowCoord.xyz)];
  const area = a.x.mul(b.y).sub(a.y.mul(b.x));
  const flat = abs(area).lessThan(1e-12); // seen exactly from the edge
  const slope = select(flat, vec2(0), vec2(b.y.mul(a.z).sub(a.y.mul(b.z)), a.x.mul(b.z).sub(b.x.mul(a.z))).div(select(flat, 1, area)));
  const spare = min(abs(slope.x).add(abs(slope.y)).mul(1 / points), MOST);
  const parts = [];
  for (let x = -2; x <= 2; x++)
    for (let y = -2; y <= 2; y++) {
      const aside = vec2((x * STEP) / points, (y * STEP) / points);
      const depth = shadowCoord.z.add(clamp(slope.dot(aside), -MOST, MOST)).sub(spare);
      parts.push(texture(depthTexture, shadowCoord.xy.add(aside)).compare(depth).mul(((3 - Math.abs(x)) * (3 - Math.abs(y))) / 81));
    }
  return parts.reduce((sum, part) => sum.add(part));
});

/** `solid`: see look.py. There one robot fills the picture, and a hard edge of a shadow looks like an edge of a thing. */
export function makeLight({ solid = false } = {}) {
  renderer.toneMapping = THREE.NeutralToneMapping; // keeps colours as they are, and only bends what is nearly white
  renderer.toneMappingExposure = EXPOSURE;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const maker = new THREE.PMREMGenerator(renderer);
  const room = studio();
  view.userData.roomEnvironment = maker.fromScene(room, 0.03).texture; // here the viewer looks when it changes its quality
  if (view.environment) view.environment = view.userData.roomEnvironment;
  view.environmentIntensity = SURROUNDINGS;
  maker.dispose();
  room.traverse((wall) => wall.material?.dispose());

  // Of the viewer's own lights one lamp stays, weak. A light that is not visible costs nothing, one with intensity 0 costs as much as any.
  let own = null;
  view.traverse((light) => {
    if (light.isDirectionalLight) own ??= light;
    if (light.isLight) light.visible = light === own;
  });
  own.intensity = AT_CAMERA;

  const lamp = new THREE.DirectionalLight(0xfffdf8, LAMP);
  lamp.castShadow = true;
  lamp.shadow.mapSize.set(SHADOW_PIXELS, SHADOW_PIXELS);
  if (solid) {
    lamp.shadow.mapSize.set(FINE, FINE);
    lamp.shadow.filterNode = softEdge(FINE);
  }
  lamp.shadow.autoUpdate = false; // only when something has moved: turning the view then costs nothing
  // Not a second lamp: flat lids would mirror it and turn white when one looks against it. This kind of light is never mirrored.
  const second = new THREE.HemisphereLight(0xf4f8ff, 0x000000, FROM_BEHIND);
  second.position.copy(BEHIND); // its "sky" is on this side
  view.add(lamp, lamp.target, second);

  let known = null;
  const points = fewerPoints(solid ? STILL_POINTS : 1);
  let state = "";
  let last = 0;
  const light = () => {
    // On its lowest step of quality the viewer takes the surroundings away. Metal shows nothing else, so it would turn black. They cost
    // little (see README.md), so they stay, and the picture looks the same on every step.
    view.environment ??= view.userData.roomEnvironment;
    points();
    if (known !== drawn.meshes) {
      known = drawn.meshes;
      reach(lamp);
    }
    const now = whereAll();
    if (now === state) return;
    if (performance.now() - last < SHADOW_EVERY_MS[qualityNow()]) return invalidate(); // in one of the next frames
    state = now;
    last = performance.now();
    lamp.shadow.needsUpdate = true;
    invalidate(); // the new shadows are seen one frame later
  };
  light.again = () => (state = "");
  return light;
}

/**
 * How many points are drawn is what costs a small graphics chip most. So while something moves, a computer that does not reach some 50 frames
 * per second draws fewer; and as soon as nothing moves, the picture is drawn once with all points. The viewer's own lower steps of quality,
 * for still slower computers, changed on a normal screen nothing but the reflections, which stay here. They take away points now, too.
 */
function fewerPoints(more) {
  const all = renderer.getPixelRatio();
  const best = Math.max(all, Math.min(more, all * more));
  let step = all; // so many are drawn while something moves
  let last = 0; // when the last frame was drawn
  let still = false; // the picture that stands there has all points
  let slow = false;
  let between = 0; // ms between two frames, on average
  let counted = 0;
  const draw = (points) => {
    renderer.setPixelRatio(points);
    renderer.setSize(viewportEl.clientWidth || 1, viewportEl.clientHeight || 1);
  };
  setInterval(() => {
    if (still || step === best || document.body.classList.contains("plr-preparing") || performance.now() - last < (step === all ? LONG_STILL_MS : STILL_MS)) return;
    still = true;
    last = Infinity; // the next frame is this one, and not a movement
    draw(best);
    invalidate();
  }, STILL_MS / 2);
  return () => {
    const now = performance.now();
    const moves = last !== Infinity;
    if (moves && now - last < 100) {
      between += (now - last - between) / Math.min(++counted, 60);
      slow ||= counted > 180 && between > TOO_SLOW_MS;
    }
    last = now;
    const wanted = qualityNow() > 0 ? POINTS[qualityNow()] : slow ? all * POINTS[0] : all;
    if (wanted === step && !(still && moves)) return;
    step = wanted;
    still = false;
    draw(step);
  };
}

/** The lamp lights the whole room, and its shadow picture is just as large as the room. */
function reach(lamp) {
  const all = new THREE.Box3();
  world.parentOf.forEach((parent, index) => parent < 0 && all.union(drawn.worldBox(index)));
  const ball = all.getBoundingSphere(new THREE.Sphere());
  lamp.target.position.copy(ball.center);
  lamp.position.copy(LAMP_FROM).normalize().multiplyScalar(ball.radius * 2).add(ball.center);
  lamp.target.updateMatrixWorld();
  const camera = lamp.shadow.camera;
  Object.assign(camera, { left: -ball.radius, right: ball.radius, top: ball.radius, bottom: -ball.radius, near: ball.radius * 0.5, far: ball.radius * 3.5 });
  camera.updateProjectionMatrix();
  const pixel = (2 * ball.radius) / lamp.shadow.mapSize.x; // mm
  lamp.shadow.normalBias = pixel * 1.5;
  lamp.shadow.bias = -0.0004;
}

/** Changes when anything in the picture has moved, came or went. Also says what throws a shadow: everything solid. */
function whereAll() {
  let moved = 0;
  let count = 0;
  const solid = (mesh) => {
    const throws = mesh.visible && mesh.material.visible && !(mesh.material.transparent && mesh.material.opacity < 0.9);
    if (mesh.castShadow !== throws) mesh.castShadow = throws;
    if (!mesh.receiveShadow) mesh.receiveShadow = true;
    if (throws) count++;
  };
  for (const { mesh } of drawn.meshes) {
    solid(mesh);
    if (mesh.castShadow) moved += mesh.instanceMatrix.version;
  }
  for (const { meshes } of drawn.modelMeshes)
    for (const mesh of meshes) {
      solid(mesh);
      moved += mesh.instanceMatrix.version;
    }
  for (const root of drawn.meshRoots) {
    if (root.visible) root.traverse((part) => part.isMesh && solid(part));
    const { elements } = root.matrix;
    moved += elements[12] + 3 * elements[13] + 7 * elements[14] + 1000 * elements[0];
  }
  return `${count} ${moved}`;
}
