// The steps of the run: a list below the racks, or a bar below two gels. Plays the order of loading quickly, or shows how far a run is.
import * as stage from "./stage.js";
import { ladderKey, shade } from "./draw.js";

const $ = (id) => document.getElementById(id);
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const LONG = { buffer: 2.4, ladder: 1.5, mix: 2, strip: 3, half: 2.6 };        // seconds on the screen for one step
const TAKE = 0.32, THERE = 0.58, LOADED = 0.7, GONE = 0.95;           // of a step: the tips are full, over the gel, the wells are full, away

let plan = null, at = null /* { i, part, plays, real } */, last = 0, quiet = "", unsure = null;

export const minutes = (seconds) => seconds < 50 ? "less than a minute" : `about ${Math.round(seconds / 60)} min`;

export function show(next) {
  plan = next; at = null; unsure = null;
  $("list").innerHTML = plan.steps.map((step, i) => `<li style="--share:${Math.max(step.seconds, 1)}"><button type="button" data-i="${i}" class="${step.ladder ?? (step.strip ? shade(step.strip) : "buffer")}" title="${step.short}"><i></i><span>${step.short}</span></button></li>`).join("");
  const last = plan.strips.filter((strip) => strip.there).at(-1);
  quiet = last?.side === "left" ? `Strip ${last.strip} stands alone in its rack, so every second well beside it stays empty.` : "Point at a tube to see its well, or at a well to see its tube.";
  paint();
}

/** What a pointer tells; null = nothing. */
export function say(words) { $("line").textContent = $("now").textContent = words ?? (at?.real ? "" : quiet); }

/** A run: step `n` runs (1 = the first), 0 = none yet. */
export function follow(n) { unsure = null; at = { i: Math.max(0, n - 1), part: n ? 0.64 : 0, plays: false, real: true }; paint(); }
/** A run that was broken off in step `n`. `inside`: what is in the gels for certain and what is not, each with wells and ladders. */
export function broken(n, inside) { unsure = inside; at = { i: Math.max(0, n - 1), part: 0, plays: false, real: true }; paint(); }
export function whole(real = false) { unsure = null; at = real ? { i: plan.steps.length, part: 0, plays: false, real } : null; paint(); }

const wellOf = ([gel, line, well]) => plan.wells.find((one) => one.gel === gel && one.line === line && one.well === well);
/** The tubes that the tips of a mixing step stand in, from the front to the back. */
const mixed = (step) => { const strip = plan.strips.find((one) => one.strip === step.strip), some = step.half === "front" ? strip.numbers.slice(0, 4) : step.half === "back" ? strip.numbers.slice(4) : strip.numbers; return some.filter((number) => !strip.empty?.includes(number)); };
const numbersOf = (step) => step.wells.map((well) => wellOf(well).sample).filter(Boolean);

function paint() {
  const real = !!at?.real, end = plan.steps.length - 1, over = at && at.i === end && at.part >= 1;
  $("play").textContent = !at ? "Play" : at.plays ? "Pause" : over ? "Play again" : "Go on";
  $("play").setAttribute("aria-label", !at ? "Play the order of loading" : $("play").textContent);
  $("play").hidden = $("step").hidden = real; $("all").hidden = !at || real;
  document.body.classList.toggle("ordered", !!at);
  [...$("list").querySelectorAll("button")].forEach((one, i) => {
    const state = !at ? "" : unsure && i === at.i && plan.steps[i].kind !== "buffer" && (unsure.unsure.wells.length || unsure.unsure.ladders.length) ? "unsure" : i < at.i || i === at.i && at.part >= 1 ? "done" : i === at.i && (at.part > 0 || !real) ? "now" : "later";
    one.className = `${one.className.split(" ")[0]} ${state}`; one.style.setProperty("--part", !at ? 1 : i < at.i ? 1 : i === at.i ? at.part : 0);
    if (state === "now") one.setAttribute("aria-current", "step"); else one.removeAttribute("aria-current");
  });
  const now = $("list").querySelector(".now, .unsure"), list = $("list");
  if (now && list.scrollHeight > list.clientHeight + 2) list.scrollTop = now.offsetTop - list.clientHeight / 2;
  if (!at) { stage.progress(null); $("why").textContent = ""; $("left").textContent = ""; return say(null); }
  const done = { wells: new Set(), tubes: new Set(), ladders: new Set(), unsure: new Set(), inTube: new Map(), buffer: 0 };
  plan.steps.slice(0, at.i + 1).forEach((one, i) => {
    const now = i === at.i, there = !now || at.part >= LOADED;
    for (const number of numbersOf(one)) { if (there) done.wells.add(number); if (!now || at.part >= TAKE) done.tubes.add(number); }
    if (one.kind === "ladder" && there) one.into_tube ? done.inTube.set(one.into_tube, one.ladder) : done.ladders.add(ladderKey(one));
    const first = one.wells.map(wellOf).find((well) => well.ladder);          // a ladder at the left end goes from its tube into the gel together with the strip
    if (first && there) done.ladders.add(`${first.gel}-${first.line}-start`);
    if (first && (!now || at.part >= TAKE)) done.inTube.delete(first.number);
    if (one.kind === "buffer") done.buffer = now ? Math.floor(Math.max(0, at.part - 0.2) / 0.75 * 8 + 0.4) : 8;
  });
  if (unsure) {
    done.wells = new Set(numbersOf(unsure.sure)); done.ladders = new Set(unsure.sure.ladders.map(ladderKey));
    done.unsure = new Set([...numbersOf(unsure.unsure), ...unsure.unsure.ladders.map(ladderKey)]);
  }
  stage.progress(done);
  const step = plan.steps[at.i];
  if (real) $("why").textContent = $("left").textContent = "";
  else {
    const rest = plan.seconds - step.starts - step.seconds * at.part;
    $("why").textContent = step.why; say(`${step.short}.`);
    $("left").textContent = over ? "all loaded" : rest < 60 ? "less than 1 min left" : `about ${Math.round(rest / 60)} min left`;
  }
  if (step) movePipette(step, at.part, real); else stage.pipette(null);
}

