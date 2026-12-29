// The twin's run panel, added to PyLabRobot's 3D viewer page by src/twin/overlay.py.
//
// It adds: run controls to the viewer's navbar, a "Workflow" button to its left tool rail that
// opens the step list, and a Problems / Log drawer along the bottom of the 3D view. It only shows
// what the run server reports and sends commands back; the run itself is controlled in Python
// (src/twin/gate.py). If the viewer's page no longer has the landmarks below, everything is shown
// as one floating box instead, with a notice.
//
// A collision is outlined in the 3D view through the viewer's own `window.plrViewer.focus(name)`,
// which selects one object and turns the camera to it: the obstacle when the run pauses, and
// either object from its "Show in 3D" button.
//
// A run that tells its problems with a title and a level (src/exercise) gets a card for the newest one, beside the step list: the drawer below then stays closed,
// so the picture does not move. If the page has src/plr_collisions, the place is marked there.
//
// Add ?twin-preview to the URL to see the panel with sample steps and no robot.

(() => {
  "use strict";
  const CFG = window.TWIN_CONFIG || {};

  const STATUS = {
    waiting: ["Waiting", '<circle cx="12" cy="12" r="8" fill="none" stroke="currentColor" stroke-width="2"/>'],
    running: ["Running", '<circle cx="12" cy="12" r="8" fill="none" stroke="currentColor" stroke-width="2"/><path d="M10 8.5v7l5.5-3.5z" fill="currentColor"/>'],
    done:    ["Done",    '<circle cx="12" cy="12" r="9" fill="currentColor"/><path d="M8 12.5l3 3 5-6" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'],
    warning: ["Warning", '<path d="M12 3l10 18H2z" fill="currentColor"/><path d="M12 10v5M12 17.5v.5" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/>'],
    failed:  ["Failed",  '<circle cx="12" cy="12" r="9" fill="currentColor"/><path d="M9 9l6 6M15 9l-6 6" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/>'],
    stopped: ["Stopped by you", '<rect x="5" y="5" width="14" height="14" rx="2" fill="currentColor"/>'],
    problem: ["Problem", '<path d="M12 3l10 18H2z" fill="currentColor"/><path d="M12 10v5M12 17.5v.5" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/>'],
    not_run: ["Not run", '<circle cx="12" cy="12" r="8" fill="none" stroke="currentColor" stroke-width="2" stroke-dasharray="3 3"/>'],
  };
  const STATE_TEXT = { idle: "Ready", running: "Running", stepping: "One step", paused: "Paused", stopped: "Stopped", done: "Finished" };
  const ICON_PLAY = "M7 4.5v15l12-7.5z";
  const ICON_PAUSE = "M7 5h3.5v14H7zM13.5 5H17v14h-3.5z";

  const esc = t => String(t).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fmt = s => { const m = Math.floor(s / 60); return `${m}:${(s - m * 60).toFixed(1).padStart(4, "0")}`; };
  const el = html => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };

  // ---- build the pieces ------------------------------------------------------------------
  const run = el(`
    <div id="twin-run" role="group" aria-label="Run the workflow">
      <button id="twin-play" class="twin-btn twin-btn-primary" type="button" aria-keyshortcuts="Space">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path id="twin-play-icon" d="${ICON_PLAY}"/></svg><span id="twin-play-label">Play</span></button>
      <button id="twin-step" class="twin-btn" type="button" aria-keyshortcuts="ArrowRight">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 4.5v15l10-7.5z"/><rect x="16.5" y="4.5" width="2.5" height="15" rx=".5"/></svg><span>Step</span></button>
      <button id="twin-stop" class="twin-btn twin-btn-danger" type="button" >
        <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="5.5" y="5.5" width="13" height="13" rx="1.5"/></svg><span>Stop</span></button>
      <button id="twin-restart" class="twin-btn" type="button">
        <svg class="twin-stroke" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12a8 8 0 1 0 2.4-5.7"/><path d="M4 4v4.5h4.5"/></svg><span>Restart</span></button>
      <label class="twin-speed">Speed <select id="twin-speed">
        <option value="0.25">0.25×</option><option value="0.5">0.5×</option><option value="1" selected>1×</option>
        <option value="2">2×</option><option value="4">4×</option><option value="8">8×</option></select></label>
      <span class="twin-readout twin-current"><span class="twin-readout-label" id="twin-current-label">Step</span><span id="twin-current" class="twin-readout-value" title="">Not started</span></span>
      <span class="twin-readout"><span class="twin-readout-label">Robot time</span><span id="twin-time" class="twin-readout-value twin-mono">0:00.0</span></span>
      <span id="twin-state" class="twin-pill" data-state="idle"><span class="twin-dot" aria-hidden="true"></span><span id="twin-state-text">Ready</span></span>
    </div>`);

  // One small sign for both lines of the page: to the viewer, which brings the picture, and to the run. It only gets loud when one of them is lost.
  const sign = el(`<button id="twin-conn" type="button" data-conn="wait"><span class="twin-dot" aria-hidden="true"></span><span id="twin-conn-text">Connecting</span></button>`);

  const card = el(`<section id="twin-card" role="status" hidden></section>`);

  const railButton = el(`
    <button class="toolbar-btn" id="twin-workflow-btn" type="button" title="Workflow" aria-label="Workflow" aria-pressed="true" aria-controls="twin-workflow">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1.2"/><circle cx="4.5" cy="12" r="1.2"/><circle cx="4.5" cy="18" r="1.2"/></svg>
    </button>`);

  const panel = el(`
    <aside id="twin-workflow" aria-labelledby="twin-workflow-title">
      <div class="twin-head"><h2 id="twin-workflow-title">Workflow</h2><span id="twin-progress" class="twin-sub twin-mono">0 of 0 done</span></div>
      <ol id="twin-steps" class="twin-steps"></ol>
      <section id="twin-details" class="twin-details" aria-live="polite" hidden></section>
      <p class="twin-hint"><kbd>Space</kbd> play/pause · <kbd>→</kbd> one step</p>
    </aside>`);

  const drawer = el(`
    <section id="twin-drawer" aria-label="Problems and log">
      <div class="twin-tabs" role="tablist">
        <button id="twin-tab-problems" class="twin-tab" role="tab" aria-selected="true" aria-controls="twin-pane-problems" type="button">What stopped the run <span id="twin-count" class="twin-count">0</span></button>
        <button id="twin-tab-log" class="twin-tab" role="tab" aria-selected="false" aria-controls="twin-pane-log" type="button">Event log</button>
        <button id="twin-collapse" class="twin-btn twin-collapse" type="button" aria-expanded="true" aria-controls="twin-drawer-body">Hide</button>
      </div>
      <div id="twin-drawer-body" class="twin-drawer-body">
        <div id="twin-pane-problems" role="tabpanel" aria-labelledby="twin-tab-problems">
          <ul id="twin-problems" class="twin-problems"></ul>
          <p id="twin-no-problems" class="twin-empty">No problems. Collisions and errors are listed here, with a link to the step.</p>
          <p class="twin-sub twin-limits"><strong>What the collision check can see:</strong> boxes, not real shapes, and only the
            gripper's fingers and the plate it carries. The arm's links and the pipetting channels are not checked.
            The sealer and the qPCR machine are boxes at their real outer sizes; where the plate sits inside them is estimated.</p>
        </div>
        <div id="twin-pane-log" role="tabpanel" aria-labelledby="twin-tab-log" hidden><ol id="twin-log" class="twin-log"></ol></div>
      </div>
    </section>`);

  const announcer = el(`<div class="twin-sr-only" role="status" aria-live="polite"></div>`);

  // ---- place them in the viewer's page ---------------------------------------------------
  const navbar = document.querySelector(".navbar");
  const deviceTools = document.getElementById("navbar-device-tools");
  const leftRail = document.getElementById("toolbar-left");
  const viewport = document.getElementById("viewport");
  const integrated = !!(navbar && deviceTools && leftRail && viewport);

  if (integrated) {
    deviceTools.after(run);
    document.body.classList.add("twin-bar");
    const theirs = document.querySelector(".status-box");
    if (theirs) theirs.after(sign); else run.append(sign);
    leftRail.appendChild(railButton);
    document.body.append(panel, drawer, card, announcer);
    const layout = () => {
      const r = viewport.getBoundingClientRect();
      const drawerH = drawer.getBoundingClientRect().height;
      drawer.style.left = `${r.left}px`; drawer.style.width = `${r.width}px`; drawer.style.bottom = `${window.innerHeight - r.bottom}px`;
      card.style.left = `${r.left + panel.getBoundingClientRect().width + 12}px`; card.style.top = `${r.top + 12}px`;
      card.style.maxHeight = `${Math.max(120, r.height - drawerH - 60)}px`;
      panel.style.left = `${r.left}px`; panel.style.top = `${r.top}px`; panel.style.height = `${Math.max(120, r.height - drawerH)}px`;
    };
    new ResizeObserver(layout).observe(viewport);
    new ResizeObserver(layout).observe(drawer);
    new ResizeObserver(layout).observe(panel);
    window.addEventListener("resize", layout);
    layout();
  } else {
    const box = el(`<div id="twin-float"><p class="twin-notice">PyLabRobot's viewer page has changed, so the run panel is shown here as a floating box.</p></div>`);
    run.append(sign);
    box.append(run, card, panel, drawer);
    document.body.append(box, announcer);
  }

  const $ = id => document.getElementById(id);
  const ui = {
    play: $("twin-play"), playLabel: $("twin-play-label"), playIcon: $("twin-play-icon"), step: $("twin-step"),
    stop: $("twin-stop"), restart: $("twin-restart"), speed: $("twin-speed"), time: $("twin-time"),
    state: $("twin-state"), stateText: $("twin-state-text"), conn: $("twin-conn"), connText: $("twin-conn-text"),
    steps: $("twin-steps"), progress: $("twin-progress"), details: $("twin-details"),
    problems: $("twin-problems"), noProblems: $("twin-no-problems"), count: $("twin-count"), log: $("twin-log"),
    tabProblems: $("twin-tab-problems"), tabLog: $("twin-tab-log"), paneProblems: $("twin-pane-problems"),
    paneLog: $("twin-pane-log"), collapse: $("twin-collapse"), body: $("twin-drawer-body"),
    current: $("twin-current"), currentLabel: $("twin-current-label"),
  };

  // ---- model and rendering ---------------------------------------------------------------
  const model = { workflow: [], state: "idle", speed: 1, simTime: 0, current: -1, problems: [], result: [], selected: null, connected: false, tried: false, picture: null, preview: false };
  const announce = t => { announcer.textContent = t; };

  function renderSteps() {
    ui.steps.innerHTML = model.workflow.map((s, i) => {
      const wrong = ["running", "warning", "done"].includes(s.status) && model.problems.some(p => p.step_index === i && p.level === "error");
      const status = wrong ? "problem" : s.status;
      const [text, icon] = STATUS[status] || STATUS.waiting;
      return `<li><button class="twin-step" type="button" data-index="${i}" aria-expanded="${model.selected === i}"${i === model.current ? ' aria-current="step"' : ""}>` +
        `<span class="twin-num">${i + 1}</span><span class="twin-label">${esc(s.say || s.label)}</span>` +
        (s.say ? `<code class="twin-code">${esc(s.label)}</code>` : "") +
        `<span class="twin-status" data-status="${esc(status)}"><svg viewBox="0 0 24 24" aria-hidden="true">${icon}</svg>${text}${s.round ? `<span class="twin-round">${esc(s.round)}</span>` : ""}</span></button></li>`;
    }).join("");
    const done = model.workflow.filter(s => s.status === "done" || s.status === "warning").length;
    ui.progress.textContent = `${done} of ${model.workflow.length} done`;
    const cur = ui.steps.querySelector('[aria-current="step"]');
    if (cur) cur.scrollIntoView({ block: "nearest" });
    renderDetails();
  }

  function renderDetails() {
    const i = model.selected, s = model.workflow[i];
    if (i === null || !s) { ui.details.hidden = true; return; }
    const params = Object.entries(s.params || {}).map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(Array.isArray(v) ? v.join(", ") : v)}</dd>`).join("");
    const problems = (s.problems || []).map(p => `<p class="twin-problem-text">${esc(p)}</p>`).join("");
    const canRunTo = i > model.current && !["stopped", "done"].includes(model.state);
    ui.details.hidden = false;
    ui.details.innerHTML = `<h3>Step ${i + 1}: ${esc(s.say || s.label)}</h3><dl><dt>Kind</dt><dd>${esc(s.kind)}</dd>${params}</dl>${problems}` +
      `<button class="twin-btn" type="button" id="twin-run-to"${canRunTo ? "" : " disabled"}>Run to here</button>` +
      (canRunTo ? "" : `<p class="twin-sub" style="margin:6px 0 0">Only a later step can be a target.</p>`);
    if (canRunTo) $("twin-run-to").addEventListener("click", () => send({ cmd: "run_to", index: i }));
  }

  function renderRun() {
    const running = model.state === "running" || model.state === "stepping";
    const finished = model.state === "stopped" || model.state === "done";
    const live = model.connected || model.preview;
    ui.playLabel.textContent = running ? "Pause" : "Play";
    ui.playIcon.setAttribute("d", running ? ICON_PAUSE : ICON_PLAY);
    ui.play.disabled = ui.step.disabled = !live || finished;
    ui.stop.disabled = !live || finished || model.state === "idle";
    ui.restart.disabled = ui.speed.disabled = !live;
    ui.speed.value = String(model.speed);
    const now = model.workflow[model.current];
    ui.currentLabel.textContent = now ? `Step ${model.current + 1} of ${model.workflow.length}${now.round ? `, ${now.round}` : ""}` : "Step";
    ui.current.textContent = now ? now.say || now.label : (model.workflow.length ? "Not started" : "—");
    ui.current.title = ui.current.textContent;
    ui.time.textContent = fmt(model.simTime);
    ui.state.dataset.state = model.state;
    ui.stateText.textContent = STATE_TEXT[model.state] || model.state;
    renderSign();
  }

  function renderSign() {
    const lost = model.tried && !model.connected ? "run" : model.picture === false ? "picture" : null;
    const [state, text, title] = model.preview ? ["preview", "Preview", "Sample steps, no robot"]
      : lost ? ["off", "Connection lost", `The page has lost the ${lost === "run" ? "program" : "picture"}. Is the terminal still open? Click to try again.`]
      : model.connected ? ["on", "Connected", "The page and the program are connected"] : ["wait", "Connecting", ""];
    ui.conn.dataset.conn = state; ui.connText.textContent = text; ui.conn.title = title;
  }
  // PyLabRobot's own light knows about the line that brings the picture.
  const light = document.getElementById("status-indicator");
  window.addEventListener("plr:status", e => { model.picture = e.detail.connected; renderSign(); });
  if (light && (light.classList.contains("connected") || light.classList.contains("disconnected"))) model.picture = light.classList.contains("connected");
  sign.addEventListener("click", () => { if (model.picture === false && light) light.click(); });

  // ---- the card beside the step list: the newest problem, or one word about the run --------
  const shut = new Set();       // what the reader has closed stays closed while it grows
  let onCard = null;
  function showCard(kind, level, title, parts, buttons) {
    onCard = kind;
    card.dataset.level = level;
    card.innerHTML = `<button class="twin-x" type="button" aria-label="Close">×</button><h2>${esc(title)}</h2>` +
      parts.filter(Boolean).map(([name, text]) => `<p class="${name}">${esc(text)}</p>`).join("") + `<div class="twin-card-buttons"></div>`;
    for (const [text, act] of buttons.filter(Boolean)) {
      const b = el(`<button class="twin-btn" type="button">${esc(text)}</button>`);
      b.addEventListener("click", act); card.lastElementChild.append(b);
    }
    card.firstElementChild.addEventListener("click", () => { shut.add(kind); hideCard(); });
    card.hidden = false;
  }
  function hideCard() { onCard = null; card.hidden = true; }
  function showProblem(p) {
    if (shut.has(p.key) || p.quiet) return;
    showCard(p.key, p.level, p.title, [["", p.text], p.help && ["twin-help", p.help]], [
      p.place && ["Look at it", () => lookAt(p.place)],
      Number.isInteger(p.step_index) && [`Go to step ${p.step_index + 1}`, () => goToStep(p.step_index)],
      model.problems.length > 1 && [`All ${model.problems.length} problems`, () => { selectTab("problems"); setDrawerOpen(true); }]]);
  }
  function showResult() {
    if (!model.result.length || onCard && model.problems.some(p => p.key === onCard)) return;
    showCard("result", "good", "Finished. Your script says:", model.result.map(line => ["", line]), []);
  }
  const marks = () => window.plrCollisions || {};
  function lookAt(place) { if (marks().look) marks().look(place); else addLog("Not shown: this page has no marks"); }

  function renderProblems() {
    ui.problems.innerHTML = model.problems.map(p =>
      `<li class="twin-problem" data-level="${esc(p.level || "error")}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l10 18H2z" fill="currentColor"/></svg><span>` +
      (p.title ? `<strong>${esc(p.title)}.</strong> ` : "") + esc(p.text) + (p.help ? ` <span class="twin-help">${esc(p.help)}</span>` : "") +
      (Number.isInteger(p.step_index) ? ` <button class="twin-link" type="button" data-goto="${p.step_index}">Go to step ${p.step_index + 1}</button>` : "") +
      (p.place ? ` <button class="twin-link" type="button" data-place="${model.problems.indexOf(p)}">Look at it</button>` : "") +
      (p.small ? ` <span class="twin-sub">${esc(p.small)}</span>` : "") +
      (p.resources || []).map((name, k) =>
        ` <button class="twin-link" type="button" data-show="${esc(name)}">Show ${esc((p.objects || [])[k] || name)} in 3D</button>`).join("") +
      `</span></li>`).join("");
    ui.noProblems.hidden = model.problems.length > 0;
    ui.count.textContent = String(model.problems.length);
    ui.count.dataset.nonzero = String(model.problems.length > 0);
    ui.count.dataset.level = model.problems.some(p => p.level !== "warning") ? "error" : "warning";
  }

  function addLog(text) {
    const li = document.createElement("li");
    li.innerHTML = `<span class="twin-t">${fmt(model.simTime)}</span>${esc(text)}`;
    ui.log.appendChild(li);
    while (ui.log.children.length > 500) ui.log.removeChild(ui.log.firstChild);
  }

  // ---- messages from the run server ------------------------------------------------------
  function handle(m) {
    if (typeof m.sim_time === "number") model.simTime = m.sim_time;      // the robot's time at which this was said
    if (m.type === "hello") {
      Object.assign(model, { workflow: m.workflow || [], state: m.state, speed: m.speed, simTime: m.sim_time || 0,
        current: m.current ?? -1, problems: m.problems || [], result: m.result || [], selected: null });
      shut.clear(); hideCard(); marks().clear?.();
      ui.log.innerHTML = "";
      renderSteps(); renderRun(); renderProblems();
      addLog(`Workflow loaded: ${model.workflow.length} steps`);
      if (m.alone) showCard("alone", "note", "Paused", [["", "The page was closed or loaded again, so nobody was watching. Press Play to go on."]], []);
      else if (model.problems.length && model.problems[0].title) showProblem(model.problems[model.problems.length - 1]);
      else showResult();
    } else if (m.type === "step") {
      const s = model.workflow[m.index];
      if (!s) return;
      s.status = m.status;
      for (const field of ["problems", "say", "round"]) if (m[field] !== undefined) s[field] = m[field];
      const words = `Step ${m.index + 1}: ${s.say || s.label}`;
      if (m.status === "running") { model.current = m.index; announce(words); addLog(words + (s.round ? ` (${s.round})` : "")); }
      else if (marked === m.index && ["done", "warning"].includes(m.status)) { marked = null; marks().clear?.(); }      // it is over; "Look at it" marks it again
      renderSteps(); renderRun();
    } else if (m.type === "state") {
      Object.assign(model, { state: m.state, speed: m.speed, simTime: m.sim_time });
      if (Number.isInteger(m.current)) model.current = m.current;
      if (onCard === "alone" && m.state !== "paused") hideCard();
      renderRun(); renderDetails();
    } else if (m.type === "time") {
      ui.time.textContent = fmt(model.simTime);
    } else if (m.type === "result") {
      model.result = m.lines; showResult();
    } else if (m.type === "problems") {
      const known = new Set(model.problems.map(p => p.key)), p = m.problems.find(one => one.key === m.fresh);
      model.problems = m.problems; renderProblems(); renderSteps();
      if (!p) return;
      showProblem(p);
      if (!known.has(p.key)) { announce(`${p.title}. ${p.text}`); addLog(`${p.level === "error" ? "PROBLEM" : "Warning"}: ${p.title}. ${p.text}`); }
      if (p.place && !known.has(p.key)) { marked = p.step_index; if (!p.quiet) marks().mark?.(p.place); }
    } else if (m.type === "problem") {
      model.problems.push(m); renderProblems(); selectTab("problems"); setDrawerOpen(true);
      if (m.resources && m.resources.length) showIn3d(m.resources[m.resources.length - 1]);   // the obstacle
      announce(`Problem: ${m.text}`); addLog(`PROBLEM: ${m.text}`);
    } else if (m.type === "log") {
      addLog(m.text);
    } else if (m.type === "error") {
      addLog(`Not done: ${m.text}`); announce(m.text);
    }
  }

  let marked = null;            // the step whose problem is marked in the picture
  let socket = null;
  function connect() {
    if (!CFG.ws) return;
    socket = new WebSocket(CFG.ws);
    socket.addEventListener("open", () => { model.connected = model.tried = true; renderRun(); });
    socket.addEventListener("message", e => { try { handle(JSON.parse(e.data)); } catch (err) { console.error("twin:", err); } });
    socket.addEventListener("close", () => { model.connected = false; model.tried = true; renderRun(); setTimeout(connect, 2000); });
  }
  function send(c) {
    if (model.preview) return preview.command(c);
    if (socket && socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify(c));
  }

  // ---- controls --------------------------------------------------------------------------
  const togglePlay = () => send({ cmd: (model.state === "running" || model.state === "stepping") ? "pause" : "play" });
  ui.play.addEventListener("click", togglePlay);
  ui.step.addEventListener("click", () => send({ cmd: "step" }));
  ui.stop.addEventListener("click", () => send({ cmd: "stop" }));
  ui.restart.addEventListener("click", () => send({ cmd: "restart" }));
  ui.speed.addEventListener("change", () => send({ cmd: "speed", value: Number(ui.speed.value) }));
  railButton.addEventListener("click", () => {
    panel.hidden = !panel.hidden;
    railButton.setAttribute("aria-pressed", String(!panel.hidden));
    railButton.classList.toggle("active", !panel.hidden);
  });
  railButton.classList.add("active");

  ui.steps.addEventListener("click", e => {
    const b = e.target.closest(".twin-step"); if (!b) return;
    const i = Number(b.dataset.index);
    model.selected = model.selected === i ? null : i;
    renderSteps();
    const again = ui.steps.querySelector(`[data-index="${i}"]`); if (again) again.focus();
  });
  // Outline one object in the 3D view, with the viewer's own selection; quietly nothing if this
  // viewer has no such call or no such object.
  function showIn3d(name) {
    try { const v = window.plrViewer; if (v && typeof v.focus === "function") return v.focus(name) === true; }
    catch (err) { console.error("twin: could not show", name, err); }
    return false;
  }
  ui.problems.addEventListener("click", e => {
    const s = e.target.closest("[data-show]");
    if (s) { if (!showIn3d(s.dataset.show)) addLog(`Not shown: the 3D view has no "${s.dataset.show}"`); return; }
    const at = e.target.closest("[data-place]"); if (at) return lookAt(model.problems[Number(at.dataset.place)].place);
    const l = e.target.closest("[data-goto]"); if (l) goToStep(Number(l.dataset.goto));
  });
  function goToStep(index) {
    panel.hidden = false; model.selected = index; renderSteps();
    const t = ui.steps.querySelector(`[data-index="${index}"]`); if (t) { t.scrollIntoView({ block: "center" }); t.focus(); }
  }
  function selectTab(which) {
    const p = which === "problems";
    ui.tabProblems.setAttribute("aria-selected", String(p)); ui.tabLog.setAttribute("aria-selected", String(!p));
    ui.paneProblems.hidden = !p; ui.paneLog.hidden = p;
  }
  ui.tabProblems.addEventListener("click", () => selectTab("problems"));
  ui.tabLog.addEventListener("click", () => selectTab("log"));
  function setDrawerOpen(open) {
    ui.collapse.setAttribute("aria-expanded", String(open)); ui.collapse.textContent = open ? "Hide" : "Show";
    ui.body.hidden = !open;
  }
  ui.collapse.addEventListener("click", () => setDrawerOpen(ui.collapse.getAttribute("aria-expanded") !== "true"));
  ui.tabProblems.addEventListener("click", () => setDrawerOpen(true));
  ui.tabLog.addEventListener("click", () => setDrawerOpen(true));
  setDrawerOpen(false);   // start small so the 3D view stays clear; a problem opens it
  document.addEventListener("keydown", e => {
    const tag = (e.target.tagName || "").toLowerCase();
    if (["input", "select", "textarea"].includes(tag) || e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.key === " " && tag !== "button") { e.preventDefault(); if (!ui.play.disabled) togglePlay(); }
    else if (e.key === "ArrowRight" && tag !== "button") { if (!ui.step.disabled) { e.preventDefault(); send({ cmd: "step" }); } }
    // Not Escape: everybody presses it to close a window, and a run that was stopped cannot go on.
  });

  // ---- preview: sample steps, no robot ---------------------------------------------------
  const preview = {
    timer: null,
    start() {
      model.preview = true;
      handle({ type: "hello", state: "idle", speed: 1, sim_time: 0, current: -1, problems: [], workflow: [
        ["Pick up tips (column 1)", "pick_up_tips", { column: 1 }],
        ["Draw 20 µL master mix", "aspirate", { trough: "mastermix", volume: "20 µL" }],
        ["Dispense into column 1", "dispense", { column: 1, volume: "20 µL" }],
        ["Drop tips", "drop_tips", { column: 1 }],
        ["Carry the plate to the sealer", "move_plate", { to: "sealer_dock" }],
        ["Seal the plate", "seal", { temperature: "170 °C", duration: "2 s" }],
        ["Carry the plate to the cycler", "move_plate", { to: "qpcr" }],
        ["Run the PCR gradient", "run_pcr", { annealing: "48–69 °C by row" }],
        ["Carry the plate home", "move_plate", { to: "plate_carrier-0" }],
      ].map(([label, kind, params], i) => ({ id: `s${i}`, label, kind, params, status: "waiting", problems: [] })) });
    },
    command(c) {
      const wf = model.workflow;
      if (c.cmd === "speed") { model.speed = c.value; renderRun(); return; }
      if (c.cmd === "restart") { clearInterval(this.timer); model.problems = []; renderProblems(); this.start(); return; }
      if (c.cmd === "run_to") { this.target = c.index; c = { cmd: "play" }; }
      if (c.cmd === "stop") {
        clearInterval(this.timer);
        wf.forEach(s => { if (s.status === "running") s.status = "stopped"; else if (s.status === "waiting") s.status = "not_run"; });
        model.state = "stopped"; renderSteps(); renderRun(); return;
      }
      if (c.cmd === "pause") { clearInterval(this.timer); model.state = "paused"; renderRun(); return; }
      model.state = c.cmd === "step" ? "stepping" : "running";
      renderRun(); clearInterval(this.timer);
      this.timer = setInterval(() => this.tick(), 1000 / model.speed);
    },
    tick() {
      const wf = model.workflow;
      if (model.current >= 0 && wf[model.current].status === "running") {
        const i = model.current;
        wf[i].status = i === 4 ? "warning" : "done";
        if (i === 4) {
          wf[4].problems = ["Sample: the carried plate passes 3 mm from the sealer dock"];
          handle({ type: "problem", step_index: 4, text: "Sample: the carried plate passes 3 mm from the sealer dock",
                   objects: ["pcr_plate", "sealer_dock"], resources: ["pcr_plate", "sealer_dock"] });
        }
        if (model.state === "stepping" || this.target === i + 1) { model.state = "paused"; this.target = null; clearInterval(this.timer); }
        if (i === wf.length - 1) { model.state = "done"; clearInterval(this.timer); }
      } else if (model.current < wf.length - 1) {
        model.current += 1; wf[model.current].status = "running";
        addLog(`Step ${model.current + 1}: ${wf[model.current].label}`);
      }
      model.simTime += 7.5;
      renderSteps(); renderRun();
    },
  };

  renderRun(); renderProblems();
  if (new URLSearchParams(location.search).has("twin-preview")) preview.start(); else connect();
})();
