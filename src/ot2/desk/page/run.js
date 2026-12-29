// A run that goes on, or is over: one card in the place of the choices. The list of steps and the gel stand beside it.
import { minutes } from "./order.js";

const $ = (id) => document.getElementById(id);
const button = (id, words, name = "") => `<button type="button" data-do="${id}" class="${name}">${words}</button>`;
const put = (html) => { if ($("run-body").dataset.html !== html) { $("run-body").innerHTML = html; $("run-body").dataset.html = html; } };
let began = 0, shown = null, sure = 0, last = null;

/** What stands in these wells, in words: "2 ladders; samples 1 to 16", "samples 17 to 23, odd numbers". */
export function inWords(plan, { wells, ladders }) {
  const numbers = plan.wells.filter((one) => wells.some(([gel, line, well]) => one.gel === gel && one.line === line && one.well === well)).filter((one) => one.sample).map((one) => one.number).sort((a, b) => a - b), parts = [];
  const long = (k, by) => { let n = 1; while (numbers[k + n] === numbers[k] + n * by) n++; return n; };
  for (let k = 0; k < numbers.length;) {
    let one = long(k, 1); const two = long(k, 2), odd = two >= 3 && two > one;
    if (!odd && one > 1 && long(k + one - 1, 2) >= 3) one--;              // 1 ... 16, 17, 19, 21, 23: the 17 belongs to the others
    const n = odd ? two : one;
    parts.push(`${numbers[k]}${n > 1 ? ` to ${numbers[k + n - 1]}` : ""}${odd ? (numbers[k] % 2 ? ", odd numbers" : ", even numbers") : ""}`); k += n;
  }
  return [ladders.length && `${ladders.length} ${ladders.length > 1 ? "ladders" : "ladder"}`, parts.length && `${numbers.length > 1 ? "samples" : "sample"} ${parts.join("; ")}`].filter(Boolean).join("; ");
}

/** `inside`: what is in the gels, { sure, unsure }, each with wells and ladders. */
export function show(run, inside) {
  last = [run, inside];
  const { plan, state } = run, step = plan?.steps[run.step - 1], many = plan?.wells.some((well) => well.gel === 2), simulated = run.simulated !== false, gels = many ? "gels" : "gel";
  const begun = run.step > 0, over = state === "stopped" || state === "failed";
  $("run").dataset.state = state; $("run").classList.toggle("remark", state === "finished" && !!run.remarks?.length);
  $("run-title").textContent = { starting: "The robot gets ready", ready: "The robot waits", running: `The robot loads the ${gels}`, paused: "The run stands still", finished: run.remarks?.length ? "Loaded, with a remark" : `The ${simulated ? "simulated " : ""}${gels} ${many ? "are" : "is"} loaded`,
    stopped: begun ? `Stopped in step ${run.step} of ${run.of}` : "The run was stopped", failed: begun ? `Broken off in step ${run.step} of ${run.of}` : "The run did not begin" }[state];
  if (state === "starting") {
    const long = Math.max(2, Math.round(run.starts_in ?? 7));
    if (shown !== run.number + state) { began = performance.now(); put(`<p class="big">About ${long} seconds.</p><div class="line" style="--long:${long}s"><i></i></div><p>Then this page turns into the 3D view, and the run begins by itself.</p><p class="hint" id="still"></p>`); }
    if (performance.now() - began > 1000 * long + 6000) $("still").textContent = "It takes a little longer this time.";
  } else if (state === "finished") put(run.remarks?.length ? `<div class="says-warning"><p>${run.remarks.map((one) => one[0].toUpperCase() + one.slice(1)).join("<br>")}</p></div>` + `<p>${simulated ? "Nothing real was loaded. " : ""}The picture shows the plan.</p>` + button("map", "Print the gel map", "main") + (run.viewer ? button("robot", `Look at the ${gels} in 3D`) : "") + button("again", "New gel run")
    : `<p>${simulated ? `So your ${gels} would look: every sample in its well. Nothing real was loaded.` : "Every sample is in its well, as the picture shows."} The map helps you at the bench.</p>` + button("map", "Print the gel map", "main") + (run.viewer ? button("robot", `Look at the ${gels} in 3D`) : "") + button("again", "New gel run"));
  else if (over && begun) {
    const full = plan ? inWords(plan, inside.sure) : "", open = plan ? inWords(plan, inside.unsure) : "";
    put((state === "failed" ? `<div class="says-stop"><p>${run.text}</p></div>` : "") + `${full || open ? `<dl>${full ? `<dt>In the ${gels}</dt><dd>${full}</dd>` : ""}${open ? `<dt class="open">Not sure</dt><dd>${open}</dd>` : ""}</dl><p class="hint">${simulated ? "Nothing real was loaded, so a new run begins with empty gels." : `Look at the ${gels} before you load again.`} Tips that were taken count as used.</p>` : `<p>Nothing is in the ${gels} yet. Tips that were taken count as used.</p>`}`
      + (full || open ? button("map", "Print the gel map", "main") : "") + (run.viewer ? button("robot", "Look at the robot") : "") + button("again", "New gel run", full || open ? "" : "main"));
  } else if (over) {
    const slot = run.slot;
    put((state === "failed" ? `<div class="says-stop"><p>${run.text || "The robot cannot do this run."}</p></div>` : "") + (run.details ? `<details><summary>Details</summary><pre>${String(run.details).replace(/[&<]/g, (c) => ({ "&": "&amp;", "<": "&lt;" })[c])}</pre></details>` : "") + "<p>Nothing was loaded, and no tip was used.</p>"
      + (slot ? `<button type="button" data-do="rack" data-slot="${slot}" class="main">New rack in slot ${slot}</button>` : "") + button("again", "Back to the choices", slot ? "" : "main"));
  } else {
    const really = performance.now() < sure, waits = state === "ready";
    put(waits ? "<p>It begins when the 3D view is open.</p>" + (run.viewer ? button("robot", "Open the 3D view", "main") : "") + button("stop", "Do not run", "quiet")
      : `<p class="big">${step ? step.short : "It begins now"}</p><div class="line"><i style="transform:scaleX(${run.of ? run.step / run.of : 0})"></i></div><p class="side"><span>Step ${run.step} of ${run.of}</span><b>${run.seconds_left ? minutes(run.seconds_left) + " left" : ""}</b></p>${state === "paused" ? "<p>It was paused in the 3D view, and goes on there.</p>" : ""}`
        + (run.viewer ? button("robot", "To the robot", "main") : "") + button("stop", really ? (inside.sure.wells.length + inside.sure.ladders.length + inside.unsure.wells.length + inside.unsure.ladders.length ? `Really stop? The ${gels} ${many ? "stay" : "stays"} half loaded` : "Really stop?") : "Stop the run", "quiet"));
  }
  const words = step && !over && state !== "finished" ? `Step ${run.step} of ${run.of}: ${step.short}` : $("run-title").textContent;
  if ($("spoken").textContent !== words) $("spoken").textContent = words;
  shown = run.number + state;
}
export const listen = (does) => $("run-body").addEventListener("click", (event) => {
  const one = event.target.closest("[data-do]"), what = one?.dataset.do;
  if (what === "stop" && last[0].state !== "ready" && performance.now() >= sure) { sure = performance.now() + 5000; show(...last); setTimeout(() => $("run").offsetParent && show(...last), 5100); }
  else if (what) { sure = 0; does[what](one.dataset.slot); }
});
