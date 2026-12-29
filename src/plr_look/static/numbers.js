// The numbers of the pipetting channels. PyLabRobot shows them as balls in two rows, 1 3 5 7 on one side and 0 2 4 6 on the other. The balls are
// wider than the channels stand apart, so they cover each other, hang over other channels than their own, and change their order on the picture
// when the channels move apart. Here each number stands on its own channel, like a print on the black tube, as long as the tubes are wide enough in the
// picture. From farther away, from straight in front and from above, they are tags in one row, always in the order of the channels, with a line from
// each tag to the end of its channel. PyLabRobot's own button on the left switches them.
// They are part of the page and not of the 3D scene: so they stay sharp, and nothing in the scene can hide them. They are placed in the same
// moment as the picture is drawn, from the same numbers, so they never run behind it.

import * as THREE from "three";

import { isVisible } from "/drawn.js";
import { invalidate } from "/frame.js";
import * as marks from "/marks.js";
import * as renderer from "/renderer.js";
import { modelOf, sizeOf, world } from "/world.js";
import { freeArea } from "./free_area.js";
import { isBehindTheArm } from "./before_it.js";
import { inside, spread, wayOf } from "./spread.js";
import { showVolumes } from "./volumes.js";

const WIDE = 20; // pixels for one tag, with the gap to the next one
const HIGH = 20;
const ABOVE = 26; // pixels between the row and the highest channel
const ON_THE_ARM = 40; // mm over the lower side of the arm: there the row stands, also while the channels go down
// mm over the lower end of the channel: on its black sleeve, and over the rim of a trough when the tips are at its floor. While the channels are up, the
// front plate of the arm stands before the sleeves: then the number stands on the collar of the tip. Where nothing of a channel is seen, it has no number.
const ON_THE_TUBE = 22;
const ON_THE_TIP = -12;
const SLIDE_SECONDS = 0.15; // from the one to the other
const TUBE = 68; // mm, the length of the sleeve
const WIDE_ENOUGH = 5.4; // pixels from one channel to the next: from there on a number has room on its tube
const TOO_NARROW = 4.9; // less, so that it does not change to and fro
const TOO_NEAR = 40; // pixels: when a tube is so wide, the camera stands under the arm to look into a vessel, and only the first tubes are seen
const TOGETHER = 3; // pixels from one channel to the next: nearer, eight lines would meet in one point and cover the channels. Then one tag says it for all
const EDGE = 6; // pixels to the edge of the picture

const isChannel = (index) => modelOf(index).category === "pipette_channel";
const shaftOf = (index) => world.childrenOf[index].find((child) => modelOf(child).category === "tip_mounting_shaft");
const hasTip = (index) => shaftOf(index) !== undefined && world.childrenOf[shaftOf(index)].length > 0;
const numberOf = (index, place) => /(\d+)$/.exec(world.names[index])?.[1] ?? String(place);

const point = new THREE.Vector3();

/** Pixels in the picture, or null behind the camera. */
export function onPicture(index, x, y, z) {
  const { camera, viewportEl } = renderer;
  point.set(x, y, z).applyMatrix4(world.matrices[index]);
  const behind = renderer.projection === "perspective" && (point.x - camera.position.x) * camera.matrixWorldInverse.elements[2] + (point.y - camera.position.y) * camera.matrixWorldInverse.elements[6] + (point.z - camera.position.z) * camera.matrixWorldInverse.elements[10] > 0;
  if (behind) return null;
  point.project(camera);
  return { x: ((point.x + 1) / 2) * viewportEl.clientWidth, y: ((1 - point.y) / 2) * viewportEl.clientHeight };
}

export function makeNumbers() {
  const layer = document.createElement("div");
  layer.id = "plr-look-channels";
  layer.setAttribute("aria-hidden", "true"); // PyLabRobot's tree and its panel have the same numbers as text
  const lines = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  layer.append(lines);
  document.querySelector("main").append(layer);
  document.getElementById("toolbar-halos-btn").title = "Numbers of the pipetting channels: blue with a tip, white without";

  let known = null;
  let rows = []; // for each arm: { arm, tags: [{ index, tag, line, end }], way, back }
  const build = () => {
    known = world;
    lines.replaceChildren();
    for (const tag of layer.querySelectorAll("span")) tag.remove();
    const byArm = new Map();
    world.names.forEach((_, index) => {
      if (isChannel(index)) byArm.set(world.parentOf[index], [...(byArm.get(world.parentOf[index]) ?? []), index]);
    });
    rows = [...byArm].map(([arm, channels]) => ({ arm, way: "x", back: false, print: 0, tags: channels.map((index, place) => makeTag(layer, lines, index, numberOf(index, place))) }));
  };
  return () => {
    if (known !== world) build();
    if (marks.halos) marks.halos.visible = false;
    const shown = marks.showHalos;
    if (layer.hidden === shown) layer.hidden = !shown;
    renderer.camera.updateMatrixWorld(); // else it still has the place of the picture before, and the numbers would swim when one turns the view
    if (shown) for (const row of rows) place(row);
    showVolumes(layer, shown);
  };
}

