// The panel at the right, with the Facility Tree, starts closed: the picture needs the room. Its own button opens it. After a reload of the
// page it is as the owner left it.

const KEPT = "plr-look-panel"; // the button of what is open, or "none"
const BUTTONS = ["toolbar-tree-btn", "toolbar-search-btn"];

/** PyLabRobot's panels with the tips on the channels and the gripper open by themselves when a robot is ready, over the middle of the picture. They stay
 * closed until somebody clicks on their buttons in the upper bar. Only this first time: after it they are as the owner leaves them. */
export function keepPanelsClosed() {
  const bar = document.getElementById("navbar-device-tools");
  const watch = new MutationObserver(() => {
    if (!document.querySelector(".dt-panel")) return;
    watch.disconnect();
    for (const button of bar.querySelectorAll(".dt-btn.active")) button.click();
  });
  bar.addEventListener("click", (event) => event.isTrusted && watch.disconnect(), true);
  watch.observe(document.querySelector("main"), { childList: true });
}

export function keepSidePanel() {
  const panel = document.getElementById("sidepanel");
  const open = () => (panel.classList.contains("collapsed") ? "none" : BUTTONS.find((id) => document.getElementById(id).classList.contains("active")));
  const wanted = sessionStorage.getItem(KEPT) ?? "none";
  if (wanted !== open()) document.getElementById(wanted === "none" ? open() : wanted).click(); // the button of an open panel closes it
  for (const id of [...BUTTONS, "toolbar-right-toggle"]) document.getElementById(id).addEventListener("click", () => sessionStorage.setItem(KEPT, open()));
}
