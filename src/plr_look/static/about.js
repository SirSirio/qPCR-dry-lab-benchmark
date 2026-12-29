// What a thing is, in the words of a person, for the page with one robot: in the window about the thing that was clicked, and in the small one under the mouse.
// PyLabRobot shows there all that a programmer may want. That is still there, folded away.

import { stateOf } from "/drawn.js";
import { modelOf, sizeOf, world } from "/world.js";
import { onSelection } from "/panel.js";

const KINDS = { // category -> what a person calls it
  plate: (model, index) => `Plate with ${world.childrenOf[index].length} wells`,
  well: () => "Well",
  trough: () => "Trough for liquid",
  tip: (model) => `Pipette tip${model.nominal_volume ? ` for ${model.nominal_volume} uL` : ""}${model.has_filter ? ", with a filter" : ""}`,
  tip_rack: (model, index) => `Rack with ${world.childrenOf[index].filter((spot) => world.childrenOf[spot].length).length} tips`,
  tip_spot: (model, index) => (world.childrenOf[index].length ? "Place with a tip" : "Empty place for a tip"),
  plate_carrier: () => "Carrier for plates",
  tip_carrier: () => "Carrier for tip racks",
  trough_carrier: () => "Carrier for troughs",
  resource_holder: () => "Place on a carrier",
  plate_holder: () => "Place on a carrier",
  deck: () => "The deck, on which the carriers stand",
  trash: () => "Waste for used tips",
  waste_block: () => "Waste block: here the tips are thrown away",
  x_arm: () => "The arm. It carries the channels to the left and right",
  pipette_channel: () => "Pipetting channel: it takes a tip, draws and gives liquid",
  channel_carriage: () => "Holder of a channel, with its motors",
  head96: () => "Head with 96 channels",
  iswap_head: () => "Plate gripper",
  iswap_column: () => "Plate gripper",
  iswap_link: () => "Plate gripper",
  mechanical_gripper: () => "Plate gripper",
  finger: () => "Finger of the plate gripper",
  autoload_sled: () => "Loader: it draws the carriers in and reads their labels",
  autoload_loading_tray: () => "Tray in front of the deck, for carriers to be loaded",
};

const words = (text) => text.replaceAll("_", " ");
const mL = (uL) => (uL >= 1000 ? `${(uL / 1000).toFixed(2)} mL` : `${Number(uL.toFixed(1))} uL`);

/** { title, kind, holds, size } */
function describe(index) {
  const model = modelOf(index);
  const name = world.names[index];
  const [, of, spot] = /^(.+)_(?:well|tipspot|tip_spot)_([A-P]?\d+)(?:#\d+)?$/.exec(name) ?? [];
  const channel = /_pipette_channel_(\d+)$/.exec(name)?.[1];
  const own = /^STAR[A-Za-z]*_(?:deck_)?(.+)$/.exec(name)?.[1]; // a part of the robot
  const title = channel ? `Channel ${channel}` : spot ? `${spot} of ${words(of)}` : own ? words(own[0].toUpperCase() + own.slice(1)) : words(name);
  const volume = stateOf.get(index)?.volume;
  const room = model.nominal_volume ?? model.max_volume;
  return {
    title,
    kind: KINDS[model.category]?.(model, index) ?? words(model.type ?? ""),
    holds: volume === undefined ? null : volume === 0 ? `nothing${room ? `, room for ${mL(Number(room)).replace(".00", "")}` : ""}` : `${mL(volume)}${room ? ` of ${mL(Number(room)).replace(".00", "")}` : ""}`,
    size: sizeOf(model).map((mm) => Math.round(mm * 10) / 10).join(" \u00d7 ") + " mm",
  };
}

const make = (tag, className, text = "") => {
  const made = document.createElement(tag);
  made.className = className;
  made.textContent = text; // never as HTML: names come from the script
  return made;
};

let shown = null; // { index, card }
let open = false; // the data of PyLabRobot, as the reader left them

function draw() {
  if (!shown?.card.isConnected || shown.index >= world.names.length) return;
  const it = describe(shown.index);
  const text = JSON.stringify(it);
  if (shown.text === text) return;
  shown.text = text;
  const facts = make("dl", "");
  for (const [key, value] of [["In it", it.holds], ["Size", it.size]]) if (value) facts.append(make("dt", "", key), make("dd", "", value));
  shown.card.replaceChildren(make("h2", "", it.title), make("p", "", it.kind), facts);
}

/** PyLabRobot fills its window again for each thing. */
function dress(panel, index) {
  if (index < 0 || panel.querySelector(":scope > .plr-look-about")) return;
  const [close, ...theirs] = panel.children;
  if (!close) return;
  const card = make("div", "plr-look-about");
  const data = make("details", "plr-look-data");
  data.open = open;
  data.addEventListener("toggle", () => (open = data.open));
  data.append(make("summary", "", "All data of PyLabRobot"), ...theirs);
  panel.replaceChildren(close, card, data);
  shown = { index, card, text: "" };
  draw();
}

export function tellInWords() {
  let selected = -1;
  onSelection((index) => (selected = index ?? -1));
  const main = document.querySelector("main");
  const filled = new MutationObserver(() => {
    const panel = main.querySelector(":scope > .uml-panel");
    if (panel) dress(panel, selected);
  });
  new MutationObserver(() => {
    const panel = main.querySelector(":scope > .uml-panel");
    if (!panel || panel.dataset.told) return;
    panel.dataset.told = "yes";
    filled.observe(panel, { childList: true });
    dress(panel, selected);
  }).observe(main, { childList: true });
  setInterval(draw, 300); // the volume runs down while the window is open

  const readout = document.getElementById("hover-readout");
  let mine = "";
  new MutationObserver(() => {
    if (readout.textContent === mine) return;
    const lines = readout.innerText.split("\n").map((line) => line.trim());
    const index = world?.indexOfName.get(lines[0]);
    if (index === undefined) return; // it shows a measure, or a thing of another kind
    const it = describe(index);
    readout.replaceChildren(...[it.title, it.kind.split(/[:.,]/)[0], it.holds].filter(Boolean).map((line) => make("div", "", line)));
    mine = readout.textContent;
  }).observe(readout, { childList: true, characterData: true, subtree: true });
}
