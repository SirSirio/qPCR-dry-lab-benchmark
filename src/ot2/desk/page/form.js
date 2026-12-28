// The choices at the left: what is chosen, what the program says to it.
import { tubeFromTheSide, shade } from "./draw.js";
import { minutes } from "./order.js";

const $ = (id) => document.getElementById(id);
const FIELDS = ["strips", "in_tube", "to_load", "buffer"];
let limits = { strips: [2, 12], in_tube: [1, 200], to_load: [1, 19] }, choices = null, change = () => {};

export const listen = (more) => { change = more; };
export const message = (one) => `<p class="says-${one.level}"><svg viewBox="0 0 20 20" aria-hidden="true">${one.level === "stop" ? '<circle cx="10" cy="10" r="9"/>' : '<path d="M10 1.5L19.2 18H.8Z"/>'}<path d="M10 6v5.4M10 14.3v.6" class="mark"/></svg><span>${one.text}</span></p>`;

$("picker").innerHTML = [0, 1, 2, 3, 4, 5].map((rack) => `<span class="pair">${[1, 2].map((side) => { const n = rack * 2 + side; return `<b data-strip="${n}" class="${shade(n)}">${"<i></i>".repeat(8)}</b>`; }).join("")}</span>`).join("");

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
  const possible = plan.ladders.filter((one) => one.possible), same = possible.every((one) => one.choice === possible[0]?.choice);
  for (const one of document.getElementsByName("ladder")) one.checked = same && one.value === possible[0]?.choice;
  $("ladder-hint").textContent = same ? "For one line only: choose at the gel." : "The lines differ, see the gel.";
  $("time").innerHTML = plan.steps.length ? `<b>${minutes(plan.seconds)}</b> robot time` : "";
  says(plan.messages);
}

/** Every remark stands at its field; below, beside Start, stands why it cannot begin. */
export function says(messages) {
  for (const name of FIELDS) {
    const some = messages.filter((one) => one.field === name);
    $("says-" + name).innerHTML = some.map(message).join("");
    $(name)?.closest(".number")?.setAttribute("data-says", some.some((one) => one.level === "stop") ? "stop" : some.length ? "warning" : "");
    if ($(name)?.tagName === "INPUT") $(name).setAttribute("aria-invalid", some.some((one) => one.level === "stop"));
  }
  const PLACE = { strips: "the strips", in_tube: "the sample volume", to_load: "the volume for the wells", buffer: "the loading buffer", ladders: "the ladders", tips: "tips" };
  const stops = [...new Set(messages.filter((one) => one.level === "stop").map((one) => PLACE[one.field] ?? one.text))];
  const tips = messages.find((one) => one.field === "tips"), others = stops.filter((words) => words !== PLACE.tips);
  $("says-start").innerHTML = (others.length ? message({ level: "stop", text: `Not yet: look at ${others.join(" and ")}.` }) : "")
    + (tips ? message({ level: "stop", text: `${tips.text} <button type="button" data-new="${tips.slot}">New rack in slot ${tips.slot}</button>` }) : "");
  $("start").disabled = stops.length > 0;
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

const pick = (event) => { const one = document.elementFromPoint(event.clientX, event.clientY)?.closest("#picker [data-strip]"); if (one) { const n = Math.max(limits.strips[0], +one.dataset.strip); if (n !== choices.strips) change({ strips: n }); } };
$("picker").addEventListener("pointerdown", (event) => { $("picker").setPointerCapture(event.pointerId); pick(event); });
$("picker").addEventListener("pointermove", (event) => { if (event.buttons) pick(event); });
