// The run panel in PyLabRobot's 3D viewer: Play, Step and Speed in the top bar, and the list of steps beside the tools. The place and the look
// are those of the older qPCR model (src/twin/static/overlay.js). It only shows what the program says, four times a second, and sends
// what the player presses; see run_panel.py. There is no Stop: Ctrl-C in the terminal ends the run.

import "./info.js";

const ASK_MS = 250;
const SPEEDS = ["auto", 1, 2, 5, 10, 20, 50, 100, 200];
const speedName = (value) => (value === "auto" ? "Auto" : `${value}\u00d7`);
const AUTO_TITLE = "Auto: slowly while something moves, and quickly through long waits. A number: always so many times real time, as far as this computer can follow.";
const REAL_MS = 1500; // the real speed is a mean over so long

const CIRCLE = '<circle cx="12" cy="12" r="8" fill="none" stroke="currentColor" stroke-width="2"/>';
const mark = (path) => `<path d="${path}" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>`;
const TRIANGLE = `<path d="M12 3l10 18H2z" fill="currentColor"/>${mark("M12 10v5M12 17.5v.5")}`;
const STATUS = {
  waiting: ["Waiting", CIRCLE],
  running: ["Running", `${CIRCLE}<path d="M10 8.5v7l5.5-3.5z" fill="currentColor"/>`],
  done: ["Done", `<circle cx="12" cy="12" r="9" fill="currentColor"/>${mark("M8 12.5l3 3 5-6")}`],
  warning: ["", TRIANGLE], // its word is one of WORDS
  failed: ["Failed", `<circle cx="12" cy="12" r="9" fill="currentColor"/>${mark("M9 9l6 6M15 9l-6 6")}`],
  stopped: ["Stopped", '<circle cx="12" cy="12" r="8" fill="none" stroke="currentColor" stroke-width="2"/><path d="M8.5 8.5h7v7h-7z" fill="currentColor"/>'],
  not_run: ["Not run", '<circle cx="12" cy="12" r="8" fill="none" stroke="currentColor" stroke-width="2" stroke-dasharray="3 3"/>'],
};
const STATE = {
  waiting: "Ready",
  running: "Running",
  stepping: "One step",
  paused: "Paused",
  finished: "Finished",
  failed: "Failed",
  silent: "No answer",
  gone: "Program ended",
  again: "Starting again",
};
const OVER = ["finished", "failed"];
// The sentences of this lab. Another lab that uses this panel sends its own ones, see `words` in run_panel.py.
const WORDS = {
  silent: "The program does not answer just now. It is busy with something in your file. Is there a time.sleep? It stops the whole lab: write await lab.sleep(...) instead.",
  real_title: "So fast lab time really runs just now. The arm's program needs time for every move, so above about 5 times it cannot follow.",
  time_title: "Lab time counts from the moment when the machines are switched on. They need some seconds until your experiment can begin.",
  list_title: "Your file was tried out once, without the machines, to make this list.",
  time_label: "Lab time",
  hint_end: "Going back is not possible. Ctrl-C in the terminal ends the run.",
  hint_over: "Going back is not possible. Ctrl-C in the terminal ends the run.",
  gone: "This run is over, and its program has ended.",
  hint: "Click a machine: what it is, and what it does now.",
  trouble: "Will fail, see below",
  warning: "Done, with a remark",
  home: "New run",
  home_done: "New run", // after its end
  leave_title: "Stop this run?",
  leave_text: "The robot stops where it is, and this run cannot go on later.",
  leave_early: "The robot stops, and this run cannot go on later.", // before the first real step
  leave_no: "No, go on",
  leave_yes: "Stop this run",
  light: "Done, light touch", // a step with `notes`: something that is worth a look, and no warning
};
const say = (key) => run?.words?.[key] ?? WORDS[key];
const STARTS_AGAIN = "The lab starts once more. This page shows it as soon as it stands.";
const START_MS = 90000; // so long we wait for it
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
    <label class="lab-speed" title="${AUTO_TITLE}"><span>Speed</span> <select id="lab-speed" aria-label="Speed, times real time">${SPEEDS.map((v) => `<option value="${v}">${speedName(v)}</option>`).join("")}</select></label>
    <span id="lab-real" class="lab-real lab-mono" ></span>
    <span class="lab-readout lab-current"><span class="lab-readout-label" id="lab-current-label">Step</span><span id="lab-current" class="lab-readout-value"></span><span id="lab-doing" class="lab-doing" hidden></span></span>
    <span class="lab-readout"><span class="lab-readout-label" id="lab-time-label"></span><span id="lab-time" class="lab-readout-value lab-mono">0:00:00</span></span>
    <span id="lab-state" class="lab-pill"><span class="lab-dot" aria-hidden="true"></span><span></span></span>
    <button id="lab-home" class="lab-btn" type="button" hidden></button>
  </div>`);
// Where a run is prepared on a page of its own, one goes back there from here (`home` in the state). While a run goes on, this asks first.
const leaving = made(`
  <dialog id="lab-leave" aria-labelledby="lab-leave-title">
    <h2 id="lab-leave-title"></h2><p></p>
    <form method="dialog"><button class="lab-btn" value="stay" autofocus></button><button class="lab-btn lab-btn-primary" value="leave"></button></form>
  </dialog>`);
const railButton = made(`
  <button class="toolbar-btn active" id="lab-workflow-btn" type="button" title="Workflow" aria-label="Workflow" aria-pressed="true" aria-controls="lab-workflow">
    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1.2"/><circle cx="4.5" cy="12" r="1.2"/><circle cx="4.5" cy="18" r="1.2"/></svg>
  </button>`);
const panel = made(`
  <aside id="lab-workflow" aria-labelledby="lab-workflow-title">
    <div class="lab-head"><h2 id="lab-workflow-title">Workflow</h2><span id="lab-progress" class="lab-sub lab-mono"></span></div>
    <div id="lab-message" class="lab-message" role="alert" hidden></div>
    <p id="lab-note" class="lab-note" hidden></p>
    <details id="lab-table" class="lab-table" open hidden><summary>What is where now</summary><div></div></details>
    <ol id="lab-steps" class="lab-steps"></ol>
    <p id="lab-tips" class="lab-tips" hidden></p>
    <p class="lab-hint"><span id="lab-hint-keys"><kbd>Space</kbd> play/pause \u00b7 <kbd>\u2192</kbd> one step<br></span><span id="lab-hint-click"></span><br><span id="lab-hint-end"></span></p>
  </aside>`);
const announcer = made('<div class="lab-sr-only" role="status" aria-live="polite"></div>');
document.body.classList.add("lab-panel", "lab-list-open");
document.getElementById("navbar-device-tools").after(bar);
document.getElementById("toolbar-left").append(railButton);
document.getElementById("toolbar-left").after(panel);
document.body.append(announcer, leaving);

const $ = (id) => document.getElementById(id);
const play = $("lab-play");
const step = $("lab-step");
const speed = $("lab-speed");
const list = $("lab-steps");
const message = $("lab-message");

// ---- what the program said last

let run = null;
let shown = ""; // the list as it is drawn
let told = ""; // the message as it is drawn
let selected = null; // the id of a step
const unfolded = new Set(); // the keys of what is open, see `foldable`
let current = -1; // the place of the step that runs, or comes next, or was the last one

// src/plr_look is not ready to draw yet: whoever presses Play now would miss the beginning.
const preparing = () => document.body.classList.contains("plr-preparing");

// Switched off, but still there for the keyboard: a button that vanishes from the Tab order takes the focus with it.
const allow = (button, yes) => button.setAttribute("aria-disabled", String(!yes));
const allowed = (button) => button.getAttribute("aria-disabled") !== "true";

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

// The first step in the list has the number 1, or another one: 0, if it only gets the machine ready (`first` in the state).
const numberOf = (k) => k + (run.first ?? 1);

// Lab time against real time. A jump over a sleep is no speed: then it begins to count again.
let times = [];
function drawRealSpeed(going) {
  const now = { real: performance.now(), lab: run.time ?? 0 };
  const last = times.at(-1);
  if (!going || (last && now.lab - last.lab > (250 * (now.real - last.real + ASK_MS)) / 1000)) times = [];
  times = [...times.filter((t) => now.real - t.real < REAL_MS), now];
  const real = (1000 * (now.lab - times[0].lab)) / (now.real - times[0].real);
  $("lab-real").title = say("real_title");
  const enough = going && now.real - times[0].real > REAL_MS / 2;
  $("lab-real").textContent = enough && (run.speed === "auto" || real < 0.8 * run.speed) ? `${run.speed === "auto" ? "" : "really "}${real < 10 ? real.toFixed(1) : Math.round(real)}\u00d7` : "";
}

function drawBar() {
  const going = run.run === "running" || run.run === "stepping";
  const live = going || run.run === "waiting" || run.run === "paused";
  const over = OVER.includes(run.run);
  play.lastElementChild.textContent = going ? "Pause" : over ? "Run again" : "Play";
  play.title = over ? "Start the same command once more, with your file as it is now, on this page" : "Space";
  play.hidden = Boolean(run.home) && !live;
  const home = $("lab-home");
  home.hidden = !run.home;
  home.classList.toggle("lab-btn-primary", !live); // then it is the next thing to do
  const goes = say(run.run === "finished" ? "home_done" : "home");
  if (home.textContent !== goes) home.textContent = goes;
  play.querySelector("path").setAttribute("d", going ? ICON_PAUSE : ICON_PLAY);
  allow(play, (live || over) && !preparing());
  allow(step, live && !preparing() && run.run !== "stepping");
  speed.disabled = !live;
  if (![...speed.options].some((option) => option.value === String(run.speed))) speed.add(new Option(speedName(run.speed), run.speed));
  if (document.activeElement !== speed) speed.value = run.speed;
  drawRealSpeed(going);
  const [at, word] = place();
  const now = run.steps[at];
  const others = run.steps.filter((s) => s.status === "running").length - 1;
  $("lab-current-label").textContent = now ? `${word} ${numberOf(at)} of ${numberOf(run.steps.length - 1)}${others > 0 ? ` (and ${others} more)` : ""}` : "Step";
  $("lab-current").textContent = $("lab-current").title = now ? now.text : going ? "It begins" : "Not started";
  $("lab-doing").hidden = !run.doing;
  $("lab-doing").textContent = $("lab-doing").title = run.doing ?? "";
  $("lab-time").textContent = clock(run.time ?? 0);
  $("lab-time").title = say("time_title");
  $("lab-hint-click").textContent = say("hint");
  $("lab-hint-end").textContent = say(over ? "hint_over" : "hint_end");
  $("lab-hint-keys").hidden = play.hidden; // nothing is left to play
  $("lab-time-label").textContent = say("time_label");
  $("lab-state").dataset.state = run.run;
  const target = going ? run.steps.findIndex((s) => s.target) : -1;
  $("lab-state").lastElementChild.textContent = preparing() ? "Preparing" : target >= 0 ? `To step ${numberOf(target)}` : (STATE[run.run] ?? run.run);
  if (at !== current) {
    current = at;
    if (now) announcer.textContent = `${word} ${numberOf(at)}: ${now.text}`;
    return true;
  }
  return false;
}

// Why the run ended, or stopped somewhere else than it was told. The first line is the sentence, the others help.
function drawMessage() {
  const text = run.run === "silent" ? say("silent") : run.run === "again" ? STARTS_AGAIN : run.run === "gone" ? [run.message, say("gone")].filter(Boolean).join("\n") : run.message;
  if (text === told) return false;
  told = text;
  message.hidden = !text;
  message.classList.toggle("lab-bad", run.run === "failed");
  message.replaceChildren(
    ...text.split("\n").map((line) => {
      const row = document.createElement("p");
      const file = /^\s*File "(.+)", line (\d+)(?:, in \w+)?:?\s*(.*)$/.exec(line);
      row.textContent = file ? `${file[1].split(/[\\/]/).pop()}, line ${file[2]}${file[3] ? `: ${file[3]}` : ""}` : line;
      row.className = file ? "lab-mono" : "";
      return row;
    }),
  );
  return true; // the list below has another height now
}

function statusOf(s) {
  if (s.trouble && s.status === "waiting") return [say("trouble"), TRIANGLE, "warning"];
  const [word, icon] = s.status === "done" && s.notes?.length ? [say("light"), STATUS.done[1]] : STATUS[s.status];
  return [s.target ? "Stops before this step" : s.blocked ? "Waits for its turn" : s.next ? "Comes next" : word || say("warning"), icon, s.target ? "target" : s.status];
}

function drawList(moved) {
  const key = panel.contains(document.activeElement) ? document.activeElement.dataset.key : null;
  list.innerHTML = run.steps
    .map((s, k) => {
      const [word, icon, look] = statusOf(s);
      // Of a step that has not come, only the circle is seen. The word is there for people who cannot see it.
      const quiet = word === "Waiting" ? ' class="lab-sr-only"' : "";
      return `<li${quiet ? ' class="lab-quiet"' : ""}><button class="lab-step" type="button" data-key="step-${s.id}" data-id="${s.id}" aria-expanded="${s.id === selected}"${k === current ? ' aria-current="step"' : ""}>
        <span class="lab-num">${numberOf(k)}</span><span class="lab-label">${esc(s.text)}</span>
        <span class="lab-status" data-status="${look}"><svg viewBox="0 0 24 24" aria-hidden="true">${icon}</svg><span${quiet}>${word}</span></span></button>${s.id === selected ? details(s) : ""}</li>`;
    })
    .join("");
  if (run.ending) list.insertAdjacentHTML("beforeend", `<li class="lab-note">${esc(run.ending)}</li>`);
  const over = run.steps.filter((s, k) => numberOf(k) > 0 && (s.status === "done" || s.status === "warning")).length;
  $("lab-progress").textContent = `${over} of ${numberOf(run.steps.length - 1)} done`;
  $("lab-progress").title = run.note ? "" : say("list_title");
  $("lab-note").hidden = !run.note;
  $("lab-note").textContent = run.note;
  if (key) panel.querySelector(`[data-key="${key}"]`)?.focus({ preventScroll: true });
  if (moved) list.querySelector("[aria-current]")?.scrollIntoView({ block: "nearest" });
}

// A remark about a place in the room: src/plr_collisions knows where that is.
const canLook = (text) => window.plrCollisions?.has(text) ?? false;

/** Something that stays folded until somebody opens it. `key`: so it is known after the list was drawn anew. */
const foldable = (key, title, inside) => `<details class="lab-commands" data-fold="${key}"${unfolded.has(key) ? " open" : ""}><summary>${esc(title)}</summary>${inside}</details>`;

function details(s) {
  const facts = [];
  if (s.line) facts.push([`${s.file.split(/[\\/]/).pop()}, line ${s.line}`, s.source]);
  if (s.call !== s.source.replace(/^await /, "")) facts.push([s.source ? "with its values" : "in the file", s.call]);
  if (s.begin !== null) facts.push(["began at", clock(s.begin)]);
  if (s.end !== null) facts.push(["ended at", clock(s.end)]);
  if (!s.planned && !run.note) facts.push(["note", "this step was not in the list before the run"]);
  const problems = s.problems.map((text) => {
    if (text.startsWith("Collision: ")) text = "The arm stopped before a collision: see the report.";
    if (!canLook(text)) return `<p class="lab-problem">${esc(text)}</p>`;
    return `<p class="lab-remark">${esc(text)}</p><button class="lab-btn" type="button" data-key="look" data-look="${esc(text)}">Look at it</button>`;
  });
  if (s.trouble && s.status === "waiting") problems.push(`<p class="lab-problem">${esc(s.trouble)}</p>`);
  (s.notes ?? []).forEach(({ text, numbers }, k) => {
    const look = canLook(text) ? `<button class="lab-btn" type="button" data-key="look-${k}" data-look="${esc(text)}">Look at it</button>` : "";
    problems.push(`<p class="lab-light">${esc(text)}</p>${look}${foldable(`${s.id}/${k}`, "Numbers", `<ul>${numbers.map((line) => `<li>${esc(line)}</li>`).join("")}</ul>`)}`);
  });
  // Of a lab whose steps consist of many small commands: they stay folded, until somebody opens them.
  const small = s.commands?.length
    ? foldable(`${s.id}`, `${s.commands.length} small command${s.commands.length === 1 ? "" : "s"}`, `<ol>${s.commands
        .map((text, k) => `<li data-status="${k < s.at || s.end !== null ? "done" : k === s.at && s.status === "running" ? "running" : "waiting"}">${esc(text)}</li>`)
        .join("")}</ol>`)
    : "";
  const live = !["finished", "failed", "gone", "again", "silent"].includes(run.run);
  const button = !live || s.status !== "waiting" || s.next ? "" : s.target
    ? '<button class="lab-btn" type="button" data-key="go" data-go="resume">Do not stop here</button>'
    : `<button class="lab-btn" type="button" data-key="go" data-go="${s.id}" title="Stop before this step begins">Run to here</button>`;
  return `<div class="lab-details"><dl>${facts.map(([name, value]) => `<dt>${esc(name)}</dt><dd>${esc(value)}</dd>`).join("")}</dl>${problems.join("")}${small}${button}</div>`;
}

/** For a lab that tells what is where at the end: `table`, rows of thing, count, volume and what. And what is in the tips of a pipette now. */
let tabled = "";
function drawLiquids() {
  $("lab-tips").hidden = !run.tips;
  if ($("lab-tips").textContent !== (run.tips ?? "")) $("lab-tips").textContent = run.tips ?? "";
  const text = JSON.stringify(run.table ?? []);
  if (text === tabled) return;
  tabled = text;
  $("lab-table").hidden = !run.table?.length;
  let group = ""; // "gel 1, left row, lane 1" and "gel 1, left row, lane 2" get one heading: "gel 1, left row"
  const rows = (run.table ?? []).map(({ thing, count, volume, what }) => {
    const [, before, name] = /^(.*?, .*?), (.*)$/.exec(thing) ?? [null, "", thing];
    const heading = before && before !== group ? `<tr><th colspan="3">${esc(before)}</th></tr>` : "";
    group = before;
    return `${heading}<tr><td>${esc(name)}</td><td>${count} \u00d7 ${esc(volume)} \u00b5L</td><td>${esc(what)}</td></tr>`;
  });
  $("lab-table").lastElementChild.innerHTML = `<table>${rows.join("")}</table>`;
}

let wasOver = null; // for whoever wants to show something at the end: only when it ends before our eyes
function tellTheEnd() {
  const over = OVER.includes(run.run);
  if (over && wasOver === false) window.dispatchEvent(new CustomEvent("lab-run-over", { detail: { run: run.run } }));
  wasOver = over;
}

function draw(now) {
  run = now;
  drawLiquids();
  tellTheEnd();
  beginByItself();
  const moved = [drawBar(), drawMessage()].some(Boolean);
  const places = run.steps.flatMap((s) => s.problems.map(canLook));
  const text = JSON.stringify([places, run.steps, run.note, run.ending, run.run, current, selected]);
  if (text === shown) return;
  shown = text;
  drawList(moved);
}

// ---- asking and sending

let asking = Promise.resolve();
let address = ""; // of this run, with its key. Another one: the program was started again
let pressedAgain = -Infinity;
const ask = () => {
  asking = asking.then(async () => {
    const now = await (await fetch("/run/state.json")).json();
    if (address && now.address && now.address !== address) {
      history.replaceState(null, "", now.address);
      return location.reload();
    }
    address ||= now.address;
    draw(now);
  });
  return asking;
};

async function send(order) {
  const answer = await fetch("/run/order", { method: "POST", body: JSON.stringify(order) });
  const { problem } = await answer.json();
  if (order.type === "again" && !problem) pressedAgain = performance.now();
  if (problem) {
    announcer.textContent = problem;
    told = "";
    message.hidden = false;
    message.textContent = `Not done: ${problem}`;
  }
  await ask();
}

function pressPlay() {
  if (!allowed(play)) return;
  send({ type: OVER.includes(run.run) ? "again" : run.run === "waiting" ? "start" : run.run === "paused" ? "resume" : "pause" });
}
function pressStep() {
  if (allowed(step)) send({ type: "step" });
}
play.addEventListener("click", pressPlay);
step.addEventListener("click", pressStep);

$("lab-home").addEventListener("click", () => {
  if (play.hidden) return location.assign(run.home); // the run is over
  for (const [where, word] of [["h2", "title"], ["p", "text"], ["[value=stay]", "no"], ["[value=leave]", "yes"]]) leaving.querySelector(where).textContent = say(`leave_${word}`);
  if (!run.steps.some((s, k) => numberOf(k) > 0 && s.begin !== null)) leaving.querySelector("p").textContent = say("leave_early");
  leaving.returnValue = "stay";
  leaving.showModal();
});
leaving.addEventListener("close", async () => {
  if (leaving.returnValue !== "leave") return;
  const home = run.home;
  try {
    await fetch("/run/order", { method: "POST", body: JSON.stringify({ type: "leave" }) });
  } catch {
    // The run has ended in this moment.
  }
  location.assign(home);
});

// Somebody has pressed Start on the page before: the run begins by itself, when the picture is there.
let begun = false;
function beginByItself() {
  if (begun || !run.begins || run.run !== "waiting" || preparing()) return;
  begun = true;
  send({ type: "start" }).catch(() => (begun = false));
}
speed.addEventListener("change", () => {
  speed.blur(); // else the arrow key would change the speed again, and not do a step
  send({ type: "speed", value: speed.value === "auto" ? "auto" : Number(speed.value) });
});

function openList(open) {
  panel.hidden = !open;
  document.body.classList.toggle("lab-list-open", open);
  railButton.setAttribute("aria-pressed", String(open));
  railButton.classList.toggle("active", open);
}
railButton.addEventListener("click", () => openList(panel.hidden));
list.addEventListener("click", (event) => {
  const go = event.target.closest("[data-go]");
  if (go) return send(go.dataset.go === "resume" ? { type: "resume" } : { type: "run_to", step: Number(go.dataset.go) });
  const look = event.target.closest("[data-look]");
  if (look) return window.plrCollisions.lookAt(look.dataset.look);
  const button = event.target.closest(".lab-step");
  if (!button) return;
  const id = Number(button.dataset.id);
  selected = selected === id ? null : id;
  draw(run);
});

list.addEventListener("toggle", ({ target }) => {
  if (target.dataset.fold) unfolded[target.open ? "add" : "delete"](target.dataset.fold);
}, true); // it does not bubble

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
  if (event.target.closest?.("#sidepanel") || leaving.open) return; // PyLabRobot's tree has its own arrow keys
  // Space on a button in focus is a click of the browser. And it must not start a new run by accident.
  if (event.key === " " && tag !== "button" && !OVER.includes(run.run) && !play.hidden) pressPlay();
  else if (event.key === "ArrowRight") pressStep();
  else return;
  event.preventDefault();
});

for (;;) {
  try {
    await ask();
  } catch {
    asking = Promise.resolve();
    // The page keeps its last picture.
    if (run) draw({ ...run, run: performance.now() - pressedAgain < START_MS ? "again" : "gone" });
  }
  await new Promise((done) => setTimeout(done, ASK_MS));
}
