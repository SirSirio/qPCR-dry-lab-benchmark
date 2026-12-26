// A calmer, clearer picture in PyLabRobot's 3D viewer: studio light with soft shadows, solid blocks with their names instead of
// see-through boxes, a quiet floor, and buttons for good views. It works on the scene that the viewer has built, after the viewer's
// own rules for a frame and before the frame is drawn; no file of PyLabRobot is changed. What it uses of them: LANDMARKS in look.py.

// The page first finds out how it can draw. If we loaded its modules before that, it would draw in the wrong way.
while (!window.plrViewer) await new Promise((done) => setTimeout(done, 50));
const settings = await (await fetch("/plr_look/settings.json")).json();
const { beforeDraw, invalidate } = await import("/frame.js");
const scene = await import("/world.js");
const { makeLight } = await import("./light.js");
const { makeFloor } = await import("./floor.js");
const { makeMerged } = await import("./merge.js");
const { makeBlocks, stopsClick } = await import("./blocks.js");
const { makeViews } = await import("./views.js");

const parts = [makeMerged(), makeBlocks(settings), makeFloor(), makeLight()]; // in this order: the light looks at what is solid
beforeDraw(() => {
  if (scene.world) for (const part of parts) part(); // there are frames before the first scene has come
});
window.plrLook = { ...window.plrLook, stopsClick };
invalidate();

// The file of a model can arrive while nothing moves. The viewer draws no frame for it, and the machine would stay away until the next click.
const drawn = await import("/drawn.js");
let arrived = 0;
setInterval(() => {
  const now = drawn.modelMeshes.length + drawn.meshRoots.length;
  if (now !== arrived) invalidate();
  arrived = now;
}, 250);

parts.push(await makeViews(settings));
invalidate();
