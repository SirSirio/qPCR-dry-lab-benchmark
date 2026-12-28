// Drawings in millimetres, in the true sizes of the parts (src/plr_models/gel_parts/spec.json, Opentrons' data for the deck and the tips).
// A thing is placed by its front left corner (x, y); on the screen the front is at the bottom, so y counts downwards and depth is taken off.

export const RACK = { width: 31.93, depth: 85.43, apart: 31.94, left: [6.46, 8.97], right: [15.46, 13.47], pitch: 9 };
export const STAND = { width: 127.76, depth: 128.3 };
const AGAR = { x: 4.38, y: 6.65, width: 119, depth: 115 };
const LINE_X = [9.25, 66.25], FIRST_WELL = 10.95, WELL_PITCH = 4.5, LADDER_WELL = 118.22;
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

export const shade = (strip) => `s${(strip - 1) % 6 + 1}`;

// ---- colours that run over a surface: once for each picture

export const paints = (id) => `<defs>
  <linearGradient id="${id}-agar" x1="0" y1="0" x2="1" y2="1"><stop offset="0" class="agar-1"/><stop offset=".55" class="agar-2"/><stop offset="1" class="agar-3"/></linearGradient>
  <linearGradient id="${id}-stand" x1="0" y1="0" x2=".25" y2="1"><stop offset="0" class="stand-1"/><stop offset="1" class="stand-2"/></linearGradient>
  <linearGradient id="${id}-rack" x1="0" y1="0" x2="0" y2="1"><stop offset="0" class="rack-1"/><stop offset="1" class="rack-2"/></linearGradient>
  <linearGradient id="${id}-shine" class="shine" x1="0" y1="0" x2="1" y2=".7"><stop offset="0" stop-color="#fff" stop-opacity=".5"/><stop offset=".35" stop-color="#fff" stop-opacity="0"/></linearGradient>
  ${[1, 2, 3, 4, 5, 6].map((n) => `<linearGradient id="${id}-dye-${n}"><stop offset="0" class="s${n}" stop-opacity=".42"/><stop offset=".3" class="s${n}" stop-opacity=".17"/><stop offset="1" class="s${n}" stop-opacity="0"/></linearGradient>`).join("")}
  <filter id="${id}-shadow" x="-10%" y="-10%" width="120%" height="125%"><feDropShadow dx="0" dy="1.3" stdDeviation="1.5" class="shadow"/></filter></defs>`;

// ---- the parts

/** One rack with two places for strips. `both`: its two entries of plan.strips. */
export function rack(id, x, y, both, { small = false } = {}) {
  let out = `<g ${small ? "" : `filter="url(#${id}-shadow)"`}>` + rect(x + 0.3, y - RACK.depth, RACK.width - 0.6, RACK.depth, 1.8, "", `fill="url(#${id}-rack)"`)
    + rect(x + 20.4, y - RACK.depth, RACK.width - 20.7, RACK.depth, 1.8, "slope") + "</g>";
  if (!small) out += text(x + 26, y - 7.6, 3.5, "engraved", both[0].numbers[0]) + text(x + 26, y - RACK.depth + 9.4, 3.5, "engraved", both[1].numbers[7]);
  for (const strip of both) {
    const [dx, dy] = RACK[strip.side], cx = x + dx;
    out += `<g class="strip ${shade(strip.strip)}${strip.there ? " there" : ""}" data-strip="${strip.strip}">` + rect(cx - 4.4, y - dy - 67.4, 8.8, 71.8, 4.4, "plastic");
    strip.numbers.forEach((number, k) => {
      const cy = y - dy - RACK.pitch * k;
      out += circle(cx, cy, 3.3, "hole") + `<g class="tube" data-sample="${number}">` + circle(cx, cy, 3.75, "rim") + circle(cx, cy, 3.3, "liquid") + (small ? "" : text(cx, cy + 1.25, 3.5, "in-tube", number)) + "</g>";
    });
    out += "</g>";
  }
  return out;
}

