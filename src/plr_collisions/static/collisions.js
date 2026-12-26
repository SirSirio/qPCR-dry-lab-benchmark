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
const { setGlideSeconds } = await import("/live.js");
setGlideSeconds(0.06); // the program sends about 20 positions a second; the page draws the way between two of them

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
  frameBox(box.expandByScalar(AROUND), new THREE.Vector3(0.5, -1, 0.7));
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
  element("h2", collisions.length ? "Collision: the arm has stopped" : "Very close, but no contact", panel);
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
  }
  element("button", "Hide", panel).addEventListener("click", () => {
    panel.remove();
    marks.visible = false;
    invalidate();
  });
  marks.visible = true;
}

// ---- play, pause and speed, in the middle of PyLabRobot's top bar

const SPEEDS = [1, 2, 5, 10, 20, 50, 100, 200];
const send = (order) => fetch("/collisions/order", { method: "POST", body: JSON.stringify(order) });
let run = null; // the last state that the program told us

const bar = document.createElement("div");
bar.id = "lab-run";
bar.hidden = true;
const play = element("button", "Play", bar, "play");
const speed = element("select", "", bar);
speed.setAttribute("aria-label", "Speed");
for (const value of SPEEDS) element("option", `${value}x`, speed).value = value;
const doing = element("span", "", bar);
document.getElementById("viewport").parentElement.append(bar);
play.addEventListener("click", async () => {
  await send({ type: run.run === "waiting" ? "start" : run.paused ? "resume" : "pause" });
  await ask();
});
speed.addEventListener("change", () => send({ type: "speed", value: Number(speed.value) }));

function showRun(state) {
  run = state;
  bar.hidden = !state;
  if (!state) return;
  const over = !["waiting", "running"].includes(state.run);
  play.textContent = state.run === "waiting" ? "\u25B6 Play" : state.paused ? "\u25B6 Go on" : "\u275A\u275A Pause";
  play.disabled = speed.disabled = over;
  if (![...speed.options].some((option) => Number(option.value) === state.speed)) element("option", `${state.speed}x`, speed).value = state.speed;
  if (document.activeElement !== speed) speed.value = state.speed;
  const minutes = Math.floor(state.time / 60);
  doing.textContent = over ? `Finished (${state.run})` : `${minutes} min ${String(Math.floor(state.time % 60)).padStart(2, "0")} s in the lab`;
}

async function ask() {
  showRun(await (await fetch("/collisions/run.json")).json());
}

// TEMPORARY, for the owner's look at the centrifuge: the camera starts in front of it.
setTimeout(() => {
  setProjection("perspective");
  frameBox(new THREE.Box3(new THREE.Vector3(1080, 300, 380), new THREE.Vector3(1540, 760, 830)), new THREE.Vector3(0.75, 0.8, 1.15));
  invalidate();
}, 2500);

for (;;) {
  try {
    const text = await (await fetch("/collisions/findings.json")).text();
    if (text !== shown) {
      shown = text;
      show(JSON.parse(text));
    }
    await ask();
  } catch {
    // The program has ended. The page keeps its last picture.
  }
  await new Promise((done) => setTimeout(done, ASK_MS));
}
