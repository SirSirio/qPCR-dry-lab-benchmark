// The arm glides in PyLabRobot's 3D viewer. What a click selects is changed in run_panel.py; light, blocks and views: src/plr_look.

while (!window.plrViewer?.resources().length) await new Promise((done) => setTimeout(done, 100));
const { setGlideSeconds } = await import("/live.js");

setGlideSeconds(0.06); // the program sends about 20 positions a second; the page draws the way between two of them

// PyLabRobot opens pictures of the grippers and of the pipetting channels over the room. They stay one click away, in the top bar.
if (document.querySelector("main .dt-panel")) for (const button of [...document.querySelectorAll("#navbar-device-tools button.active")]) button.click();
