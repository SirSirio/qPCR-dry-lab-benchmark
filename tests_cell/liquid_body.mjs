// Run by test_hamilton_carriers.py in a folder with our level.js and the numbers of a vessel (shape.js): the drawn body of some volumes.
import { bodyOf, heightOf, skinOf } from "./level.js";
import { shape, volumes } from "./shape.js";

/** The room inside the triangles, and whether they are a closed skin that looks outwards. */
function measure(points) {
  let room = 0;
  let top = -Infinity;
  for (let i = 0; i < points.length; i += 9) {
    const [ax, ay, az, bx, by, bz, cx, cy, cz] = points.slice(i, i + 9);
    room += (ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)) / 6;
    top = Math.max(top, az, bz, cz);
  }
  return { room, top };
}
/** Where the surface of the liquid lies in x, from its triangles that look up at the level: [[from, to], ...]. */
function across(points, top) {
  const spans = [];
  for (let i = 0; i < points.length; i += 9) {
    const [x, z] = [[0, 3, 6].map((k) => points[i + k]), [2, 5, 8].map((k) => points[i + k])];
    if (z.every((height) => Math.abs(height - top) < 1e-4)) spans.push([Math.min(...x), Math.max(...x)]);
  }
  spans.sort((a, b) => a[0] - b[0]);
  return spans.reduce((all, [from, to]) => {
    if (to - from < 1e-6) return all;
    if (all.length && from <= all.at(-1)[1] + 1e-3) all.at(-1)[1] = Math.max(all.at(-1)[1], to);
    else all.push([from, to]);
    return all;
  }, []);
}

const seen = volumes.map((volume) => {
  const body = bodyOf(shape, volume);
  const { room, top } = measure(body);
  return { room, top, height: heightOf(shape, volume), numbers: body.length, across: across(body, top), skin: Math.max(...skinOf(shape, volume).filter((_, i) => i % 3 === 2)) };
});
console.log(JSON.stringify(seen, (_, value) => (value === -Infinity ? null : value)));
