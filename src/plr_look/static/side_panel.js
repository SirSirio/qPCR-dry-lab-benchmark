// The panel at the right, with the Facility Tree, starts closed: the picture needs the room. Its own button opens it. After a reload of the
// page it is as the owner left it.

const KEPT = "plr-look-panel"; // the button of what is open, or "none"
const BUTTONS = ["toolbar-tree-btn", "toolbar-search-btn"];

export function keepSidePanel() {
  const panel = document.getElementById("sidepanel");
  const open = () => (panel.classList.contains("collapsed") ? "none" : BUTTONS.find((id) => document.getElementById(id).classList.contains("active")));
  const wanted = sessionStorage.getItem(KEPT) ?? "none";
  if (wanted !== open()) document.getElementById(wanted === "none" ? open() : wanted).click(); // the button of an open panel closes it
  for (const id of [...BUTTONS, "toolbar-right-toggle"]) document.getElementById(id).addEventListener("click", () => sessionStorage.setItem(KEPT, open()));
}
