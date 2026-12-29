// The gel map for the bench: one sheet A4 for each gel, with a line to write on beside every number. To print, or as a picture.
// Readable without colours, too: every bar carries the number of its strip.

const $ = (id) => document.getElementById(id);
const SHEET = [210, 297], ROW = 8.25, TOP = 70, LINE_LEFT = [16, 109], LINE_WIDE = 85;      // mm
const INK = "#16222e", SOFT = "#4c5966", PALE = "#b9c3cc", FONT = "'Segoe UI', Arial, sans-serif";
const STRIPS = [["#174a8b", "#fff"], ["#3f87cc", "#0c1a28"], ["#11695a", "#fff"], ["#2f8f76", "#0c1a28"], ["#7a3b1f", "#fff"], ["#bb7d37", "#0c1a28"]], LADDERS = { ladder_1: ["#f78d1e", "#0c1a28"], ladder_2: ["#3f7d12", "#fff"] };
const text = (x, y, size, words, more = "") => `<text x="${x}" y="${y.toFixed(2)}" font-size="${size}" ${more}>${words}</text>`;
const bar = (x, y, high, colours, words) => `<rect x="${x}" y="${y.toFixed(2)}" width="7" height="${high}" rx=".7" fill="${colours?.[0] ?? "#fff"}" stroke="${colours?.[0] ?? (words ? SOFT : PALE)}" stroke-width=".3"/>` + (words ? text(x + 3.5, y + high / 2 + 1.25, 3.5, words, `text-anchor="middle" font-weight="600" fill="${colours?.[1] ?? INK}"`) : "");
let titles = [];

function sheet(plan, gel, when, inside, words) {
  const has = (some, well) => some.wells.some((one) => one[0] === gel && one[1] === well.line && one[2] === well.well), ladderIn = (some, line, end = "end") => some.ladders.some((one) => one[0] === gel && one[1] === line && (one[2] ?? "end") === end);
  const state = (sure, unsure) => !inside || sure ? "" : unsure ? "not sure" : "not loaded";
  const { choices, volumes } = plan, wells = plan.wells.filter((well) => well.gel === gel), many = plan.wells.some((well) => well.gel === 2);
  const loaded = `${choices.to_load} µL in each well. ${choices.buffer === "mix" ? `Loading buffer: ${volumes.buffer_per_tube} µL mixed into each ${choices.in_tube} µL of sample.` : "Loading buffer was in the samples."}`;
  let out = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${SHEET.join(" ")}" font-family="${FONT}" fill="${INK}"><rect width="${SHEET[0]}" height="${SHEET[1]}" fill="#fff"/>`
    + text(16, 24, 9, many ? `Gel ${gel}` : "Gel map", 'font-weight="650"') + text(16, 31.5, 4, loaded) + text(16, 37, 4, when, `fill="${SOFT}"`) + lines(words).map((one, k) => text(16, 42.4 + k * 4.6, 3.7, one, 'font-weight="600"')).join("");
  [["Name", 16, 76], ["Date", 84, 122], ["Gel", 130, 194]].forEach(([name, x, end]) => { out += text(x, 55, 3.6, name, `fill="${SOFT}"`) + `<path d="M${x + 10} 55.6H${end}" stroke="${SOFT}" stroke-width=".25"/>`; });
  for (const line of [1, 2]) {
    const x = LINE_LEFT[line - 1], ladder = plan.ladders.find((one) => one.gel === gel && one.line === line && one.at !== "start")?.ladder;
    out += text(x, TOP - 4.6, 4.4, `Line ${line}`, 'font-weight="650"') + text(x + 9, TOP - 0.6, 2.9, "strip", `fill="${SOFT}"`);
    const how = ladder ? state(ladderIn(inside?.sure ?? { ladders: [] }, line), ladderIn(inside?.unsure ?? { ladders: [] }, line)) : "";
    out += bar(x + 9, TOP + 0.6, 4.6, how ? null : LADDERS[ladder], ladder && "L") + text(x + 19, TOP + 4.4, 4.2, ladder ? ladder.replace("ladder_", "Ladder ") + (how && `, ${how}`) : "no ladder", ladder ? 'font-weight="600"' : `fill="${SOFT}"`);
    for (const well of wells.filter((one) => one.line === line)) {
      const y = TOP + 6.4 + (24 - well.well) * ROW, base = y + ROW - 2.3;
      if (well.ladder) {
        const how = inside ? state(ladderIn(inside.sure, line, "start"), ladderIn(inside.unsure, line, "start")) : "";
        out += bar(x + 9, y + 1, ROW - 2, how ? null : LADDERS[well.ladder], "L") + text(x + 19, base, 4.2, well.ladder.replace("ladder_", "Ladder ") + `<tspan font-size="3.6" font-weight="400"> in place of sample ${well.number}${how && `, ${how}`}</tspan>`, 'font-weight="600"');
        continue;
      }
      const how = well.sample && inside ? state(has(inside.sure, well), has(inside.unsure, well)) : "";
      out += bar(x + 9, y + 1, ROW - 2, how ? null : STRIPS[(well.strip - 1) % 6], how === "not sure" ? "?" : well.strip);
      out += well.sample ? text(x + 7, base, 5.4, well.sample, 'font-weight="650" text-anchor="end"') + `<path d="M${x + 19} ${(y + ROW - 1.2).toFixed(2)}H${x + LINE_WIDE}" stroke="${PALE}" stroke-width=".25"/>` + (how ? text(x + LINE_WIDE, base, 3.4, how, `text-anchor="end" fill="${how === "not sure" ? INK : SOFT}"${how === "not sure" ? ' font-weight="650"' : ""}`) : "") : text(x + 19, base, 3.6, "empty", `fill="${SOFT}"`);
    }
  }
  const foot = TOP + 6.4 + 24 * ROW + 3;
  return out + `<path d="M16 ${foot}H194" stroke="${INK}" stroke-width=".5"/>` + text(16, foot + 6, 4.2, "Front of the gel", 'font-weight="600"')
    + text(150, foot + 6, 4.2, "samples run this way", 'text-anchor="end"') + `<path d="M153 ${foot + 4.6}H192M188.4 ${foot + 2.6}L192 ${foot + 4.6}L188.4 ${foot + 6.6}" fill="none" stroke="${INK}" stroke-width=".5" stroke-linecap="round"/>`
    + text(16, foot + 12.4, 3.4, "Seen from above, as the gel stands on the robot: the wells at the left end of each lane, number 1 at the front.", `fill="${SOFT}"`) + "</svg>";
}

