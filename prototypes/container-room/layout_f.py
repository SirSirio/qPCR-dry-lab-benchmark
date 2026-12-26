"""Layout F: layout E improved. One front line for every rack, sealer on a shelf, reader loaded by the STARlet's own gripper,
three turning places, supplies in the corner the arm cannot reach. Engine and frame: layout_e.py. Run: python layout_f.py [quick]"""
import json, math, os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout_e as E
from layout_e import b, st, F, K, R, LFT, L, W, H, X0, S0, YR, TRAVEL, GRIP
FRONT, BACK, DEEP = 700, 1459, 700                 # front line of the racks on both walls; depth of every rack
def rack(id, x, w, y0, shelves, h=2050, p=45, joined=False):
    """shelves: (seat height, x from, x to). joined: shares its left posts with the rack before it"""
    o = [b(f"{id}_post{i}", px, py, 0, p, p, h) for i, (px, py) in enumerate(((x, y0), (x+w-p, y0), (x, y0+DEEP-p), (x+w-p, y0+DEEP-p))) if not (joined and px == x)]
    return o + [b(f"{id}_shelf{z}", x+p if a is None else a, y0, z-40, (w-2*p) if a is None else c-a, DEEP, 40) for z, a, c in shelves]
def build():
    B, T = [], {}
    # ---- front wall
    B += rack("rackA", 0, 1045, 0, ((300, 400, 1000), (600, 400, 1000), (900, None, None), (1600, None, None)))
    B += [b("chiller", 100, 60, 40, 200, 430, 581), b("sealer", 300, 475, 900, 507, 230, 276), b("sealer_tray", 807, 515, 960, 165, 150, 20)]
    T["Sealer a4S"] = st((897, 590), 980, "x", (F,), ["sealer", "sealer_tray"])
    B += [b("turning_nest_left", 775, 545, 600, 150, 150, 0.1)]
    T["turning place, left"] = st((850, 620), 600, "x", (F, E.E), ["rackA_shelf600", "turning_nest_left"])
    T["rescue place, front"] = st((700, 620), 300, "x", (F,), ["rackA_shelf300"])
    T["rescue place, front, plate turned"] = st((700, 620), 300, "y", (F,), ["rackA_shelf300"])      # a plate held on its long sides fits too
    B += rack("rackB", 1000, 610, 0, ((1000, None, None), (1500, None, None)), joined=True)
    B += [b("microspin_frame", 1085, 244, 360, 450, 450, 40), b("microspin", 1107, 288, 400, 406, 406, 381)]
    T["MicroSpin"] = st((1310, 599), 645, "x", (F,), ["microspin"])
    B += [b("intellixcap", 1182, 116, 1000, 256, 464, 340), b("intellixcap_tray", 1240, 580, 1012, 140, 121, 15)]
    T["IntelliXcap 96"] = st((1310, 649), 1031.5, "x", (F,), ["intellixcap", "intellixcap_tray"])
    for i, z in (("cold", 50), ("warm", 1000)):
        B += [b(f"cytomat_{i}", 1700, 60, z, 572, 511, 905), b(f"cytomat_{i}_station", 1700, 571, z+100, 572, 176, 250, "zone")]
        T[f"Cytomat {i}, {'below' if i == 'cold' else 'above'}"] = st((2019, 676), z+214, "y", (F,), [f"cytomat_{i}"])
    B += [b("cytomat_skid", 1700, 60, 0, 572, 511, 50), b("cytomat_shelf", 1700, 60, 960, 572, 511, 40)]
    B += [b(f"cyto_post{i}", x, y, 0, 45, 45, 1000) for i, (x, y) in enumerate(((1650, 60), (2277, 60), (1650, 526), (2277, 526)))]
    B += [b("freezer_base", 2380, 130, 0, 485, 541, 400), b("freezer", 2380, 130, 400, 485, 440, 823)]
    T["Freezer STX44-DF"] = st((2625, 671), 1000, "y", (F,), ["freezer"])
    B += [b("waste_bin", 2870, 620, 0, 180, 240, 460)]
    T["waste bin"] = st((2940, 750), 500, "x", (F,), ["waste_bin"])
    T["waste bin, plate turned"] = st((2940, 750), 500, "y", (F,), ["waste_bin"])      # a used plate may fall in either way round
    # ---- back wall
    B += [b("reader_table", 100, 1840, 783, 620, 440, 40), b("cytation5", 162, 1864, 823, 514, 416, 445), b("reader_tray", 676, 2007, 930, 135, 130, 10)]
    B += [b(f"reader_leg{i}", x, y, 0, 45, 45, 783) for i, (x, y) in enumerate(((100, 1840), (675, 1840), (100, 2235), (675, 2235)))]
    B += [b("starlet_table", 840, BACK, 783, 1124, 831, 40), b("starlet", 840, BACK, 823, 1124, 781, 903), b("starlet_nest", 679, 1615, 1048, 128, 86, 40)]
    B += [b(f"starlet_leg{i}", x, y, 0, 45, 45, 783) for i, (x, y) in enumerate(((840, BACK), (1919, BACK), (840, 2245), (1919, 2245)))]
    T["STARlet nest"] = st((743, 1658), 1088, "x", (K,), ["starlet_nest"])
    B += [b("under_shelf", 885, BACK, 460, 1034, DEEP, 40)]
    for n, x in (("buffer 1", 970), ("buffer 2", 1140)):
        B += [b(n.replace(" ", "_"), x-64, 1496, 500, 128, 86, 45)]; T[n] = st((x, 1539), 500, "x", (K,), ["under_shelf", n.replace(" ", "_")])
    T["turning place, middle"] = st((1760, 1539), 500, "x", (K, E.E), ["under_shelf"])
    B += rack("rackC", 1985, 680, BACK, ((340, None, None), (580, None, None), (820, None, None), (1060, None, None), (1500, None, None)))
    B += rack("rackD", 2620, 680, BACK, ((400, None, None), (900, None, None), (1500, None, None)), joined=True)
    B += [b("tecan", 2678, 1470, 900, 425, 457, 253), b("tecan_tray", 2825, 1335, 985, 130, 135, 15)]      # size: maker's manual. Tray height and reach: assumption
    T["Tecan reader"] = st((2890, 1400), 1000, "x", (K,), ["tecan", "tecan_tray"])
    for z, what, h in ((340, "empty tubes", 49), (580, "tips", 60), (820, "plates", 45), (1060, "filled tubes", 49)):
        for c, x in (("1", 2145), ("2", 2325), ("3", 2505)):
            B += [b(f"{what}_{c}", x-64, 1496, z, 128, 86, h)]; T[f"{what} {c}"] = st((x, 1539), z, "x", (K,), [f"rackC_shelf{z}", f"{what}_{c}"])
    B += [b("turning_nest_right", 2685, 1270, 820, 150, 189, 40)]
    T["turning place, right"] = st((2760, 1345), 860, "x", (K, E.E), ["turning_nest_right"])
    # ---- end of the rail and door side
    B += [b("benchcel_table", 3060, 998, 660, 864, 203, 40), b("benchcel", 3060, 998, 700, 864, 203, 1260), b("benchcel_nest", 2856, 1036, 860, 128, 128, 40)]
    T["BenchCel nest"] = st((2920, 1100), 900, "y", (E.E,), ["benchcel_nest"])
    B += [b("power_cabinet", 4951, 1890, 0, 400, 400, 2000)]
    B += [b("rail", X0, YR-103, 0, TRAVEL+381, 206, 105), b("arm_lane", X0+84, YR-117, 0, TRAVEL+234, 234, 1565, "zone")]
    return B, T
