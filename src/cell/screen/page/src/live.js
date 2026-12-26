/* Live mode: connects to the run that served this page and shows what its program believes. The arm stands where the driver
   reported it, a little later and smoothly; nothing here plans or guesses a movement. Only the live page contains this file.
   From the server: {"type":"state", ...everything} first, then {"type":"change", ...only the keys that changed}.
   last_messages: the newest at the end. machines.centrifuge.door ("open" / "closed") is optional: without it the door stays shut.
   To the server: {"type":"start"}, {"type":"pause"}, {"type":"resume"}, {"type":"speed","value":20}. */
{
const C = LiveCore, SETTINGS = JSON.parse($('#live-data').textContent), SPEEDS = [1, 5, 20, 60];
const track = new C.Track(), clock = new C.LabClock();
let run = null, socket = null, connected = false, wait = 500, lostAt = 0, room = SETTINGS.room, room3d = null, shownPlates = {}, lastHeld = null;
const html = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const places = () => SETTINGS.places[room];
/* writes only when something is new, so a screen reader and the scroll position stay calm */
function fill(el, text) { if (el.dataset.text !== text) { el.dataset.text = text; el.innerHTML = text; } }

/* ---------- the picture ---------- */
/* everything that belongs to one drawn room: the plates, their labels and the numbers on the machine labels */
function dressRoom(door) {
  const { pose, hooks, stations, OPTIONS, PARTS, LABELS, on, world, HOME } = door;
  const solid = new door.Part('livePlates', 'mid'), ghost = new door.Part('ghostPlates', 'mid'), rim = door.lineMaterial('plate', .95);
  door.LOOSE.push('livePlates', 'ghostPlates'); ghost.fade = .32;
  const pool = { solid: [], ghost: [] }, arrived = {}, yawOf = {}, names = Object.fromEntries(LABELS.map(l => [l.id, l.e.textContent]));
  let drawn = null, last = null, lastTime = 0, order = 0, inHand = false, withPlates = new Set();

  function plateFrom(kind, i) {
    if (pool[kind][i]) return pool[kind][i];
    const part = kind === 'solid' ? solid : ghost, g = door.item(part, 'plate'), p = { g, used: false };
    if (kind === 'ghost') g.children[0].children[0].material = rim;                    // see-through with a strong rim
    world.add(g); p.label = door.makeLabel(`plate ${kind} ${i}`, '', () => g.position.clone().setZ(g.position.z + 25), 'plate' + (kind === 'ghost' ? ' unsure' : ''));
    p.label.show = () => p.used && g.visible && on.labels && !!p.text;
    lab.setTheme(); return pool[kind][i] = p;                                          // gives the new materials their colours
  }
  /* the plate lies as the arm left it; if we did not see that, as the arm would take it */
  function yawAt(station, name) {
    const ways = OPTIONS.filter(o => o.name === station).map(door.plateYaw), off = a => Math.abs(Math.sin(a - yawOf[name]));
    return !ways.length ? 0 : yawOf[name] === undefined ? ways[0] : ways.reduce((a, b) => off(b) < off(a) ? b : a);
  }
  function drawPlates(plates) {
    drawn = plates; const taken = new Set(), count = {}, unsure = {}, use = { solid: 0, ghost: 0 }; inHand = false;
    for (const l of [pool.solid, pool.ghost].flat()) { l.used = false; l.g.visible = false; }
    for (const name in plates) { const p = plates[name]; if (arrived[name]?.[0] !== p.place) arrived[name] = [p.place, ++order]; }
    for (const name of Object.keys(plates).sort((a, b) => arrived[b][1] - arrived[a][1])) {      // the plate that came last lies on top
      const plate = plates[name], sure = C.isCertain(plate), kind = sure ? 'solid' : 'ghost';
      for (const n of C.namesOf(plate.place)) {
        const w = C.locate(n, places()); if (w.at === 'gone' || w.at === 'unknown') continue;
        const spot = w.at === 'arm' ? 'arm' : w.at === 'spot' ? w.point.join() : null;
        if (w.at === 'inside' || w.behind_door || taken.has(spot)) (count[w.machine] ??= new Set()).add(name);
        if (!spot || taken.has(spot)) continue; taken.add(spot);
        const d = plateFrom(kind, use[kind]++), text = w.behind_door ? '' : sure ? name : name + '?';
        Object.assign(d, { used: true, held: w.at === 'arm', name, machine: w.machine, text }); d.label.e.textContent = text;
        if (d.held) inHand = true; else { d.g.position.set(...w.point); d.g.rotation.z = yawAt(w.station, name); }
      }
    }
    for (const l of LABELS) if (names[l.id]) { const c = count[l.id]; l.e.textContent = names[l.id] + (!c ? '' : c.size > 2 ? `: ${c.size} plates` : ': ' + Object.keys(plates).filter(n => c.has(n)).map(n => C.isCertain(plates[n]) ? n : n + '?').join(', ')); }
    withPlates = new Set(Object.keys(count)); door.measureLabels();
  }
  hooks.frame = now => {
    const r = track.at(now); if (!r) return false;
    if (reduced.matches && r.moving && now - lastTime < 1000) return true;               // reduced motion: one picture per second
    const passed = Math.min(50, now - lastTime); lastTime = now; if (r.plates !== drawn) { drawPlates(r.plates); last = null; }
    const spin = Object.entries(run.machines ?? {}).find(([k]) => C.machineOf(k, places())?.machine === 'spin')?.[1], open = spin?.door === 'open' ? 1 : 0;
    const turn = pose.door !== open; if (turn) pose.door = reduced.matches ? open : pose.door + Math.sign(open - pose.door) * Math.min(passed / 300, Math.abs(open - pose.door));
    if (turn || !last || Object.keys(r.pose).some(k => r.pose[k] !== last[k])) {
      Object.assign(pose, r.pose); last = r.pose; door.applyPose();
      const c = door.fk(pose), yaw = pose.yaw + (pose.jaw > 106 ? Math.PI / 2 : 0);      // wide jaws hold the plate by its short sides
      for (const d of [...pool.solid, ...pool.ghost]) if (d.used && d.held) { d.g.position.set(c[0], c[1], c[2] - 20); d.g.rotation.z = yaw; yawOf[d.name] = yaw; }
    }
    for (const d of [...pool.solid, ...pool.ghost]) d.g.visible = d.used && (d.held || PARTS[d.machine].g.visible);
    return r.moving || turn;
  };
  /* a small screen names only the arm, the plates and the machines with a plate */
  hooks.quiet = id => id !== 'arm' && !withPlates.has(id);
  /* machines in front of the arm become see-through while it works at a place */
  hooks.working = () => $('#app').dataset.sel === '' && (inHand || Math.abs(pose.j2 - HOME.j2) + Math.abs(pose.j3 - HOME.j3) > .1);
  hooks.panel = m => {
    if (!reportsOf(m.id).length) return; const box = document.createElement('section'); box.id = 'machine-now'; box.setAttribute('aria-label', 'Now');
    $('#info .head').after(box); showMachine(m.id);
  };
  return door;
}
/* the shell builds the picture again when the room changes; then the plates need their new room */
function enterRoom() {
  if (run?.room && run.room !== room) { room = run.room; show(room); }
  if (room3d === window.labView) return; room3d = dressRoom(window.labView); room3d.setView('run', false);
}

/* ---------- the panels ---------- */
const reportsOf = part => Object.entries(run?.machines ?? {}).filter(([k]) => C.machineOf(k, places())?.machine === part);
const standIn = m => m.stand_in ? '<span class="tag">stand-in</span>' : '';
function showMachine(part) {
  const box = $('#machine-now'); if (!box) return;
  fill(box, reportsOf(part).map(([, m]) => `<h3>Now: ${html(m.state)}</h3>${standIn(m)}${m.stand_in ? '<p class="small">A simple replacement. It only takes the time of the real machine.</p>' : ''}
    ${m.last_messages?.length ? `<p class="small">Last messages, the newest at the end</p><ol>${m.last_messages.map(t => `<li>${html(t)}</li>`).join('')}</ol>` : '<p class="small">No messages yet.</p>'}`).join(''));
}
function showMachines() {
  for (const b of $$('#list [data-m]')) { const now = reportsOf(b.dataset.m).map(([, m]) => `<small>${html(m.state)}</small>${standIn(m)}`).join(''), name = b.querySelector('span').textContent; fill(b, `<span>${name}</span>${now}`); }
  const other = Object.entries(run.machines ?? {}).filter(([k]) => !$(`#list [data-m="${C.machineOf(k, places())?.machine}"]`));      // never lose a machine that the picture does not have
  let box = $('#other-machines'); if (!box && other.length) { box = document.createElement('div'); box.id = 'other-machines'; $('#list').append(box); }
  if (box) fill(box, other.length ? `<h3>Not in the picture</h3><ul>${other.map(([k, m]) => `<li><p>${html(k)}<small>${html(m.state)}</small>${standIn(m)}</p></li>`).join('')}</ul>` : '');
  showMachine($('#app').dataset.sel);
}
function showPlates() {
  const all = Object.entries(run.plates ?? {}), past = ([, p]) => p.place === 'gone'; all.sort((a, b) => past(a) - past(b));
  fill($('#plates tbody'), all.map(e => { const [name, p] = e, t = C.outside(past(e) ? null : p.minutes_outside);
    return `<tr${past(e) ? ' class="past"' : ''}><th scope="row">${html(name)}</th><td>${html(C.placeText(p.place, places()))}${C.isCertain(p) ? '' : ' <span class="tag silent">not certain</span>'}</td><td>${t.minutes}</td><td${t.late ? ' class="late"' : ''}>${t.left}</td></tr>`; }).join(''));
  $('#plates table').hidden = !all.length; $('#no-plates').hidden = !!all.length;
}
function showAlarms() {
  const a = run.alarms ?? []; $('#alarms').hidden = !a.length;
  fill($('#alarms'), a.length ? `<h2>${a.length === 1 ? 'Alarm' : a.length + ' alarms'}</h2><ul>${a.map(t => `<li>${html(t)}</li>`).join('')}</ul>` : '');
}
const over = () => run?.run === 'finished' || run?.run === 'failed';
function showRun() {
  const b = $('#run-button'), waiting = run?.run === 'waiting';
  b.textContent = waiting ? 'Start' : run?.paused && !over() ? 'Resume' : 'Pause'; b.disabled = !connected || !run || over();
  b.classList.toggle('main', waiting || !!run?.paused);
  const speeds = [...new Set([...SPEEDS, ...(run?.speed ? [run.speed] : [])])].sort((x, y) => x - y);
  fill($('#run-speed'), '<legend>Speed</legend>' + speeds.map(v => `<label><input type="radio" name="run-speed" value="${v}" aria-label="${v} times lab time"><span>${v}×</span></label>`).join(''));
  for (const i of $$('input[name=run-speed]')) { i.checked = +i.value === run?.speed; i.disabled = !connected || over(); }
  if (!run) return;
  $('#run-word').textContent = { waiting: 'Waiting for Start.', finished: 'Finished.', failed: 'Failed.' }[run.run] ?? (run.paused ? 'Paused.' : 'Running.');
  $('#run-step').textContent = run.step ?? ''; const m = $('#run-message'); if (m.textContent !== (run.message ?? '')) m.textContent = run.message ?? ''; m.classList.toggle('failed', run.run === 'failed');
}
function showLink() {
  const l = $('#link'); l.hidden = connected;
  fill(l, !run ? 'Connecting to the run…' : over() ? 'The run is over and its server has stopped. You see the last state.' : 'Connection lost. You see the last known state. Trying again…');
}
const showClock = () => { const t = C.clockText(clock.read(performance.now())), b = $('#clock b'); if (b.textContent !== t) b.textContent = t; };

/* ---------- the connection ---------- */
function take(message) {
  const now = performance.now(), { type, ...news } = message, old = run;
  if (type === 'state') { run = news; track.clear(); if (!old || (news.time ?? 0) < (old.time ?? 0)) clock.restart(); wait = 500; }      // an earlier time: a new run
  else if (type === 'change' && run) run = { ...run, ...news }; else return;
  clock.set(now, { time: news.time, speed: run.speed ?? 1, runs: run.run === 'running' && !run.paused });
  enterRoom();
  if (run.arm && (news.arm || news.plates)) {
    const held = run.arm.jaws?.holds ?? null; if (type === 'state' || news.plates || held !== lastHeld) shownPlates = C.inHand(run.plates ?? {}, held); lastHeld = held;
    track.push(now, C.toPose(run.arm), shownPlates); room3d.invalidate();
  }
  if (type === 'state' || news.plates) showPlates(); if (type === 'state' || news.machines) { showMachines(); room3d.invalidate(); } if (type === 'state' || news.alarms) showAlarms();
  showRun(); showLink(); showClock();
}
function connect() {
  socket = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}${SETTINGS.ws}`);
  socket.onmessage = e => { connected = true; take(JSON.parse(e.data)); };
  socket.onclose = () => {                         // also after a try that failed
    connected = false; clock.set(performance.now(), { speed: 1, runs: false }); showLink(); showRun(); setTimeout(connect, wait); wait = Math.min(3000, wait * 1.5);
  };
}
const send = message => { if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message)); };
$('#run-button').addEventListener('click', () => send({ type: run.run === 'waiting' ? 'start' : run.paused ? 'resume' : 'pause' }));
$('#run-speed').addEventListener('change', e => send({ type: 'speed', value: +e.target.value }));

document.title = 'Automated lab: live'; $('#title h1').textContent = 'Automated lab, live'; $('[data-tab-b=move]').textContent = 'Plates'; $('#side').append($('#plates')); $('#list-toggle').insertAdjacentHTML('afterend', '<button class="btn fold" id="plates-toggle" aria-controls="plates">Plates</button>'); fold('plates', $('#plates-toggle'), true); $('#info').setAttribute('aria-live', 'off');
tab('move'); showRun(); showLink(); setInterval(showClock, 100); connect();
window.labLive = { run: () => run, track, clock };          // small door for tests
}
