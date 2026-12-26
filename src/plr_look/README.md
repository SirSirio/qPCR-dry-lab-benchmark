# A better look for PyLabRobot's 3D viewer

An addition to the page of PyLabRobot's `visualizer3D`. No file of PyLabRobot is changed, and nothing here knows our lab: its views and
names come from `src/cell/screen/lab_look.py`. How to use it: `look.py`.

| File in `static/` | What it does |
|---|---|
| `light.js` | A studio made in code (no picture is loaded) for reflections, one lamp with soft shadows, tone mapping that keeps colours |
| `floor.js` | Background, and a floor that fades into it. Its squares are those of the viewer's scale bar |
| `blocks.js` | Things without a 3D model: solid, with a soft edge and their name. Things with a model: no box, no lines |
| `merge.js` | Makes one thing to draw out of the many meshes of a model |
| `views.js`, `sight.js` | The first view, the menu of all machines, and the search for a side from which nothing stands in the way |

## Decisions

- **Solid blocks, no lines.** The form comes from light on a rounded edge. Racks and other thin things are a little darker than machines.
- **Names stand on the block** like a sign, on four sides and on the top. So what stands in front of a machine also covers its name, and
  the picture stays calm. Only things of 150 mm or more to every side get one.
- **A block can be looked into.** While a block with something inside it is selected (double click), it is glass.
- **A click ends at a solid machine.** The viewer lets it pass, because it draws such boxes see-through. This is the one line of its page
  that we change on the way to the browser: `PICK` in `look.py`.
- **The lamp stands still in the room.** The viewer's lights ride on the camera; shadows would then turn with every move of the mouse.
- **Shadows are drawn again only when something has moved**, at most 11 times a second. Turning the view does not draw them again.
- **The same look on every step of quality.** On a slow computer the viewer lowers its quality by itself, and on the last step it takes the
  reflections away. Metal shows nothing else, so it turned black. Here they stay; only the picture gets coarser and shadows follow later.
- **The menu comes from the tree**: all that stands in the room, is no furniture (`furniture`, by category) and is 150 mm or more to every side.
- **The house button** leads to the first view of the page. The plan from above is still there: click the Z of the small axes.

## What costs time

Measured with the complete lab (ten machines, room, arm) at 1400 x 850 on an integrated graphics chip, on a laptop at full load:

| | Things to draw | Work of the processor for a frame | Frames per second |
|---|---|---|---|
| The viewer as it is | 871 | 58 ms | 10 to 12 |
| With this look | 172 | 23 ms | 27 |

- **The number of things to draw costs most, by far.** A model has one mesh for each colour, and the outlines are extra. So `merge.js` puts the
  colours into the corners of one mesh. Meshes with a picture on them, with clear coat or with another transparency stay alone.
- The shadow costs about 6 ms of the graphics chip. For the reflections, the two weak lights and the floor no cost could be measured.

## Known limits

- Two machines of the same kind share the lines of what is inside them, so a plan from above may show those of the second one, too.
- The shadow picture covers the whole room with 2048 x 2048 points: about 3 mm for each in our room, coarser in a large hall.
