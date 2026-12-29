// The page: takes the choices to the program, and draws the plan that comes back. It works out nothing by itself.
import * as talk from "./talk.js";
import * as stage from "./stage.js";
import * as order from "./order.js";
import * as form from "./form.js";
import * as deck from "./deck.js";
import * as runs from "./run.js";
import * as map from "./map.js";

const $ = (id) => document.getElementById(id);
const GOES_ON = ["starting", "ready", "running", "paused"], OVER = ["finished", "failed", "stopped"];
let choices = null, plan = null, run = { state: "none" }, asking = null, mine = false, timer = 0;

const listOf = (ladders) => ["1-1", "1-2", "2-1", "2-2"].map((line, k) => (Array.isArray(ladders) ? ladders[k] : ladders?.[line]) ?? "none");
const wordsOf = (some) => ({ ...some, ladders: listOf(some.ladders), ladders_start: listOf(some.ladders_start) });
const nameOf = (one) => String(one.number ?? one.ended ?? one.state);
const view = (name) => { document.body.dataset.view = name; };
const gone = (is) => {
  $("gone").hidden = !is;
  if (run.start_again) { $("how").textContent = "To start it again, put this line into the terminal and press Enter."; $("command").hidden = false; $("command").querySelector("code").textContent = run.start_again; }
  document.body.classList.toggle("alone", is); document.querySelector("main").inert = is;
};
$("command").querySelector("button").onclick = async (event) => { try { await navigator.clipboard.writeText(run.start_again); event.target.textContent = "Copied"; } catch { getSelection().selectAllChildren($("command").querySelector("code")); } };
const simulated = () => run.simulated !== false;
/** What is in the gels for certain, and what is not: the program knows it. Without its word: all steps before the one in which the run was broken off. */
function inside() {
  if (run.gel) return Object.fromEntries(["sure", "unsure"].map((name) => [name, { wells: run.gel[name].wells, ladders: [...run.gel[name].ladders, ...(run.gel[name].ladders_start ?? []).map(([gel, line]) => [gel, line, "start"])] }]));
  const of = (steps) => ({ wells: steps.flatMap((step) => step.wells), ladders: [...steps.filter((step) => step.line_of_ladder && !step.into_tube).map((step) => step.line_of_ladder),
    ...steps.flatMap((step) => step.wells).filter(([gel, line, well]) => run.plan.ladders.some((one) => one.at === "start" && one.ladder && one.gel === gel && one.line === line && well === 1)).map(([gel, line]) => [gel, line, "start"])] }), steps = run.plan?.steps ?? [];
  return { sure: of(steps.slice(0, run.done ?? Math.max(0, run.step - 1))), unsure: of(steps.slice((run.unsure ?? run.step) - 1, run.unsure ?? run.step)) };
}

// ---- the choices

const note = (words) => { $("note").textContent = words; $("note").hidden = !words; };

function take(next, how) {
  plan = next;
  if (!plan.wells.length) return form.says(plan.messages);          // nothing to draw: the last picture stays
  stage.show(plan, how); order.show(plan); form.showPlan(plan); deck.show(plan);
}

async function change(what) {
  choices = { ...choices, ...what };
  note("");
  form.showChoices(choices);
  asking?.abort();
  const mineNow = asking = new AbortController();
  $("start").disabled = true;
  try {
    take(await talk.plan(choices, mineNow.signal));
    gone(false);
  } catch (error) {
    if (error.name === "AbortError") return;
    if (error instanceof talk.Wrong) form.says([{ level: "stop", field: error.field, text: error.message }]);
    else gone(true);
  }
}

// ---- the run

