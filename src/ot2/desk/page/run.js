// A run that goes on, or is over: one card in the place of the choices. The list of steps and the gel stand beside it.
import { minutes } from "./order.js";

const $ = (id) => document.getElementById(id);
const button = (id, words, name = "") => `<button type="button" data-do="${id}" class="${name}">${words}</button>`;
const put = (html) => { if ($("run-body").dataset.html !== html) { $("run-body").innerHTML = html; $("run-body").dataset.html = html; } };
let began = 0, shown = null, sure = 0, last = null;

/** Which samples are in these steps, in words: "samples 1 to 16", "samples 17 to 23, odd numbers", "2 ladders". */
export function inWords(plan, steps) {
  const numbers = steps.flatMap((step) => step.wells.map(([gel, line, well]) => plan.wells.find((one) => one.gel === gel && one.line === line && one.well === well).sample)).sort((a, b) => a - b);
  const ladders = steps.filter((step) => step.kind === "ladder").length, found = ladders ? [ladders === 1 ? "1 ladder" : `${ladders} ladders`] : [];
  for (let k = 0; k < numbers.length;) {
    const by = numbers[k + 1] - numbers[k] <= 2 ? numbers[k + 1] - numbers[k] : 1; let to = k;
    while (numbers[to + 1] - numbers[to] === by) to++;
    found.push(`${found.some((words) => words.startsWith("sample")) ? "" : numbers.length > 1 ? "samples " : "sample "}${numbers[k]}${to > k ? ` to ${numbers[to]}` : ""}${by === 2 ? (numbers[k] % 2 ? ", odd numbers" : ", even numbers") : ""}`); k = to + 1;
  }
  return found.join("; ");
}

export function show(run, { done, broken }) {
  last = [run, { done, broken }];
  const { plan, state } = run, step = plan?.steps[run.step - 1], many = plan?.wells.some((well) => well.gel === 2), simulated = run.simulated !== false, gels = many ? "gels" : "gel";
  const begun = run.step > 0, over = state === "stopped" || state === "failed";
  $("run").dataset.state = state;
  $("run-title").textContent = { starting: "The robot gets ready", ready: "The robot waits", running: `The robot loads the ${gels}`, paused: "The run stands still", finished: `The ${simulated ? "simulated " : ""}${gels} ${many ? "are" : "is"} loaded`,
    stopped: begun ? `Stopped in step ${run.step} of ${run.of}` : "The run was stopped", failed: begun ? `Broken off in step ${run.step} of ${run.of}` : "The run did not begin" }[state];
  if (state === "starting") {
    const long = Math.max(2, Math.round(run.starts_in ?? 7));
    if (shown !== run.number + state) { began = performance.now(); put(`<p class="big">${long} seconds, about.</p><div class="line" style="--long:${long}s"><i></i></div><p>Then this page turns into the 3D view, and the run begins by itself.</p><p class="hint" id="still"></p>`); }
    if (performance.now() - began > 1000 * long + 6000) $("still").textContent = "It takes a little longer this time.";
  } else if (state === "finished") put(`<p>${simulated ? "So your gel would look: every sample in its well. Nothing real was loaded." : "Every sample is in its well, as the picture shows."} The map helps you at the bench.</p>` + button("map", "Print the gel map", "main") + (run.viewer ? button("robot", `Look at the ${gels} in 3D`) : "") + button("again", "New gel run"));
  else if (over && begun) {
    const full = plan ? inWords(plan, plan.steps.slice(0, done)) : "", open = plan && broken ? inWords(plan, [plan.steps[broken - 1]]) : "";
    put((state === "failed" ? `<div class="says-stop"><p>${run.text}</p></div>` : "") + `<dl><dt>In the ${gels}</dt><dd>${full || "nothing yet"}</dd>${open ? `<dt class="open">Not sure</dt><dd>${open}</dd>` : ""}</dl><p class="hint">Look at the gel before you load it again. Tips that were taken count as used.</p>`
      + button("map", "Print the gel map", "main") + (run.viewer ? button("robot", "Look at the robot") : "") + button("again", "New gel run"));
  } else if (over) {
    const slot = run.slot;
    put((state === "failed" ? `<div class="says-stop"><p>${run.text || "The robot cannot do this run."}</p></div>` : "") + (run.details ? `<details><summary>Details</summary><pre>${String(run.details).replace(/[&<]/g, (c) => ({ "&": "&amp;", "<": "&lt;" })[c])}</pre></details>` : "") + "<p>Nothing was loaded, and no tip was used.</p>"
      + (slot ? `<button type="button" data-do="rack" data-slot="${slot}" class="main">New rack in slot ${slot}</button>` : "") + button("again", "Back to the choices", slot ? "" : "main"));
  } else {
    const really = performance.now() < sure, waits = state === "ready";
    put(waits ? "<p>It begins when the 3D view is open.</p>" + (run.viewer ? button("robot", "Open the 3D view", "main") : "") + button("stop", "Do not run", "quiet")
      : `<p class="big">${step ? step.short : "It begins now"}</p><div class="line"><i style="transform:scaleX(${run.of ? run.step / run.of : 0})"></i></div><p class="side"><span>Step ${run.step} of ${run.of}</span><b>${run.seconds_left ? minutes(run.seconds_left) + " left" : ""}</b></p>${state === "paused" ? "<p>It was paused in the 3D view, and goes on there.</p>" : ""}`
        + (run.viewer ? button("robot", "To the robot", "main") : "") + button("stop", really ? (begun ? `Really stop? The ${gels} ${many ? "stay" : "stays"} half loaded` : "Really stop?") : "Stop the run", "quiet"));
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
