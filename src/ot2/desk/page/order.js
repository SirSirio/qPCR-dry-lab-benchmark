// The order of loading: plays the steps of the plan quickly, or shows how far a real run is. The pipette goes as in the lab, without its heights.
import * as stage from "./stage.js";
import { shade } from "./draw.js";

const $ = (id) => document.getElementById(id);
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const LONG = { buffer: 2.4, ladder: 1.5, strip: 3, half: 2.6 };        // seconds on the screen for one step
const TAKE = 0.32, THERE = 0.58, LOADED = 0.7, GONE = 0.95;           // of a step: the tips are full, over the gel, the wells are full, away

let plan = null, at = null /* { i, part, plays, real } */, last = 0, quiet = "";

export const minutes = (seconds) => seconds < 50 ? "less than a minute" : `about ${Math.round(seconds / 60)} min`;
export const playing = () => !!at;

export function show(next) {
  plan = next; at = null;
  $("bar").innerHTML = plan.steps.map((step, i) => `<button type="button" data-i="${i}" class="${step.strip ? shade(step.strip) : step.ladder ?? "buffer"}" style="flex-grow:${Math.max(step.seconds, 1)}" title="${step.short}" aria-label="${step.short}"><i></i></button>`).join("");
  const last = plan.strips.filter((strip) => strip.there).at(-1);
  quiet = last?.side === "left" ? `<b>Strip ${last.strip} stands alone in its rack,</b> so every second well beside it stays empty.` : "Point at a tube to see its well, or at a well to see its tube.";
  paint();
}

/** What a pointer tells; null = nothing. */
export function say(words) { if (!at) $("line").innerHTML = words ?? quiet; }

/** A real run: `n` = the step that runs (1 = the first), 0 = none yet, more than there are = all done. `moving`: false when the robot has stopped for good. */
export function follow(n, moving = true) { at = { i: Math.min(Math.max(n - 1, 0), plan.steps.length - 1), part: n > plan.steps.length ? 1 : n < 1 || !moving ? 0 : 0.64, plays: false, real: true }; paint(); }
export function whole() { at = null; paint(); }

const numbersOf = (step) => step.wells.map(([gel, line, well]) => plan.wells.find((one) => one.gel === gel && one.line === line && one.well === well).sample);

function paint() {
  const real = !!at?.real;
  $("play").innerHTML = !at ? "Show the order<span> of loading</span>" : at.plays ? "Pause" : at.i === plan.steps.length - 1 && at.part >= 1 ? "Play again" : "Go on";
  $("play").hidden = $("step").hidden = real; $("all").hidden = !at || real;
  document.body.classList.toggle("ordered", !!at);
  [...$("bar").children].forEach((one, i) => { one.style.setProperty("--part", !at ? 1 : i < at.i ? 1 : i === at.i ? at.part : 0); one.classList.toggle("now", at?.i === i); });
  if (!at) { stage.progress(null); $("left").textContent = plan.steps.length ? minutes(plan.seconds) : ""; say(null); return; }
  const step = plan.steps[at.i], loaded = at.part >= LOADED, taken = at.part >= TAKE;
  const done = { wells: new Set(), tubes: new Set(), ladders: new Set(), fresh: new Set(), buffer: 0 };
  plan.steps.slice(0, at.i + 1).forEach((one, i) => {
    const now = i === at.i, there = !now || loaded;
    for (const number of numbersOf(one)) { if (there) done.wells.add(number); if (now && loaded && at.part < 1) done.fresh.add(number); if (!now || taken) done.tubes.add(number); }
    if (one.kind === "ladder" && there) done.ladders.add(one.line_of_ladder.join("-"));
    if (one.kind === "buffer") done.buffer = now ? Math.floor(Math.max(0, at.part - 0.2) / 0.75 * 8 + 0.4) : 8;
  });
  stage.progress(done);
  if (real) { $("left").textContent = ""; $("line").textContent = ""; } else {
    $("line").innerHTML = `<b>${step.short}.</b> ${step.why}`;
    const rest = plan.seconds - step.starts - step.seconds * at.part;
    $("left").textContent = at.i === plan.steps.length - 1 && at.part >= 1 ? "all loaded" : rest < 60 ? "less than 1 min left" : `about ${Math.round(rest / 60)} min left`;
  }
  movePipette(step, at.part, real);
}

const between = (a, b, k) => { const e = k <= 0 ? 0 : k >= 1 ? 1 : k * k * (3 - 2 * k); return [a[0] + (b[0] - a[0]) * e, a[1] + (b[1] - a[1]) * e]; };
function movePipette(step, part, real) {
  if (part >= GONE + 0.04 || real && part === 0) return stage.pipette(null);
  const opacity = Math.min(1, part / 0.07 + (real ? 1 : 0), (GONE + 0.05 - part) / 0.08), way = (part - TAKE) / (THERE - TAKE);
  if (step.kind === "buffer") {
    const k = Math.min(7.999, Math.max(0, part - 0.2) / 0.75 * 8), tube = Math.floor(k) + 1, from = tube === 1 ? stage.where.bigTube("buffer") : stage.where.buffer(tube - 1);
    return stage.pipette(part < 0.2 ? stage.where.bigTube("buffer") : between(from, stage.where.buffer(tube), (k % 1) * 2.2), 1, "buffer", { opacity });
  }
  if (step.kind === "ladder") return stage.pipette(between(stage.where.bigTube(step.ladder), stage.where.ladderWell(step.line_of_ladder), way), 1, step.ladder, { opacity });
  const front = numbersOf(step).at(-1);             // a step names its wells from the back to the front
  stage.pipette(between(stage.where.tube(front), stage.where.well(step.wells.at(-1)), way), step.wells.length, shade(step.strip), { opacity, ruler: part > THERE });
}

function tick(now) {
  if (!at?.plays) return;
  at.part += Math.min(0.1, (now - last) / 1000) / LONG[plan.steps[at.i].kind]; last = now;
  if (at.part >= 1) { if (at.i < plan.steps.length - 1) at = { i: at.i + 1, part: 0, plays: true }; else at = { i: at.i, part: 1, plays: false }; }
  paint();
  requestAnimationFrame(tick);
}
function go(i, part, plays) { stage.point(null); at = { i: Math.max(0, Math.min(plan.steps.length - 1, i)), part, plays }; paint(); if (plays) { last = performance.now(); requestAnimationFrame(tick); } }

$("play").onclick = () => {
  if (!plan?.steps.length) return;
  if (at?.plays) { at.plays = false; return paint(); }
  const over = !at || at.i === plan.steps.length - 1 && at.part >= 1;
  if (calm.matches) return go(over ? 0 : at.i + 1, 0.8, false);       // no moving picture: one step for each press
  go(over ? 0 : at.i, over ? 0 : at.part, true);
};
$("step").onclick = () => plan?.steps.length && go(at ? at.i + 1 : 0, 0.8, false);
$("all").onclick = whole;
$("bar").onclick = (event) => { const one = event.target.closest("[data-i]"); if (one && !at?.real) go(+one.dataset.i, 0.8, false); };
