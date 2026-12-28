// A calmer, clearer picture in PyLabRobot's 3D viewer: studio light with soft shadows, solid blocks with their names instead of
// see-through boxes, a quiet floor, and a menu of all machines. It works on the scene that the viewer has built, after the viewer's
// own rules for a frame and before the frame is drawn; no file of PyLabRobot is changed. What it uses of them: LANDMARKS in look.py.

import { firstPicture, hold } from "./prepare.js";
import { makeAxes, prepareSurface } from "./surface.js";

// The page first finds out how it can draw. If we loaded its modules before that, it would draw in the wrong way.
while (!window.plrViewer) await new Promise((done) => setTimeout(done, 5));
const picture = await import("/renderer.js");
hold(picture);
prepareSurface(picture);
const frames = await import("/frame.js");
const drawn = await import("/drawn.js");
let light;
let quick = false;
try {
  const settings = await (await fetch("/plr_look/settings.json")).json();
  const scene = await import("/world.js");
  const { makeLight } = await import("./light.js");
  const { makeFloor } = await import("./floor.js");
  const { makeMerged } = await import("./merge.js");
  const { click } = await import("./click.js");
  const { hitsBySight } = await import("./pick.js");
  const { isBare, keepModels, makeBlocks, stopsClick } = await import("./blocks.js");
  const { makeViews } = await import("./views.js");
  const { followCamera } = await import("./window.js");
  const { keepSidePanel } = await import("./side_panel.js");
  const { addButton, makeSeeThrough, seeThrough } = await import("./glass.js");

  keepSidePanel(); // before the first view: the picture is wider without the panel

  light = makeLight(settings);
  quick = !!settings.one_machine;
  const parts = [makeMerged(), makeSeeThrough(settings), followCamera, ...(settings.one_machine ? [keepModels] : []), makeBlocks(settings), makeFloor(), light, makeAxes(picture)]; // in this order: the light looks at what is solid
  // `world`, `camera` and other names that the parts import always mean the present ones.
  frames.beforeDraw(() => {
    if (scene.world) for (const part of parts) part(); // there are frames before the first scene has come
  });
  window.plrLook = { ...window.plrLook, seeThrough, click, stopsClick, hits: (raycaster, candidates) => hitsBySight(raycaster, candidates, isBare) };

  // The file of a model can arrive while nothing moves. The viewer draws no frame for it, and the machine would stay away until the next click.
  let arrived = 0;
  setInterval(() => {
    const now = drawn.modelMeshes.length + drawn.meshRoots.length;
    if (now !== arrived) frames.invalidate();
    arrived = now;
  }, 250);

  parts.push(await makeViews(settings));
  addButton(document.getElementById("plr-look-views"));
} finally {
  await firstPicture(picture, drawn, frames, () => light?.again(), quick); // also after a mistake of ours: the viewer must draw again
}
