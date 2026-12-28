// The big picture: racks and gels as they stand on the deck, what belongs together, and the samples that flow into their wells.
import * as draw from "./draw.js";

const $ = (id) => document.getElementById(id);
const GAP = 6, BESIDE = 7, EDGE = 3;                // mm: between rack and gel, between the two gels, room for shadows
const calm = matchMedia("(prefers-reduced-motion: reduce)");

let plan = null, drawnFor = "", samples = new Map(), flowing = [], onPoint = () => {}, pointing = null;
let handlers = {};

const rackX = (gel) => EDGE + (gel - 1) * (draw.STAND.width + BESIDE);
const rackY = EDGE + draw.RACK.depth;
const gelY = rackY + GAP + draw.STAND.depth;
export const stripOf = (sample) => plan.strips.find((strip) => strip.numbers.includes(sample));

/** Places in the picture, for the pipette, the lines and the drops. */
export const where = {
  tube(sample) { const strip = stripOf(sample), [x, y] = draw.tubeAt(strip, strip.numbers.indexOf(sample) + 1); return [rackX(strip.gel) + x, rackY - y]; },
  well([gel, line, well]) { const [x, y] = draw.wellAt(line, well); return [rackX(gel) + x, gelY - y]; },
  ladderWell([gel, line]) { const [x, y] = draw.ladderAt(line); return [rackX(gel) + x, gelY - y]; },
  bigTube(name) { const [x, y] = draw.bigTubeAt(name); return [EDGE + draw.BUFFER_RACK_X + x, rackY - y]; },
  buffer(tube) { const [x, y] = draw.bufferAt(tube); return [EDGE + draw.BUFFER_RACK_X + x, rackY - y]; },
};

export function listen(more) { handlers = more; onPoint = more.point; }

/** Draw a plan. If strips were added, their samples flow into their wells. */
export function show(next, { flow = true } = {}) {
  const before = plan, gels = Math.max(...next.wells.map((well) => well.gel)), size = `${gels}`;
  const added = before && flow && size === drawnFor ? next.strips.filter((strip) => strip.there && !before.strips.find((one) => one.strip === strip.strip)?.there) : [];
  stopFlowing();
  plan = next;
  samples = new Map(plan.wells.filter((well) => well.sample).map((well) => [well.sample, well]));
  const picture = $("picture"), width = gels * draw.STAND.width + (gels - 1) * BESIDE + 2 * EDGE, depth = gelY + EDGE;
  if (size !== drawnFor) {
    picture.setAttribute("viewBox", `0 0 ${width} ${depth}`);
    $("stage").style.setProperty("--wide", width); $("stage").style.setProperty("--high", depth);
    document.body.dataset.gels = gels;
  }
  let out = draw.paints("big");
  for (let gel = 1; gel <= gels; gel++) {
    const racks = [1, 2, 3].map((k) => plan.strips.filter((strip) => strip.gel === gel && strip.rack === k));
    out += `<g class="${gel === 2 && size !== drawnFor && before ? "arrives" : ""}">` + racks.map((both, k) => draw.rack("big", rackX(gel) + k * draw.RACK.apart, rackY, both)).join("")
      + (gel === 1 ? draw.bufferRack("big", rackX(1) + draw.BUFFER_RACK_X, rackY, plan) : "") + draw.gel("big", rackX(gel), gelY, gel, plan) + "</g>";
  }
  const kept = document.activeElement?.closest?.("#picture [data-sample]");
  picture.innerHTML = out + '<g id="over"></g><g id="pipette"></g>';
  drawnFor = size;
  names(kept?.dataset.sample);
  ladderChoices(width, depth);
  for (const strip of added) flowIn(strip, added.length);
}

function names(focus) {                             // for the keyboard and for who listens to the page
  const first = { ".tube": true, ".well": true };
  for (const [number, well] of samples) for (const kind of [".tube", ".well"]) {
    const one = $("picture").querySelector(`${kind}[data-sample="${number}"]`);
    one.setAttribute("role", "img"); one.setAttribute("aria-label", tell(number, well));
    one.tabIndex = first[kind] ? 0 : -1; first[kind] = false;
  }
  if (focus) $("picture").querySelector(`.well[data-sample="${focus}"]`)?.focus();
}
const tell = (number, well) => `Sample ${number}: strip ${well.strip}, tube ${well.tube} from the front, goes into gel ${well.gel}, line ${well.line}, well ${well.well}`;

// ---- the ladder is chosen where it goes

function ladderChoices(width, depth) {
  const box = $("ladders"), kept = document.activeElement?.name, places = plan.ladders.filter((one) => one.possible);
  box.innerHTML = places.map((one) => {
    const [x, y] = where.ladderWell([one.gel, one.line]), name = `ladder-${one.gel}-${one.line}`;
    return `<div class="at-well" role="radiogroup" aria-label="Ladder for gel ${one.gel}, line ${one.line}" style="left:${(x + 10.5) / width * 100}%;top:${y / depth * 100}%"><b aria-hidden="true">Ladder</b>`
      + [["none", "no", "No ladder"], ["ladder_1", "1", "Ladder 1"], ["ladder_2", "2", "Ladder 2"]].map(([value, short, long]) =>
        `<label title="${long}"><input type="radio" name="${name}" value="${value}" aria-label="${long}" ${one.choice === value ? "checked" : ""}><span>${short}</span></label>`).join("") + "</div>";
  }).join("");
  if (kept) box.querySelector(`[name="${kept}"]:checked`)?.focus();
}
$("ladders").addEventListener("change", (event) => { const [, gel, line] = event.target.name.split("-"); handlers.ladder(+gel, +line, event.target.value); });

