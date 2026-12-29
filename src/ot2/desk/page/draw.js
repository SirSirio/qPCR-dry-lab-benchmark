// Drawings in millimetres, in the true sizes of the parts (src/plr_models/gel_parts/spec.json, Opentrons' data for the deck and the tips).
// A thing is placed by its front left corner (x, y); on the screen the front is at the bottom, so y counts downwards and depth is taken off.

export const RACK = { width: 31.93, depth: 85.43, apart: 31.94, left: [6.46, 8.97], right: [15.46, 13.47], pitch: 9 };
export const STAND = { width: 127.76, depth: 128.3 };
const AGAR = { x: 4.38, y: 6.65, width: 119, depth: 115 };
export const LINE_X = [9.25, 66.25], FIRST_WELL = 10.95, WELL_PITCH = 4.5, LADDER_WELL = 118.22;
export const BUFFER_RACK_X = 3 * RACK.apart;
const TUBES = { buffer: [20.95, 70.72], ladder_1: [20.95, 42.72], ladder_2: [20.95, 14.72] };
const SLOT = { width: 127.76, depth: 85.48, right: 132.5, back: 90.5 };
export const DECK = { width: 2 * SLOT.right + SLOT.width, depth: 3 * SLOT.back + SLOT.depth };

const f = (value) => +value.toFixed(2);
export const rect = (x, y, width, height, radius, name, more = "") => `<rect x="${f(x)}" y="${f(y)}" width="${f(width)}" height="${f(height)}" rx="${radius}" class="${name}" ${more}/>`;
export const circle = (x, y, r, name, more = "") => `<circle cx="${f(x)}" cy="${f(y)}" r="${r}" class="${name}" ${more}/>`;
export const text = (x, y, size, name, words, more = "") => `<text x="${f(x)}" y="${f(y)}" font-size="${size}" class="${name}" ${more}>${words}</text>`;

// ---- where things are, seen from the corner of their rack or gel: [to the right, to the back]

export function tubeAt(strip, tube) {               // strip: one of plan.strips; tube 1 = front
  const [x, y] = RACK[strip.side];
  return [(strip.rack - 1) * RACK.apart + x, y + RACK.pitch * (tube - 1)];
}
export const wellAt = (line, well) => [LINE_X[line - 1], FIRST_WELL + WELL_PITCH * (well - 1)];
export const ladderAt = (line) => [LINE_X[line - 1], LADDER_WELL];
export const bufferAt = (tube) => [RACK.left[0], RACK.left[1] + RACK.pitch * (tube - 1)];
export const bigTubeAt = (name) => TUBES[name];
export const slotAt = (slot) => [((slot - 1) % 3) * SLOT.right, DECK.depth - Math.floor((slot - 1) / 3) * SLOT.back];

/** The name of a ladder well: "1-2" at the end beside 24 or 48, "1-2-start" in place of the first sample. Of an entry of plan.ladders, a step, or [gel, line, at]. */
export function ladderKey(one) { const [gel, line, at] = Array.isArray(one) ? one : [...(one.line_of_ladder ?? [one.gel, one.line]).slice(0, 2), one.at]; return at === "start" ? `${gel}-${line}-start` : `${gel}-${line}`; }

export const shade = (strip) => `s${(strip - 1) % 6 + 1}`;

// ---- colours that run over a surface, and soft edges: once for each picture

const stops = (...some) => some.map(([offset, name, opacity]) => `<stop offset="${offset}" class="${name}"${opacity === undefined ? "" : ` stop-opacity="${opacity}"`}/>`).join("");

