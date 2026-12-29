// All talk with the program behind the page. A key in the address goes along with every request.

const KEY = new URLSearchParams(location.search).get("key");

export class Wrong extends Error {                  // the program has understood and says no
  constructor(text, field) { super(text); this.field = field; }
}
export class Gone extends Error {}                  // no answer at all

async function ask(path, words = {}, options = {}) {
  const query = new URLSearchParams(KEY ? { ...words, key: KEY } : words).toString();
  let answer, told;
  try {
    answer = await fetch(path + (query ? "?" + query : ""), { cache: "no-store", ...options });
    told = await answer.json();
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new Gone("no answer");
  }
  if (!answer.ok) throw new Wrong(told.error ?? "That did not work.", told.field);
  return told;
}
const post = (path, body) => ask(path, {}, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export const lastPlan = () => ask("plan");
export const plan = (choices, signal) => ask("plan", { ...choices, ladders: choices.ladders.join(","), ladders_start: choices.ladders_start.join(",") }, { signal });
export const run = () => ask("run.json");
export const start = (choices, theme) => post("start", { choices, theme });
export const stop = () => post("stop", {});
export const newRack = (slot) => post("new_rack", { slot });
export const oldRack = (slot) => post("old_rack", { slot });
