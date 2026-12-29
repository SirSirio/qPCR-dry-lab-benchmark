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

// ---- the gel map

const plan = await (await fetch("/gelrun/plan.json")).json();
const css = (await (await fetch("/gelrun/picture.css")).text()).replaceAll(":root", ":host").replaceAll('[data-theme="dark"]', ':host([data-theme="dark"])');
const gels = [...new Set(plan.wells.map((well) => well.gel))];
const samples = plan.wells.filter((well) => well.sample).length;
const GAP = 6;
const wide = gels.length * STAND.width + (gels.length - 1) * GAP;

const box = made(`<section id="gel-map" aria-label="Gel map"><header><b>Gel map</b><span id="gel-map-count" role="status"></span></header><div></div></section>`);
box.style.setProperty("--gels", gels.length);
const inside = box.lastElementChild.attachShadow({ mode: "open" });
box.lastElementChild.dataset.theme = theme;
inside.innerHTML = `<style>${css}
  :host { display: block; }
  svg { display: block; width: 100%; height: auto; }
  text { font-family: "Segoe UI", system-ui, sans-serif; }
  .well.now .pit, .ladder-well.now .pit { stroke: var(--now); stroke-width: 1.3; }
  .running, .on-stand { display: none; }
</style><svg id="picture" class="playing" viewBox="0 0 ${wide} ${STAND.depth}" role="img" aria-label="The gels from above, front at the bottom">
  ${paints("map")}${gels.map((gel, k) => drawGel("map", k * (STAND.width + GAP), STAND.depth, gel, plan, { small: true })).join("")}</svg>`;
document.querySelector(".content main").append(box);

const wellsOf = (some) => new Set(some.wells.map(([gel, line, well]) => 48 * (gel - 1) + 24 * (line - 1) + well));
const laddersOf = (some) => new Set(some.ladders.map((one) => one.join("-")));
let last = "";
function draw({ sure, unsure }) {
  const [full, now] = [wellsOf(sure), wellsOf(unsure)];
  const [ladders, coming] = [laddersOf(sure), laddersOf(unsure)];
  for (const one of inside.querySelectorAll(".well.there")) {
    one.classList.toggle("in", full.has(+one.dataset.sample));
    one.classList.toggle("now", now.has(+one.dataset.sample));
  }
  for (const one of inside.querySelectorAll(".ladder-well")) {
    one.classList.toggle("in", ladders.has(one.dataset.ladder));
    one.classList.toggle("now", coming.has(one.dataset.ladder));
  }
  document.getElementById("gel-map-count").textContent = `${full.size} of ${samples} samples loaded`;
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
