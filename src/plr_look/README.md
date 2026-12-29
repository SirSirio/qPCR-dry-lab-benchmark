# A better look for PyLabRobot's 3D viewer

An addition to the page of PyLabRobot's `visualizer3D`. No file of PyLabRobot is changed, and nothing here knows our lab: its views and
names come from `src/cell/screen/lab_look.py`. How to use it: `look.py`.

**A page with one Hamilton STAR** needs one call, `show_star(viewer)` in `plain_viewer.py`, for any `Viewer3D`, before or after its `start()`. Who
reads `viewer.fs_port` later, such as the page of `src/twin`, gets the look without a change. The call also gives the robot its better shapes
(`src/plr_models/hamilton_star`, `hamilton_carriers`, `vessels`) and brings the script that draws the true level of the liquid. To try it with a
script of `my_experiments`: `star.cmd` in the main folder of the repository.

| File in `static/` | What it does |
|---|---|
| `light.js` | A studio made in code (no picture is loaded) for reflections, one lamp with soft shadows, tone mapping that keeps colours |
| `floor.js` | Background, and a floor that fades into it. Its squares are those of the viewer's scale bar |
| `steel.js` | Brushed steel for the surfaces that a model calls `steel_sheet`: fine lines along the tracks, and lamps drawn out across them |
| `bench.js` | A white lab bench under the robot; the floor lies 900 mm lower. Only a picture, no resource |
| `blocks.js` | Things without a 3D model: solid, with a soft edge and their name. Things with a model: no box, no lines |
| `prepare.js` | Holds the picture back until all models are here and all programs of the graphics card are built |
| `pick.js`, `click.js` | What is under the mouse, by the drawn shape; one click selects it |
| `merge.js` | Makes one thing to draw out of the many meshes of a model |
| `window.js`, `cut.js` | A window through what stands in the way: for the picture, and the same rule for the mouse |
| `views.js`, `sight.js` | The buttons for the views, the menu, and the search for a side from which nothing stands in the way |
| `travel.js` | The camera glides to a view |
| `rows.js`, `room.js` | A view of one row of machines, without the other; which thing stands where in the room |
| `follow.js`, `chase.js`, `mark.js` | The camera goes along with a plate or the arm; its soft movement; the colour of the plate that is followed |
| `side_panel.js` | The Facility Tree starts closed |
| `numbers.js`, `spread.js` | The numbers of the pipetting channels, and the arithmetic that keeps them apart and in order |
| `before_it.js` | Whether the arm stands before a channel: then its number goes to the tip, or away |
| `volumes.js` | A small sign with the volume at the front of a trough |
| `soon.js` | Reads the models of the arm and the channels before Play; PyLabRobot makes them only in `setup()` |
| `solid_arm.js`, `hood.js`, `cut_shape.js` | For one robot: the arm is solid, and its front window is folded up |
| `free_area.js` | The part of the picture that no panel covers; the views are placed in it |
| `glass.js`, `solid.js`, `edges.js`, `edges_worker.js` | See-through: housings and racks as glass with their edges, and the rule for what stays solid |

## Decisions

- **Solid blocks, no lines.** The form comes from light on a rounded edge. Racks and other thin things are a little darker than machines.
- **Names stand on the block** like a sign, on four sides and on the top. So what stands in front of a machine also covers its name, and
  the picture stays calm. Only things of 150 mm or more to every side get one.
- **A block can be looked into.** While a block with something inside it is selected (double click), it is glass.
- **A click takes what one sees.** The viewer looks at boxes, and the box of a rack is mostly air, so a click on a machine took the rack in
  front of it. Now the drawn shape counts, and glass lets the click pass. For this, two lines of the viewer's page are changed on the way to
  the browser: `PICK` and `HITS` in `look.py`.
- **One click selects**, a click into the empty takes the selection away. The viewer needs a double click for that, and nobody finds it. The
  double click is still there: it takes the part under the mouse when its machine is selected.
- **White is white.** The photos of the makers show white housings at 235 to 245 of 255. Our upright sides were at 150 to 175, because the lamp
  hangs above. They have more light from the room and from the camera now: 205 to 230 upright, up to 248 on top, and nothing is burnt out.
- **Quiet at first:** the numbers of the pipetting channels (button on the left), the box with numbers (last entry of the menu), and the thin
  coloured lines at the reference points of moving parts are off.
- **First the picture, then Play.** With an empty cache the graphics card needs seconds for its programs, and the page stood still for 2 to 5 s
  in the middle of the first movement. Now the page says "Preparing the picture ..." for some seconds, and then nothing stands still.
