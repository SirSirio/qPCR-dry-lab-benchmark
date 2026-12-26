/* Live mode, the part without a picture: from the numbers of a run to the numbers of the page. No page is needed to test it. */
'use strict';
const LiveCore = (() => {
const RAD = Math.PI / 180;
const RAIL_ZERO = 1452, Z_ZERO = 152.52;            // driver to room: shoulder x = rail + 1452, grip height = z joint + 152.52 (plan 14)
const MINUTES_ALLOWED = 30;                         // a plate may stay outside for 30 minutes

/* the joints as the driver reports them -> the pose that the drawing of the arm uses */
function toPose(arm) {
  return { s: arm.rail + RAIL_ZERO, z: arm.z + Z_ZERO, j2: arm.shoulder * RAD, j3: arm.elbow * RAD, yaw: (arm.shoulder + arm.elbow + arm.wrist) * RAD, jaw: arm.jaws?.width ?? 95 };
}

/* The arm between two reports. The picture runs a little behind the reports, so there is always a next report to move to.
   A report holds the pose and the plates together: a plate changes its place exactly when the arm is there. */
class Track {
  constructor(delay = 200) { this.delay = delay; this.reports = []; }
  push(now, pose, plates) {
    const r = this.reports, last = r.at(-1);
    if (last && last.t < now - this.delay) r.push({ ...last, t: now - this.delay });      // it stood still until now
    r.push({ t: now, pose, plates });
    while (r.length > 2 && r[1].t <= now - this.delay) r.shift();
  }
  clear() { this.reports = []; }
  at(now) {
    const r = this.reports, t = now - this.delay; if (!r.length) return null;
    let i = 0; while (i < r.length - 1 && r[i + 1].t <= t) i++;
    const a = r[i], b = r[i + 1]; if (!b || t <= a.t) return { pose: a.pose, plates: a.plates, moving: !!b };
    const f = (t - a.t) / (b.t - a.t), pose = {}; for (const k in a.pose) pose[k] = a.pose[k] + (b.pose[k] - a.pose[k]) * f;
    return { pose, plates: a.plates, moving: true };
  }
}

/* Lab time between two messages. It never runs backwards: if the page was a little too fast, it waits. */
class LabClock {
  constructor() { this.base = 0; this.since = 0; this.speed = 1; this.runs = false; this.shown = 0; }
  set(now, { time, speed, runs }) { this.base = time ?? this.read(now); this.since = now; this.speed = speed; this.runs = runs; }
  read(now) { const t = this.base + (this.runs ? (now - this.since) / 1000 * this.speed : 0); return this.shown = Math.max(this.shown, t); }
  restart() { this.shown = 0; this.base = 0; this.runs = false; }
}
function clockText(seconds) { const s = Math.floor(seconds), two = n => String(n).padStart(2, '0'); return `${Math.floor(s / 3600)}:${two(Math.floor(s / 60) % 60)}:${two(s % 60)}`; }

/* "uncertain: A or B" -> both names */
function namesOf(place) { return place.startsWith('uncertain:') ? place.slice(10).split(' or ').map(s => s.trim()) : [place]; }
/* One place name -> where it is. at: 'arm', 'gone', 'spot' (a plate can be seen there), 'inside' (somewhere in that machine) or 'unknown' */
function locate(name, places) {
  if (name === 'arm') return { at: 'arm', text: 'in the gripper' };
  if (name === 'gone') return { at: 'gone', text: 'thrown away' };
  const p = places[name]; if (p) return { at: 'spot', ...p, text: p.spot ? `${p.name}, ${p.spot}` : p.name };
  const dot = name.indexOf('.'), of = dot > 0 && machineOf(name.slice(0, dot), places); if (!of) return { at: 'unknown', text: name };
  return { at: 'inside', machine: of.machine, name: of.name, text: `${of.name}, ${name.slice(dot + 1).replace(/([a-z])(\d)/, '$1 $2')}` };
}
/* a machine of the run ("centrifuge") -> its part of the picture */
function machineOf(name, places) { return places[name] ?? places[Object.keys(places).find(k => k.startsWith(name + '.'))] ?? (name === 'arm' ? { machine: 'arm', name: 'Robot arm' } : null); }
function placeText(place, places) { return namesOf(place).map(n => locate(n, places).text).join(' or '); }
function isCertain(plate) { return plate.certain !== false && !plate.place.startsWith('uncertain:'); }

/* the arm says what it holds: that plate is drawn in the gripper, even if the plate list comes a message later */
function inHand(plates, held) { const p = plates[held]; return p && isCertain(p) && p.place !== 'arm' ? { ...plates, [held]: { ...p, place: 'arm' } } : plates; }

/* minutes outside -> two short texts; late: more than the allowed time */
function outside(minutes) {
  if (typeof minutes !== 'number') return { minutes: '–', left: '–', late: false };
  const left = MINUTES_ALLOWED - minutes; return { minutes: `${Math.floor(minutes)} min`, left: left >= 0 ? `${Math.floor(left)} min` : `${Math.ceil(-left)} min late`, late: left < 0 };
}
return { toPose, Track, LabClock, clockText, namesOf, locate, machineOf, placeText, isCertain, inHand, outside };
})();
