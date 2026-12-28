// The page: takes the choices to the program, and draws the plan that comes back. It works out nothing by itself.
import * as talk from "./talk.js";
import * as stage from "./stage.js";
import * as order from "./order.js";
import * as form from "./form.js";
import * as deck from "./deck.js";
import * as runs from "./run.js";
import * as map from "./map.js";

const $ = (id) => document.getElementById(id);
const GOES_ON = ["starting", "ready", "running", "paused"], OVER = ["finished", "failed"];
let choices = null, plan = null, run = { state: "none" }, asking = null, mine = false, timer = 0;

const listOf = (ladders) => ["1-1", "1-2", "2-1", "2-2"].map((line) => ladders[line] ?? "none");
const nameOf = (one) => String(one.number ?? one.ended ?? one.state);
const view = (name) => { document.body.dataset.view = name; };
const gone = (is) => { $("gone").hidden = !is; document.body.classList.toggle("alone", is); };

// ---- the choices

function take(next, how) {
  plan = next;
  if (!plan.wells.length) return form.says(plan.messages);          // nothing to draw: the last picture stays
  stage.show(plan, how); order.show(plan); form.showPlan(plan); deck.show(plan);
}

async function change(what) {
  choices = { ...choices, ...what };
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
    run = await talk.run();
    gone(false);
    if (!run.plan && run.choices && (GOES_ON.includes(run.state) || OVER.includes(run.state))) run.plan = before.number === run.number && before.plan || await talk.plan({ ...run.choices, ladders: listOf(run.choices.ladders) });
    if (!choices || wasGone && !GOES_ON.includes(run.state)) await begin();
    if (GOES_ON.includes(run.state)) delete sessionStorage.seen;
    if (mine && run.viewer) { location.href = run.viewer; return; }
    if (GOES_ON.includes(run.state) || OVER.includes(run.state) && nameOf(run) !== sessionStorage.seen) follow(before);
    else if (document.body.dataset.view !== "choose") choose();
    $("note").textContent = run.state === "none" ? run.text ?? "" : "";
  } catch (error) {
    if (error instanceof talk.Wrong) { view("choose"); form.says([{ level: "stop", field: error.field, slot: 10, text: error.message }]); }
    else { if (!(error instanceof talk.Gone)) console.error(error); gone(true); }
  }
  timer = setTimeout(look, GOES_ON.includes(run.state) ? 1000 : 5000);
}
function follow(before) {
  if (document.body.dataset.view !== "run" || before.state === "none") { view("run"); if (run.plan) { stage.show(run.plan, { flow: false }); order.show(run.plan); deck.show(run.plan); } }
  runs.show(run);
  if (!run.plan) return;
  if (run.state === "finished") order.whole(); else order.follow(run.step, run.state !== "failed");
}
async function begin() {
  const last = await talk.lastPlan();
  choices = { ...last.choices, ladders: listOf(last.choices.ladders) };
  form.showChoices(choices); take(last, { flow: false });
}
function choose() { view("choose"); if (plan?.wells.length) take(plan, { flow: false }); }

async function start() {
  $("start").disabled = true;
  try {
    await talk.start(choices);
    mine = true; deck.clear();
    await look();
  } catch (error) {
    if (error instanceof talk.Gone) return gone(true);
    form.says([...plan.messages, { level: "stop", field: "", text: error.message }]);
    $("says-start").innerHTML = form.message({ level: "stop", text: error.message });
    $("start").disabled = false;
  }
}
const when = () => run.ended && document.body.dataset.view === "run" ? `Loaded on ${new Date(run.ended).toLocaleString("en-GB", { dateStyle: "long", timeStyle: "short" })}.` : `Planned on ${new Date().toLocaleDateString("en-GB", { dateStyle: "long" })}, not loaded yet.`;
const paper = () => { const shown = document.body.dataset.view === "run" && run.plan || plan; if (shown?.wells.length) map.open(shown, when()); };

form.listen(change);
stage.listen({ point: order.say, strips: (n) => change({ strips: Math.max(2, n) }), ladder: (gel, line, value) => { const all = [...choices.ladders]; all[(gel - 1) * 2 + line - 1] = value; change({ ladders: all }); } });
deck.listen(async (which, slot) => { try { take(await (which === "new" ? talk.newRack : talk.oldRack)(slot)); } catch (error) { if (error instanceof talk.Gone) gone(true); else form.says([...plan?.messages ?? [], { level: "stop", field: "", text: error.message }]); } });
runs.listen({ stop: async () => { try { run = { ...run, ...await talk.stop() }; } catch (error) { if (error instanceof talk.Gone) gone(true); } look(); }, robot: () => { location.href = run.viewer; }, map: paper, again: async () => { sessionStorage.seen = nameOf(run); deck.clear(); await begin(); view("choose"); } });
$("start").onclick = start;
$("map-button").onclick = paper;
$("theme").onclick = () => { const dark = document.documentElement.dataset.theme !== "dark"; localStorage.theme = document.documentElement.dataset.theme = dark ? "dark" : "light"; $("theme").textContent = dark ? "Light" : "Dark"; };
$("theme").textContent = document.documentElement.dataset.theme === "dark" ? "Light" : "Dark";

look();