/** Long words in lines of the sheet's width. */
const lines = (words) => { const found = [""]; for (const word of words.replaceAll("\n", " ").split(" ")) found.at(-1).length + word.length > 98 ? found.push(word) : found.push([found.pop(), word].filter(Boolean).join(" ")); return found.filter(Boolean).slice(0, 2); };

/** `inside`: only for a run that was broken off, what is in the gels for certain and what is not. `words`: what one must know about it. */
export function open(plan, when, inside = null, words = "") {
  titles = [...new Set(plan.wells.map((well) => well.gel))];
  $("sheets").innerHTML = titles.map((gel) => sheet(plan, gel, when, inside, words)).join("");
  $("paper").showModal();
}
$("print").onclick = () => print();
$("close").onclick = () => $("paper").close();
$("paper").addEventListener("click", (event) => { if (event.target === $("paper")) $("paper").close(); });
$("save").onclick = async () => {                   // all sheets side by side in one picture
  const across = 1240, down = Math.round(across * SHEET[1] / SHEET[0]), canvas = Object.assign(document.createElement("canvas"), { width: across * titles.length, height: down }), pen = canvas.getContext("2d");
  for (const [k, svg] of [...$("sheets").children].entries()) {
    const picture = new Image(across, down), copy = svg.cloneNode(true);
    copy.setAttribute("width", across); copy.setAttribute("height", down);
    picture.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(copy.outerHTML);
    await picture.decode();
    pen.drawImage(picture, k * across, 0, across, down);
  }
  const link = Object.assign(document.createElement("a"), { href: canvas.toDataURL("image/png"), download: `gel-map-${new Date().toISOString().slice(0, 10)}.png` });
  document.body.append(link); link.click(); link.remove();
  $("save").textContent = "Saved"; setTimeout(() => { $("save").textContent = "Save as picture"; }, 2500);
};