const between = (a, b, k) => { const e = k <= 0 ? 0 : k >= 1 ? 1 : k * k * (3 - 2 * k); return a.map((value, i) => value + (b[i] - value) * e); };
function movePipette(step, part, real) {
  if (part >= GONE + 0.04 || real && part === 0) return stage.pipette(null);
  const opacity = Math.min(1, part / 0.07 + (real ? 1 : 0), (GONE + 0.05 - part) / 0.08), way = (part - TAKE) / (THERE - TAKE);
  if (step.kind === "buffer") {
    const k = Math.min(7.999, Math.max(0, part - 0.2) / 0.75 * 8), tube = Math.floor(k) + 1, from = tube === 1 ? stage.where.bigTube("buffer") : stage.where.buffer(tube - 1);
    return stage.pipette(part < 0.2 ? stage.where.bigTube("buffer") : between(from, stage.where.buffer(tube), (k % 1) * 2.2), 1, "buffer", { opacity });
  }
  if (step.kind === "ladder") return stage.pipette(between(stage.where.bigTube(step.ladder), step.into_tube ? stage.where.tube(step.into_tube) : stage.where.ladderWell(step.line_of_ladder), way), 1, step.ladder, { opacity });
  if (step.kind === "mix") { const some = mixed(step); return stage.pipette(between(stage.where.buffer(9 - some.length), stage.where.tube(some[0]), way), some.length, part < THERE ? "buffer" : shade(step.strip), { opacity }); }
  const front = wellOf(step.wells.at(-1));          // a step names its wells from the back to the front
  stage.pipette(between(stage.where.tube(front.number), stage.where.well(step.wells.at(-1)), way), step.wells.length, shade(step.strip), { opacity, ruler: part > THERE && !real, first: front.ladder });
}

function tick(now) {
  if (!at?.plays) return;
  at.part += Math.min(0.1, (now - last) / 1000) / LONG[plan.steps[at.i].kind]; last = now;
  if (at.part >= 1) { if (at.i < plan.steps.length - 1) at = { i: at.i + 1, part: 0, plays: true }; else at = { i: at.i, part: 1, plays: false }; }
  paint();
  requestAnimationFrame(tick);
}
function go(i, part, plays) { stage.point(null); at = { i: Math.max(0, Math.min(plan.steps.length - 1, i)), part, plays }; paint(); if (plays) { last = performance.now(); requestAnimationFrame(tick); } }
/** The window has another size: the same moment once more. */
export const again = () => { if (plan) paint(); };

$("play").onclick = () => {
  if (!plan?.steps.length) return;
  if (at?.plays) { at.plays = false; return paint(); }
  const over = !at || at.i === plan.steps.length - 1 && at.part >= 1;
  if (calm.matches) return go(over ? 0 : at.i + 1, 0.8, false);       // no moving picture: one step for each press
  go(over ? 0 : at.i, over ? 0 : at.part, true);
};
$("step").onclick = () => plan?.steps.length && go(at ? at.i + 1 : 0, 0.8, false);
$("all").onclick = () => whole();
$("list").onclick = (event) => { const one = event.target.closest("[data-i]"); if (one && !at?.real) go(+one.dataset.i, 0.8, false); };
