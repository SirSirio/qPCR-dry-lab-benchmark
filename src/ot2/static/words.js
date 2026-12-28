// The label under the mouse, in the words of the info window: "Strip 3" and what is in it, not the names in the program. See LABELS in run.py.

const ASK_MS = 1000;
let known = {};

window.ot2Label = (name) => {
  const it = known[name];
  return it ? [it.title, ...(it.facts ?? []).map(([key, value]) => `${key}: ${value}`)].join("\n") : null;
};

for (;;) {
  if (!document.hidden) {
    try {
      known = await (await fetch("/run/about.json")).json();
    } catch {
      // The program has ended. The labels stay as they are.
    }
  }
  await new Promise((done) => setTimeout(done, ASK_MS));
}