export const paints = (id) => `<defs>
  <linearGradient id="${id}-agar" x1="0" y1="0" x2="1" y2="1">${stops([0, "agar-1"], [0.5, "agar-2"], [1, "agar-3"])}</linearGradient>
  <linearGradient id="${id}-stand" x1="0" y1="0" x2="1" y2="1">${stops([0, "stand-1"], [0.55, "stand-2"], [1, "stand-3"])}</linearGradient>
  <linearGradient id="${id}-floor" x1="0" y1="0" x2="1" y2="1">${stops([0, "floor-1"], [1, "floor-2"])}</linearGradient>
  <linearGradient id="${id}-rack" x1="0" y1="0" x2="0" y2="1">${stops([0, "rack-1"], [1, "rack-2"])}</linearGradient>
  <linearGradient id="${id}-slope" x1="0" y1="0" x2="1" y2="0">${stops([0, "slope-1"], [1, "slope-2"])}</linearGradient>
  <linearGradient id="${id}-pit" x1="0" y1="0" x2="1" y2="1">${stops([0, "pit-1"], [1, "pit-2"])}</linearGradient>
  <linearGradient id="${id}-rim" x1="0" y1="0" x2="1" y2="1">${stops([0, "light", 0.95], [0.4, "light", 0.35], [1, "light", 0.05])}</linearGradient>
  <radialGradient id="${id}-gloss" cx=".12" cy=".06" r=".75">${stops([0, "light", 0.85], [0.35, "light", 0.32], [1, "light", 0])}</radialGradient>
  <linearGradient id="${id}-streak" x1="0" y1="0" x2="1" y2="0">${stops([0, "light", 0], [0.5, "light", 0.34], [1, "light", 0])}</linearGradient>
  <linearGradient id="${id}-fade">${stops([0, "white", 0.72], [0.12, "white", 0.5], [0.3, "white", 0.31], [0.55, "white", 0.13], [0.8, "white", 0.035], [1, "white", 0])}</linearGradient>
  <mask id="${id}-lanes" maskUnits="userSpaceOnUse" x="0" y="-130" width="34" height="132"><rect x="0" y="-130" width="34" height="132" fill="url(#${id}-fade)"/></mask>
  <mask id="${id}-short" maskUnits="userSpaceOnUse" x="0" y="-130" width="13" height="132"><rect x="0" y="-130" width="13" height="132" fill="url(#${id}-fade)"/></mask>
  <filter id="${id}-shadow" x="-15%" y="-10%" width="130%" height="130%"><feDropShadow dx="0" dy=".5" stdDeviation=".5" class="shadow near"/><feDropShadow dx="0" dy="2.2" stdDeviation="2.6" class="shadow far"/></filter>
  <filter id="${id}-soft" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="1.1"/></filter>
  <filter id="${id}-dye" x="-5%" y="-5%" width="110%" height="110%"><feGaussianBlur stdDeviation=".2 .28"/></filter></defs>`;

// ---- the parts

/** One rack with two places for strips. `both`: its two entries of plan.strips. */
export function rack(id, x, y, both, { small = false } = {}) {
  let out = `<g ${small ? "" : `filter="url(#${id}-shadow)"`}>` + rect(x + 0.35, y - RACK.depth, RACK.width - 0.7, RACK.depth, 1.8, "", `fill="url(#${id}-rack)"`)
    + rect(x + 20.4, y - RACK.depth, RACK.width - 20.75, RACK.depth, 1.8, "", `fill="url(#${id}-slope)"`) + "</g>";
  if (!small) out += rect(x + 0.6, y - RACK.depth + 0.25, RACK.width - 1.2, RACK.depth - 0.5, 1.6, "rack-edge") + text(x + 26, y - 7.4, 4.2, "engraved", both[0].numbers[0]) + text(x + 26, y - RACK.depth + 10.2, 4.2, "engraved", both[1].numbers[7]);
  for (const strip of both) {
    const [dx, dy] = RACK[strip.side], cx = x + dx;
    out += `<g class="strip ${shade(strip.strip)}${strip.there ? " there" : ""}" data-strip="${strip.strip}">` + rect(cx - 4.3, y - dy - 67.3, 8.6, 71.6, 4.3, "plastic");
    strip.numbers.forEach((number, k) => {
      const cy = y - dy - RACK.pitch * k;
      out += circle(cx, cy, 3.3, "hole") + `<g class="tube${strip.empty?.includes(number) ? " kept-empty" : ""}" data-sample="${number}">` + tube(cx, cy, 3.8, 3.35, "liquid", small) + (small ? "" : text(cx, cy + 1.5, 4.2, "in-tube", number)) + "</g>";
    });
    out += "</g>";
  }
  return out;
}
const tube = (x, y, outside, inside, name, small) => circle(x, y, outside, "rim") + circle(x, y, inside, name) + (small ? "" : `<path d="M${f(x - inside * 0.72)} ${f(y - inside * 0.36)}A${inside * 0.8} ${inside * 0.8} 0 0 1 ${f(x + inside * 0.1)} ${f(y - inside * 0.8)}" class="glint"/>`);

