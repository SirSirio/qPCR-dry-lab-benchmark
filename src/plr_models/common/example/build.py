"""Builds the GLB files of the example machine. Start it with Blender, see ../README.md."""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))        # in a machine folder: HERE.parent / "common"
import blender_tools as bt

spec = bt.load_spec(HERE)
v = spec["values"]
at = {part["name"]: part["at"] for part in spec["parts"]}
wide, deep, high = spec["size"]
wall, foot = v["wall"], 10

bt.start()

# The body: a hollow box with an opening for the door, a gap between two panels, vents and feet.
front = v["door thickness"]                 # the door stands in front of the housing
shell = bt.box("shell", (wide, deep - front, high - foot), (0, front, foot), radius=6, segments=3)
bt.cut(shell, bt.box("room", (wide - 2 * wall, deep - front - 2 * wall, high - foot - 2 * wall), (wall, front + wall, foot + wall)),
       inside="mid_grey")
bt.cut(shell, bt.box("opening", (v["door width"] - 10, 40, v["door height"] - 10), (45, -10, 65)), inside="mid_grey")
bt.seam(shell, (0, front, 40), (wide, front, 40), "-y")
bt.vents(shell, 80, 40, 6, (wide, 130, 120), "x")
bt.cut(shell, bt.cylinder("lamp hole", 6, 20, (271, front - 1, 176), "y"), inside="black_plastic")
unlit = bt.cylinder("unlit", 5.8, 1, (271, 14, 176), "y", material="lamp_off")
bt.shade(unlit, 0.6)                        # it lies in a hole: darker than its colour
name = bt.text("example", 10, (wide / 2, front, 182), "-y")
body = bt.export("body", [shell, unlit, name, bt.feet([(25, 30), (275, 30), (25, 235), (275, 235)], 12, foot),
                          bt.screw((20, front, 25), "-y")], HERE / "body.glb")

door = bt.plate("door", (220, 5, 100), at["door"], corner=8, edge=1, axis="y", material="smoked_glass")
door = bt.export("door", [door], HERE / "door.glb", origin=at["door"])
tray = bt.export("tray", [bt.plate("tray", (140, 180, 6), at["tray"], corner=6, material="aluminium")], HERE / "tray.glb",
                 origin=at["tray"])
lamps = [bt.export(f"lamp_{colour}", [bt.cylinder("lens", 6, 3, (271, 5, 176), "y", edge=0.5, material=f"lamp_{colour}")],
                   HERE / f"lamp_{colour}.glb", origin=at["lamp"]) for colour in ("green", "red")]
lamps[1].hide_render = True
bt.measure(HERE)                            # compares the numbers of spec.json with the finished files, see "probes" there

if "--render" in bt.arguments():
    bt.render(HERE / "preview" / "corner.png")
    open_door = bt.turn(bt.copy(door), 90, "x", spec["motions"][0]["pivot"])
    open_tray = bt.move(bt.copy(tray), (0, -150, 0))
    print("tray cuts door:", bt.overlaps(open_door, open_tray), "tray cuts body:", bt.overlaps(open_tray, body))
    bt.render(HERE / "preview" / "open.png", "corner_right", [body, open_door, open_tray, lamps[1]])
