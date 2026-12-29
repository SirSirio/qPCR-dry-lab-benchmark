// The body of the liquid in a well, from the same pieces as in ../shapes.py. Only numbers here, no picture: so a test can run it.
//
// shape = { middle: [x, y], floor, volumes: [uL up to each piece], pieces: [{ low, high, cone | sphere | x and y }] }, see Inside.for_the_page.

export const SIDES = 24; // of a round well, as in ../build.py: so no corner of the liquid looks through the wall
const STEPS = 4; // of a sphere
const OFF_THE_WALL = 0.05; // mm: two faces at the same place would flicker

const lerp = (a, b, share) => a + (b - a) * share;

export function radius({ low, high, cone, sphere }, height) {
  if (cone) return lerp(cone[0], cone[1], (height - low) / (high - low));
  return Math.sqrt(Math.max(0, sphere[0] ** 2 - (height - sphere[1]) ** 2));
}

/** The spans [from, to] of the rectangles of a grid at this height, for one axis. */
const spans = ({ low, high }, [below, above], height) => below.map(([a, b], k) => [lerp(a, above[k][0], (height - low) / (high - low)), lerp(b, above[k][1], (height - low) / (high - low))]);

function surface(piece, height) {
  if (!piece.x) return Math.PI * radius(piece, height) ** 2;
  const wide = (axis) => spans(piece, axis, height).reduce((sum, [a, b]) => sum + b - a, 0);
  return wide(piece.x) * wide(piece.y);
}

const between = (piece, height) => ((height - piece.low) / 6) * (surface(piece, piece.low) + 4 * surface(piece, (piece.low + height) / 2) + surface(piece, height));

/** mm above the lowest point of the inside. More than the well holds stands at its rim. */
export function heightOf({ volumes, pieces }, volume) {
  let k = 0;
  while (k < pieces.length - 1 && volumes[k + 1] < volume) k++;
  let { low, high } = pieces[k];
  for (let i = 0; i < 50; i++) {
    const half = (low + high) / 2;
    if (volumes[k] + between(pieces[k], half) < volume) low = half;
    else high = half;
  }
  return (low + high) / 2;
}

/** Heights at which the wall of a round well gets a ring of points; the liquid uses those below its level. */
function ringsOf({ pieces }) {
  const heights = new Set([0]);
  for (const { low, high, sphere } of pieces) {
    if (sphere) for (let k = 1; k < STEPS; k++) heights.add(low + (high - low) * (1 - Math.cos((Math.PI / 2) * (k / STEPS))));
    heights.add(high);
  }
  return [...heights].sort((a, b) => a - b);
}

/** What all wells of one kind share: how many points one of them needs, and its triangles. */
export function plan(shape) {
  const heights = ringsOf(shape);
  const triangles = [];
  const at = (ring, side) => ring * SIDES + (side % SIDES);
  for (let ring = 1; ring < heights.length; ring++)
    for (let side = 0; side < SIDES; side++) triangles.push(at(ring - 1, side), at(ring - 1, side + 1), at(ring, side + 1), at(ring - 1, side), at(ring, side + 1), at(ring, side));
  const top = heights.length; // the surface has points of its own, for they look up
  for (let side = 1; side < SIDES - 1; side++) triangles.push(at(top, 0), at(top, side), at(top, side + 1));
  return { heights, triangles, points: (heights.length + 1) * SIDES };
}

/** Writes the points of one round well into `positions` and `normals`, from point number `first` on. `place` puts them where the well stands. */
export function fill(shape, { heights }, volume, positions, normals, first, place) {
  const level = volume > 0 ? heightOf(shape, volume) : 0;
  let at = first * 3;
  const put = (x, y, z, nx, ny, nz) => {
    const [px, py, pz] = volume > 0 ? place(shape.middle[0] + x, shape.middle[1] + y, shape.floor + z) : [0, 0, 0]; // an empty well: all in one point, so nothing is seen
    positions[at] = px;
    positions[at + 1] = py;
    positions[at + 2] = pz;
    normals[at] = nx;
    normals[at + 1] = ny;
    normals[at + 2] = nz;
    at += 3;
  };
  const pieceAt = (height) => shape.pieces.find((piece) => height <= piece.high) ?? shape.pieces.at(-1);
  const wall = (height) => Math.max(0, radius(pieceAt(height), height) - OFF_THE_WALL);
  for (const ring of [...heights, null]) {
    const height = ring === null ? level : Math.min(ring, level);
    const r = wall(height);
    const lean = (wall(Math.min(height + 0.05, heights.at(-1))) - wall(Math.max(0, height - 0.05))) / 0.1;
    const long = Math.hypot(1, lean);
    for (let side = 0; side < SIDES; side++) {
      const [c, s] = [Math.cos((2 * Math.PI * side) / SIDES), Math.sin((2 * Math.PI * side) / SIDES)];
      if (ring === null) put(r * c, r * s, height, 0, 0, 1);
      else put(r * c, r * s, height + 0.02, c / long, s / long, -lean / long);
    }
  }
}

/** The liquid in a trough plate, as triangles (a list of x, y, z in the frame of the well): in each pit, and above them as one block. */
export function block(shape, volume) {
  const level = heightOf(shape, volume);
  const out = [];
  const [x0, y0] = shape.middle;
  const four = (a, b, c, d) => out.push(...a, ...b, ...c, ...a, ...c, ...d);
  for (const piece of shape.pieces) {
    if (piece.low >= level) break;
    const end = Math.min(piece.high, level);
    const [xa, ya, xb, yb] = [spans(piece, piece.x, piece.low), spans(piece, piece.y, piece.low), spans(piece, piece.x, end), spans(piece, piece.y, end)];
    xa.forEach((_, i) =>
      ya.forEach((_, j) => {
        const corners = (xs, ys, z) => [[xs[0], ys[0]], [xs[1], ys[0]], [xs[1], ys[1]], [xs[0], ys[1]]].map(([x, y], k) => {
          const inward = [k === 0 || k === 3 ? OFF_THE_WALL : -OFF_THE_WALL, k < 2 ? OFF_THE_WALL : -OFF_THE_WALL];
          return [x0 + x + inward[0], y0 + y + inward[1], shape.floor + z + 0.02];
        });
        const [low, high] = [corners(xa[i], ya[j], piece.low), corners(xb[i], yb[j], end)];
        for (let k = 0; k < 4; k++) four(low[k], low[(k + 1) % 4], high[(k + 1) % 4], high[k]);
        if (end === level) four(...high);
      }),
    );
  }
  return new Float32Array(out);
}