/** The rack beside them: the strip for the buffer and the tubes with buffer and ladders. */
export function bufferRack(id, x, y, plan, { small = false } = {}) {
  const mix = plan.choices.buffer === "mix", used = { buffer: mix, ladder_1: false, ladder_2: false };
  for (const { ladder } of plan.ladders) if (ladder) used[ladder] = true;
  let out = `<g ${small ? "" : `filter="url(#${id}-shadow)"`}>` + rect(x + 0.35, y - RACK.depth, RACK.width - 0.7, RACK.depth, 1.8, "", `fill="url(#${id}-rack)"`) + "</g>" + (small ? "" : rect(x + 0.6, y - RACK.depth + 0.25, RACK.width - 1.2, RACK.depth - 0.5, 1.6, "rack-edge"));
  out += `<g class="buffer-strip${mix ? " there" : ""}">` + rect(x + 2.16, y - 76.3, 8.6, 71.6, 4.3, "plastic");
  for (let k = 1; k <= 8; k++) { const [dx, dy] = bufferAt(k); out += circle(x + dx, y - dy, 3.3, "hole") + `<g class="tube" data-buffer="${k}">` + tube(x + dx, y - dy, 3.8, 3.35, "liquid buffer", small) + "</g>"; }
  out += "</g>";
  for (const [name, words] of [["buffer", "Buffer"], ["ladder_1", "Ladder 1"], ["ladder_2", "Ladder 2"]]) {
    const [dx, dy] = TUBES[name];
    out += `<g class="big-tube${used[name] ? " there" : ""}">` + circle(x + dx, y - dy, 5.7, "hole") + `<g class="tube">` + tube(x + dx, y - dy, 6.2, 4.7, "liquid " + name, small) + "</g>" + (small ? "" : text(x + dx, y - dy + 11, 4, "engraved", words)) + "</g>";
  }
  return out + (small ? "" : "");
}

