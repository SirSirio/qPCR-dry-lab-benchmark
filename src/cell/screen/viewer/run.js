// The run panel in PyLabRobot's 3D viewer: Play, Step and Speed in the top bar, and the list of steps beside the tools. The place and the look
// are those of the older qPCR model (src/twin/static/overlay.js). It only shows what the program says, four times a second, and sends
// what the player presses; see run_panel.py. There is no Stop and no Restart: Ctrl-C in the terminal ends the run.

const ASK_MS = 250;
const SPEEDS = [1, 2, 5, 10, 20, 50, 100, 200];

const CIRCLE = '<circle cx="12" cy="12" r="8" fill="none" stroke="currentColor" stroke-width="2"/>';
const mark = (path) => `<path d="${path}" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>`;
const STATUS = {
  waiting: ["Waiting", CIRCLE],
  running: ["Running", `${CIRCLE}<path d="M10 8.5v7l5.5-3.5z" fill="currentColor"/>`],
  done: ["Done", `<circle cx="12" cy="12" r="9" fill="currentColor"/>${mark("M8 12.5l3 3 5-6")}`],
  warning: ["Done, with a remark", `<path d="M12 3l10 18H2z" fill="currentColor"/>${mark("M12 10v5M12 17.5v.5")}`],
  failed: ["Failed", `<circle cx="12" cy="12" r="9" fill="currentColor"/>${mark("M9 9l6 6M15 9l-6 6")}`],
  stopped: ["Stopped", '<circle cx="12" cy="12" r="8" fill="none" stroke="currentColor" stroke-width="2"/><path d="M8.5 8.5h7v7h-7z" fill="currentColor"/>'],
  not_run: ["Not run", '<circle cx="12" cy="12" r="8" fill="none" stroke="currentColor" stroke-width="2" stroke-dasharray="3 3"/>'],
};
const STATE = { waiting: "Ready", running: "Running", stepping: "One step", paused: "Paused", finished: "Finished", failed: "Failed", gone: "The program has ended" };
const ICON_PLAY = "M7 4.5v15l12-7.5z";
const ICON_PAUSE = "M7 5h3.5v14H7zM13.5 5H17v14h-3.5z";