function makeTag(layer, lines, index, number) {
  const tag = document.createElement("span");
  tag.textContent = number;
  layer.append(tag);
  const make = (name) => lines.appendChild(document.createElementNS("http://www.w3.org/2000/svg", name));
  const [under, line, end] = [make("line"), make("line"), make("circle")];
  under.setAttribute("class", "under");
  end.setAttribute("r", "2.6");
  return { index, number, tag, under, line, end };
}

/** Puts the tags of one arm in their row, before each frame. */
function place(row) {
  const { arm, tags } = row;
  const free = freeArea();
  const at = tags.map(({ index }) => {
    const [sx, sy, sz] = sizeOf(modelOf(index));
    // The row stands at the arm, so it does not go up and down with each channel. What is not on an arm has its row over its own upper end.
    const level = arm < 0 ? sz : ON_THE_ARM - world.local[6 * index + 2];
    const [end, high] = [onPicture(index, sx / 2, sy / 2, 0), onPicture(index, sx / 2, sy / 2, level)];
    const there = end && high && isVisible(index) && end.x > free.left && end.x < free.right && end.y > free.top && end.y < free.bottom;
    return there ? { end, high } : null;
  });
  const seen = tags.flatMap((_, k) => (at[k] ? [k] : []));
  row.print = hasRoom(tags, seen, row.print);
  const level = levelOf(row, seen);
  const none = level === null || seen.some((k) => widthOf(tags[k].index) > TOO_NEAR);
  if (row.one && (row.print || none || seen.length < tags.length)) forAll(row, false);
  tags.forEach((tag, k) => show(tag, at[k] !== null && !none && !(row.one && k), row.print > 0));
  if (!seen.length || none) return;
  if (row.print) {
    slide(row, level);
    return seen.forEach((k) => print(tags[k], row.print, row.level));
  }

  const [first, last] = [at[seen[0]], at[seen[seen.length - 1]]];
  const [across, down] = [last.high.x - first.high.x, last.high.y - first.high.y];
  row.way = wayOf(across, down, row.way);
  const along = row.way === "x" ? across : down;
  if (Math.abs(along) > 4) row.back = along < 0; // seen exactly from the front the channels stand behind each other: then the order stays as it was
  const order = row.back ? [...seen].reverse() : seen;
  const apart = Math.hypot(at[seen[seen.length - 1]].end.x - at[seen[0]].end.x, at[seen[seen.length - 1]].end.y - at[seen[0]].end.y) / Math.max(1, seen.length - 1);
  if (seen.length > 2 && seen.length === tags.length && apart < (row.one ? TOGETHER * 1.15 : TOGETHER)) return one(row, at);
  if (row.one) forAll(row, false);

  if (row.way === "x") {
    const places = inside(spread(order.map((k) => at[k].high.x), WIDE), free.left + EDGE + WIDE / 2, free.right - EDGE - WIDE / 2);
    const highest = Math.min(...seen.map((k) => Math.min(at[k].high.y, at[k].end.y - ABOVE)));
    const y = Math.min(Math.max(highest, free.top + EDGE + HIGH / 2), free.bottom - EDGE - HIGH / 2);
    order.forEach((k, n) => put(tags[k], places[n], y, at[k].end, 0, HIGH / 2));
  } else {
    const places = inside(spread(order.map((k) => at[k].high.y), HIGH), free.top + EDGE + HIGH / 2, free.bottom - EDGE - HIGH / 2);
    const x = Math.min(Math.max(...seen.map((k) => Math.max(at[k].high.x, at[k].end.x))) + ABOVE + WIDE / 2, free.right - EDGE - WIDE / 2);
    order.forEach((k, n) => put(tags[k], x, places[n], at[k].end, -WIDE / 2, 0));
  }
}

/** One tag for all channels: "0-7", with one line to their middle. */
function one(row, at) {
  if (!row.one) forAll(row, true);
  const { tags } = row;
  const free = freeArea();
  const end = { x: (at[0].end.x + at[at.length - 1].end.x) / 2, y: (at[0].end.y + at[at.length - 1].end.y) / 2 };
  const y = Math.max(free.top + EDGE + HIGH / 2, Math.min(...at.map((one) => Math.min(one.high.y, one.end.y - ABOVE))));
  put(tags[0], Math.min(Math.max(end.x, free.left + 30), free.right - 30), y, end, 0, HIGH / 2);
}

