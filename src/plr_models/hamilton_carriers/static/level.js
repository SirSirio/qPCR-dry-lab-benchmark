// The body of the liquid in a vessel, from the same outlines as in ../inside.py. Only numbers here, no picture: so a test can run it.
//
// shape = { middle, floor, volumes: [uL up to each ring], rings: [[height, [[y, half], ...]], ...], bodies?, skin?: two rings }, see
// Inside.for_the_page. The points of a body are always as many, and always joined to the same triangles, however much liquid there is. So many
// vessels can share one thing to draw, and only the places of the points of a vessel are written again when its volume changes.

const OFF_THE_WALL = 0.04; // mm: two faces at the same place would flicker
const BORDER = 0.7; // mm: along the wall the surface curves up and catches the light. Drawn flat, only lighter
const [WALLS, EDGE, SURFACE] = [0.8, 1.5, 1]; // how light each of them is

const area = (outline) => outline.reduce((sum, [y, half], k) => (k ? sum + (y - outline[k - 1][0]) * (half + outline[k - 1][1]) : 0), 0);
const mix = (a, b, share) => a + (b - a) * share;

const known = new WeakMap(); // shape -> what is worked out from it once

/** One part of the liquid: rings of 2 x n points (right side, left side), then as many for the edge of its surface, the middle of it, and its underside. */
function planBody({ middle, rings }, smooth, first) {
  const n = rings[0][1].length;
  const triangles = [];
  const four = (a, b, c, d) => triangles.push(a, b, c, a, c, d); // counter-clockwise, seen from outside
  const at = (ring, side, i) => first + ring * 2 * n + side * n + i;
  for (let r = 1; r < rings.length; r++) {
    for (let i = 1; i < n; i++) {
      four(at(r - 1, 0, i - 1), at(r - 1, 0, i), at(r, 0, i), at(r, 0, i - 1));
      four(at(r - 1, 1, i), at(r - 1, 1, i - 1), at(r, 1, i - 1), at(r, 1, i));
    }
    four(at(r - 1, 0, n - 1), at(r - 1, 1, n - 1), at(r, 1, n - 1), at(r, 0, n - 1)); // the two ends, if they are flat
    four(at(r - 1, 1, 0), at(r - 1, 0, 0), at(r, 0, 0), at(r, 1, 0));
  }
  const [top, inner, under] = [rings.length, rings.length + 1, rings.length + 2];
  for (let i = 1; i < n; i++) {
    four(at(top, 0, i - 1), at(top, 0, i), at(inner, 0, i), at(inner, 0, i - 1));
    four(at(top, 1, i), at(top, 1, i - 1), at(inner, 1, i - 1), at(inner, 1, i));
    four(at(inner, 1, i - 1), at(inner, 0, i - 1), at(inner, 0, i), at(inner, 1, i));
    four(at(under, 0, i - 1), at(under, 1, i - 1), at(under, 1, i), at(under, 0, i));
  }
  four(at(top, 0, n - 1), at(top, 1, n - 1), at(inner, 1, n - 1), at(inner, 0, n - 1));
  four(at(top, 1, 0), at(top, 0, 0), at(inner, 0, 0), at(inner, 1, 0));
  // which way the wall looks: only a round one needs it, for the others the picture takes it from each triangle
  const normals = [];
  const shades = [];
  const largest = rings.reduce((most, ring) => (area(ring[1]) > area(most[1]) ? ring : most))[1];
  const centre = (largest[0][0] + largest[n - 1][0]) / 2;
  for (let r = 0; r < rings.length + 3; r++)
    for (const side of [1, -1])
      for (let i = 0; i < n; i++) {
        const [y, half] = largest[i];
        const long = Math.hypot(half, y - centre) || 1;
        const shade = r === top ? EDGE : r === inner ? SURFACE : WALLS;
        shades.push(shade, shade, shade);
        if (r >= rings.length) normals.push(0, 0, r === under ? -1 : 1);
        else normals.push(...(smooth ? [(side * half) / long, (y - centre) / long, 0] : [0, 0, 1]));
      }
  // a flat wall across the end, and not the tip of a round one: there the liquid keeps away from it, too
  const flat = [0, n - 1].map((i) => largest[i][1] > 0 || Math.abs(largest[i][0] - largest[i ? i - 1 : 1][0]) < 1e-6);
  return { middle, rings, n, first, flat, points: (rings.length + 3) * 2 * n, triangles, normals, shades };
}

/** What all vessels of one kind share. */
export function planOf(shape) {
  if (known.has(shape)) return known.get(shape);
  const pieces = shape.rings.slice(1).map(([high, b], k) => {
    const [low, a] = shape.rings[k];
    return { low, high, from: shape.volumes[k], a: area(a), half: area(a.map(([y, h], i) => [mix(y, b[i][0], 0.5), mix(h, b[i][1], 0.5)])), b: area(b) };
  });
  const bodies = [];
  let points = 0;
  for (const body of shape.bodies ?? [shape]) {
    bodies.push(planBody(body, shape.smooth, points));
    points += bodies.at(-1).points;
  }
  const all = (what) => bodies.flatMap((body) => body[what]);
  const plan = { pieces, bodies, points, index: Uint32Array.from(all("triangles")), normals: Float32Array.from(all("normals")), shades: Float32Array.from(all("shades")) };
  known.set(shape, plan);
  return plan;
}