/** One gel in its casting stand, seen from above, light from the left at the back. */
export function gel(id, x, y, number, plan, { small = false } = {}) {
  const { width, depth } = STAND, top = y - AGAR.y - AGAR.depth, left = x + AGAR.x, back = y - depth, right = left + AGAR.width, front = top + AGAR.depth;
  const wells = plan.wells.filter((one) => one.gel === number), ladders = plan.ladders.filter((one) => one.gel === number && one.at !== "start");
  let out = `<g class="gel" data-gel="${number}">` + `<g ${small ? "" : `filter="url(#${id}-shadow)"`}>` + rect(x, back, width, depth, 2.4, "", `fill="url(#${id}-stand)"`) + "</g>";
  if (small) out += rect(x + 3.6, back + 3.6, width - 7.2, depth - 7.2, 1, "floor") + rect(left, top, AGAR.width, AGAR.depth, 0.8, "", `fill="url(#${id}-agar)"`);
  else {
    const [a, b, c, d] = [x + 3.5, back + 3.4, x + width - 3.5, y - 3.4], in_ = 1.7;          // the opening of the stand, and how far its walls go in downwards
    const wall = (name, ...points) => `<path d="M${points.map((p) => p.map(f).join(" ")).join("L")}Z" class="${name}"/>`;
    out += rect(x + 0.3, back + 0.3, width - 0.6, depth - 0.6, 2.2, "stand-rim", `stroke="url(#${id}-rim)"`)
      + rect(x + 15.3, back + 0.55, 86.2, 2.4, 0.6, "lower") + rect(x + 15.3, y - 2.95, 86.2, 2.4, 0.6, "lower")                // front and back wall are lower in the middle
      + wall("in-shade", [a, b], [c, b], [c - in_, b + in_], [a + in_, b + in_]) + wall("in-shade", [a, b], [a + in_, b + in_], [a + in_, d - in_], [a, d])
      + wall("in-light", [c, b], [c, d], [c - in_, d - in_], [c - in_, b + in_]) + wall("in-light", [a, d], [a + in_, d - in_], [c - in_, d - in_], [c, d])
      + rect(a + in_, b + in_, c - a - 2 * in_, d - b - 2 * in_, 0.4, "", `fill="url(#${id}-floor)"`);
    for (let k = 0; k < 8; k++) out += rect(x + 9.25 + 14.25 * k - 0.65, back + 3.1, 1.3, 1.4, 0.2, "groove") + rect(x + 9.25 + 14.25 * k - 0.65, y - 4.5, 1.3, 1.4, 0.2, "groove");
    out += rect(left + 0.8, top + 1.6, AGAR.width + 0.2, AGAR.depth + 0.6, 1.4, "agar-shadow", `filter="url(#${id}-soft)"`) + rect(left, top + 1.1, AGAR.width, AGAR.depth, 1.3, "agar-side")
      + rect(left, top, AGAR.width, AGAR.depth, 1.3, "", `fill="url(#${id}-agar)"`) + rect(left + 1, top + 1, AGAR.width - 2, AGAR.depth - 2, 0.9, "agar-glow", `filter="url(#${id}-soft)"`)
      + rect(left, top, AGAR.width, AGAR.depth, 1.3, "gloss", `fill="url(#${id}-gloss)"`)
      + `<path d="M${f(left + 58)} ${f(top)}h20L${f(left + 40)} ${f(front)}h-20Z" class="gloss" fill="url(#${id}-streak)"/><path d="M${f(left + 84)} ${f(top)}h6L${f(left + 52)} ${f(front)}h-6Z" class="gloss" fill="url(#${id}-streak)"/>`
      + rect(left + 0.2, top + 0.2, AGAR.width - 0.4, AGAR.depth - 0.4, 1.1, "agar-edge", `stroke="url(#${id}-rim)"`) + `<path d="M${f(left + 1.2)} ${f(front - 0.15)}H${f(right - 1.2)}" class="agar-front"/>`;
    out += [1, 2].map((line) => text(x + LINE_X[line - 1] + 1.6, y - 1, 3.2, "on-stand", `Line ${line}`)).join("") + `<g class="running" transform="translate(${f(right - 21.5)} ${f(front - 44)})"><path d="M0 0H15M12.4 -2L15 0L12.4 2"/>${text(-1, 5, 3, "", "samples will")}${text(-1, 8.6, 3, "", "run this way")}</g>`;
  }
  // the dye lies in the gel, below the wells and the numbers
  // (whole colours, softened, and only then faded by a mask: a blur over a pale gradient would make stripes)
  const lanes = (line, mask, inside) => `<g transform="translate(${f(x + LINE_X[line - 1] + 0.9)} ${f(y)})" mask="url(#${id}-${mask})"><g ${small ? "" : `filter="url(#${id}-dye)"`}>${inside}</g></g>`;
  for (const line of [1, 2]) {
    out += lanes(line, "lanes", wells.filter((well) => well.line === line).map((one) => rect(-0.6, -wellAt(line, one.well)[1] - 1.45, 34, 2.9, 0.6, `well-lane ${shadeOf(plan, one)}${one.sample ? " there" : ""}`, `data-lane="${one.number}"`)).join(""));
    const first = wells.find((well) => well.line === line && well.ladder), one = ladders.find((ladder) => ladder.line === line);
    if (first) out += lanes(line, "short", rect(-0.6, -wellAt(line, first.well)[1] - 1.45, 13, 2.9, 0.6, `well-lane there ${first.ladder}`, `data-lane="${number}-${line}-start"`));
    if (one?.ladder) out += lanes(line, "short", rect(-0.6, -LADDER_WELL - 0.8, 13, 1.6, 0.5, `well-lane there ${one.ladder}`, `data-lane="${number}-${line}"`));
  }
  for (const one of wells) {                        // small: a ladder in place of a sample is a well like the others; the map in the 3D page finds it by data-sample
    const [dx, dy] = wellAt(one.line, one.well), wx = x + dx, wy = y - dy;
    out += `<g class="${one.ladder && small ? `well ${one.ladder} there" data-sample="${one.number}` : one.ladder ? `ladder-well ${one.ladder} there" data-ladder="${one.gel}-${one.line}-start" data-instead="${one.number}` : `well ${shadeOf(plan, one)}${one.sample ? " there" : ""}" data-sample="${one.number}`}">` + (small ? rect(wx - 0.5, wy - 1.5, 2, 3, 0.3, "dye")
      : rect(wx - 6, wy - 2.25, 37, 4.5, 0, "hand") + hollow(id, wx, wy, 3.1) + text(wx - 1.05, wy + 1.18, 3.4, "label", one.ladder ? "L" : one.number)) + "</g>";
  }
  for (const one of ladders) {
    const [dx, dy] = ladderAt(one.line), wx = x + dx, wy = y - dy;
    out += `<g class="ladder-well ${one.ladder ?? ""}${one.ladder ? " there" : ""}" data-ladder="${one.gel}-${one.line}">` + (small ? rect(wx - 0.5, wy - 0.8, 2, 1.6, 0.3, "dye") : hollow(id, wx, wy, 1.7) + (one.possible ? text(wx - 1.05, wy + 1.05, 3, "label", "L") : "")) + "</g>";
  }
  return out + "</g>";
}
/** A well: a small slit in the gel, drawn 1.9 wide instead of 1.0, all to the side of the dye. */
const hollow = (id, x, y, high) => rect(x - 0.38, y - high / 2 + 0.1, 1.98, high + 0.12, 0.36, "lip") + rect(x - 0.5, y - high / 2, 1.9, high, 0.32, "", `fill="url(#${id}-pit)"`)
  + rect(x - 0.5, y - high / 2, 1.9, high, 0.32, "dye") + `<path d="M${f(x - 0.32)} ${f(y + high / 2 - 0.25)}V${f(y - high / 2 + 0.34)}Q${f(x - 0.32)} ${f(y - high / 2 + 0.16)} ${f(x - 0.1)} ${f(y - high / 2 + 0.16)}H${f(x + 1.15)}" class="depth"/>`;
