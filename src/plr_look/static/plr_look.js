// A calmer, clearer picture in PyLabRobot's 3D viewer: studio light with soft shadows, solid blocks with their names instead of
// see-through boxes, a quiet floor, and a menu of all machines. It works on the scene that the viewer has built, after the viewer's
// own rules for a frame and before the frame is drawn; no file of PyLabRobot is changed. What it uses of them: LANDMARKS in look.py.

import { firstPicture, hold } from "./prepare.js";

// The page first finds out how it can draw. If we loaded its modules before that, it would draw in the wrong way.
while (!window.plrViewer) await new Promise((done) => setTimeout(done, 5));
const picture = await import("/renderer.js");
hold(picture);
const frames = await import("/frame.js");
const drawn = await import("/drawn.js");
let light;
let soon;
try {
  const settings = await (await fetch("/plr_look/settings.json")).json();
  const scene = await import("/world.js");
  const { makeLight } = await import("./light.js");
  const { makeFloor } = await import("./floor.js");
  const { makeMerged } = await import("./merge.js");
  const { brushSteel } = await import("./steel.js");
  const { makeBench } = await import("./bench.js");
  const { click } = await import("./click.js");
  const { hitsBySight } = await import("./pick.js");
  const { isBare, makeBlocks, stopsClick } = await import("./blocks.js");
  const { makeViews } = await import("./views.js");
  const { makeHood } = await import("./hood.js");
  const { keepSolid } = await import("./solid_arm.js");
  const { followCamera } = await import("./window.js");
  const { keepPanelsClosed, keepSidePanel } = await import("./side_panel.js");
  const { makeCamera } = await import("./one_robot.js");
  const { makeHover } = settings.solid ? await import("./hover.js") : {};
  const { makeNumbers } = await import("./numbers.js");
  const { addButton, makeSeeThrough, seeThrough } = await import("./glass.js");

  if (settings.closed_panels) keepPanelsClosed();
  if (settings.solid) (await import("./about.js")).tellInWords();
  keepSidePanel(); // before the first view: the picture is wider without the panel

  light = makeLight(settings);
  const bench = settings.bench ? makeBench(settings.bench) : null;
  const parts = [...(settings.solid ? [makeCamera(settings), keepSolid] : []), ...(settings.hood ? [makeHood(settings.hood)] : []), brushSteel, makeMerged(settings), makeSeeThrough(settings), followCamera, makeBlocks(settings), ...(bench ? [bench] : []), makeFloor(bench?.height), light, makeNumbers(), ...(makeHover ? [makeHover()] : [])]; // in this order: the light looks at what is solid
  // `world`, `camera` and other names that the parts import always mean the present ones.
  frames.beforeDraw(() => {
    if (scene.world) for (const part of parts) part(); // there are frames before the first scene has come
  });
  window.plrLook = { ...window.plrLook, seeThrough, click, stopsClick, hits: (raycaster, candidates) => hitsBySight(raycaster, candidates, isBare, settings.solid) };

  // The file of a model can arrive while nothing moves. The viewer draws no frame for it, and the machine would stay away until the next click.
  let arrived = 0;
  setInterval(() => {
    const now = drawn.modelMeshes.length + drawn.meshRoots.length;
    if (now !== arrived) frames.invalidate();
    arrived = now;
  }, 250);

  if (settings.soon?.length) soon = (await import("./soon.js")).loadSoon(settings.soon);
  parts.push(await makeViews(settings));
  if (settings.menu) addButton(document.getElementById("plr-look-views"));
} finally {
  await firstPicture(picture, drawn, frames, () => light?.again(), soon); // also after a mistake of ours: the viewer must draw again
}