/** The rack beside them: the strip for the buffer and the tubes with buffer and ladders. */
export function bufferRack(id, x, y, plan, { small = false } = {}) {
  const mix = plan.choices.buffer === "mix", used = { buffer: mix, ladder_1: false, ladder_2: false };
  for (const { ladder } of plan.ladders) if (ladder) used[ladder] = true;
  let out = `<g ${small ? "" : `filter="url(#${id}-shadow)"`}>` + rect(x + 0.3, y - RACK.depth, RACK.width - 0.6, RACK.depth, 1.8, "", `fill="url(#${id}-rack)"`) + "</g>";
  out += `<g data-part="buffer_strip" class="buffer-strip${mix ? " there" : ""}">` + rect(x + 2.06, y - 76.4, 8.8, 71.8, 4.4, "plastic");
  for (let tube = 1; tube <= 8; tube++) { const [dx, dy] = bufferAt(tube); out += circle(x + dx, y - dy, 3.3, "hole") + `<g class="tube" data-buffer="${tube}">` + circle(x + dx, y - dy, 3.75, "rim") + circle(x + dx, y - dy, 3.3, "liquid buffer") + "</g>"; }
  out += "</g>";
  for (const [name, words] of [["buffer", "Buffer"], ["ladder_1", "Ladder 1"], ["ladder_2", "Ladder 2"]]) {
    const [dx, dy] = TUBES[name];
    out += `<g data-part="${name}" class="big-tube${used[name] ? " there" : ""}">` + circle(x + dx, y - dy, 5.7, "hole") + `<g class="tube">` + circle(x + dx, y - dy, 6, "rim") + circle(x + dx, y - dy, 4.3, "liquid " + name) + (name === "ladder_2" ? circle(x + dx, y - dy, 1.9, "eye") : "") + "</g>"
      + (small ? "" : text(x + dx, y - dy + 10.2, 3.4, "engraved", words)) + "</g>";
  }
  return out;
}

/** One gel in its casting stand. */
export function gel(id, x, y, number, plan, { small = false } = {}) {
  const { width, depth } = STAND, top = y - AGAR.y - AGAR.depth, left = x + AGAR.x;
  let out = `<g class="gel" data-gel="${number}"><g ${small ? "" : `filter="url(#${id}-shadow)"`}>` + rect(x, y - depth, width, depth, 2.6, "", `fill="url(#${id}-stand)"`) + "</g>"
    + rect(x + 0.35, y - depth + 0.35, width - 0.7, depth - 0.7, 2.3, "stand-edge") + rect(x + 3.4, y - depth + 3.4, width - 6.8, depth - 6.8, 1.2, "stand-floor")
    + rect(left - 0.5, top + 0.9, AGAR.width + 1, AGAR.depth + 0.3, 1, "agar-side") + rect(left, top, AGAR.width, AGAR.depth, 0.8, "", `fill="url(#${id}-agar)"`)
    + `<path d="M${f(left)} ${f(top)}h52L${f(left + 14)} ${f(top + AGAR.depth)}H${f(left)}z" fill="url(#${id}-shine)"/>` + rect(left + 0.25, top + 0.25, AGAR.width - 0.5, AGAR.depth - 0.5, 0.7, "agar-edge");
  if (!small) out += [1, 2].map((line) => text(x + LINE_X[line - 1] - 0.6, y - 1.55, 3.3, "on-stand", `Line ${line}`)).join("") + text(x + width - 5, y - 1.55, 3.3, "on-stand end", `Gel ${number}`) + running(left + 24, y - 24);
  for (const one of plan.wells) if (one.gel === number) {
    const [dx, dy] = wellAt(one.line, one.well), wx = x + dx, wy = y - dy, n = one.strip ? (one.strip - 1) % 6 + 1 : (shadeOf(plan, one.number) ?? 1);
    out += `<g class="well s${n}${one.sample ? " there" : ""}" data-sample="${one.number}">` + rect(wx + 0.5, wy - 1.42, 15, 2.84, 0.3, "smear", `fill="url(#${id}-dye-${n})"`)
      + rect(wx - 0.62, wy - 1.5, 1.24, 3, 0.25, "pit") + rect(wx - 0.5, wy - 1.42, 1, 2.84, 0.2, "dye") + (small ? "" : rect(wx - 2, wy - 2.25, 14, 4.5, 0, "hand") + text(wx + 5, wy + 1.28, 3.7, "label", one.number)) + "</g>";
  }
  for (const one of plan.ladders) if (one.gel === number) {
    const [dx, dy] = ladderAt(one.line), wx = x + dx, wy = y - dy;
    out += `<g class="ladder-well ${one.ladder ?? ""}" data-ladder="${one.gel}-${one.line}">` + rect(wx - 0.62, wy - 0.85, 1.24, 1.7, 0.25, "pit") + rect(wx - 0.5, wy - 0.78, 1, 1.55, 0.2, "dye")
      + [6.6, 5.4, 4.2].map((long, k) => rect(wx + 1.9, wy - 1.75 + k * 1.3, long, 0.75, 0.37, "rung")).join("") + "</g>";
  }
  return out + "</g>";
}
const shadeOf = (plan, number) => { const strip = plan.strips.find((one) => one.numbers.includes(number)); return strip && (strip.strip - 1) % 6 + 1; };
const running = (x, y) => `<g class="running" transform="translate(${f(x)} ${f(y)})"><path d="M0 0H20M16.6 -2.6L20 0L16.6 2.6"/>${text(0, 5.6, 3, "", "the samples will run")}${text(0, 9.4, 3, "", "this way")}</g>`;