// ---- the samples of a new strip go to their wells

function flowIn(strip, together) {
  if (calm.matches) return;
  const over = $("picture").querySelector("#over");
  strip.numbers.forEach((number, k) => {
    const well = samples.get(number), from = where.tube(number), to = where.well([well.gel, well.line, well.well]), wait = k * 22 + (together > 1 ? (strip.strip % 6) * 55 : 0), long = 620;
    over.insertAdjacentHTML("beforeend", draw.circle(0, 0, 1.7, `drop ${draw.shade(strip.strip)}`));
    const drop = over.lastElementChild, mark = $("picture").querySelector(`.well[data-sample="${number}"]`);
    mark.classList.add("coming");
    const middle = [(from[0] + to[0]) / 2 - 3, (from[1] + to[1]) / 2];
    const way = drop.animate([{ transform: `translate(${from[0]}px,${from[1]}px)`, opacity: 0 }, { transform: `translate(${from[0]}px,${from[1] + 2}px)`, opacity: 1, offset: 0.12 },
      { transform: `translate(${middle[0]}px,${middle[1]}px)`, opacity: 1, offset: 0.55 }, { transform: `translate(${to[0]}px,${to[1]}px) scale(.5)`, opacity: 1 }], { duration: long, delay: wait, easing: "cubic-bezier(.45,.05,.3,1)", fill: "both" });
    way.onfinish = () => { drop.remove(); mark.classList.remove("coming"); };
    flowing.push(way);
  });
}
function stopFlowing() { for (const way of flowing) way.cancel(); flowing = []; }

// ---- pointing: a tube and its well belong together

export function point(number) {
  if (number === pointing && number) return;
  pointing = number;
  const picture = $("picture"), over = picture.querySelector("#over"), well = samples.get(number), busy = picture.classList.contains("playing");
  picture.querySelectorAll(".hot").forEach((one) => one.classList.remove("hot"));
  picture.classList.toggle("pointing", !!well && !busy);
  over?.querySelector("#link")?.remove();
  if (busy) return;
  if (!well) return onPoint(null);
  picture.querySelectorAll(`[data-sample="${number}"]`).forEach((one) => one.classList.add("hot"));
  const a = where.tube(number), b = where.well([well.gel, well.line, well.well]), long = Math.hypot(b[0] - a[0], b[1] - a[1]), way = [(b[0] - a[0]) / long, (b[1] - a[1]) / long];
  over.insertAdjacentHTML("beforeend", `<path id="link" d="M${a[0] + way[0] * 4.2} ${a[1] + way[1] * 4.2}L${b[0] - way[0] * 2} ${b[1] - way[1] * 2}"/>`);
  onPoint(tell(number, well) + ".");
}
const numberOf = (event) => { const number = +(event.target.closest?.("[data-sample]")?.dataset.sample ?? 0); return samples.has(number) ? number : null; };
$("picture").addEventListener("pointerover", (event) => point(numberOf(event)));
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
  if (one) { event.target.tabIndex = -1; one.tabIndex = 0; one.focus(); }
});

// ---- how far a run is: which wells are full and which tubes are done. null = everything is in its place

export function progress(done) {
  const picture = $("picture");
  if (done) { stopFlowing(); picture.querySelectorAll(".drop").forEach((one) => one.remove()); picture.querySelectorAll(".coming").forEach((one) => one.classList.remove("coming")); }
  picture.classList.toggle("playing", !!done);
  if (!done) { picture.querySelector("#pipette").innerHTML = ""; return; }
  picture.querySelectorAll(".well.there").forEach((one) => { const n = +one.dataset.sample; one.classList.toggle("in", done.wells.has(n)); one.classList.toggle("fresh", done.fresh.has(n)); });
  picture.querySelectorAll(".strip .tube").forEach((one) => one.classList.toggle("out", done.tubes.has(+one.dataset.sample)));
  picture.querySelectorAll(".ladder-well").forEach((one) => one.classList.toggle("in", done.ladders.has(one.dataset.ladder)));
  picture.querySelectorAll("[data-buffer]").forEach((one) => one.classList.toggle("in", +one.dataset.buffer <= done.buffer));
}
export function pipette(at, tips, name, { opacity = 1, ruler = false } = {}) {
  const box = $("picture").querySelector("#pipette");
  if (!at) { box.innerHTML = ""; return; }
  const kind = `${tips}-${name}`;
  if (box.dataset.kind !== kind || !box.firstChild) { box.innerHTML = draw.pipette(tips, name); box.dataset.kind = kind; }
  box.setAttribute("transform", `translate(${at[0].toFixed(2)} ${at[1].toFixed(2)})`); box.setAttribute("opacity", opacity.toFixed(2)); box.classList.toggle("measured", ruler);
}
