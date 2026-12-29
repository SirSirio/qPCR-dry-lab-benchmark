// The box and the name of what is under the mouse, on the page with one robot. PyLabRobot writes them when the mouse moves, and leaves them there when the picture goes on
// under a mouse that rests: yellow lines across the wells, and the name of a carrier over the waste. Here they belong to the mouse. As soon as the camera moves, a view is
// chosen, or the thing itself moves away, both go, and only the mouse brings them back.
// The box is a thin pale line, hidden where the thing or something before it hides it. What is larger than the picture gets only its name: its box would be lines across all.

import * as THREE from "three";

import { boxMatrix } from "/drawn.js";
import { invalidate } from "/frame.js";
import { hoverBox } from "/panel.js";
import * as renderer from "/renderer.js";
import { modelOf, sizeOf, world } from "/world.js";
import { describe } from "./about.js";
import { freeArea } from "./free_area.js";
import { isTravelling } from "./travel.js";

const PALE = 0x9db8d6;
const FAINT = 0.7;
const AIR = 0.8; // mm between the thing and its box: at the same place the two would flicker
const HARDLY = 0.01; // mm that count as standing still

const readout = document.getElementById("hover-readout");
const corner = new THREE.Vector3();
const eye = new THREE.Vector3();
const turned = new THREE.Quaternion();
const place = new THREE.Matrix4();
let open = 0; // how wide the camera sees
let under = null; // what is under the mouse, in the scene `scene`; null: nothing, or a measure of PyLabRobot's other tool
let scene = null;
let written = ""; // our text, to know a new one of PyLabRobot from it
let given = null; // a button of a view was pressed

const isShown = () => readout.style.display === "block" || hoverBox.visible;

/** PyLabRobot itself takes all of it away when the mouse leaves the picture, also the mark in its tree. */
function takeAway() {
  under = null;
  written = "";
  if (isShown()) renderer.renderer.domElement.dispatchEvent(new PointerEvent("pointerleave"));
}

function cameraMoved() {
  const { camera } = renderer;
  const now = camera.zoom * (camera.fov ?? 1);
  const moved = eye.distanceTo(camera.position) > HARDLY || Math.abs(turned.dot(camera.quaternion)) < 1 - 1e-9 || now !== open;
  eye.copy(camera.position);
  turned.copy(camera.quaternion);
  open = now;
  return moved;
}

/** Whether all of its box is in the part of the picture that one sees. */
function isInside(index) {
  const { camera, viewportEl } = renderer;
  const { clientWidth: wide, clientHeight: high } = viewportEl;
  const { left, right, top, bottom } = freeArea();
  const size = sizeOf(modelOf(index));
  camera.updateMatrixWorld();
  for (let k = 0; k < 8; k++) {
    corner.set(...size.map((side, axis) => (k & (1 << axis) ? side : 0))).applyMatrix4(world.matrices[index]).project(camera);
    if (corner.z > 1) return false; // behind the camera
    const [x, y] = [((corner.x + 1) / 2) * wide, ((1 - corner.y) / 2) * high];
    if (x < left || x > right || y < top || y > bottom) return false;
  }
  return true;
}

/** PyLabRobot has just answered the mouse. */
function answer() {
  under = world.indexOfName.get(readout.textContent.split("\n")[0]) ?? null;
  if (under === null) return void (written = readout.textContent);
  if (modelOf(under).category === "facility") return takeAway(); // the room is everywhere: there is nothing under the mouse
  const it = describe(under);
  readout.replaceChildren(
    ...[it.title, it.kind.split(/[:.,]/)[0], it.holds].filter(Boolean).map((line) => {
      const row = document.createElement("div");
      row.textContent = line; // never as HTML: names come from the script
      return row;
    }),
  );
  written = readout.textContent;
  readout.style.left = `${Math.min(parseFloat(readout.style.left) || 0, renderer.viewportEl.clientWidth - readout.offsetWidth)}px`; // our words may be longer than its own
  scene = world;
  place.copy(world.matrices[under]);
  hoverBox.visible = isInside(under);
  if (!hoverBox.visible) return;
  const [x, y, z] = sizeOf(modelOf(under));
  hoverBox.matrix.copy(boxMatrix(world.matrices[under], x + AIR, y + AIR, z + AIR, x / 2, y / 2, z / 2));
  hoverBox.matrixWorldNeedsUpdate = true;
}

const hasMoved = () => scene !== world || world.matrices[under].elements.some((value, k) => Math.abs(value - place.elements[k]) > HARDLY);

/** Returns the part for each frame. It comes last, when the camera and all things stand where they are drawn. */
export function makeHover() {
  hoverBox.material.color.setHex(PALE);
  Object.assign(hoverBox.material, { opacity: FAINT, depthTest: true, needsUpdate: true });
  document.querySelector("main").addEventListener("click", ({ target }) => {
    if (!target.closest("#plr-look-views, #home-button")) return;
    given = true;
    invalidate();
  }, true);
  return () => {
    const goes = cameraMoved() || isTravelling() || given;
    given = null;
    if (!isShown()) return;
    if (goes) return takeAway();
    if (readout.textContent !== written || under === null) answer();
    else if (hasMoved()) takeAway();
  };
}