E.build = build                                     # worker processes import this file too, so they use this layout
def straight(a):
    name, d, short = a; return E.station((name, d, short, np.zeros(E.GRID[0].shape, bool)))[:5]
def main(out):
    B, T = build(); print("static:", E.static(B) or "no overlaps, all inside, ducts free", flush=True)
    lo, hi = min(t["z"] for t in T.values()), max(t["z"] for t in T.values()); grip = lambda t, d: (d[1] != 0) == (t["long"] == "x")
    todo = [(n, d, grip(t, d)) for n, t in T.items() for d in t["dirs"]]; res = []
    with ProcessPoolExecutor(10) as ex:
        home = {True: None, False: None}
        for sh, f in ex.map(E.travel, [(True, lo, hi+10), (False, lo, hi+10)]):
            best, left = np.zeros_like(f), f.copy()
            while left.any():
                seed = np.zeros_like(left); seed[tuple(np.argwhere(left)[0])] = True; r = E.flood(f, seed); left &= ~r
                if r.sum() > best.sum(): best = r
            home[sh] = best; print("travel poses,", "short" if sh else "long", "sides:", int(best.sum()), flush=True)
        for n, d, sh, raw, ok, good in ex.map(E.station, [(n, d, sh, home[sh]) for n, d, sh in todo]):
            print(f"{n:24s} {str(d):8s} {'short' if sh else 'long '} | reach {E.spans(raw):20s} | straight in {E.spans(ok):20s} | path at {sorted(good) or 'NONE'} air {max(good.values()) if good else 0:.0f}", flush=True)
            res.append(dict(station=n, plate_centre=T[n]["p"], seat_height=T[n]["z"]-GRIP, gripper_points=d, grip="short sides" if sh else "long sides", full_path_at_shoulder_x=sorted(good), least_air_mm=round(max(good.values())) if good else None))
    json.dump(dict(note=f"{out}: output of the script with the same name. mm. Positions are our proposal (estimate).", room=dict(L=L, W=W, H=H, duct_zone=E.DUCT), rail=dict(x0=X0, y=YR, travel=TRAVEL, shoulder_x=[S0, S0+TRAVEL]),
              arm=dict(L1=E.L1, L2=E.L2, tool=E.TCP), boxes=B, stations=res), open(os.path.join(E.HERE, out), "w"), indent=1)
if __name__ == "__main__": main("layout_f.json")
