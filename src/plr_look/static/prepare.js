// The first picture. A graphics card must build a program for every kind of surface, and with an empty cache that takes seconds, in which
// the page stands still. So nothing is drawn until all models are here and all programs are built, and the page says so.
// While <body> has the class `plr-preparing`, other additions can hold back what needs the picture (Play in our run panel).

import { drawQuick } from "./surface.js";

const LONGEST_MS = 60000; // then it goes on in any case
const NO_NEWS_MS = 10000; // a file that does not come must not stop everything
const SMOOTH_MS = 120; // a frame that is faster shows that all is built

const card = document.createElement("div");
card.id = "plr-look-preparing";
card.setAttribute("role", "status");
card.textContent = "Preparing the picture \u2026";
document.body.classList.add("plr-preparing");
document.querySelector("main").append(card);

const wait = (ms) => new Promise((done) => setTimeout(done, ms));
// A page in the background gets no frames, so do not wait for ever.
const frame = () => Promise.race([new Promise((done) => requestAnimationFrame(done)), wait(500)]);

/** From now on the viewer works as ever, only without drawing its scene. (The room that metal reflects is drawn before, see light.js.) */
export function hold({ renderer, view }) {
  const draw = renderer.render;
  renderer.render = (scene, camera) => (scene === view ? undefined : draw.call(renderer, scene, camera));
}

/** `released` is called when the drawing begins. `quick`: also build the programs for the quick way of drawing, see surface.js. */
export async function firstPicture({ renderer, view, camera }, drawn, { applyQuality, invalidate, qualityNow, qualityPinned, sceneArrived }, released, quick) {
  const end = performance.now() + LONGEST_MS;
  try {
    await models(drawn, end);
    for (let k = 0; k < 2; k++) { // our own changes to the scene are made before a frame
      invalidate();
      await frame();
    }
    await Promise.race([build(renderer, view, camera, drawn, quick), wait(Math.max(0, end - performance.now()))]);
  } catch (error) {
    console.warn("the picture could not be prepared; it is built while it is drawn", error);
  } finally {
    delete renderer.render;
    // Slow frames until now say nothing about the computer: the viewer shall not have a lower quality for them.
    if (qualityPinned === null && qualityNow() > 0) applyQuality(0);
    sceneArrived();
    released();
  }
  for (let last = performance.now(), k = 0; k < 20 && performance.now() < end; k++) {
    invalidate();
    await frame();
    const now = performance.now();
    if (k > 2 && now - last < SMOOTH_MS) break;
    last = now;
  }
  sceneArrived();
  document.body.classList.remove("plr-preparing");
  card.remove();
}

async function models(drawn, end) {
  let news = performance.now();
  let before = -1;
  while (performance.now() < Math.min(end, news + NO_NEWS_MS)) {
    const wanted = drawn.meshes.filter(({ model }) => model.mesh?.url);
    const here = wanted.filter((entry) => entry.modelDrawn).length;
    if (drawn.meshes.length && here === wanted.length) return;
    if (here !== before) news = performance.now();
    before = here;
    card.textContent = `Preparing the picture \u2026 ${here} of ${wanted.length} models`;
    await wait(60);
  }
}

/** All programs, also for what stands behind the camera or is hidden now. `_getFrameBufferTarget`: the programs must be for the picture that is drawn later. */
async function build(renderer, view, camera, drawn, quickToo) {
  card.textContent = "Preparing the picture \u2026";
  await frame();
  const changed = [];
  const show = (thing, name, value) => {
    if (thing[name] === value) return;
    changed.push([thing, name, thing[name]]);
    thing[name] = value;
  };
  // Hidden now, but not for ever: what stands inside a machine. The boxes of things that have a model never come.
  const later = new Set(drawn.meshes.flatMap((entry) => (entry.shutIn && !entry.modelDrawn ? [entry.mesh, ...entry.overlays] : [])));
  for (const { meshes } of drawn.modelMeshes) for (const mesh of meshes) later.add(mesh);
  view.traverse((part) => {
    if (!part.isMesh) return;
    show(part, "frustumCulled", false);
    if (later.has(part)) show(part, "visible", true);
  });
  const { wear } = await import("./window.js"); // not at the top: it loads modules of the viewer, see plr_look.js
  const before = renderer.getRenderTarget();
  const built = [];
  const { tryOut } = await import("./glass.js");
  // Also with the window and with glass, and as it is drawn while something moves (see surface.js), or the picture would stand still when one of
  // them comes for the first time.
  const kinds = [[true, false], [false, true], [false, false]];
  for (const [cut, glass, quick] of [...(quickToo ? kinds.map((kind) => [...kind, true]) : []), ...kinds]) {
    drawQuick(!!quick);
    const undo = glass ? tryOut() : null;
    for (const { meshes } of drawn.modelMeshes) for (const mesh of meshes) wear(mesh, cut);
    renderer.setRenderTarget(renderer._getFrameBufferTarget());
    built.push(renderer.compileAsync(view, camera));
    renderer.setRenderTarget(before);
    undo?.();
  }
  for (const [thing, name, value] of changed.reverse()) thing[name] = value;
  await Promise.all(built);
}