export function tipRack(x, y, tips) {
  const used = new Set(tips.used), now = new Set(tips.now);
  let out = rect(x, y - SLOT.depth, SLOT.width, SLOT.depth, 3, "tip-rack");
  for (let column = 1; column <= 12; column++) [..."ABCDEFGH"].forEach((row, k) => {
    const name = row + column, state = used.has(name) ? "used" : now.has(name) ? "now" : "free";
    out += circle(x + 14.36 + 9 * (column - 1), y - 74.26 + 9 * k, state === "used" ? 2.4 : 3.4, "tip " + state);
  });
  return out;
}

export const slotPlate = (slot) => { const [x, y] = slotAt(slot); return rect(x, y - SLOT.depth, SLOT.width, SLOT.depth, 3, "slot"); };
export const slotFrame = (slot, id) => { const [x, y] = slotAt(slot), depth = slot < 3 ? STAND.depth : SLOT.depth; return rect(x - 2.5, y - depth - 2.5, SLOT.width + 5, depth + 5, 5, "slot-frame", `data-frame="${id}"`); };

/** The 8 nozzles, 9 mm apart, seen from above. The origin is the front tip; with 4 tips the 4 front nozzles are empty. */
export function pipette(tips, name) {
  let out = "";
  if (tips > 1) {
    const empty = 8 - tips;
    out += rect(-5, -9 * (tips - 1) - 5, 10, 73, 5, "bar");
    for (let k = 1; k <= empty; k++) out += circle(0, 9 * k, 1.7, "no-tip");
    out += `<g class="ruler"><path d="M14 0H16M14 -9H16M15 0V-9"/>${text(17.5, -3.4, 3.4, "", "9 mm")}</g>`;
  } else out += circle(0, 0, 5.2, "bar");
  for (let k = 0; k < tips; k++) out += circle(0, -9 * k, 3, "tip-end " + name);
  return out;
}

/** One tube of a strip from the side, with what is in it. */
export function tubeFromTheSide(volumes, choices) {
  const bottom = 196, height = 128, sample = choices.in_tube, full = Math.max(volumes.mixture, choices.to_load, 1);
  const at = (value) => f(bottom - height * Math.max(0, value) / full), shape = "M14 22H72V104L58 186Q43 204 28 186L14 104Z", low = volumes.left_in_tube;
  const tooMuch = choices.to_load > volumes.mixture + 1e-9, middle = f((at(volumes.mixture) + at(low)) / 2);
  return `<svg viewBox="0 0 112 206" aria-hidden="true"><defs><clipPath id="tube-shape"><path d="${shape}"/></clipPath></defs><path d="${shape}" class="glass"/>
    <g clip-path="url(#tube-shape)"><rect class="sample" x="0" width="90" y="${at(sample)}" height="210"/>${volumes.buffer_per_tube ? `<rect class="buffer" x="0" width="90" y="${at(volumes.mixture)}" height="${f(at(sample) - at(volumes.mixture))}"/>` : ""}
    <rect class="glint" x="20" y="22" width="6" height="150" rx="3"/></g><path d="${shape}" class="outline"/><path d="M8 22H78" class="outline"/>
    <g class="takes${tooMuch ? " wrong" : ""}"><path d="M80 ${at(volumes.mixture)}h6V${at(low)}h-6"/><text x="91" y="${middle}">${choices.to_load}</text><text x="91" y="${middle + 14}" class="unit">µL</text></g></svg>`;
}
