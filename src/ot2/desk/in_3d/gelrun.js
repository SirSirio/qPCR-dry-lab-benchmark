// The 3D page of a gel run, see __init__.py. It moves nothing of PyLabRobot's page: a class on the body hides its tools, and "More" shows them.
// The gel map is drawn by the page's own draw.js with its own colours. It stands in a shadow root, so the two pages cannot disturb each other.

import { gel as drawGel, paints, STAND } from "./draw.js";

const ASK_MS = 400;
const MORE = "gel-run-more"; // open or not, for the page after a reload
const theme = document.body.dataset.theme;
const made = (html) => Object.assign(document.createElement("template"), { innerHTML: html.trim() }).content.firstElementChild;

// ---- the bar at the top

const brand = document.querySelector(".navbar-brand");
brand.replaceChildren(made("<span>Gel run</span>"), made('<small title="Nothing real moves.">Simulated robot</small>'));
brand.removeAttribute("href");

const more = made('<button id="gel-more" class="lab-btn" type="button" aria-expanded="false" title="The tools of PyLabRobot\u2019s viewer, and the tree of all things">More</button>');
const open = (yes) => {
  document.body.classList.toggle("gel-more", yes);
  more.setAttribute("aria-expanded", String(yes));
  sessionStorage.setItem(MORE, yes ? "yes" : "");
  window.dispatchEvent(new Event("resize"));
};
more.addEventListener("click", () => open(!document.body.classList.contains("gel-more")));
document.querySelector("nav.navbar .container-fluid").append(more);
open(sessionStorage.getItem(MORE) === "yes");
document.getElementById("lab-workflow-title").textContent = "Steps";

// ---- the gel map

const plan = await (await fetch("/gelrun/plan.json")).json();
const css = (await (await fetch("/gelrun/picture.css")).text()).replaceAll(":root", ":host").replaceAll('[data-theme="dark"]', ':host([data-theme="dark"])');
const gels = [...new Set(plan.wells.map((well) => well.gel))];
const samples = plan.wells.filter((well) => well.sample).length;
const GAP = 6;
const wide = gels.length * STAND.width + (gels.length - 1) * GAP;

const box = made(`<section id="gel-map" aria-label="Gel map"><header><button type="button" aria-expanded="true" title="Fold it, or open it"><b>Gel map</b></button><span id="gel-map-count" role="status" title="So many samples are in the gel."></span></header><div></div></section>`);
box.style.setProperty("--gels", gels.length);
const inside = box.lastElementChild.attachShadow({ mode: "open" });
box.lastElementChild.dataset.theme = theme;
inside.innerHTML = `<style>${css}
  :host { display: block; }
  svg { display: block; width: 100%; height: auto; }
  text { font-family: "Segoe UI", system-ui, sans-serif; }
  .running, .on-stand, .smear { display: none; }
  .dye { opacity: 1 !important; stroke-width: 1.7; } /* so small, one must still see it */
  .in .dye { fill: var(--dye); stroke: var(--dye); }
  .now .dye { fill: var(--now); stroke: var(--dye); } /* on its way */
  .well:not(.in, .now) .dye, .ladder-well:not(.in, .now) .dye { fill: var(--empty); stroke: none; }
  .well:not(.there) .dye, .ladder-well:not(.ladder_1, .ladder_2) .dye { opacity: .4 !important; }
</style><svg id="picture" class="playing" viewBox="0 0 ${wide} ${STAND.depth}" role="img" aria-label="The gels from above, front at the bottom">
  ${paints("map")}${gels.map((gel, k) => drawGel("map", k * (STAND.width + GAP), STAND.depth, gel, plan, { small: true })).join("")}</svg>`;
document.querySelector(".content main").append(box);

const FOLDED = "gel-run-map"; // for the page after a reload
const fold = (yes) => {
  box.classList.toggle("folded", yes);
  box.querySelector("button").setAttribute("aria-expanded", String(!yes));
  sessionStorage.setItem(FOLDED, yes ? "yes" : "");
};
box.querySelector("button").addEventListener("click", () => fold(!box.classList.contains("folded")));
fold(sessionStorage.getItem(FOLDED) === "yes");

const wellsOf = (some) => new Set(some.wells.map(([gel, line, well]) => 48 * (gel - 1) + 24 * (line - 1) + well));
const firstOf = (some) => new Set(some.ladders_start.map(([gel, line]) => 48 * (gel - 1) + 24 * (line - 1) + 1)); // a ladder in the place of a sample
const laddersOf = (some) => new Set(some.ladders.map((one) => one.join("-")));
let last = "";
function draw({ sure, unsure }) {
  const [full, now] = [wellsOf(sure), wellsOf(unsure)];
  const [first, comingFirst] = [firstOf(sure), firstOf(unsure)];
  const [ladders, coming] = [laddersOf(sure), laddersOf(unsure)];
  for (const one of inside.querySelectorAll(".well")) {
    const number = +one.dataset.sample;
    one.classList.toggle("in", full.has(number) || first.has(number));
    one.classList.toggle("now", now.has(number) || comingFirst.has(number));
  }
  for (const one of inside.querySelectorAll(".ladder-well")) {
    one.classList.toggle("in", ladders.has(one.dataset.ladder));
    one.classList.toggle("now", coming.has(one.dataset.ladder));
  }
  document.getElementById("gel-map-count").textContent = `${full.size} of ${samples}`;
}

for (;;) {
  if (!document.hidden) {
    try {
      const text = await (await fetch("/gelrun/gel.json")).text();
      if (text !== last) draw(JSON.parse((last = text)));
    } catch {
      // The run is over, and its program has ended. The map stays as it is.
    }
  }
  await new Promise((done) => setTimeout(done, ASK_MS));
}
