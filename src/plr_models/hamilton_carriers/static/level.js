// The body of the liquid in a vessel, from the same outlines as in ../inside.py. Only numbers here, no picture: so a test can run it.
//
// shape = { middle, floor, volumes: [uL up to each ring], rings: [[height, [[y, half], ...]], ...], skin?: { from, outline } }, see
// Inside.for_the_page. A body always has the same number of triangles, however much liquid there is: so many vessels can share one thing to draw.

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
  if (!(volume > 0)) return 0;
  const { k, share } = place(shape, volume);
  const [[low], [high]] = [shape.rings[k - 1], shape.rings[k]];
  return low + (high - low) * share;
}

/** How many numbers a body has: three for each corner. */
export const lengthOf = ({ rings }) => ((rings.length - 1) * (2 * (rings[0][1].length - 1) + 1) + rings[0][1].length - 1) * 18;

/** Triangles as one list of x, y, z in the frame of the vessel. An empty vessel has a body without size. */
export function bodyOf(shape, volume) {
  const { middle, floor, rings } = shape;
  const out = new Float32Array(lengthOf(shape));
  if (!(volume > 0)) return out;
  const { k, share } = place(shape, volume);
  const level = heightOf(shape, volume);
  const surface = [level, between(rings[k - 1][1], rings[k][1], share)];
  const walls = rings.map((ring, i) => (i < k ? ring : surface)); // all rings above the level lie in the surface
  let n = 0;
  const put = (side, [y, half], height) => {
    out[n++] = middle + side * Math.max(0, half - OFF_THE_WALL);
    out[n++] = y;
    out[n++] = floor + height;
  };
  const four = (...corners) => [0, 1, 2, 0, 2, 3].forEach((c) => put(...corners[c])); // counter-clockwise, seen from outside
  for (let r = 1; r < walls.length; r++) {
    const [[low, a], [high, b]] = [walls[r - 1], walls[r]];
    for (let i = 1; i < a.length; i++) {
      four([1, a[i - 1], low], [1, a[i], low], [1, b[i], high], [1, b[i - 1], high]);
      four([-1, a[i], low], [-1, a[i - 1], low], [-1, b[i - 1], high], [-1, b[i], high]);
    }
    four([1, a.at(-1), low], [-1, a.at(-1), low], [-1, b.at(-1), high], [1, b.at(-1), high]); // at the flat end
  }
  const top = surface[1];
  for (let i = 1; i < top.length; i++) four([-1, top[i - 1], level], [1, top[i - 1], level], [1, top[i], level], [-1, top[i], level]);
  return out;
}

export const skinLengthOf = ({ skin }) => (skin ? (2 * (skin.outline.length - 1) + 1) * 18 : 0);

/** Through a milky wall one sees where the liquid touches it, and nothing else: a band on the outside, from `skin.from` up to the level. */
export function skinOf(shape, volume) {
  const { middle, floor, skin } = shape;
  const out = new Float32Array(skinLengthOf(shape));
  const level = heightOf(shape, volume);
  if (!skin || level <= skin.from) return out;
  let n = 0;
  const [low, high] = [floor + skin.from, floor + level];
  const wall = (x0, y0, x1, y1) => {
    for (const [x, y, z] of [[x0, y0, low], [x1, y1, low], [x1, y1, high], [x0, y0, low], [x1, y1, high], [x0, y0, high]]) {
      out[n++] = x;
      out[n++] = y;
      out[n++] = z;
    }
  };
  const line = skin.outline;
  for (let i = 1; i < line.length; i++) {
    wall(middle + line[i - 1][1], line[i - 1][0], middle + line[i][1], line[i][0]);
    wall(middle - line[i][1], line[i][0], middle - line[i - 1][1], line[i - 1][0]);
  }
  const [y, half] = line.at(-1);
  wall(middle + half, y, middle - half, y);
  return out;
}
