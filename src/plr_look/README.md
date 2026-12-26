# A better look for PyLabRobot's 3D viewer

An addition to the page of PyLabRobot's `visualizer3D`. No file of PyLabRobot is changed, and nothing here knows our lab: its views and
names come from `src/cell/screen/lab_look.py`. How to use it: `look.py`.

| File in `static/` | What it does |
|---|---|
| `light.js` | A studio made in code (no picture is loaded) for reflections, one lamp with soft shadows, tone mapping that keeps colours |
| `floor.js` | Background, and a floor that fades into it. Its squares are those of the viewer's scale bar |
| `blocks.js` | Things without a 3D model: solid, with a soft edge and their name. Things with a model: no box, no lines |
| `views.js`, `sight.js` | The first view, the buttons, and the search for a side from which nothing stands in the way |

## Decisions

- **Solid blocks, no lines.** The form comes from light on a rounded edge. Racks and other thin things are a little darker than machines.
- **Names stand on the block** like a sign, on four sides and on the top. So what stands in front of a machine also covers its name, and
  the picture stays calm. Only things of 150 mm or more to every side get one.
- **A block can be looked into.** While a block with something inside it is selected (double click), it is glass.
- **A click ends at a solid machine.** The viewer lets it pass, because it draws such boxes see-through. This is the one line of its page
  that we change on the way to the browser: `PICK` in `look.py`.
- **The lamp stands still in the room.** The viewer's lights ride on the camera; shadows would then turn with every move of the mouse.
- **Shadows are drawn again only when something has moved**, at most 11 times a second. Turning the view costs nothing for them.
- **On a slow computer** the viewer lowers its quality by itself. Then the shadows go first, after that the reflections.
- **The house button** leads to the first view of the page. The plan from above is still there: click the Z of the small axes.

## Known limits

- Two machines of the same kind share the lines of what is inside them, so a plan from above may show those of the second one, too.
- The shadow picture covers the whole room with 2048 x 2048 points: about 3 mm for each in our room, coarser in a large hall.
