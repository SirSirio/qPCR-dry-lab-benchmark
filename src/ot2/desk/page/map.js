// The gel map for the bench: one sheet A4 for each gel, with a line to write on beside every number. To print, or as a picture.

const $ = (id) => document.getElementById(id);
const SHEET = [210, 297], ROW = 8.6, TOP = 62, LINE_LEFT = [16, 111], LINE_WIDE = 83;      // mm
const INK = "#16222e", SOFT = "#5a6875", PALE = "#c3ccd4", FONT = "'Segoe UI', Arial, sans-serif";
const SHADES = ["#174a8b", "#3f87cc", "#11695a", "#2f8f76", "#7a3b1f", "#bb7d37"];
const text = (x, y, size, words, more = "") => `<text x="${x}" y="${y}" font-size="${size}" ${more}>${words}</text>`;
let titles = [];

function sheet(plan, gel, when) {
  const { choices, volumes } = plan, wells = plan.wells.filter((well) => well.gel === gel), many = plan.wells.some((well) => well.gel === 2);
  const loaded = `${choices.to_load} µL in each well${choices.buffer === "mix" ? `, with ${volumes.buffer_per_tube} µL of loading buffer mixed into each ${choices.in_tube} µL` : ", loading buffer was in the samples"}`;
  let out = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${SHEET.join(" ")}" font-family="${FONT}" fill="${INK}"><rect width="${SHEET[0]}" height="${SHEET[1]}" fill="#fff"/>`
    + text(16, 24, 9, many ? `Gel ${gel}` : "Gel map", 'font-weight="650"') + text(16, 31.5, 4, `${loaded}.`) + text(16, 37, 4, when, `fill="${SOFT}"`);
  [["Name", 16, 60], ["Date", 82, 40], ["Gel", 128, 66]].forEach(([name, x, wide]) => { out += text(x, 49, 3.6, name, `fill="${SOFT}"`) + `<path d="M${x + 11} 49.6H${x + wide}" stroke="${SOFT}" stroke-width=".25"/>`; });
  for (const line of [1, 2]) {
    const x = LINE_LEFT[line - 1], ladder = plan.ladders.find((one) => one.gel === gel && one.line === line)?.ladder;
    out += text(x, TOP - 3.4, 4.4, `Line ${line}`, 'font-weight="650"');
    out += `<rect x="${x}" y="${TOP}" width="2" height="3.6" rx=".4" fill="${ladder ? INK : "none"}" stroke="${ladder ? INK : PALE}" stroke-width=".3"/>` + text(x + 15, TOP + 3.6, 4.4, ladder ? ladder.replace("ladder_", "Ladder ") : "no ladder", ladder ? 'font-weight="600"' : `fill="${SOFT}"`);
    for (const well of wells.filter((one) => one.line === line)) {
      const y = TOP + 6 + (24 - well.well) * ROW, fill = well.strip ? SHADES[(well.strip - 1) % 6] : "none";
      out += `<rect x="${x}" y="${y + 1}" width="2" height="${ROW - 2.4}" rx=".4" fill="${fill}" stroke="${well.strip ? fill : PALE}" stroke-width=".3"/>`;
      out += well.sample ? text(x + 12, y + ROW - 2.3, 5.6, well.sample, 'font-weight="650" text-anchor="end"') + `<path d="M${x + 15} ${y + ROW - 1.4}H${x + LINE_WIDE}" stroke="${PALE}" stroke-width=".25"/>` : text(x + 15, y + ROW - 2.4, 3.6, "empty", `fill="${SOFT}"`);
    }
  }
  const foot = TOP + 6 + 24 * ROW + 7;
  return out + `<path d="M16 ${foot - 4.5}H194" stroke="${INK}" stroke-width=".5"/>` + text(105, foot + 1.5, 4, "Front of the gel", 'text-anchor="middle"') + text(16, foot + 10, 3.4, "Seen from above, as the gel stood on the robot. The bars show the strips by their colours.", `fill="${SOFT}"`) + "</svg>";
}

export function open(plan, when) {
  const gels = [...new Set(plan.wells.map((well) => well.gel))];
  $("sheets").innerHTML = gels.map((gel) => sheet(plan, gel, when)).join("");
  titles = gels;
  $("paper").showModal();
}
$("print").onclick = () => print();
$("close").onclick = () => $("paper").close();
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
