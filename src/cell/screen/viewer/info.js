// The window about the thing that is selected. PyLabRobot shows there all data of the resource, for programmers. In front of it now stands what
// it is, what it does now, which plates are in it, and what one can write in an experiment (about.py). The data are still there, folded away.

const ASK_MS = 500;

let known = {}; // name in the tree -> what about.py says
let shown = null; // { panel, name }
let open = false; // the data of PyLabRobot, as the owner left them

const make = (tag, className, text = "") => {
  const made = document.createElement(tag);
  made.className = className;
  made.textContent = text; // never as HTML: names come from the experiment
  return made;
};

/** Called by PyLabRobot's panel.js each time it has filled its window, see INFO in run_panel.py. `names`: the thing, and what it is a part of. */
window.labInfo = (panel, names) => {
  const name = names.find((one) => known[one]) ?? null;
  const [close, ...theirs] = panel.children;
  const data = make("details", "lab-data");
  data.open = open;
  data.addEventListener("toggle", () => (open = data.open));
  data.append(make("summary", "", "All data of PyLabRobot"), ...theirs);
  const card = make("div", "lab-about");
  panel.replaceChildren(close, card, data);
  panel.classList.add("lab-info");
  shown = { card, name, part: names[0] };
  draw();
};

function draw() {
  if (!shown?.card.isConnected) return;
  const { card, name, part } = shown;
  const it = known[name];
  const follow = it && followButton(part);
  const text = JSON.stringify([name, part, it, follow?.textContent]);
  if (card.dataset.text === text) return; // so a line that is being copied stays selected
  card.dataset.text = text;
  if (!it) return card.replaceChildren(make("h2", "", part.replaceAll("_", " ")), make("p", "", "Part of the room."));
  const facts = make("dl", "");
  const fact = (key, value) => facts.append(make("dt", "", key), make("dd", "", value));
  if (it.now) fact("Now", it.now);
  if (it.plates) fact("Plates", it.plates.join(", ") || "none");
  for (const [key, value] of it.facts ?? []) fact(key, value); // what another lab wants to say, see `about` in run_panel.py
  if (part !== name) fact("Selected part", part.replace(`${name}_`, "").replaceAll("_", " "));
  card.replaceChildren(make("h2", "", it.title), ...(it.product ? [make("p", "lab-product", it.product)] : []), make("p", "", it.about), facts);
  if (follow) card.append(follow);
  if (it.lines.length) card.append(make("p", "lab-try", it.lines_title ?? "In your experiment"), make("pre", "", it.lines.join("\n")));
}

/** For a plate and for the arm: the camera goes along with it, see src/plr_look/static/follow.js. */
function followButton(part) {
  const look = window.plrLook;
  if (!look?.canFollow?.(part)) return null;
  const now = look.followed(part) === part;
  const button = make("button", "lab-btn lab-follow", now ? "Stop following" : "Follow");
  button.type = "button";
  button.addEventListener("click", () => {
    look.follow(now ? null : part);
    draw();
  });
  return button;
}

async function keepAsking() {
  for (;;) {
    if (!document.hidden && (shown?.card.isConnected || !Object.keys(known).length)) {
      try {
        known = await (await fetch("/run/about.json")).json();
        if (shown && !shown.name) shown.name = [shown.part].find((one) => known[one]) ?? null;
        draw();
      } catch {
        // The program has ended. The window keeps what it says.
      }
    }
    await new Promise((done) => setTimeout(done, ASK_MS));
  }
}
keepAsking(); // not awaited: run.js imports this file and must go on
