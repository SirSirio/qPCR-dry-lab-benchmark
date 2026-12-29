// The big picture: racks and gels as they stand on the deck, what belongs together, and the samples that flow into their wells.
import * as draw from "./draw.js";

const $ = (id) => document.getElementById(id);
const BESIDE = 9, BETWEEN = 6;                      // mm: between two gels, between racks and gel when the racks stand behind it
const calm = matchMedia("(prefers-reduced-motion: reduce)");

let plan = null, place = null, samples = new Map(), flowing = [], onPoint = () => {}, pointing = null, handlers = {};

export const stripOf = (sample) => plan.strips.find((strip) => strip.numbers.includes(sample));

/** Where everything stands, in pixels of the stage. One gel: the racks beside it, the steps below them. Two gels: the racks behind them, as on the deck. */
function arrange(gels, some = false) {            // some: words stand under the racks
  const box = $("stage"), W = box.clientWidth, H = box.clientHeight, em = parseFloat(getComputedStyle(box).fontSize), head = Math.round(em * 2.3), clamp = (low, value, high) => Math.max(low, Math.min(value, high));
  const { width, depth } = draw.STAND, whole = 4 * draw.RACK.apart;
  if (gels === 1 && W >= 560 && W > H * 0.72) {
    const foot = Math.round(em * 3.2), gap = clamp(18, W * 0.028, 40), least = clamp(270, W * (W > 1000 ? 0.31 : 0.345), 540), side = Math.min(W - least - gap, (H - head - foot) * width / depth, 1060);
    const racks = Math.min(W - gap - side, Math.max(least, side * 0.72)), left = Math.max(0, (W - racks - gap - side) / 2), s = racks / whole, big = side / width, down = head + draw.RACK.depth * s;
    return { mode: "beside", head, racks: [[left, down, s]], gels: [[left + racks + gap, head + depth * big, big]], left, right: left + racks + gap + side,
      steps: { left, top: down + em * (some ? 1.9 : 1.2), width: racks, height: H - down - em * (some ? 1.9 : 1.2) }, foot: { left: left + racks + gap, top: head + depth * big + em * 0.6, width: side } };
  }
  const foot = Math.round(em * 3.4), ratio = 0.7, wide = gels * width + (gels - 1) * BESIDE, high = depth + BETWEEN + draw.RACK.depth * ratio;
  const s = Math.max(1.2, Math.min(W / wide, (H - head - foot) / high, 8)), left = (W - wide * s) / 2, x = (gel) => left + (gel - 1) * (width + BESIDE) * s, down = head + draw.RACK.depth * ratio * s, front = down + (BETWEEN + depth) * s;
  return { mode: "behind", head, racks: [1, 2].slice(0, gels).map((gel) => [x(gel), down, s * ratio]), gels: [1, 2].slice(0, gels).map((gel) => [x(gel), front, s]), left, right: left + wide * s,
    steps: { left, top: front + em * 0.7, width: wide * s, height: foot - em * 0.7 }, foot: null };
}
const at = ([x, y, s], [dx, dy]) => [x + dx * s, y - dy * s, s];

/** Places in the picture, for the pipette, the lines and the drops: [x, y, pixels for one mm]. */
export const where = {
  tube(sample) { const strip = stripOf(sample); return at(place.racks[strip.gel - 1], draw.tubeAt(strip, strip.numbers.indexOf(sample) + 1)); },
  well: ([gel, line, well]) => at(place.gels[gel - 1], draw.wellAt(line, well)),
  ladderWell: ([gel, line], end) => at(place.gels[gel - 1], end === "start" ? draw.wellAt(line, 1) : draw.ladderAt(line)),
  bigTube(name) { const [x, y] = draw.bigTubeAt(name); return at(place.racks[0], [draw.BUFFER_RACK_X + x, y]); },
  buffer(tube) { const [x, y] = draw.bufferAt(tube); return at(place.racks[0], [draw.BUFFER_RACK_X + x, y]); },
};

export function listen(more) { handlers = more; onPoint = more.point; }
export const again = () => plan && show(plan, { flow: false });            // the window has another size

