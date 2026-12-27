// The edges of a shape: where two of its faces meet at an angle, or where a face ends. three.js can do that, too, but it took 4 s for our lab, and it
// does not know which edges belong together. No picture is needed here, so this also runs beside the page, see edges_worker.js.

const SHORT = 8; // a piece of 2 mm is only drawn where something 16 mm wide is drawn
const FINE = 0.05; // mm: corners that are nearer than this are one corner

/**
 * `places`: x, y, z of all corners in mm; `corners`: three for each face; `angle` in degrees.
 * Gives the two ends of each edge, and for each edge how wide the thing is that it belongs to: a slot of 150 x 4 mm is 4 wide, a letter perhaps 5, a
 * housing 400. A very short piece of a line (of a small round corner) counts as narrow, too. The widest come first, so from far away one draws only the beginning.
 */
export function edgesOf(places, corners, angle) {
  const count = places.length / 3;
  const same = new Int32Array(count); // the first corner at this place
  const byPlace = new Map();
  let [lowX, lowY, lowZ] = [Infinity, Infinity, Infinity];
  for (let i = 0; i < places.length; i += 3) {
    lowX = Math.min(lowX, places[i]);
    lowY = Math.min(lowY, places[i + 1]);
    lowZ = Math.min(lowZ, places[i + 2]);
  }
  const step = (value, low) => Math.round((value - low) / FINE);
  for (let i = 0; i < count; i++) {
    const key = (step(places[3 * i], lowX) * 131072 + step(places[3 * i + 1], lowY)) * 131072 + step(places[3 * i + 2], lowZ); // 17 bits each: 6.5 m
    const first = byPlace.get(key);
    if (first === undefined) byPlace.set(key, i);
    same[i] = first ?? i;
  }
  const flat = Math.cos((angle * Math.PI) / 180);
  const open = new Map(); // an edge that has one face so far -> the direction of that face
  const found = [];
  for (let i = 0; i < corners.length; i += 3) {
    const [a, b, c] = [same[corners[i]], same[corners[i + 1]], same[corners[i + 2]]];
    if (a === b || b === c || c === a) continue;
    const [ax, ay, az] = [places[3 * a], places[3 * a + 1], places[3 * a + 2]];
    const [ux, uy, uz] = [places[3 * b] - ax, places[3 * b + 1] - ay, places[3 * b + 2] - az];
    const [vx, vy, vz] = [places[3 * c] - ax, places[3 * c + 1] - ay, places[3 * c + 2] - az];
    let [nx, ny, nz] = [uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx];
    const length = Math.hypot(nx, ny, nz) || 1;
    [nx, ny, nz] = [nx / length, ny / length, nz / length];
    for (const [p, q] of [[a, b], [b, c], [c, a]]) {
      const key = p < q ? p * count + q : q * count + p;
      const other = open.get(key);
      if (other === undefined) open.set(key, [nx, ny, nz]);
      else {
        open.delete(key);
        if (other[0] * nx + other[1] * ny + other[2] * nz <= flat) found.push(key);
      }
    }
  }
  found.push(...open.keys()); // only one face: the shape ends here
  return sorted(places, count, found);
}

function sorted(places, count, found) {
  const parent = new Int32Array(count).map((_, i) => i);
  const top = (i) => {
    while (parent[i] !== i) i = parent[i] = parent[parent[i]];
    return i;
  };
  const ends = found.map((key) => [Math.floor(key / count), key % count]);
  for (const [p, q] of ends) parent[top(p)] = top(q);
  const boxes = new Map(); // the edges that hang together -> their box
  for (const end of ends.flat()) {
    const at = top(end);
    if (!boxes.has(at)) boxes.set(at, [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity]);
    const box = boxes.get(at);
    for (let k = 0; k < 3; k++) {
      box[k] = Math.min(box[k], places[3 * end + k]);
      box[k + 3] = Math.max(box[k + 3], places[3 * end + k]);
    }
  }
  const wide = new Map([...boxes].map(([at, box]) => [at, [0, 1, 2].map((k) => box[k + 3] - box[k]).sort((a, b) => a - b)[1]]));
  const all = ends.map(([p, q]) => [Math.min(wide.get(top(p)), SHORT * Math.hypot(...[0, 1, 2].map((k) => places[3 * p + k] - places[3 * q + k]))), p, q]).sort(([a], [b]) => b - a);
  const points = new Float32Array(6 * all.length);
  all.forEach(([, p, q], k) => {
    for (let i = 0; i < 3; i++) [points[6 * k + i], points[6 * k + 3 + i]] = [places[3 * p + i], places[3 * q + i]];
  });
  return { points, widths: Float32Array.from(all, ([width]) => width) };
}

/** How many of the widths, which begin with the largest, are at least `least`. */
export function howMany(widths, least) {
  let [from, to] = [0, widths.length];
  while (from < to) {
    const middle = (from + to) >> 1;
    if (widths[middle] >= least) from = middle + 1;
    else to = middle;
  }
  return from;
}