const ESCAPED = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
const esc = (text) => String(text).replace(/[&<>"']/g, (sign) => ESCAPED[sign]);
const two = (number) => String(Math.floor(number)).padStart(2, "0");
const clock = (t) => `${Math.floor(t / 3600)}:${two((t / 60) % 60)}:${two(t % 60)}`;

function made(html) {
  const template = document.createElement("template");
  template.innerHTML = html.trim();
  return template.content.firstElementChild;
}

// ---- the pieces, and their places in the page

const bar = made(`
  <div id="lab-run" role="group" aria-label="Run the experiment">
    <button id="lab-play" class="lab-btn lab-btn-primary" type="button" aria-keyshortcuts="Space" title="Space">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="${ICON_PLAY}"/></svg><span>Play</span></button>
    <button id="lab-step" class="lab-btn" type="button" aria-keyshortcuts="ArrowRight" title="Do one step, then stop (right arrow)">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 4.5v15l10-7.5z"/><rect x="16.5" y="4.5" width="2.5" height="15" rx=".5"/></svg><span>Step</span></button>
    <label class="lab-speed"><span>Speed</span> <select id="lab-speed" aria-label="Speed, times real time">${SPEEDS.map((v) => `<option value="${v}">${v}\u00d7</option>`).join("")}</select></label>
    <span class="lab-readout lab-current"><span class="lab-readout-label" id="lab-current-label">Step</span><span id="lab-current" class="lab-readout-value"></span></span>
    <span class="lab-readout"><span class="lab-readout-label">Lab time</span><span id="lab-time" class="lab-readout-value lab-mono">0:00:00</span></span>
    <span id="lab-state" class="lab-pill"><span class="lab-dot" aria-hidden="true"></span><span></span></span>
  </div>`);
const railButton = made(`
  <button class="toolbar-btn active" id="lab-workflow-btn" type="button" title="Workflow" aria-label="Workflow" aria-pressed="true" aria-controls="lab-workflow">
    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1.2"/><circle cx="4.5" cy="12" r="1.2"/><circle cx="4.5" cy="18" r="1.2"/></svg>
  </button>`);
const panel = made(`
  <aside id="lab-workflow" aria-labelledby="lab-workflow-title">
    <div class="lab-head"><h2 id="lab-workflow-title">Workflow</h2><span id="lab-progress" class="lab-sub lab-mono"></span></div>
    <p id="lab-note" class="lab-note" hidden></p>
    <ol id="lab-steps" class="lab-steps"></ol>
    <section id="lab-details" class="lab-details" aria-live="polite" hidden></section>
    <p class="lab-hint"><kbd>Space</kbd> play/pause \u00b7 <kbd>\u2192</kbd> one step<br>Going back is not possible. Ctrl-C in the terminal ends the run.</p>
  </aside>`);
const announcer = made('<div class="lab-sr-only" role="status" aria-live="polite"></div>');
document.body.classList.add("lab-panel", "lab-list-open");
document.getElementById("navbar-device-tools").after(bar);
document.getElementById("toolbar-left").append(railButton);
document.getElementById("toolbar-left").after(panel);
document.body.append(announcer);

const $ = (id) => document.getElementById(id);
const play = $("lab-play");
const step = $("lab-step");
const speed = $("lab-speed");
const list = $("lab-steps");
const details = $("lab-details");

// ---- what the program said last

let run = null;
let shown = ""; // the list as it is drawn
let selected = null; // the id of a step
let current = -1; // the place of the step that runs, or comes next, or was the last one

function place() {
  const steps = run.steps;
  const running = steps.findIndex((s) => s.status === "running" && !s.blocked);
  if (running >= 0) return [running, "Step"];
  const next = steps.findIndex((s) => s.next);
  if (next >= 0) return [next, "Next: step"];
  const begun = steps.map((s) => s.begin !== null).lastIndexOf(true);
  if (run.run === "waiting" || begun < 0) return [-1, "Step"];
  return [begun, "Step"];
}

function drawBar() {
  const going = run.run === "running" || run.run === "stepping";
  const live = going || run.run === "waiting" || run.run === "paused";
  play.lastElementChild.textContent = going ? "Pause" : "Play";
  play.querySelector("path").setAttribute("d", going ? ICON_PAUSE : ICON_PLAY);
  play.disabled = speed.disabled = !live;
  step.disabled = !live || run.run === "stepping";
  if (![...speed.options].some((option) => Number(option.value) === run.speed)) speed.add(new Option(`${run.speed}\u00d7`, run.speed));
  if (document.activeElement !== speed) speed.value = run.speed;
  const [at, word] = place();
  const now = run.steps[at];
  const others = run.steps.filter((s) => s.status === "running").length - 1;
  $("lab-current-label").textContent = now ? `${word} ${at + 1} of ${run.steps.length}${others > 0 ? ` (and ${others} more)` : ""}` : "Step";
  $("lab-current").textContent = $("lab-current").title = now ? now.text : "Not started";
  $("lab-time").textContent = clock(run.time ?? 0);
  $("lab-state").dataset.state = run.run;
  $("lab-state").lastElementChild.textContent = STATE[run.run] ?? run.run;
  if (at !== current) {
    current = at;
    if (now) announcer.textContent = `${word} ${at + 1}: ${now.text}`;
    return true;
  }
  return false;
}

function drawList(moved) {
  const steps = run.steps;
  const focus = list.contains(document.activeElement) ? document.activeElement.dataset.id : null;
  list.innerHTML = steps
    .map((s, k) => {
      const [word, icon] = STATUS[s.status];
      const text = s.blocked ? "Waits for its turn" : s.next ? "Comes next" : word;
      return `<li><button class="lab-step" type="button" data-id="${s.id}" aria-expanded="${s.id === selected}"${k === current ? ' aria-current="step"' : ""}>
        <span class="lab-num">${k + 1}</span><span class="lab-label">${esc(s.text)}</span>
        <span class="lab-status" data-status="${s.status}"><svg viewBox="0 0 24 24" aria-hidden="true">${icon}</svg>${text}</span></button></li>`;
    })
    .join("");
  const over = steps.filter((s) => s.status === "done" || s.status === "warning").length;
  $("lab-progress").textContent = `${over} of ${steps.length} done`;
  $("lab-note").hidden = !run.note;
  $("lab-note").textContent = run.note;
  if (focus) list.querySelector(`[data-id="${focus}"]`)?.focus({ preventScroll: true });
  if (moved) list.querySelector("[aria-current]")?.scrollIntoView({ block: "nearest" });
  drawDetails();
}

function drawDetails() {
  const at = run.steps.findIndex((s) => s.id === selected);
  const s = run.steps[at];
  details.hidden = !s;
  if (!s) return;
  const facts = [["In the file", s.call]];
  if (s.begin !== null) facts.push(["Began at", clock(s.begin)]);
  if (s.end !== null) facts.push(["Ended at", clock(s.end)]);
  if (!s.planned && !run.note) facts.push(["Rehearsal", "did not have this step"]);
  details.innerHTML = `<h3>Step ${at + 1}: ${esc(s.text)}</h3><dl>${facts.map(([name, value]) => `<dt>${name}</dt><dd>${esc(value)}</dd>`).join("")}</dl>${s.problems.map((text) => `<p class="lab-problem">${esc(text)}</p>`).join("")}`;
  if (s.status === "waiting" && !s.next && !["finished", "failed", "gone"].includes(run.run)) {
    const button = made('<button class="lab-btn" type="button">Run to here</button>');
    button.title = "Stop before this step begins";
    button.addEventListener("click", () => send({ type: "run_to", step: s.id }));
    details.append(button);
  }
}

function draw(now) {
  run = now;
  const moved = drawBar();
  const text = JSON.stringify([run.steps, run.note, run.run, current, selected]);
  if (text === shown) return;
  shown = text;
  drawList(moved);
}

// ---- asking and sending

let asking = Promise.resolve();
const ask = () => {
  asking = asking.then(async () => draw(await (await fetch("/run/state.json")).json()));
  return asking;
};

async function send(order) {
  const answer = await fetch("/run/order", { method: "POST", body: JSON.stringify(order) });
  const { problem } = await answer.json();
  if (problem) announcer.textContent = problem;
  await ask();
}

const togglePlay = () => send({ type: run.run === "waiting" ? "start" : run.run === "paused" ? "resume" : "pause" });
play.addEventListener("click", togglePlay);
step.addEventListener("click", () => send({ type: "step" }));
speed.addEventListener("change", () => send({ type: "speed", value: Number(speed.value) }));

function openList(open) {
  panel.hidden = !open;
  document.body.classList.toggle("lab-list-open", open);
  railButton.setAttribute("aria-pressed", String(open));
  railButton.classList.toggle("active", open);
}
railButton.addEventListener("click", () => openList(panel.hidden));
list.addEventListener("click", (event) => {
  const button = event.target.closest(".lab-step");
  if (!button) return;
  const id = Number(button.dataset.id);
  selected = selected === id ? null : id;
  draw(run);
});

// The collision report has a button for this.
window.showStep = (id) => {
  openList(true);
  selected = id;
  draw(run);
  const button = list.querySelector(`[data-id="${id}"]`);
  button?.scrollIntoView({ block: "center" });
  button?.focus({ preventScroll: true });
};

document.addEventListener("keydown", (event) => {
  const tag = event.target.tagName?.toLowerCase();
  if (["input", "select", "textarea"].includes(tag) || event.altKey || event.ctrlKey || event.metaKey) return;
  if (event.target.closest?.("#sidepanel")) return; // PyLabRobot's tree has its own arrow keys
  if (event.key === " " && tag !== "button" && !play.disabled) togglePlay(); // a button in focus is pressed by the browser
  else if (event.key === "ArrowRight" && !step.disabled) send({ type: "step" });
  else return;
  event.preventDefault();
});

for (;;) {
  try {
    await ask();
  } catch {
    asking = Promise.resolve();
    if (run) draw({ ...run, run: "gone" }); // the page keeps its last picture
  }
  await new Promise((done) => setTimeout(done, ASK_MS));
}