/** Draw a plan. If strips were added, their samples flow into their wells. */
export function show(next, { flow = true } = {}) {
  const before = plan, gels = Math.max(...next.wells.map((well) => well.gel)), same = before && Math.max(...before.wells.map((well) => well.gel)) === gels;
  const added = flow && same ? next.strips.filter((strip) => strip.there && !before.strips.find((one) => one.strip === strip.strip)?.there) : [];
  stopFlowing();
  plan = next; document.body.dataset.gels = gels; place = arrange(gels, plan.strips.some((strip) => strip.empty?.length));
  samples = new Map(plan.wells.filter((well) => well.sample).map((well) => [well.sample, well]));
  const picture = $("picture"), group = ([x, y, s], inside, more = "") => `<g transform="translate(${x.toFixed(1)} ${y.toFixed(1)}) scale(${s.toFixed(4)})"${more}>${inside}</g>`;
  let out = draw.paints("big");
  for (let gel = 1; gel <= gels; gel++) {
    const racks = [1, 2, 3].map((k) => plan.strips.filter((strip) => strip.gel === gel && strip.rack === k)).map((both, k) => draw.rack("big", k * draw.RACK.apart, 0, both)).join("");
    out += `<g class="${gel === 2 && flow && before && !same ? "arrives" : ""}">` + group(place.racks[gel - 1], racks + notUsed(gel, place.racks[gel - 1][2]) + (gel === 1 ? draw.bufferRack("big", draw.BUFFER_RACK_X, 0, plan) : "")) + group(place.gels[gel - 1], draw.gel("big", 0, 0, gel, plan)) + "</g>";
  }
  const kept = document.activeElement?.closest?.("#picture [data-sample]");
  picture.innerHTML = out + '<g id="over"></g><g id="pipette"></g>';
  $("stage").dataset.mode = place.mode;
  put($("heads"), { left: place.left, top: 0, width: place.right - place.left, height: place.head }); $("heads").style.setProperty("--racks", (place.mode === "beside" ? place.foot.left - place.left : 0) + "px");
  put($("steps"), place.steps); if (place.foot) put($("below"), place.foot); else $("below").removeAttribute("style");
  (place.mode === "beside" ? $("stage") : $("steps")).append($("below"));
  names(kept?.dataset.sample, kept?.classList.contains("tube") ? ".tube" : ".well");
  ladderChoices();
  for (const strip of added) flowIn(strip, added.length);
}
/** Under the racks, in words: which tubes are not used, because a ladder takes the place of their sample. */
function notUsed(gel, s) {
  const some = plan.strips.filter((strip) => strip.gel === gel).flatMap((strip) => strip.empty ?? []);
  return some.length ? draw.text(0.5, 13 / s, 12.5 / s, "not-used-words", `${some.length > 1 ? "Tubes" : "Tube"} ${some.join(" and ")} ${some.length > 1 ? "are" : "is"} not used`) : "";
}
const put = (one, box) => { for (const [name, value] of Object.entries(box)) one.style[name] = `${value.toFixed(1)}px`; };

function names(focus, kept) {                       // for the keyboard and for who listens to the page: one tube and one well, the arrow keys go to the others
  const first = { ".tube": true, ".well": true };
  for (const [number, well] of samples) for (const kind of [".tube", ".well"]) {
    const one = $("picture").querySelector(`${kind}[data-sample="${number}"]`);
    one.setAttribute("role", "img"); one.setAttribute("aria-label", tell(number, well));
    canBeReached(one, first[kind]); first[kind] = false;
  }
  if (focus) $("picture").querySelector(`${kept}[data-sample="${focus}"]`)?.focus({ preventScroll: true });
}
const canBeReached = (one, yes) => { one.tabIndex = yes ? 0 : -1; one.setAttribute("aria-hidden", !yes); };
const tell = (number, well) => `Sample ${number}: strip ${well.strip}, tube ${well.tube} from the front, goes into gel ${well.gel}, line ${well.line}, well ${well.well}`;

// ---- the ladder is chosen where it goes

