// Shows collision findings in PyLabRobot's 3D viewer. A collision: the part that moves in red, the thing in its way in orange, both where
// they would meet, and the text of the report. What only came near or touched is marked when somebody asks for it. It uses the page's own scene, see LANDMARKS in viewer.py.

import * as THREE from "three";

const PART = 0xc1121f;
const THING = 0xf77f00;
const ASK_MS = 500;
const LARGE = 400; // mm: a larger thing is not covered by its mark
const PIECE = 120; // mm around the place: what is filled of a large thing
const SMALL_PIECE = 45;
const DOT = 6;
const TINY = 0.3; // so much of these two in a lab in which one looks from near: there a whole tube is 10 mm wide
const AROUND = 350; // mm shown around the place
const AROUND_REMARK = 260;
const REMARK_MS = 12000;
const KIND = { "very close": "Very close here, no contact", touches: "Touched here", "stands in": "In contact here" };

// The page first finds out how it can draw. If we loaded its modules before that, it would draw in the wrong way.
while (!window.plrViewer) await new Promise((done) => setTimeout(done, 100));
const { view, frameBox, setProjection } = await import("/renderer.js");
const { invalidate } = await import("/frame.js");

const marks = new THREE.Group();
view.add(marks);
let shown = "";

const isSmall = (size) => Math.max(...size) <= LARGE;

/** The piece of a box that lies within `reach` mm of a point. */
function near({ middle, size, turn }, at, reach) {
  const up = new THREE.Vector3(0, 0, 1);
  const angle = (turn * Math.PI) / 180;
  const point = new THREE.Vector3(...at).sub(new THREE.Vector3(...middle)).applyAxisAngle(up, -angle); // in the frame of the box
  const [low, high] = [[], []];
  size.forEach((side, k) => {
    const place = THREE.MathUtils.clamp(point.getComponent(k), -side / 2, side / 2);
    low.push(Math.max(-side / 2, place - reach));
    high.push(Math.min(side / 2, place + reach));
  });
  const centre = new THREE.Vector3(...low.map((x, k) => (x + high[k]) / 2)).applyAxisAngle(up, angle).add(new THREE.Vector3(...middle));
  return { middle: centre.toArray(), size: low.map((x, k) => high[k] - x), turn };
}

function mark({ middle, size, turn }, color, opacity) {
  const shape = new THREE.BoxGeometry(...size.map((side) => side + 2)); // a little larger than what it covers
  const look = { color, transparent: true, depthTest: false }; // seen through everything
  const box = new THREE.Group();
  if (opacity) box.add(new THREE.Mesh(shape, new THREE.MeshBasicMaterial({ ...look, opacity })));
  box.add(new THREE.LineSegments(new THREE.EdgesGeometry(shape), new THREE.LineBasicMaterial(look)));
  box.position.set(...middle);
  box.rotation.z = (turn * Math.PI) / 180;
  box.traverse((part) => (part.renderOrder = 1e9));
  marks.add(box);
}

/** A thing of a metre must not vanish under its own mark: then only the piece at the place is filled, and the thing gets an outline. */
function markCollision({ boxes, at }) {
  boxes.forEach((box, k) => {
    const color = k ? THING : PART;
    if (isSmall(box.size)) return mark(box, color, 0.45);
    mark(near(box, at, PIECE), color, 0.45);
    mark(box, color, 0);
  });
}

/** What was no collision: the two small pieces that came near, and a dot between them. */
function markRemark({ boxes, at }) {
  const size = window.plrLook?.near ? TINY : 1;
  boxes.forEach((box, k) => mark(near(box, at, SMALL_PIECE * size), k ? THING : PART, 0.25));
  const dot = new THREE.Mesh(new THREE.SphereGeometry(DOT * size, 20, 14), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, depthTest: false }));
  dot.position.set(...at);
  dot.renderOrder = 1e9 + 1;
  marks.add(dot);
}

function clearMarks() {
  marks.traverse((part) => {
    part.geometry?.dispose();
    part.material?.dispose();
  });
  marks.clear();
  invalidate();
}

function element(name, text, parent, className = "") {
  const made = document.createElement(name);
  made.textContent = text; // never as HTML: names come from the experiment
  made.className = className;
  parent.append(made);
  return made;
}

