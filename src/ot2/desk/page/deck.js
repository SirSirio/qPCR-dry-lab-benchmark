// What the person puts on the deck: a map that fills while one ticks, the list, and the next thing in both.
import * as draw from "./draw.js";
import { message } from "./form.js";

const $ = (id) => document.getElementById(id);
const TIPS = { tips_10: "Tip columns", tips_11: "Single tips" };
const keyOf = (thing) => thing.kind === "tips" ? thing.id : [thing.id, thing.what, thing.amount, thing.kind === "strips" ? plan.strips.filter((strip) => strip.slot === thing.slot).flatMap((strip) => strip.empty ?? []).join("-") : ""].join("|");     // another amount: look again
let ticked = new Set(JSON.parse(sessionStorage.ticked ?? "[]")), plan = null, renewed = new Set(), rack = () => {}, counted = () => {};

export const listen = (more, count) => { rack = more; counted = count; };
export const clear = () => { ticked = new Set(); renewed = new Set(); keep(); };
const keep = () => { sessionStorage.ticked = JSON.stringify([...ticked]); };

export function show(next) {
  plan = next;
  const things = plan.deck, coming = things.find((thing) => !ticked.has(keyOf(thing))), is = (id) => things.some((thing) => thing.id === id && ticked.has(keyOf(thing)));
  counted(things.filter((thing) => ticked.has(keyOf(thing))).length, things.length);
  $("things").innerHTML = things.map((thing) => row(thing, thing === coming)).join("");
  map(is, coming);
  const now = $("things").querySelector(".says-stop") ?? $("things").querySelector(".next"), box = $("things");
  if (now && box.scrollHeight > box.clientHeight) box.scrollTop = Math.max(0, now.offsetTop - box.clientHeight / 2);
}

/** The memory of the tips cannot be read: new racks repair it. */
export const unknown = (text) => { $("things").innerHTML = `<li>${message({ level: "stop", text })}</li><li><button type="button" data-new="10">New rack in slot 10</button></li><li><button type="button" data-new="11">New rack in slot 11</button></li>`; };

function row(thing, next) {
  const on = ticked.has(keyOf(thing)), tips = thing.kind === "tips" ? plan.tips[thing.slot] : null, stop = tips && plan.messages.find((one) => one.field === "tips" && one.slot === thing.slot);
  const amount = tips ? `${tips.needed} needed` : thing.amount, empty = thing.kind === "strips" ? plan.strips.filter((strip) => strip.slot === thing.slot && strip.rack === plan.strips.find((one) => `strips_${one.strip}` === thing.id).rack).flatMap((strip) => strip.empty ?? []) : [];
  const note = tips ? `${stop ? "only " : ""}${tips.free} left` : empty.length ? `tube ${empty.join(" and ")} is not used` : thing.note;
  return `<li class="${on ? "on" : ""}${next ? " next" : ""}${stop ? " few" : ""}" data-thing="${thing.id}" data-kind="${thing.kind}"${empty.length ? " data-empty" : ""}><label><input type="checkbox" ${on ? "checked" : ""} data-key="${keyOf(thing)}"><span class="tick" aria-hidden="true"></span><span class="slot-number" title="Slot ${thing.slot}"><i>slot </i>${thing.slot}</span>`
    + `<span class="what">${tips ? TIPS[thing.id] ?? thing.what : thing.what}${note ? `<small>${note}</small>` : ""}</span><span class="amount${/\d/.test(amount) ? "" : " words"}">${amount}</span></label>`
    + (tips ? renewed.has(thing.slot) ? `<button type="button" data-old="${thing.slot}">Undo</button>` : `<button type="button" data-new="${thing.slot}" class="${stop ? "main" : ""}">New rack</button>` : "") + (stop ? message({ level: "stop", text: `Put a new rack into slot ${thing.slot}.` }) : "") + "</li>";
}

function map(is, coming) {
  const svg = $("deck-map"), at = draw.slotAt, small = { small: true }, state = (id) => `class="thing${is(id) ? " on" : ""}" data-thing="${id}"`, full = new Set(plan.deck.map((thing) => thing.slot));
  svg.setAttribute("viewBox", `-4 -4 ${draw.DECK.width + 8} ${draw.DECK.depth + 8}`);
  let out = draw.paints("small") + Array.from({ length: 12 }, (_, k) => draw.slotPlate(k + 1)).join("");
  for (let slot = 1; slot < 12; slot++) if (!full.has(slot) && !(slot > 3 && slot < 6 && full.has(slot - 3))) { const [x, y] = at(slot); out += draw.text(x + 63.9, y - 34, 26, "slot-name", slot); }
  const [tx, ty] = at(12); out += draw.rect(tx + 5, ty - 80, 118, 75, 4, "trash") + draw.text(tx + 64, ty - 37, 17, "trash-name", "Trash");
  for (const slot of ["10", "11"]) if (plan.tips[slot]) out += `<g ${state("tips_" + slot)}>${draw.tipRack(...at(+slot), plan.tips[slot])}</g>`;
  for (const left of plan.strips.filter((strip) => strip.side === "left")) {      // the racks always stand there, also the empty ones
    const both = plan.strips.filter((strip) => strip.slot === left.slot && strip.rack === left.rack), [x, y] = at(left.slot);
    out += `<g ${left.there ? state(`strips_${left.strip}`) : 'class="thing empty"'}>${draw.rack("small", x + (left.rack - 1) * draw.RACK.apart, y, both, small)}</g>`;
  }
  const [bx, by] = at(7), extras = ["buffer_strip", "buffer", "ladder_1", "ladder_2"].filter((id) => plan.deck.some((thing) => thing.id === id));
  out += `<g class="thing extras${extras.length && extras.every(is) ? " on" : ""}">${draw.bufferRack("small", bx + draw.BUFFER_RACK_X, by, plan, small)}</g>`;
  for (const thing of plan.deck.filter((one) => one.kind === "gel")) out += `<g ${state(thing.id)}>${draw.gel("small", ...at(thing.slot), thing.slot, plan, small)}</g>`;
  for (const slot of full) {
    const [x, y] = at(slot), done = plan.deck.filter((thing) => thing.slot === slot).every((thing) => is(thing.id));
    out += `<g class="badge${done ? " done" : ""}">${draw.circle(x + 111, y - 16, 14, "")}${done ? `<path d="M${x + 104.5} ${y - 16}l4.6 5l8.6 -10"/>` : draw.text(x + 111, y - 8.8, 20, "", slot)}</g>`;
  }
  if (coming) out += draw.slotFrame(coming.slot, coming.id);
  svg.innerHTML = out;
}

$("things").addEventListener("change", (event) => { const key = event.target.dataset.key; event.target.checked ? ticked.add(key) : ticked.delete(key); keep(); show(plan); [...$("things").querySelectorAll("input")].find((one) => one.dataset.key === key)?.focus({ preventScroll: true }); });
export const renew = (slot) => { renewed.add(+slot); return rack("new", slot); };
document.addEventListener("click", (event) => { const { new: fresh, old } = event.target.dataset ?? {}; if (fresh) renew(fresh); if (old) { renewed.delete(+old); rack("old", old); } });
