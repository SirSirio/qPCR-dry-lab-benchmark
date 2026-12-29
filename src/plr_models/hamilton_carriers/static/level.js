// The body of the liquid in a vessel, from the same outlines as in ../inside.py. Only numbers here, no picture: so a test can run it.
//
// shape = { middle, floor, volumes: [uL up to each ring], rings: [[height, [[y, half], ...]], ...] }, see Inside.for_the_page.

const OFF_THE_WALL = 0.04; // mm: two faces at the same place would flicker

const area = (outline) => outline.reduce((sum, [y, half], k) => (k ? sum + (y - outline[k - 1][0]) * (half + outline[k - 1][1]) : 0), 0);
const between = (low, high, share) => low.map(([y, half], k) => [y + (high[k][0] - y) * share, half + (high[k][1] - half) * share]);

/** The piece of the vessel in which this volume ends: its number, and how much of its height is filled (0 to 1). */
function place({ volumes, rings }, volume) {
  let k = 1;
  while (k < volumes.length - 1 && volumes[k] < volume) k++;
  const [[low, a], [high, b]] = [rings[k - 1], rings[k]];
  const upTo = (share) => volumes[k - 1] + ((high - low) * share * (area(a) + 4 * area(between(a, b, share / 2)) + area(between(a, b, share)))) / 6;
  let [from, to] = [0, 1];
  for (let i = 0; i < 40; i++) {
    const half = (from + to) / 2;
    if (upTo(half) < volume) from = half;
    else to = half;
  }
  return { k, share: (from + to) / 2 };
}

/** mm above the lowest point of the inside. More than the vessel holds stands at its rim. */
export function heightOf(shape, volume) {
  const { k, share } = place(shape, volume);
  const [[low], [high]] = [shape.rings[k - 1], shape.rings[k]];
  return low + (high - low) * share;
}

/** Triangles, as one list of x, y, z in the frame of the vessel. */
export function bodyOf(shape, volume) {
  const { middle, floor, rings } = shape;
  const { k, share } = place(shape, volume);
  const level = heightOf(shape, volume);
  const walls = [...rings.slice(0, k), [level, between(rings[k - 1][1], rings[k][1], share)]];
  const out = [];
  const at = (side, [y, half], height) => [middle + side * Math.max(0, half - OFF_THE_WALL), y, floor + height];
  const four = (a, b, c, d) => out.push(...a, ...b, ...c, ...a, ...c, ...d); // counter-clockwise, seen from outside
  for (let r = 1; r < walls.length; r++) {
    const [[low, a], [high, b]] = [walls[r - 1], walls[r]];
    for (let i = 1; i < a.length; i++) {
      four(at(1, a[i - 1], low), at(1, a[i], low), at(1, b[i], high), at(1, b[i - 1], high));
      four(at(-1, a[i], low), at(-1, a[i - 1], low), at(-1, b[i - 1], high), at(-1, b[i], high));
    }
    four(at(1, a.at(-1), low), at(-1, a.at(-1), low), at(-1, b.at(-1), high), at(1, b.at(-1), high)); // at the flat end
  }
  const top = walls.at(-1)[1];
  for (let i = 1; i < top.length; i++) four(at(-1, top[i - 1], level), at(1, top[i - 1], level), at(1, top[i], level), at(-1, top[i], level));
  return new Float32Array(out);
}