const shadeOf = (plan, well) => shade(well.strip ?? plan.strips.find((one) => one.numbers.includes(well.number)).strip);

export function tipRack(x, y, tips) {
  const used = new Set(tips.used), now = new Set(tips.now);
  let out = rect(x, y - SLOT.depth, SLOT.width, SLOT.depth, 3, "tip-rack");
  for (let column = 1; column <= 12; column++) [..."ABCDEFGH"].forEach((row, k) => {
    const name = row + column, state = used.has(name) ? "used" : now.has(name) ? "now" : "free";
    out += circle(x + 14.36 + 9 * (column - 1), y - 74.26 + 9 * k, state === "used" ? 2.4 : 3.5, "tip " + state);
  });
  return out;
}

export const slotPlate = (slot) => { const [x, y] = slotAt(slot); return rect(x, y - SLOT.depth, SLOT.width, SLOT.depth, 3, "slot"); };
export const slotFrame = (slot, id) => { const [x, y] = slotAt(slot), depth = slot < 3 ? STAND.depth : SLOT.depth; return rect(x - 2.5, y - depth - 2.5, SLOT.width + 5, depth + 5, 5, "slot-frame", `data-frame="${id}"`); };

/** The 8 nozzles, 9 mm apart, seen from above. The origin is the front tip; with 4 tips the 4 front nozzles are empty. */
export function pipette(tips, name, first = null) {        // first: a ladder in the front tip, beside the samples
  let out = "";
  if (tips > 1) {
    const empty = 8 - tips, end = 9 * empty + 2;
    // the empty nozzles reach over the front of the gel: there the pipette fades, so that it covers nothing
    if (empty) out += `<defs>${["body", "edge"].map((part) => `<linearGradient id="pipette-${part}" gradientUnits="userSpaceOnUse" x1="0" y1="${empty > 2 ? 4 : 0}" x2="0" y2="${end}">${stops([0, `bar-${part}`, 1], [0.35, `bar-${part}`, 0.75], [1, `bar-${part}`, 0])}</linearGradient>`).join("")}</defs>`;
    out += rect(-5, -9 * (tips - 1) - 5, 10, 73, 5, empty ? "" : "bar", empty ? 'fill="url(#pipette-body)" stroke="url(#pipette-edge)" stroke-width=".3"' : "");
    for (let k = 1; k <= empty; k++) out += circle(0, 9 * k, 1.7, "no-tip", `opacity="${empty > 2 ? 1.1 - k * 0.27 : 0.8}"`);
    out += `<g class="ruler"><path d="M35 0H37M35 -9H37M36 0V-9"/>${text(38.4, -3.3, 3.4, "", "9 mm")}</g>`;
  } else out += circle(0, 0, 5, "bar");
  for (let k = 0; k < tips; k++) out += circle(0, -9 * k, 2.7, "tip-end " + (k === 0 && first || name));
  return out;
}

