// The choices at the left: what is chosen, and what the program says to it, each remark at its own field.
import { tubeFromTheSide, shade } from "./draw.js";
import { minutes } from "./order.js";

const $ = (id) => document.getElementById(id);
const FIELDS = ["strips", "in_tube", "to_load", "buffer", "ladders_start"];
const WHERE = { strips: "the strips", in_tube: "sample volume", to_load: "volume for the wells", buffer: "the loading buffer", ladders: "the ladders", ladders_start: "the ladders at the left ends", tips: "new tips are needed" };
let limits = { strips: [2, 12], in_tube: [1, 200], to_load: [1, 19] }, choices = null, change = () => {}, time = "", counted = [0, 0], stops = [];

export const listen = (more) => { change = more; };
export const message = (one, more = "") => `<div class="says-${one.level}"><svg viewBox="0 0 20 20" aria-hidden="true">${one.level === "stop" ? '<circle cx="10" cy="10" r="9"/>' : '<path d="M10 1.5L19.2 18H.8Z"/>'}<path d="M10 6v5.4M10 14.3v.6" class="mark"/></svg><div>${one.level === "warning" ? inShort(one.text) : one.text}${more}</div></div>`;
/** A warning is short: its first sentence. The others open with "Why". */
function inShort(text) {
  const [, first, rest] = text.match(/^(.*?[.!?])\s+(?=[A-Z])(.*)$/s) ?? [];
  return rest ? `<details><summary>${first} <u>Why</u></summary>${rest}</details>` : text;
}

$("picker").innerHTML = [0, 1, 2, 3, 4, 5].map((rack) => `<span class="pair">${[1, 2].map((side) => { const n = rack * 2 + side; return `<b data-strip="${n}" class="${shade(n)}"></b>`; }).join("")}</span>`).join("");

/** At once, before the program has answered. */
export function showChoices(next) {
  choices = next;
  $("strips").textContent = choices.strips;
  for (const one of $("picker").querySelectorAll("[data-strip]")) one.classList.toggle("there", +one.dataset.strip <= choices.strips);
  for (const name of ["in_tube", "to_load"]) if (document.activeElement !== $(name)) $(name).value = choices[name];
  for (const one of document.getElementsByName("buffer")) one.checked = one.value === choices.buffer;
}

export function showPlan(plan) {
  limits = plan.limits ?? limits;
  $("title").textContent = plan.title;
  $("tube").innerHTML = tubeFromTheSide(plan.volumes, plan.choices);
  let mixed = false;
  for (const [name, end] of [["ladder", "end"], ["ladder_start", "start"]]) {           // the wells are named by the numbers beside them: "left" and "right" alone could be misread
    const some = plan.ladders.filter((one) => one.possible && (one.at ?? "end") === end), same = some.every((one) => one.choice === some[0].choice);
    const beside = some.map((one) => plan.wells.filter((well) => well.gel === one.gel && well.line === one.line).at(end === "start" ? 0 : -1).number);
    for (const one of document.getElementsByName(name)) one.checked = same && one.value === some[0]?.choice;
    $(name + "-name").querySelector("span").textContent = (beside.length > 2 ? "" : end === "start" ? "at " : "beside ") + beside.join(", "); mixed ||= !same;
  }
  $("ladder-hint").textContent = mixed ? "the wells differ, see the gel" : "single wells: at the gel";
  time = plan.steps.length ? minutes(plan.seconds) : "";
  says(plan.messages);
}

/** How much is on the deck: stands beside Start. */
export function count(done, all) { counted = [done, all]; besideStart(); }

function besideStart() {
  const [done, all] = counted;
  $("start").disabled = stops.length > 0;
  $("time").innerHTML = stops.length ? `<b class="not-yet">Not yet</b><span>${stops.length > 1 ? "look at the red remarks" : stops[0]}</span>`
    : `<b>${time}</b><span class="${done === all ? "all-there" : ""}">${done === all ? "all is on the deck" : `${done} of ${all} on the deck`}</span>`;
}

/** As long as something stops the run, only that is said; the fields of the other remarks keep their colour. */
export function says(messages) {
  const stop = messages.filter((one) => one.level === "stop");
  for (const name of FIELDS) {
    const some = messages.filter((one) => one.field === name), box = $("says-" + name), words = (stop.length ? some.filter((one) => one.level === "stop") : some).map((one) => message(one)).join("");
    if (box.words !== words) { box.innerHTML = words; box.words = words; }
    $(name)?.closest(".number")?.setAttribute("data-says", some.some((one) => one.level === "stop") ? "stop" : some.length ? "warning" : "");
    if ($(name)?.tagName === "INPUT") $(name).setAttribute("aria-invalid", some.some((one) => one.level === "stop"));
  }
  stops = [...new Set(stop.map((one) => WHERE[one.field] ?? one.text))];
  besideStart();
  const form = document.querySelector("form"), first = form.querySelector(".says-stop") ?? form.querySelector(".says-warning");
  if (first && form.scrollHeight > form.clientHeight + 1) form.scrollTop = Math.max(0, first.offsetTop + first.offsetHeight - form.clientHeight + 10);
}

const clean = (value) => value.trim().replace(",", ".");
for (const name of ["in_tube", "to_load"]) {
  $(name).addEventListener("input", (event) => change({ [name]: clean(event.target.value) }));
  $(name).addEventListener("focus", (event) => event.target.select());
  $(name).addEventListener("keydown", (event) => { const by = { ArrowUp: 1, ArrowDown: -1 }[event.key]; if (by) { event.preventDefault(); step(name, by); event.target.value = choices[name]; } });
}
function step(name, by) {
  const [low, high] = limits[name], now = Number(choices[name]) || low;
  change({ [name]: Math.max(low, Math.min(high, now + by)) });
}
document.querySelector("form").addEventListener("click", (event) => { const by = event.target.closest("[data-by]"); if (by) step(by.closest("[data-field]").dataset.field, +by.dataset.by); });
$("buffer").addEventListener("change", (event) => change({ buffer: event.target.value }));
$("ladder").addEventListener("change", (event) => change({ ladders: Array(4).fill(event.target.value) }));
$("ladder_start").addEventListener("change", (event) => change({ ladders_start: Array(4).fill(event.target.value) }));

const pick = (event) => { const one = document.elementFromPoint(event.clientX, event.clientY)?.closest("#picker [data-strip]"); if (one) { const n = Math.max(limits.strips[0], +one.dataset.strip); if (n !== choices.strips) change({ strips: n }); } };
$("picker").addEventListener("pointerdown", (event) => { pick(event); $("picker").setPointerCapture(event.pointerId); });
$("picker").addEventListener("pointermove", (event) => { if (event.buttons) pick(event); });
