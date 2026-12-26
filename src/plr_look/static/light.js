// Light like in a photo studio: a bright room to be reflected, one lamp that throws soft shadows, and a weak lamp at the camera.
// The viewer's own lights all ride on the camera and add up to more than white, so white machines lose their edges.

import * as THREE from "three";

import * as drawn from "/drawn.js";
import { view, renderer } from "/renderer.js";
import { invalidate, qualityNow } from "/frame.js";
import { sizeOf, world } from "/world.js";

const EXPOSURE = 1.0;
const SURROUNDINGS = 0.38; // the light from all sides
const SURROUNDINGS_MISSING = 1.7; // the viewer's lowest quality has no surroundings: this much light from the sky instead
const LAMP = 1.95;
const LAMP_FROM = new THREE.Vector3(-0.75, -0.5, 1.35); // over the left shoulder of somebody who stands in front of the room
const FROM_BEHIND = 0.6; // for the sides that the lamp does not reach
const BEHIND = new THREE.Vector3(0.7, 1, 0.45);
const AT_CAMERA = 0.5;
const SHADOW_PIXELS = 2048;
const SHADOW_EVERY_MS = 90; // while something moves
const SMALL = 45; // mm: a smaller part throws no shadow of its own, nobody would see it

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
  add(box, 0.55, [0, 0, 2], [20, 20, 10]); // the walls
  add(box, 0.42, [0, 0, -2.9], [19.8, 19.8, 0.1]); // the floor throws less back
  add(box, 5, [-2, -2, 6.8], [9, 5, 0.1]); // the large lamp above
  add(box, 3, [5, 4, 6.8], [5, 5, 0.1]);
  add(box, 3.2, [-9.8, -1, 2.5], [0.1, 6, 5]); // a tall one on the left: the bright line on steel and glass
  add(box, 1.8, [3, -9.8, 2], [5, 0.1, 5]);
  add(box, 1.5, [9.8, 3, 2], [0.1, 4, 5]);
  return room;
}

export function makeLight() {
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

  let sky = null;
  let first = true;
  view.traverse((light) => {
    if (light.isHemisphereLight) sky = light;
    if (light.isDirectionalLight) {
      light.intensity = first ? AT_CAMERA : 0;
      first = false;
    }
  });

  const lamp = new THREE.DirectionalLight(0xfffdf8, LAMP);
  lamp.castShadow = true;
  lamp.shadow.mapSize.set(SHADOW_PIXELS, SHADOW_PIXELS);
  lamp.shadow.radius = 3;
  lamp.shadow.autoUpdate = false; // only when something has moved: turning the view then costs nothing
  // Not a second lamp: flat lids would mirror it and turn white when one looks against it. This kind of light is never mirrored.
  const second = new THREE.HemisphereLight(0xf4f8ff, 0x000000, FROM_BEHIND);
  second.position.copy(BEHIND); // its "sky" is on this side
  view.add(lamp, lamp.target, second);

  let known = null;
  let state = "";
  let last = 0;
  return () => {
    if (sky) sky.intensity = view.environment ? 0 : SURROUNDINGS_MISSING;
    if (known !== drawn.meshes) {
      known = drawn.meshes;
      reach(lamp);
    }
    const wanted = qualityNow() === 0;
    if (lamp.castShadow !== wanted) lamp.castShadow = wanted;
    if (!wanted) return;
    const now = whereAll();
    if (now === state) return;
    if (performance.now() - last < SHADOW_EVERY_MS) return invalidate(); // in one of the next frames
    state = now;
    last = performance.now();
    lamp.shadow.needsUpdate = true;
    invalidate(); // the new shadows are seen one frame later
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
  const pixel = (2 * ball.radius) / SHADOW_PIXELS; // mm
  lamp.shadow.normalBias = pixel * 1.5;
  lamp.shadow.bias = -0.0004;
}

/** Changes when anything in the picture has moved, came or went. Also says what throws a shadow: everything solid. */
function whereAll() {
  let moved = 0;
  let count = 0;
  const solid = (mesh, scale) => {
    const throws = mesh.visible && isLarge(mesh, scale) && mesh.material.visible && !(mesh.material.transparent && mesh.material.opacity < 0.9);
    if (mesh.castShadow !== throws) mesh.castShadow = throws;
    if (!mesh.receiveShadow) mesh.receiveShadow = true;
    if (throws) count++;
  };
  for (const { mesh, model } of drawn.meshes) {
    solid(mesh, Math.max(...sizeOf(model)));
    if (mesh.castShadow) moved += mesh.instanceMatrix.version;
  }
  for (const { meshes } of drawn.modelMeshes)
    for (const mesh of meshes) {
      solid(mesh, mesh.userData.at[0].getMaxScaleOnAxis());
      moved += mesh.instanceMatrix.version;
    }
  for (const root of drawn.meshRoots) {
    if (root.visible) root.traverse((part) => part.isMesh && solid(part, part.matrixWorld.getMaxScaleOnAxis()));
    const { elements } = root.matrix;
    moved += elements[12] + 3 * elements[13] + 7 * elements[14] + 1000 * elements[0];
  }
  return `${count} ${moved}`;
}

const large = new WeakMap(); // a shape in a file never changes

function isLarge({ geometry }, scale) {
  if (!large.has(geometry)) {
    geometry.boundingSphere ?? geometry.computeBoundingSphere();
    large.set(geometry, geometry.boundingSphere.radius * 2);
  }
  return large.get(geometry) * scale > SMALL;
}
