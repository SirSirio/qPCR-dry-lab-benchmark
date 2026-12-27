// Run by test_plr_look.py in a folder with our chase.js: a camera that comes after something.
import { comeSoftly, inTheWall, pixelsWide, shiftToSee } from "./chase.js";
import { PerspectiveCamera, Vector3 } from "./three.js";

/** `goalAt(t)`: where the thing is on a line; what the camera looks at in each picture. */
function chase(goalAt, seconds, fps) {
  const [place, speed] = [new Vector3(), new Vector3()];
  const way = [];
  for (let t = 0; t < seconds; t += 1 / fps) {
    comeSoftly(place, new Vector3(goalAt(t), 0, 0), speed, 0.45, 1 / fps);
    way.push(place.x);
  }
  return way;
}
const steps = (way) => way.map((x, k) => x - (way[k - 1] ?? 0));
const jump = chase(() => 1000, 4, 60);
const slow = chase(() => 1000, 4, 10); // a slow computer
const seen = {
  arrives: [jump.at(-1), slow.at(-1)].map(Math.round),
  shootsOver: Math.max(...jump, ...slow) > 1000.01,
  turnsBack: Math.min(...steps(jump), ...steps(slow)) < -0.01,
  beginsSoftly: jump[0] < 10,
  staysBehind: Math.round(3000 - chase((t) => 1000 * t, 3, 60).at(-1)), // of a plate with 1000 mm/s
};

// The camera stands at y = -1000 and looks along y. Its picture is 2000 mm wide and 1000 high at y = 0.
const camera = new PerspectiveCamera((2 * Math.atan(0.5) * 180) / Math.PI, 2);
camera.up.set(0, 0, 1);
camera.position.set(0, -1000, 0);
camera.lookAt(0, 0, 0);
const shift = (x, y, z, share) => shiftToSee(new Vector3(x, y, z), camera.position, camera, share).toArray().map((mm) => Math.round(mm) || 0);
seen.inside = shift(790, 0, -390, 0.8);
seen.outside = shift(900, 0, -450, 0.8);
seen.deeper = shift(900, 1000, 0, 0.8);
seen.wide = Math.round(pixelsWide(100, 1000, camera, 800));
seen.wall = inTheWall(new Vector3(30, 40, 50), new Vector3(-1, 0, 0)).toArray().map((mm) => mm || 0);
console.log(JSON.stringify(seen));
