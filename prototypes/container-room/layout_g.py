"""Layout G, the main version: both readers on shelves served by the arm, two plate spots (in and out) at the pipetting robot,
supplies on a low shelf under it. Layout F (picture reader loaded by the pipetting robot) stays as the second version to compare.
Front wall, rail and door side are those of layout F. Run: python layout_g.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout_e as E
import layout_f as LF
from layout_e import b, st, K
from layout_f import rack, BACK
build_f = LF.build
def build():
    B, T = build_f(); storage = ("empty tubes", "tips", "plates", "filled tubes")
    gone = ("cytation5", "reader_", "starlet_nest", "rackC", "rackD", "tecan", *(s+"_" for s in storage))
    B = [q for q in B if not q["id"].startswith(gone)]; T = {k: v for k, v in T.items() if not k.startswith(("STARlet nest", "Tecan", *storage))}
    # under the pipetting robot: a second, low shelf with six spots for its supplies
    B += [b("under_shelf_low", 885, BACK, 200, 1034, LF.DEEP, 40)]
    for i, x in enumerate((970, 1140, 1310, 1480, 1650, 1820)):
        what, h = ("tips", 60) if i < 3 else ("empty tubes", 49); n = f"{what} {i % 3+1}"; k = n.replace(" ", "_")
        B += [b(k, x-64, 1496, 240, 128, 86, h)]; T[n] = st((x, 1539), 240, "x", (K,), ["under_shelf_low", k])
    # the corner behind the plate spots is out of the arm's reach: computers and controls only
    B += rack("rackE", 0, 600, BACK, ((400, None, None), (900, None, None), (1500, None, None)))
    # two plate spots inside the reach of the pipetting robot's own gripper: 97 mm outside its wall, 78 to 360 mm above its table
    B += [b("nest_in", 679, 1615, 875, 128, 86, 40), b("nest_out", 679, 1745, 1025, 128, 86, 40)]
    T["pipetting robot, spot A"] = st((743, 1658), 915, "x", (K,), ["nest_in"]); T["pipetting robot, spot B"] = st((743, 1788), 1065, "x", (K,), ["nest_out"])
    # readers in the middle of the back wall
    B += rack("rackC", 1985, 680, BACK, ((400, None, None), (900, None, None), (1500, None, None)))
    B += [b("cytation5", 2117, 1480, 900, 416, 514, 445), b("cytation5_tray", 2260, 1349, 1000, 130, 131, 10)]
    T["Cytation 5"] = st((2325, 1413), 1016, "y", (K,), ["cytation5", "cytation5_tray"])
    B += [b("tecan", 2112, 1480, 400, 425, 457, 253), b("tecan_tray", 2260, 1345, 485, 130, 135, 15)]
    T["Tecan reader"] = st((2325, 1410), 500, "x", (K,), ["tecan", "tecan_tray"])
    # door side: a person loads here, the arm takes it from here
    B += rack("rackD", 2620, 680, BACK, ((400, None, None), (620, None, None), (1060, None, None), (1500, None, None)), joined=True)
    for n, z in (("loading spot 1", 400), ("loading spot 2", 620), ("filled tubes", 1060)): T[n] = st((2790, 1539), z, "x", (K,), [f"rackD_shelf{z}"])
    return B, T
LF.build = E.build = build
if __name__ == "__main__": LF.main("layout_g.json")