- **One row of machines** (`Row` in `look.py`). What stands wholly between the camera and the line of the rail is taken away; what stands across that line
  stays. This follows from the places of the things, and no name is needed. The viewer's own switch for a resource does the work, so hidden things have no
  shadow, cannot be clicked, and stay away in a new scene. Their names are in `window.plrLook.hidden`.
- **Following** is a choice in the menu, or in the info window of our lab, and off at first. "Follow the plate" goes along with the plate that was moved
  last.
  - The camera goes near once, to the side `follow_from`, if a plate would be less than 60 pixels wide. If it is near enough, it stays on its side. In the
    view of one row it always stays on its side, and goes nearer only below 24 pixels.
  - The window never cuts an arm that is followed, or that is at work with the plate (`isWhole` in `openFor`). Of an arm that only stands
    in front of the plate it cuts the column, but not the links. For an arm the window is as large as its hand
    and its links. This costs nothing: these models only keep the material without the window.
  - To turn the view or to zoom does not disturb it. After somebody has pushed the picture aside, the camera waits for 1.5 s.
  - Whatever the speed of the run is, the thing never comes nearer to the edge of the picture than a fifth of the half picture.
  - With an arm, the camera goes along the rail and not after the hand: the links turn to and fro, and the picture would sway.
  - In a machine a plate may move by 300 mm before the camera goes after it. Else the picture would turn with the centrifuge.
- **What stands in the way is cut open.** In a full room no side is free: the best of 22 cameras saw a moving plate 69 % of the time. So all that
  stands between the camera and the thing it looks at is left out. For the plate that is a round window with a thin blue line, so nobody takes it for a
  hole in the machine. For a machine from the menu and for the place of a collision it is the whole picture. The camera need not jump to look for a free
  side, and the mouse goes through the window, too. Shadows stay whole. The plate is seen 92 to 93 % of the time now (31 and 48 % before); the rest is
  inside closed machines.
- **A pipetting robot is shown from inside** (`LookInto` in `look.py`): its tips, its plates and the channels above them, and not its hood.
- **The number of a channel stands on its black tube**, while the tubes are at least 5.9 pixels apart, as in all near views. From farther away the numbers are one
  row of tags, always in the order of the channels, with a line from each to the end of its channel; blue with a tip, white without. PyLabRobot's balls are 30 pixels wide and stand 34 pixels beside their channel, by turns on the left and on the right: at 9 mm
  between the channels they cover each other and hang over other channels, and when the channels move apart the two rows run into each other, so
  the order changes to 1 3 0 5 2 7 4 6. Our tags are part of the page and not of the scene, so nothing hides them and they stay sharp. They are placed in the
  same moment in which the picture is drawn.
- **For one robot nothing is cut open.** The arm is solid, panes are clear glass, and one looks in under the arm from the front, with the eyes a
  little over the deck, as on the maker's photos of an open STARlet. The front window is folded up: shut, its black lower edge lies across the
  plates. Hinge and angle are an estimate from a photo.
- **Letters are drawn by the processor** (`pencil` in `blocks.js`). Chrome lets the graphics card draw them, and on our Intel chip pieces of the numbers of
  the rails were missing in 6 of 8 loads of the page. PyLabRobot's own page has this, too.
- **Findings of a collision check** go to the page with `show_findings(viewer, findings)` (`findings.py`): a panel in plain words, the two things marked in the
  picture, and "Look at it". It takes the `Finding` of `src/plr_collisions`; `show_findings(viewer, [])` takes all away.
- **The deck is asked again for its model at each new scene.** PyLabRobot changes it in `setup()` (the belt of the loader in place of a cover), but its viewer keeps
  the first answer.
- **Shadows of one robot** have a picture of 4096 points and 25 samples close together, each compared with the slope of the wall itself (`softEdge` in
  `light.js`). With the 17 samples of three.js, 6 points apart, walls that the light only grazes had slanted streaks.
- **Nobody looks into a vessel from above:** there is the arm, and it is not cut open. So the views "Into the trough" and "Into the plate" have their camera close
  under the arm, before the labware, where one sees the level also while the channels work.
- **The camera of one robot** (`one_robot.js`). "Channels and arm" goes along with the arm. "Into the trough" stands where one sees the liquid, and beside the trough while tips
  are in it: they fill it, and from before it the picture was eight black tubes. It does not change twice within 3.5 s. Turned by hand, the camera slides along the closed side
  of the housing and stays over the deck. It never looks exactly down: there PyLabRobot changes to a plan, in which the arm is glass.
