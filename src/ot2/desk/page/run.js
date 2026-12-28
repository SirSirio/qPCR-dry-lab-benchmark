// A run that goes on, or is over: takes the place of the choices.
import { minutes } from "./order.js";

const $ = (id) => document.getElementById(id);
const TITLE = { starting: "The robot gets ready", ready: "The robot is ready", running: "The robot loads the gel", paused: "The run stands still", finished: "The gel is loaded", failed: "The run has stopped" };
const button = (id, words, name = "") => `<button type="button" data-do="${id}" class="${name}">${words}</button>`;
let shown = "", began = 0, sure = false, last = null;

export function show(run) {
  last = run;
  const plan = run.plan, step = plan?.steps[run.step - 1], many = plan?.wells.some((well) => well.gel === 2);
  $("run-title").textContent = run.state === "finished" && many ? "The gels are loaded" : TITLE[run.state];
  if (run.state === "failed" && !run.step) $("run-title").textContent = "The run did not begin";
  $("run").dataset.state = run.state;
  if (run.state === "starting") {
    if (shown !== "starting") { began = performance.now(); $("run-body").innerHTML = `<p class="big">About ${Math.max(1, Math.round(run.starts_in ?? 8))} seconds.</p><div class="line" style="--long:${run.starts_in ?? 8}s"><i></i></div><p>Then this page turns into the 3D view, and the run begins by itself.</p><p class="hint" id="still"></p>`; }
    if (performance.now() - began > 1000 * (run.starts_in ?? 8) + 6000) $("still").textContent = "It takes a little longer this time.";
  } else if (run.state === "finished") {
    if (shown !== "finished") $("run-body").innerHTML = `<p class="big">${plan?.title ?? ""}</p><p>Every sample is in its well, as the picture shows. Take the map along to the bench.</p>` + button("map", "Print the gel map", "main") + (run.viewer ? button("robot", "Look at the gels in 3D") : "") + button("again", "New gel run");
  } else if (run.state === "failed") {
    $("run-body").innerHTML = `<p class="says-stop"><span>${run.text}</span></p><p>${run.step ? `It stopped at step ${run.step} of ${run.of}. The picture shows the wells that were loaded before it. Look at the others yourself. Tips that were taken count as used.` : "Nothing was loaded, and no tip was used."}</p>` + (run.viewer ? button("robot", "Look at the robot", "main") : "") + (run.step ? button("map", "Print the gel map") : "") + button("again", run.step ? "New gel run" : "Back to the choices", run.viewer ? "" : "main");
  } else {
    const words = run.state === "paused" ? "Paused in the 3D view." : "";
    const html = `<p class="big">${step ? step.short : "It begins now"}</p><div class="line"><i style="transform:scaleX(${run.of ? run.step / run.of : 0})"></i></div><p class="side"><span>Step ${run.step} of ${run.of}</span><b>${run.seconds_left ? minutes(run.seconds_left) + " left" : ""}</b></p>${words ? `<p>${words}</p>` : ""}` + (run.viewer ? button("robot", "To the robot", "main") : "") + button("stop", sure ? "Really stop? The gel stays half loaded" : "Stop the run", "quiet");
    if ($("run-body").dataset.html !== html) { $("run-body").innerHTML = html; $("run-body").dataset.html = html; }
  }
  if (run.state === "starting" || run.state === "finished" || run.state === "failed") delete $("run-body").dataset.html;
  shown = run.state;
}
export const listen = (does) => $("run-body").addEventListener("click", (event) => { const what = event.target.dataset.do; if (what === "stop" && !sure) { sure = true; show(last); setTimeout(() => { sure = false; }, 5000); } else if (what) { sure = false; does[what](); } });