function ladderChoices() {
  const box = $("ladders"), kept = document.activeElement?.name, places = plan.ladders.filter((one) => one.possible);
  box.innerHTML = places.map((one) => {
    const first = one.at === "start", [x, y, s] = where.ladderWell([one.gel, one.line], one.at), name = `ladder-${draw.ladderKey(one)}`, number = plan.wells.find((well) => well.gel === one.gel && well.line === one.line && well.well === 1).number;
    const long = (ladder) => first ? `${ladder} in place of sample ${number}` : `${ladder} at the end of the line`;
    return `<div class="at-well${first ? " first" : ""}" role="radiogroup" aria-label="Gel ${one.gel}, line ${one.line}: ${first ? `well ${number}, sample or ladder` : "ladder well"}" style="left:${(x + (first ? Math.max(5, Math.min(14, 51 - 9.4 * Math.max(11.5, Math.min(18, 3.1 * s)) / s)) : 14) * s).toFixed(1)}px;top:${(y + (first ? 1.9 : -1.2) * s).toFixed(1)}px;--mm:${s.toFixed(2)}px">`
      + [["none", first ? "sample" : "no", first ? `Sample ${number} stays` : "No ladder"], ["ladder_1", "L1", long("Ladder 1")], ["ladder_2", "L2", long("Ladder 2")]].map(([value, short, long]) =>
        `<label title="${long}" class="${value}"><input type="radio" name="${name}" value="${value}" aria-label="${long}" ${one.choice === value ? "checked" : ""}><span>${short}</span></label>`).join("") + "</div>";
  }).join("");
  if (kept) box.querySelector(`[name="${kept}"]:checked`)?.focus();
}
$("ladders").addEventListener("change", (event) => { const [, gel, line, end] = event.target.name.split("-"); handlers.ladder(+gel, +line, event.target.value, end); });

// ---- the samples of a new strip go to their wells

function flowIn(strip, together) {
  if (calm.matches) return;
  const over = $("picture").querySelector("#over");
  strip.numbers.forEach((number, k) => {
    const well = samples.get(number), from = where.tube(number), to = where.well([well.gel, well.line, well.well]), wait = k * 22 + (together > 1 ? (strip.strip % 6) * 55 : 0), long = 620;
    over.insertAdjacentHTML("beforeend", draw.circle(0, 0, 1.6 * to[2], `drop ${draw.shade(strip.strip)}`));
    const drop = over.lastElementChild, marks = $("picture").querySelectorAll(`.well[data-sample="${number}"], [data-lane="${number}"]`);
    marks.forEach((mark) => mark.classList.add("coming"));
    const middle = [(from[0] + to[0]) / 2, Math.min(from[1], to[1]) + Math.abs(from[1] - to[1]) * 0.35];
    const way = drop.animate([{ transform: `translate(${from[0]}px,${from[1]}px)`, opacity: 0 }, { transform: `translate(${from[0]}px,${from[1] + 2}px)`, opacity: 1, offset: 0.12 },
      { transform: `translate(${middle[0]}px,${middle[1]}px)`, opacity: 1, offset: 0.55 }, { transform: `translate(${to[0]}px,${to[1]}px) scale(.55)`, opacity: 1 }], { duration: long, delay: wait, easing: "cubic-bezier(.45,.05,.3,1)", fill: "both" });
    way.onfinish = () => { drop.remove(); marks.forEach((mark) => mark.classList.remove("coming")); };
    flowing.push(way);
  });
}
function stopFlowing() { for (const way of flowing) way.cancel(); flowing = []; }

// ---- pointing: a tube and its well belong together, and so do a ladder's tube, its well and its step

