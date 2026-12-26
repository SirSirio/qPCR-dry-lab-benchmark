// Shows collision findings in PyLabRobot's 3D viewer: the part that moves in red, the thing in its way in orange, both where
// they would meet, and the text of the report. It uses the page's own scene, see LANDMARKS in viewer.py.

import * as THREE from "three";

const PART = 0xc1121f;
const THING = 0xf77f00;
const ASK_MS = 500;
const AROUND = 350; // mm shown around the two things

// The page first finds out how it can draw. If we loaded its modules before that, it would draw in the wrong way.
while (!window.plrViewer) await new Promise((done) => setTimeout(done, 100));
const { view, frameBox, setProjection } = await import("/renderer.js");
const { invalidate } = await import("/frame.js");

const marks = new THREE.Group();
view.add(marks);
let shown = "";

function mark({ middle, size, turn }, color) {
  const shape = new THREE.BoxGeometry(...size.map((side) => side + 2)); // a little larger than what it covers
  const look = { color, transparent: true, depthTest: false }; // seen through everything
  const box = new THREE.Mesh(shape, new THREE.MeshBasicMaterial({ ...look, opacity: 0.45 }));
  box.add(new THREE.LineSegments(new THREE.EdgesGeometry(shape), new THREE.LineBasicMaterial(look)));
  box.position.set(...middle);
  box.rotation.z = (turn * Math.PI) / 180;
  box.traverse((part) => {
    part.renderOrder = 1e9;
  });
  marks.add(box);
}

function element(name, text, parent, className = "") {
  const made = document.createElement(name);
  made.textContent = text; // never as HTML: names come from the experiment
  made.className = className;
  parent.append(made);
  return made;
}

function lookAt(finding) {
  const box = new THREE.Box3().setFromPoints(finding.boxes.map(({ middle }) => new THREE.Vector3(...middle)));
  setProjection("perspective");
  const from = new THREE.Vector3(0.5, -1, 0.7);
  const shown = box.clone().expandByScalar(AROUND);
  const free = window.plrLook?.seen(box, from, shown) ?? from; // src/plr_look, if it is there: machines are solid, and would hide the place
  frameBox(shown, free);
  invalidate();
}

function show(findings) {
  for (const box of [...marks.children]) {
    box.traverse((part) => {
      part.geometry.dispose();
      part.material.dispose();
    });
    marks.remove(box);
  }
  document.getElementById("collisions")?.remove();
  invalidate();
  if (!findings.length) return;

  const collisions = findings.filter(({ kind }) => kind === "collision");
  const listed = collisions.length ? collisions : findings;
  const panel = element("section", "", document.getElementById("viewport").parentElement);
  panel.id = "collisions";
  panel.setAttribute("role", "status");
  panel.classList.toggle("close-only", !collisions.length);
  const contact = findings.some(({ kind }) => kind !== "very close");
  element("h2", collisions.length ? "Collision: the arm has stopped" : contact ? "Contact" : "Very close, but no contact", panel);
  for (const finding of listed) {
    element("p", finding.text, panel);
    const legend = element("p", "", panel, "legend");
    finding.boxes.forEach((box, k) => {
      const color = k ? THING : PART;
      mark(box, color);
      element("i", "", legend, "dot").style.background = `#${color.toString(16)}`;
      element("span", k ? finding.thing : `${finding.part}, ${finding.kind === "collision" ? "where it would meet it" : "where it is nearest"}`, legend);
    });
    element("button", "Look at it", panel).addEventListener("click", () => lookAt(finding));
    if (finding.step !== null && window.showStep)
      element("button", "Show its step", panel).addEventListener("click", () => window.showStep(finding.step));
  }
  element("button", "Hide", panel).addEventListener("click", () => {
    panel.remove();
    marks.visible = false;
    invalidate();
  });
  marks.visible = true;
}

for (;;) {
  try {
    const text = await (await fetch("/collisions/findings.json")).text();
    if (text !== shown) {
      shown = text;
      show(JSON.parse(text));
    }
  } catch {
    // The program has ended. The page keeps its last picture.
  }
  await new Promise((done) => setTimeout(done, ASK_MS));
}