- **The arm is there before `setup()`** (`parked.py`), as at a robot that is switched off. A second robot lends it to the picture; the model of the script does not have it.
- **How much is in a trough** stands beside it. From near the sign also says how high the liquid is and how deep the tips are in it. An empty trough says 0.00 mL.
- **A click tells what a thing is** in plain words (`about.js`); all data of PyLabRobot are below it, folded. The small window under the mouse has the same words.
- **The name and the box under the mouse belong to the mouse** (`hover.js`). They go as soon as the camera moves, a view is chosen or the thing moves away, and only the mouse
  brings them back. The box is pale and hidden behind what stands before it; what is larger than the picture gets only its name.
- **The panes of the housing are tinted from afar and clear from near** (`clearFromNear` in `merge.js`): who looks in from behind had a grey veil over all.
- **A picture of one robot that stands still is drawn with twice the points** in each direction, 1.3 s after the last movement. Thin black edges on steel were rows of dots.
- **What waits for its model is not shown** for up to 20 s, instead of a grey box that turns into a machine.
- **After a reload** the page shows the same view and follows the same thing again.
- **The lamp stands still in the room.** The viewer's lights ride on the camera; shadows would then turn with every move of the mouse.
- **Shadows are drawn again only when something has moved**, at most 11 times a second. Turning the view does not draw them again.
- **The same look on every step of quality.** On a slow computer the viewer lowers its quality by itself, and on the last step it takes the
  reflections away. Metal shows nothing else, so it turned black. Here they stay. Instead fewer points are drawn while something moves, and shadows follow later. A picture that stands still always has all points.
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
- **Programs.** three.js writes a program of its own for each `InstancedMesh` with up to 1000 places: 279 in our lab. A model that stands in the
  room once is an ordinary mesh now, and the others have room for 1001 places, so 37 programs are enough. That took the first picture from
  11 s to 4 s (empty cache).
- **A single half-transparent outline.** For this kind of line three.js copies the whole picture in every frame. The outlines are opaque now: 35
  to 43 frames per second at 1920 x 1080.
- With all that, on a quiet laptop with an integrated graphics chip and the arm in motion: 57 to 60 frames per second at 1400 x 850. At
  1920 x 1080 the graphics chip reaches 43 with all points; so there the page draws 0.85 of a pixel in each direction while something moves, and reaches about 50.
- **A material that can leave out points** costs about 7 ms at 1920 x 1080, also when nothing is left out, because the graphics card cannot know early what
  is hidden. So each model has two materials, and wears the one with the window only while the window reaches it. Following the plate: 52 frames per
  second at 1400 x 850, 35 at 1920 x 1080.
- **Following is slower than the view of the whole lab, with glass and without it.** In frames per second, with the arm in motion at real speed, on an
  integrated graphics chip:

  | | 1400 x 850 | 1920 x 1080 |
  |---|---|---|
  | Whole lab | 59 | 45 |
  | Follow the arm: without glass, with glass | 41, 37 | 37, 32 |
  | Follow P1: without glass, with glass | 41, 41 | 36, 33 |

  The cause is the graphics chip, and not our program, which rests half of the time. From near, machines fill the picture, and each of its points must
  be lit. With one plain colour for all, or with 0.6 of the points, the same view has 60.
- The material with the window is worn only where the line from the eye to the thing comes near a piece of the model (`mayBeCut` in `cut.js`), and not by
  the whole room and all racks.
- The shadow costs about 6 ms of the graphics chip. For the reflections, the two weak lights and the floor no cost could be measured.

- One robot on the page of an exercise, 1536 x 700, same laptop, while other programs were running: a frame every 17 ms (48 ms without this look), and 89 things
  to draw instead of 157.

- **What a robot carries is sent with every picture** (`inTime` in `merge.js`). Meshes with room for 1001 places got a changed place one picture late: in 24 of
  282 pictures at 8x the tips hung below their channels.
- **What rides on the arm is merged, too:** 103 things to draw instead of 333 with the first true channels.

## Known limits

- Moving parts of a pipetting robot (its beam, the channels) are never cut open: they are what one looks at there.
- Two machines of the same kind share the lines of what is inside them, so a plan from above may show those of the second one, too.
- The shadow picture covers the whole room with 2048 x 2048 points: about 3 mm for each in our room, coarser in a large hall.
