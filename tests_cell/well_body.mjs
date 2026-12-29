// Runs the script that draws the liquid in a well, without a page: how high it stands, and how much room its body has.
import { block, fill, heightOf, plan } from "./well_shape.js";
import { shape, volumes } from "./given.js";

function triangles(volume) {
  if (shape.pieces[0].x) return block(shape, volume);
  const how = plan(shape);
  const [positions, normals] = [new Float32Array(how.points * 3), new Float32Array(how.points * 3)];
  fill(shape, how, volume, positions, normals, 0, (x, y, z) => [x, y, z]);
  if (normals.some(Number.isNaN)) throw new Error("a normal that is no number");
  // the floor of the body is open, for nobody sees it: closed here, so that it has a room
  const floor = Array.from({ length: 22 }, (_, k) => [0, k + 2, k + 1]).flat();
  return [...how.triangles, ...floor].flatMap((point) => [...positions.slice(point * 3, point * 3 + 3)]);
}

const seen = volumes.map((volume) => {
  const p = triangles(volume);
  let [room, top, low] = [0, -Infinity, Infinity];
  for (let i = 0; i < p.length; i += 9) {
    const [ax, ay, az, bx, by, bz, cx, cy, cz] = p.slice(i, i + 9);
    room += (ax * (by * cz - bz * cy) + ay * (bz * cx - bx * cz) + az * (bx * cy - by * cx)) / 6;
    top = Math.max(top, az, bz, cz);
    low = Math.min(low, az, bz, cz);
  }
  return { height: heightOf(shape, volume), room, top, low };
});
console.log(JSON.stringify(seen));