function lookAt(finding, around) {
  const place = new THREE.Vector3(...finding.at);
  const box = new THREE.Box3(place.clone(), place.clone()).expandByScalar(20);
  setProjection("perspective");
  const from = new THREE.Vector3(1, -0.35, 0.7);
  const shown = box.clone().expandByScalar(around);
  window.plrLook?.stopFollowing();
  if (window.plrLook?.near) return window.plrLook.stand(new THREE.Vector3(...window.plrLook.near).add(place), place, true); // a lab with small things: no cut
  const free = window.plrLook?.seen(box, from, shown) ?? from; // src/plr_look, if it is there: machines are solid, and would hide the place
  // What stands before the place goes out of the whole picture, but not the arm and the thing themselves.
  window.plrLook?.openFor({ middle: () => place, radius: around * 4, keep: around * 0.8 });
  frameBox(shown, free);
  invalidate();
}

let findings = [];
let leaving = 0;

/** "Look at it" of a remark: the camera goes there, the place is marked for a while, and then the picture is as before. */
function lookAtRemark(finding) {
  leaveRemark();
  markRemark(finding);
  lookAt(finding, AROUND_REMARK);
  const line = element("p", `${KIND[finding.kind]}: ${finding.part} \u2013 ${finding.thing}`, document.getElementById("viewport").parentElement);
  line.id = "collisions-remark";
  leaving = setTimeout(leaveRemark, REMARK_MS);
}

function leaveRemark() {
  clearTimeout(leaving);
  const line = document.getElementById("collisions-remark");
  if (!line) return;
  line.remove();
  clearMarks();
}

/** For a list of steps beside the picture: the finding that this text of a step is about. */
const find = (text) => findings.find((one) => one.kind !== "collision" && (one.text.startsWith(text) || (text.includes(one.part) && text.includes(one.thing))));
window.plrCollisions = { has: (text) => !!find(text), lookAt: (text) => find(text) && lookAtRemark(find(text)) };

/** Only a collision opens a window and marks the picture. What only came near is a remark at its step, or, without a list of steps, a line. */
function show() {
  const collisions = findings.filter(({ kind }) => kind === "collision");
  const listed = collisions.length ? collisions : window.showStep ? [] : findings;
  document.getElementById("collisions")?.remove();
  if (collisions.length) {
    leaveRemark();
    clearMarks();
  }
  if (!listed.length) return;
  const panel = element("section", "", document.getElementById("viewport").parentElement);
  panel.id = "collisions";
  panel.setAttribute("role", "status");
  panel.classList.toggle("close-only", !collisions.length);
  element("h2", collisions.length ? `Collision: the ${collisions[0].mover ?? "arm"} has stopped` : "Remarks: no collision", panel);
  for (const finding of listed) {
    element("p", finding.text, panel);
    if (finding.numbers?.length) {
      const more = element("details", "", panel);
      element("summary", "Numbers", more);
      for (const line of finding.numbers) element("p", line, more);
    }
    if (collisions.length) {
      markCollision(finding);
      const legend = element("p", "", panel, "legend");
      [`${finding.part}, where it would meet it`, finding.thing].forEach((text, k) => {
        element("i", "", legend, "dot").style.background = `#${(k ? THING : PART).toString(16)}`;
        element("span", text, legend);
      });
    }
    element("button", "Look at it", panel).addEventListener("click", () => (collisions.length ? lookAt(finding, AROUND) : lookAtRemark(finding)));
    if (finding.step !== null && window.showStep)
      element("button", "Show its step", panel).addEventListener("click", () => window.showStep(finding.step));
  }
  if (collisions.length && window.plrLook?.near) lookAt(collisions[0], AROUND);
  element("button", "Hide", panel).addEventListener("click", () => {
    panel.remove();
    if (collisions.length) clearMarks();
  });
}

for (;;) {
  try {
    const text = await (await fetch("/collisions/findings.json")).text();
    if (text !== shown) {
      shown = text;
      findings = JSON.parse(text);
      show();
    }
  } catch {
    // The program has ended. The page keeps its last picture.
  }
  await new Promise((done) => setTimeout(done, ASK_MS));
}
