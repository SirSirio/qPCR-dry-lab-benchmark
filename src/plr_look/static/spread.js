// Where numbers stand that must not cover each other. Only arithmetic, no page and no three.js.

/**
 * `wanted`: where each tag would like to stand along a line, in pixels, in the order in which they must stand. Gives places in the same order,
 * at least `apart` from one to the next, and all together as near as possible to what was wanted. Where there is room nothing is moved, and a small
 * change of `wanted` is always a small change of the places: so nothing jumps while the channels move.
 */
export function spread(wanted, apart) {
  const groups = []; // tags that touch: { sum of (wanted - own place in the group), count }
  wanted.forEach((at, k) => {
    groups.push({ sum: at - k * apart, count: 1 });
    while (groups.length > 1) {
      const [a, b] = groups.slice(-2);
      if (a.sum / a.count <= b.sum / b.count) break;
      groups.splice(-2, 2, { sum: a.sum + b.sum, count: a.count + b.count });
    }
  });
  return groups.flatMap(({ sum, count }) => Array(count).fill(sum / count)).map((start, k) => start + k * apart);
}

/** The same places, pushed together into the picture if they stick out of it. */
export function inside(places, low, high) {
  const over = Math.min(0, high - places[places.length - 1]);
  const under = Math.max(0, low - (places[0] + over));
  return places.map((at) => at + over + under);
}

/** Which way the row runs in the picture: "x" or "y". It only changes when the other way is clearly longer, so it does not flicker. */
export function wayOf(across, down, before) {
  if (before === "y") return Math.abs(across) > 1.3 * Math.abs(down) ? "x" : "y";
  return Math.abs(down) > 1.7 * Math.abs(across) + 20 ? "y" : "x";
}
