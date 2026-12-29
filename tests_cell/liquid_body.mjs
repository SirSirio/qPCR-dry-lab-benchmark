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
console.log(JSON.stringify(volumes.map((volume) => ({ ...measure(bodyOf(shape, volume)), height: heightOf(shape, volume), numbers: bodyOf(shape, volume).length, skin: Math.max(...skinOf(shape, volume)
  .filter((_, i) => i % 3 === 2)) }))));