function forAll(row, yes) {
  row.one = yes;
  const { tags } = row;
  tags[0].tag.textContent = yes ? `${tags[0].number}\u2013${tags[tags.length - 1].number}` : tags[0].number;
  tags[0].tag.classList.toggle("all", yes);
  tags.forEach((tag, k) => k && show(tag, !yes, false));
}

/** Pixels from one channel to the next if the numbers have room on the tubes, else 0. Nearer than now two channels never come to each other. */
function hasRoom(tags, seen, before) {
  if (seen.length < 2) return 0;
  const [first, last] = [tags[seen[0]].index, tags[seen[seen.length - 1]].index];
  const [sx, sy] = sizeOf(modelOf(first));
  const [low, high] = [onPicture(first, sx / 2, sy / 2, 0), onPicture(first, sx / 2, sy / 2, TUBE)];
  const next = onPicture(first, sx / 2, sy / 2 - sy, 0); // where a neighbour would stand that is as near as it can be
  const other = onPicture(last, sx / 2, sy / 2, 0);
  const far = other && onPicture(last, sx / 2, sy / 2 - sy, 0);
  if (!low || !high || !next || !far || low.y - high.y < TUBE / 4) return 0;
  const apart = Math.min(Math.abs(next.x - low.x), Math.abs(far.x - other.x));
  return apart >= (before ? TOO_NARROW : WIDE_ENOUGH) ? apart : 0;
}

const spot = new THREE.Vector3();

/** How high the numbers stand on their channels: where most of the row is seen. null when the arm hides the channels. The first, the middle and the last one are
 * looked at: they stand in one line. */
function levelOf({ tags }, seen) {
  const some = [...new Set([seen[0], seen[seen.length >> 1], seen[seen.length - 1]])].filter((k) => k !== undefined);
  const isSeen = (level) => some.filter((k) => {
    const { index } = tags[k];
    const [sx, sy] = sizeOf(modelOf(index));
    return !isBehindTheArm(spot.set(sx / 2, sy / 2, level).applyMatrix4(world.matrices[index]));
  }).length * 2 > some.length;
  if (isSeen(ON_THE_TUBE)) return ON_THE_TUBE;
  return some.length && some.every((k) => hasTip(tags[k].index)) && isSeen(ON_THE_TIP) ? ON_THE_TIP : null;
}

/** From the tube to the tip and back in a short glide. */
function slide(row, level) {
  const now = performance.now();
  const most = ((ON_THE_TUBE - ON_THE_TIP) * Math.min(100, now - (row.at ?? now))) / 1000 / SLIDE_SECONDS;
  row.at = now;
  row.level = row.level === undefined || row.level === null ? level : row.level + Math.max(-most, Math.min(most, level - row.level));
  if (row.level !== level) invalidate();
}

/** Pixels that a channel is wide in the picture. */
function widthOf(index) {
  const [sx, sy] = sizeOf(modelOf(index));
  const [a, b, c] = [onPicture(index, 0, 0, 0), onPicture(index, sx, 0, 0), onPicture(index, 0, sy, 0)];
  return a && b && c ? Math.max(Math.hypot(b.x - a.x, b.y - a.y), Math.hypot(c.x - a.x, c.y - a.y)) : 0;
}

/** The number on the tube. */
function print({ index, tag }, apart, level) {
  const [sx, sy] = sizeOf(modelOf(index));
  const at = onPicture(index, sx / 2, sy / 2, level);
  if (!at) return;
  tag.style.fontSize = `${Math.max(10.5, Math.min(24, Math.round((apart / 0.58) * 2) / 2))}px`;
  tag.style.transform = `translate(${round(at.x)}px, ${round(at.y)}px) translate(-50%, -50%)`;
}

function show(tag, yes, printed) {
  if (tag.shown === yes && tag.printed === printed) return;
  tag.shown = yes;
  tag.printed = printed;
  tag.tag.style.display = yes ? "" : "none";
  tag.tag.classList.toggle("printed", printed);
  if (!printed) tag.tag.style.fontSize = "";
  for (const part of [tag.under, tag.line, tag.end]) part.style.display = yes && !printed ? "" : "none";
}

const round = (value) => Math.round(value * 10) / 10;

/** `dx`, `dy`: from the middle of the tag to where its line begins. */
function put({ index, tag, under, line, end }, x, y, to, dx, dy) {
  tag.style.transform = `translate(${round(x)}px, ${round(y)}px) translate(-50%, -50%)`;
  tag.classList.toggle("with-tip", hasTip(index));
  for (const one of [under, line])
    for (const [name, value] of Object.entries({ x1: x + dx, y1: y + dy, x2: to.x, y2: to.y })) one.setAttribute(name, round(value));
  end.setAttribute("cx", round(to.x));
  end.setAttribute("cy", round(to.y));
}
