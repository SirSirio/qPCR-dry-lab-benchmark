// What the person puts on the deck: a map that fills while one ticks, the list, and the next thing in both.
import * as draw from "./draw.js";

const $ = (id) => document.getElementById(id);
const keyOf = (thing) => [thing.id, thing.what, thing.amount].join("|");        // another amount: look again
let ticked = new Set(JSON.parse(sessionStorage.ticked ?? "[]")), plan = null, renewed = new Set(), rack = () => {};

export const listen = (more) => { rack = more; };
export const clear = () => { ticked = new Set(); renewed = new Set(); keep(); };
const keep = () => { sessionStorage.ticked = JSON.stringify([...ticked]); };

export function show(next) {
  plan = next;
  const things = plan.deck, coming = things.find((thing) => !ticked.has(keyOf(thing))), is = (id) => things.some((thing) => thing.id === id && ticked.has(keyOf(thing)));
  const done = things.filter((thing) => ticked.has(keyOf(thing))).length;
  $("done").textContent = done === things.length ? "All there" : `${done} of ${things.length}`;
  $("deck").classList.toggle("ready", done === things.length);
  $("things").innerHTML = things.map((thing) => row(thing, thing === coming)).join("");
  map(is, coming);
  const now = $("things").querySelector(".next"), box = $("things");
  if (now && box.scrollHeight > box.clientHeight) box.scrollTo({ top: now.offsetTop - box.clientHeight / 3, behavior: "smooth" });
}

function row(thing, next) {
  const on = ticked.has(keyOf(thing)), tips = thing.kind === "tips" ? plan.tips[thing.slot] : null;
  const few = tips && plan.messages.some((one) => one.field === "tips" && one.slot === thing.slot);
  const note = thing.note;
  return `<li class="${on ? "on" : ""}${next ? " next" : ""}" data-thing="${thing.id}"><label><input type="checkbox" ${on ? "checked" : ""} data-key="${keyOf(thing)}"><span class="tick" aria-hidden="true"></span><span class="slot-number" title="Slot ${thing.slot}"><i>slot </i>${thing.slot}</span>`
    + `<span class="what">${thing.what}${note ? `<small>${note}</small>` : ""}</span><span class="amount">${thing.amount}</span></label>`
    + (tips ? `<p class="rack-line${few ? " few" : ""}"><span>${few ? "only " : ""}${tips.free} ${tips.unit} left</span>${renewed.has(thing.slot) ? `<button type="button" data-old="${thing.slot}">Undo</button>` : ""}<button type="button" data-new="${thing.slot}">New rack</button></p>` : "") + "</li>";
}

function map(is, coming) {
  const svg = $("deck-map"), at = draw.slotAt, small = { small: true }, state = (id) => `class="thing${is(id) ? " on" : ""}" data-thing="${id}"`;
  svg.setAttribute("viewBox", `-4 -4 ${draw.DECK.width + 8} ${draw.DECK.depth + 8}`);
  let out = draw.paints("small") + Array.from({ length: 12 }, (_, k) => draw.slotPlate(k + 1)).join("");
  const full = new Set(plan.deck.map((thing) => thing.slot));
  for (let slot = 1; slot < 12; slot++) if (!full.has(slot) && !(slot > 3 && slot < 6 && full.has(slot - 3))) { const [x, y] = at(slot); out += draw.text(x + 63.9, y - 34, 26, "slot-name", slot); }
  const [tx, ty] = at(12); out += draw.rect(tx + 5, ty - 80, 118, 75, 4, "trash") + draw.text(tx + 64, ty - 37, 15, "trash-name", "Trash");
  for (const slot of ["10", "11"]) if (plan.tips[slot]) out += `<g ${state("tips_" + slot)}>${draw.tipRack(...at(+slot), plan.tips[slot])}</g>`;
  for (const thing of plan.deck.filter((one) => one.kind === "strips")) {
    const left = plan.strips.find((strip) => `strips_${strip.strip}` === thing.id), [x, y] = at(thing.slot);       // named after the left strip of its rack
    const both = plan.strips.filter((strip) => strip.slot === left.slot && strip.rack === left.rack);
    out += `<g ${state(thing.id)}>${draw.rack("small", x + (both[0].rack - 1) * draw.RACK.apart, y, both, small)}</g>`;
  }
  const [bx, by] = at(7), extras = ["buffer_strip", "buffer", "ladder_1", "ladder_2"].filter((id) => plan.deck.some((thing) => thing.id === id));
  if (extras.length) out += `<g class="thing extras${extras.every(is) ? " on" : ""}">${draw.bufferRack("small", bx + draw.BUFFER_RACK_X, by, plan, small)}</g>`;
  for (const thing of plan.deck.filter((one) => one.kind === "gel")) out += `<g ${state(thing.id)}>${draw.gel("small", ...at(thing.slot), thing.slot, plan, small)}</g>`;
  for (const slot of full) { const [x, y] = at(slot); out += `<g class="badge">${draw.circle(x + 113, y - 14, 12, "")}${draw.text(x + 113, y - 7.6, 18, "", slot)}</g>`; }
  if (coming) out += draw.slotFrame(coming.slot, coming.id);
  svg.innerHTML = out;
}

$("things").addEventListener("change", (event) => { const key = event.target.dataset.key; event.target.checked ? ticked.add(key) : ticked.delete(key); keep(); show(plan); [...$("things").querySelectorAll("input")].find((one) => one.dataset.key === key)?.focus(); });
for (const box of [$("things"), $("says-start")]) box.addEventListener("click", (event) => { const { new: fresh, old } = event.target.dataset; if (fresh) { renewed.add(+fresh); rack("new", fresh); } if (old) { renewed.delete(+old); rack("old", old); } });
