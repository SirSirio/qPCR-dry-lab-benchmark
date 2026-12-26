// A better look at the lab in PyLabRobot's 3D viewer: the arm glides, and the page begins with the whole room, seen from above the
// front wall. What a click selects is changed in run_panel.py.

import * as THREE from "three";

// The machines stand in the first 4 m of the room. Behind them is only floor.
const MACHINES = [new THREE.Vector3(0, 0, 0), new THREE.Vector3(3950, 2290, 2050)];
const FROM = new THREE.Vector3(-0.35, -1, 0.95);

while (!window.plrViewer?.resources().length) await new Promise((done) => setTimeout(done, 100));
const { frameBox, setProjection } = await import("/renderer.js");
const { invalidate } = await import("/frame.js");
const { setGlideSeconds } = await import("/live.js");

setGlideSeconds(0.06); // the program sends about 20 positions a second; the page draws the way between two of them

function wholeRoom() {
  setProjection("perspective");
  frameBox(new THREE.Box3(...MACHINES), FROM);
  invalidate();
}
wholeRoom();

// PyLabRobot opens a picture of the arm's gripper over the room. It stays one click away, in the top bar.
if (document.querySelector("main .dt-panel")) document.querySelector("#navbar-device-tools button.active")?.click();