/** What belongs to a sample (its number) or to a ladder (its key, see draw.ladderKey): the marks in the picture, the ends of the line, the words. */
function belongs(what) {
  const well = samples.get(what), one = plan.ladders.find((some) => some.ladder && draw.ladderKey(some) === what);
  if (well) return { marks: `[data-sample="${what}"], [data-lane="${what}"]`, from: where.tube(what), radius: 4.2, to: where.well([well.gel, well.line, well.well]), words: tell(what, well) + "." };
  if (!one) return null;
  const name = `Ladder ${one.ladder.at(-1)}`, first = plan.wells.find((some) => some.gel === one.gel && some.line === one.line && some.well === 1).number;
  return { marks: `[data-ladder="${what}"], [data-lane="${what}"], [data-tube="${one.ladder}"] .tube`, from: where.bigTube(one.ladder), radius: 6.6, to: where.ladderWell([one.gel, one.line], one.at),
    words: one.at === "start" ? `${name} goes straight into well ${first}, in place of sample ${first}. Tube ${first} is not used.` : `${name} goes into the narrow well at the end of gel ${one.gel}, line ${one.line}.` };
}
export function point(what) {
  if (what === pointing && what) return;
  pointing = what;
  const picture = $("picture"), over = picture.querySelector("#over"), found = belongs(what), busy = picture.classList.contains("playing");
  picture.querySelectorAll(".hot").forEach((one) => one.classList.remove("hot"));
  picture.classList.toggle("pointing", !!found && !busy);
  over?.querySelector("#link")?.remove();
  if (busy) return;
  if (!found) return onPoint(null);
  picture.querySelectorAll(found.marks).forEach((one) => one.classList.add("hot"));
  const a = found.from, b = found.to, long = Math.hypot(b[0] - a[0], b[1] - a[1]), way = [(b[0] - a[0]) / long, (b[1] - a[1]) / long];
  over.insertAdjacentHTML("beforeend", `<path id="link" d="M${a[0] + way[0] * found.radius * a[2]} ${a[1] + way[1] * found.radius * a[2]}L${b[0] - way[0] * 6 * b[2]} ${b[1] - way[1] * 6 * b[2]}"/>`);
  onPoint(found.words, what);
}
const numberOf = (event) => { const number = +(event.target.closest?.("[data-sample]")?.dataset.sample ?? 0); return samples.has(number) ? number : null; };
/** The key of the ladder under the pointer; a tube that is not used stands for the ladder that takes its place. */
function ladderOf(event) {
  const one = event.target.closest?.("[data-ladder], .not-used"), well = one?.dataset.sample && plan.wells.find((some) => some.number === +one.dataset.sample);
  return well ? draw.ladderKey([well.gel, well.line, "start"]) : one?.dataset.ladder ?? null;
}
$("picture").addEventListener("pointerover", (event) => point(numberOf(event) ?? ladderOf(event)));
$("picture").addEventListener("pointerleave", () => point(null));
$("picture").addEventListener("focusin", (event) => point(numberOf(event)));
$("picture").addEventListener("focusout", () => point(null));
$("picture").addEventListener("click", (event) => { const strip = event.target.closest("[data-strip]"); if (strip && !strip.classList.contains("there")) handlers.strips(+strip.dataset.strip); });
$("picture").addEventListener("keydown", (event) => {
  const by = { ArrowUp: 1, ArrowDown: -1, ArrowRight: 24, ArrowLeft: -24 }[event.key], number = numberOf(event);
  if (!by || !number) return;
  event.preventDefault();
  let next = number + by;                           // over the empty wells
  while (Math.abs(by) === 1 && next > 0 && next <= 96 && !samples.has(next)) next += by;
  const kind = event.target.classList.contains("tube") ? ".tube" : ".well", one = samples.has(next) && $("picture").querySelector(`${kind}[data-sample="${next}"]`);
  if (one) { canBeReached(one, true); one.focus(); canBeReached(event.target, false); }
});

// ---- how far a run is: which wells are full and which tubes are done. null = everything is in its place

export function progress(done) {
  const picture = $("picture");
  if (done) { stopFlowing(); picture.querySelectorAll(".drop").forEach((one) => one.remove()); picture.querySelectorAll(".coming").forEach((one) => one.classList.remove("coming")); }
  picture.classList.toggle("playing", !!done);
  if (!done) { picture.querySelector("#pipette").innerHTML = ""; return; }
  picture.querySelectorAll(".well.there").forEach((one) => { const n = +one.dataset.sample; one.classList.toggle("in", done.wells.has(n)); one.classList.toggle("unsure", done.unsure.has(n)); });
  picture.querySelectorAll(".well-lane.there").forEach((one) => { const name = one.dataset.lane; one.classList.toggle("in", done.wells.has(+name) || done.ladders.has(name)); });
  picture.querySelectorAll(".strip .tube").forEach((one) => one.classList.toggle("out", done.tubes.has(+one.dataset.sample)));
  picture.querySelectorAll(".ladder-well").forEach((one) => { one.classList.toggle("in", done.ladders.has(one.dataset.ladder)); one.classList.toggle("unsure", done.unsure.has(one.dataset.ladder)); });
  picture.querySelectorAll("[data-buffer]").forEach((one) => one.classList.toggle("in", +one.dataset.buffer <= done.buffer));
}
export function pipette(at, tips, name, { opacity = 1, ruler = false } = {}) {
  const box = $("picture").querySelector("#pipette");
  if (!at) { box.innerHTML = ""; return; }
  const kind = `${tips}-${name}`;
  if (box.dataset.kind !== kind || !box.firstChild) { box.innerHTML = draw.pipette(tips, name); box.dataset.kind = kind; }
  box.setAttribute("transform", `translate(${at[0].toFixed(2)} ${at[1].toFixed(2)}) scale(${at[2].toFixed(3)})`); box.setAttribute("opacity", opacity.toFixed(2)); box.classList.toggle("measured", ruler);
}