async function look() {
  clearTimeout(timer);
  try {
    const before = run, wasGone = document.body.classList.contains("alone");
    run = await talk.run(); run.start_again ??= before.start_again;
    gone(false);
    if (!run.plan && run.choices && (GOES_ON.includes(run.state) || OVER.includes(run.state))) run.plan = before.number === run.number && before.plan || await talk.plan(wordsOf(run.choices));
    if (!choices || wasGone && !GOES_ON.includes(run.state)) await begin();
    if (GOES_ON.includes(run.state)) delete sessionStorage.seen;
    if (run.viewer && (mine || run.state === "ready" && !run.step)) { location.href = run.viewer; return; }
    if (GOES_ON.includes(run.state) || OVER.includes(run.state) && nameOf(run) !== sessionStorage.seen) follow(before);
    else if (document.body.dataset.view !== "choose") choose();
    if (run.state === "none" && run.text && run.text !== before.text) note(run.text);
  } catch (error) {
    if (error instanceof talk.Wrong) { view("choose"); form.says([{ level: "stop", field: error.field, text: error.message }]); if (error.field === "tips") deck.unknown(error.message); }
    else { if (!(error instanceof talk.Gone)) console.error(error); gone(true); }
  }
  timer = setTimeout(look, run.state === "starting" ? 300 : GOES_ON.includes(run.state) ? 1000 : 5000);
}
function follow(before) {
  if (document.body.dataset.view !== "run" || before.state === "none") { view("run"); if (run.plan) { stage.show(run.plan, { flow: false }); order.show(run.plan); deck.show(run.plan); } }
  runs.show(run, inside());
  if (!run.plan) return;
  if (run.state === "finished") order.whole(true); else if (OVER.includes(run.state)) order.broken(run.step, inside()); else order.follow(run.step);
}
async function begin() {
  const last = await talk.lastPlan();
  choices = wordsOf(last.choices);
  form.showChoices(choices); take(last, { flow: false });
}
function choose() { view("choose"); if (plan?.wells.length) take(plan, { flow: false }); }

async function start() {
  $("start").disabled = true;
  try {
    await talk.start(choices, document.documentElement.dataset.theme);
    mine = true; deck.clear();
    await look();
  } catch (error) {
    if (error instanceof talk.Gone) return gone(true);
    note(error.message);
    $("start").disabled = false;
  }
}
function when() {                                   // the sheet says honestly what it is
  const day = (new Date(run.ended ?? Date.now())).toLocaleDateString("en-GB", { dateStyle: "long" });
  if (document.body.dataset.view !== "run" || !OVER.includes(run.state) || !run.step && run.state !== "finished") return `Plan of ${new Date().toLocaleDateString("en-GB", { dateStyle: "long" })}.`;
  if (run.state !== "finished") return `Plan of ${day}. The ${simulated() ? "simulated " : ""}run was broken off in step ${run.step} of ${run.of}.`;
  return simulated() ? `Plan of ${day}, tried on the simulated robot${run.remarks?.length ? ", with a remark" : ""}.` : `Loaded on ${new Date(run.ended ?? Date.now()).toLocaleString("en-GB", { dateStyle: "long", timeStyle: "short" })}.`;
}
function paper() {
  const here = document.body.dataset.view === "run" && run.plan, broken = here && run.step && ["stopped", "failed"].includes(run.state) ? inside() : null;
  if (!(here || plan)?.wells.length) return;
  const words = !broken ? here && run.remarks?.join(" ") || "" : [["In the gel", broken.sure], ["Not sure", broken.unsure]].map(([name, some]) => [name, runs.inWords(run.plan, some)]).filter(([, some]) => some).map((one) => one.join(": ") + ".").join(" ") || "Nothing is in the gel.";
  map.open(here || plan, when(), broken, words);
}

form.listen(change);
stage.listen({ point: order.say, strips: (n) => change({ strips: Math.max(2, n) }), ladder: (gel, line, value, end) => { const name = end ? "ladders_start" : "ladders", all = [...choices[name]]; all[(gel - 1) * 2 + line - 1] = value; change({ [name]: all }); } });
const racks = async (which, slot) => { try { take(await (which === "new" ? talk.newRack : talk.oldRack)(slot)); } catch (error) { if (error instanceof talk.Gone) gone(true); else note(error.message); } };
deck.listen(racks, form.count);
runs.listen({ rack: async (slot) => { await back(); deck.renew(slot); }, stop: async () => { try { run = { ...run, ...await talk.stop() }; } catch (error) { if (error instanceof talk.Gone) gone(true); } look(); }, robot: () => { location.href = run.viewer; }, map: paper, again: () => back() });
async function back() { mine = false; sessionStorage.seen = nameOf(run); if (run.step) deck.clear(); view("choose"); await begin(); }
$("start").onclick = start;
for (const one of document.querySelectorAll(".map")) one.onclick = paper;
document.querySelector(".theme").onclick = () => { localStorage.theme = document.documentElement.dataset.theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark"; };
let size = "";
new ResizeObserver(([{ contentRect: { width, height } }]) => { const now = `${width}x${height}`; if (now !== size && size && width) { stage.again(); order.again(); } size = now; }).observe($("stage"));

look();