/** One tube of a strip from the side: what is in it, what goes out and what stays. */
export function tubeFromTheSide(volumes, choices) {
  const bottom = 178, height = 118, full = Math.max(volumes.mixture, choices.to_load, 1), shape = "M8 14H66V92L54 170Q37 190 20 170L8 92Z";
  const at = (value) => f(bottom - height * Math.max(0, value) / full), surface = at(volumes.mixture), low = at(volumes.left_in_tube), wrong = choices.to_load > volumes.mixture + 1e-9;
  const said = (y, words, name = "") => `<text x="37" y="${f(y)}" class="${name}">${words}</text>`, µ = (value) => +(+value).toFixed(2);
  const beside = (y, value, words, name = "") => `<text x="82" y="${f(y)}" class="beside ${name}">${µ(value)}<tspan x="82" dy="14">${words}</tspan></text>`;
  const out = (surface + low) / 2, stays = Math.max((low + bottom) / 2, out + 33);
  return `<svg viewBox="0 0 122 192" role="img" aria-label="${µ(choices.in_tube)} µL of sample${volumes.buffer_per_tube ? ` and ${µ(volumes.buffer_per_tube)} µL of buffer` : ""}, ${µ(choices.to_load)} go out, ${µ(volumes.left_in_tube)} stay"><defs><clipPath id="tube-shape"><path d="${shape}"/></clipPath></defs><path d="${shape}" class="glass"/>
    <g clip-path="url(#tube-shape)"><rect class="sample" x="0" width="80" y="${at(choices.in_tube)}" height="200"/>${volumes.buffer_per_tube ? `<rect class="buffer" x="0" width="80" y="${surface}" height="${f(at(choices.in_tube) - surface)}"/>` : ""}<rect class="gleam" x="14" y="16" width="5" height="140" rx="2.5"/></g>
    <path d="${shape}" class="outline"/><path d="M3 14H71" class="outline"/>${said(at(choices.in_tube) + 24, µ(choices.in_tube))}${volumes.buffer_per_tube ? said((at(choices.in_tube) + surface) / 2 + 5, "+ " + µ(volumes.buffer_per_tube), "on-buffer") : ""}
    <g class="takes${wrong ? " wrong" : ""}"><path d="M71 ${surface}h5V${wrong ? bottom : low}h-5"/>${beside(out - 1, choices.to_load, "out")}</g>${wrong ? "" : beside(Math.min(stays, 176), volumes.left_in_tube, "stay", "stays")}</svg>`;
}
