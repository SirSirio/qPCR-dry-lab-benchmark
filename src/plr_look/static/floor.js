// A quiet floor that ends in the background, with the viewer's own spacing of lines, so its scale bar still fits to the squares.

import * as THREE from "three";

import { camera, controls, view } from "/renderer.js";
import * as marks from "/marks.js";
import * as drawn from "/drawn.js";

const { color, distance, float, fract, fwidth, max, min, mix, positionWorld, screenUV, smoothstep, uniform } = THREE.TSL;

const ABOVE = 0xc2cbd3;
const BELOW = 0xd6dce1;
const FLOOR = 0x9fa7ac;
const LINES = 0x768087;
const ORIGIN_SIZE = 0.55; // of the viewer's own arrows at the corner of the room

/** `under`: how far the floor lies under the lowest thing, for a robot on a bench. */
export function makeFloor(under = () => 0) {
  view.backgroundNode = mix(color(ABOVE), color(BELOW), smoothstep(0, 0.9, screenUV.y));

  const cell = uniform(1000);
  const middle = uniform(new THREE.Vector2());
  const reach = uniform(10000);
  const at = positionWorld.xy;
  const away = distance(at, middle).div(reach);
  const grid = (spacing, pixels) => {
    const place = at.div(spacing);
    const step = max(fwidth(place), 1e-6);
    const near = fract(place.sub(0.5)).sub(0.5).abs().div(step);
    const line = float(1).sub(min(min(near.x, near.y).div(pixels), 1));
    return line.mul(float(1).sub(smoothstep(0.1, 0.45, max(step.x, step.y)))); // far away the lines would flicker
  };
  const material = new THREE.MeshStandardNodeMaterial({ roughness: 0.95, metalness: 0, transparent: true, depthWrite: false });
  material.colorNode = mix(color(FLOOR), color(LINES), grid(cell, 1.1).mul(0.55));
  material.opacityNode = float(1).sub(smoothstep(0.35, 1, away));
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), material);
  floor.receiveShadow = true;
  floor.renderOrder = -3;
  floor.frustumCulled = false;
  view.add(floor);

  let known = null;
  let state = null;
  return () => {
    if (known !== drawn.meshes) {
      known = drawn.meshes;
      const bottom = drawn.worldBox(0);
      floor.position.z = bottom.min.z - 1 - under();
      floor.userData.room = bottom.getSize(new THREE.Vector3()).length();
    }
    if (state !== marks.floorState) {
      state = marks.floorState;
      if (state) cell.value = state.cell;
      for (const line of view.children) if (line.isLineSegments2 && (line.renderOrder === -2 || line.renderOrder === -1)) line.visible = false;
    }
    const far = Math.max(camera.position.distanceTo(controls.target) * 3, floor.userData.room * 1.2);
    middle.value.set(controls.target.x, controls.target.y);
    reach.value = far;
    floor.position.x = controls.target.x;
    floor.position.y = controls.target.y;
    floor.scale.set(far, far, 1);
    softenOrigin(view);
  };
}

/** The arrows at the corner of the room stay, but smaller. The viewer sets their size before each frame, and makes new ones for a new scene. */
let arrows = null;
function softenOrigin(view) {
  if (arrows?.parent !== view) arrows = view.children.find((group) => group.isGroup && group.children.some((part) => part.geometry?.type === "RingGeometry"));
  arrows?.scale.multiplyScalar(ORIGIN_SIZE);
}