/** mm above the lowest point of the inside. More than the vessel holds stands at its rim. */
export function heightOf(shape, volume) {
  if (!(volume > 0)) return 0;
  const { pieces } = planOf(shape);
  let k = 0;
  while (k < pieces.length - 1 && (pieces[k + 1].from < volume || pieces[k].high === pieces[k].low)) k++;
  const { low, high, from, a, half, b } = pieces[k];
  // the surface grows with the square of the height between two rings, so the volume follows from three surfaces without any step width
  const [p, q] = [2 * (a - 2 * half + b), -3 * a + 4 * half - b];
  const upTo = (share) => from + (high - low) * share * (a + share * (q / 2 + (share * p) / 3));
  let [less, more] = [0, 1];
  for (let i = 0; i < 40; i++) {
    const middle = (less + more) / 2;
    if (upTo(middle) < volume) less = middle;
    else more = middle;
  }
  return mix(low, high, (less + more) / 2);
}

/**
 * Writes the points of one vessel into `out`, from point number `first` on, moved by `shift` [x, y, z]. A body that the level does not reach lies
 * in one point, so nothing of it is seen.
 */
export function pour(shape, volume, out, first = 0, shift = [0, 0, 0]) {
  const level = heightOf(shape, volume);
  let at = first * 3;
  for (const { middle, rings, n, points, flat } of planOf(shape).bodies) {
    const lowest = rings[0][0];
    if (!(level > lowest)) {
      for (let i = 0; i < points; i++) {
        out[at++] = shift[0] + middle;
        out[at++] = shift[1];
        out[at++] = shift[2] + shape.floor;
      }
      continue;
    }
    // the ring above the level, and how much of the way to it is filled
    let k = 1;
    while (k < rings.length - 1 && rings[k][0] <= level) k++;
    const [[low, a], [high, b]] = [rings[k - 1], rings[k]];
    const share = high > low ? Math.min(1, (level - low) / (high - low)) : 1;
    for (let r = 0; r < rings.length + 3; r++) {
      const below = r < k || r === rings.length + 2;
      const [height, line] = below ? rings[r < k ? r : 0] : [Math.min(level, high), null];
      const y = line ? (i) => line[i][0] : (i) => mix(a[i][0], b[i][0], share);
      const half = line ? (i) => line[i][1] : (i) => mix(a[i][1], b[i][1], share);
      const [start, end] = [y(0), y(n - 1)];
      const border = r === rings.length + 1 ? Math.min(BORDER, (end - start) / 6) : 0;
      const [from, to] = [start + border + (flat[0] ? OFF_THE_WALL : 0), end - border - (flat[1] ? OFF_THE_WALL : 0)];
      for (let side = 1; side >= -1; side -= 2)
        for (let i = 0; i < n; i++) {
          out[at++] = shift[0] + middle + side * Math.max(0, half(i) - OFF_THE_WALL - border);
          out[at++] = shift[1] + (from < to ? Math.min(to, Math.max(from, y(i))) : y(i));
          out[at++] = shift[2] + shape.floor + height;
        }
    }
  }
}

/** Triangles as one list of x, y, z in the frame of the vessel. For tests: the page draws the points of `pour` itself. */
export function bodyOf(shape, volume) {
  const { points, index } = planOf(shape);
  const places = new Float32Array(points * 3);
  pour(shape, volume, places);
  return Float32Array.from([...index].flatMap((point) => [...places.subarray(point * 3, point * 3 + 3)]));
}

export const skinLengthOf = ({ skin }) => (skin ? (2 * (skin[0][1].length - 1) + 1) * 18 : 0);

/** Through a milky wall one sees where the liquid touches it, and nothing else: a band on the outside, from the lower ring of `skin` up to the level. */
export function skinOf(shape, volume) {
  const { middle, floor, skin } = shape;
  const out = new Float32Array(skinLengthOf(shape));
  const level = heightOf(shape, volume);
  if (!skin || level <= skin[0][0]) return out;
  const [[low, a], [high, b]] = skin;
  const share = (level - low) / (high - low);
  const at = (side, i, up) => (up ? [middle + side * mix(a[i][1], b[i][1], share), mix(a[i][0], b[i][0], share), floor + level] : [middle + side * a[i][1], a[i][0], floor + low]);
  let n = 0;
  const wall = (side0, i0, side1, i1) => {
    for (const point of [at(side0, i0, 0), at(side1, i1, 0), at(side1, i1, 1), at(side0, i0, 0), at(side1, i1, 1), at(side0, i0, 1)]) for (const x of point) out[n++] = x;
  };
  for (let i = 1; i < a.length; i++) {
    wall(1, i - 1, 1, i);
    wall(-1, i, -1, i - 1);
  }
  wall(1, a.length - 1, -1, a.length - 1);
  return out;
}
