"""Builds the black tips from tips.json. Start it with Blender: blender --background --factory-startup --python src/plr_models/vessels/build_tips.py

PyLabRobot's own models have the right outline, but an even dark grey: eight of them side by side run together to one shape. These have the same outline, and
what a real one has: a glossy skin that catches the light along its edge, a collar with fine ribs below and a rounded mouth above.
"""

import json
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "common"))
import blender_tools as bt

TABLE = json.loads((HERE / "tips.json").read_text(encoding="utf-8"))["tips"]
SIDES = 24
RIBS = 12
WALL = 0.55             # mm, of the collar
KINDS = {"tip_10uL": "hamilton_tip_10uL", "tip_50uL": "hamilton_tip_50uL", "tip_300uL": "hamilton_tip_300uL", "tip_1000uL": "hamilton_tip_1000uL"}


def tip(entry):
    long, collar, line = entry["length"], entry["collar"], entry["outside"]
    r = line[-1][1]                                     # of the collar
    bore = r - WALL
    foot = long - collar
    outside = [(radius, z) for z, radius in line if z < foot - 0.01] + [(line[-3][1], foot)]
    profile = [(entry["orifice"] / 2, 0.0), *outside, (r - 0.25, foot), (r, foot + 0.3), (r, long - 0.45), (r - 0.18, long - 0.1), (r - 0.4, long)]
    profile += [(bore, long - 0.5), (bore - 0.12, long - 3.2), (bore - 0.45, foot - 1.0), (0.0, foot - 1.0)]
    # closed at its filter: nobody sees further in. The profile goes from the hole up the outside and down the inside
    body = bt.revolve("tip", [(0.0, 0.0), *profile], (r, r, 0), sides=SIDES, material="tip_black")
    things = [body]
    for k in range(RIBS):                               # below the collar, down to where the cone begins
        a = 2 * math.pi * k / RIBS
        rib = bt.box("rib", (0.55, 0.42, 1.9), (r - 0.52, -0.21, foot + 0.35), material="tip_black")
        things.append(bt.move(bt.turn(rib, math.degrees(a), "z", (0, 0, 0)), (r, r, 0)))
    return things


for name, model in KINDS.items():
    bt.start()
    # as if a little metallic: a black plastic mirrors more at its edge than a painted thing, and the viewer has one number for that
    bt.paint("tip_black", (0.080, 0.086, 0.098), metallic=0.80, roughness=0.14)
    bt.export(name, tip(TABLE[model]), HERE / "tip_models" / f"{name}.glb")
