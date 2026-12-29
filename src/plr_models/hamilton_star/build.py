"""Builds the GLB files of a pipetting channel of the STARlet from spec.json. Start it with Blender, see ../common/README.md.

Everything is drawn for a channel that hangs on the RIGHT rail of the arm, with the axis of its tube at x = 0, y = 0. The channel on the
left rail is the same one, turned by 180 degrees: that is how the real machine gets 9 mm from tube to tube with modules 18 mm thick.
Two frames, see spec.json: what goes up and down is measured from the lower end of the black sleeve, the carriage from the underside of the arm.
"""

import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "common"))
import blender_tools as bt

spec = bt.load_spec(HERE)
v = dict(spec["values"])
DRAWN = 62                                  # The module is drawn with its fork at this height and lifted to its place at the end:
LIFT = v["sleeve length"] - DRAWN           # how long the tube below the fork is, is the least sure of its numbers
for height in ("guide bottom", "module bottom", "module top", "column top", "board bottom", "board top", "piston motor bottom", "squeezer motor bottom"):
    v[height] -= LIFT
HALF = v["channel pitch"] / 2                # PyLabRobot's channel is a box of this half width around the axis
FRONT, BACK = -v["module depth"] / 2, v["module depth"] / 2
LOW, TOP = v["module bottom"], v["module top"]
GUIDE, EDGE = v["guide centre from axis"], v["module width"]
BOARD = -3.6                                 # y of the front face of the circuit board

bt.start()
BLACK = bt.paint("anodised_black", (0.026, 0.027, 0.030), metallic=0.0, roughness=0.42, shine=0.6)
COVER = bt.paint("cover_black", (0.044, 0.045, 0.050), roughness=0.52, shine=0.6)
SLEEVE = bt.paint("sleeve_black", (0.040, 0.040, 0.042), roughness=0.34, shine=1.0)
MOTOR = bt.paint("motor_black", (0.014, 0.014, 0.015), roughness=0.36, shine=0.7)
STRIP = bt.paint("strip_grey", (0.17, 0.175, 0.18), metallic=0.3, roughness=0.45)
BRACKET = bt.paint("bracket_steel", (0.30, 0.30, 0.295), metallic=0.8, roughness=0.30)
STEEL = bt.paint("ground_steel", (0.50, 0.50, 0.49), metallic=0.75, roughness=0.34)
SHEET = bt.paint("sheet_steel", (0.40, 0.40, 0.40), metallic=0.65, roughness=0.42)
CAN = bt.paint("motor_can", (0.55, 0.55, 0.54), metallic=0.8, roughness=0.25)
GREEN = bt.paint("board_green", (0.018, 0.105, 0.050), roughness=0.40, shine=0.7)
TRACK = bt.paint("board_track", (0.032, 0.165, 0.082), roughness=0.45, shine=0.5)
TEAL = bt.paint("cover_teal", (0.010, 0.170, 0.110), roughness=0.55, shine=0.5)
TEAL_DARK = bt.paint("cover_teal_dark", (0.007, 0.120, 0.078), roughness=0.55, shine=0.5)
BRONZE = bt.paint("anodised_bronze", (0.300, 0.190, 0.090), metallic=0.45, roughness=0.42)
GOLD = bt.paint("gold", (0.62, 0.36, 0.07), metallic=0.6, roughness=0.35)
COPPER = bt.paint("copper", (0.52, 0.19, 0.08), metallic=0.5, roughness=0.4)
SEAL = bt.paint("seal_red", (0.16, 0.022, 0.018), roughness=0.5, shine=0.6)
CREAM = bt.paint("belt_cream", (0.52, 0.44, 0.24), roughness=0.7, shine=0.4)
CABLE = bt.paint("cable_grey", (0.48, 0.48, 0.47), roughness=0.65, shine=0.4)
WIRE = bt.paint("wire_red", (0.30, 0.045, 0.025), roughness=0.6, shine=0.5)
LABEL = bt.paint("label_white", (0.72, 0.72, 0.70), roughness=0.6)
WARN = bt.paint("warning_yellow", (0.75, 0.42, 0.015), roughness=0.5)
PRINT = bt.paint("board_print", (0.66, 0.58, 0.16), roughness=0.7)
ORING = "rubber"


def rod(name, radius, low, high, x, y=0.0, material=STEEL, edge=0.3, sides=24):
    return bt.cylinder(name, radius, high - low, (x, y, low), edge=edge, sides=sides, material=material)


def block(name, x, y, z, radius=0.0, material=BLACK, edges="all"):
    """A box from pairs (from, to)."""
    return bt.box(name, (x[1] - x[0], y[1] - y[0], z[1] - z[0]), (x[0], y[0], z[0]), radius=radius, material=material, edges=edges)


def sheet(name, outline, y, material=SHEET, edge=0.2):
    """A flat piece, seen from the front: outline in (x, z), from y[0] to y[1]."""
    return bt.extrude(name, outline, y[1] - y[0], (0, y[0], 0), axis="y", edge=edge, material=material)


def arc(x, z, outer, inner, first, last, steps=14):
    """Part of a ring as an outline in (x, z), from one angle to the other."""
    angles = [math.radians(first + (last - first) * i / steps) for i in range(steps + 1)]
    return [(x + outer * math.cos(a), z + outer * math.sin(a)) for a in angles] + [(x + inner * math.cos(a), z + inner * math.sin(a)) for a in reversed(angles)]


def dot(x, z, radius, y=BOARD, thick=0.35, material=STEEL, sides=12):
    return bt.cylinder("dot", radius, thick, (x, y, z), axis="-y", edge=0.0, sides=sides, material=material)


def washer(x, z, outer, inner, y=BOARD, material=GOLD):
    return bt.tube("washer", outer, inner, 0.3, (x, y + 0.05, z), axis="-y", sides=20, material=material)


# --- the stop disc: what goes into the tip. z = 0 is its lower end ----------------------------------------------

def stop_disc():
    long, wide, slim = v["stop disc length"], v["stop disc diameter"] / 2, v["stop disc lower diameter"] / 2
    seen = v["steel seen below the sleeve"]
    neck = seen + 1.2                                       # the O-ring lies between the steel and the black part above it
    steel = bt.revolve("disc", [(0, 0.5), (1.1, 0.5), (1.1, 0), (slim - 0.6, 0), (slim, 0.6), (slim, seen * 0.52), (slim + 0.12, seen * 0.52 + 0.1),
                                (wide - 0.25, seen * 0.52 + 0.1), (wide, seen * 0.52 + 0.4), (wide, seen - 0.3), (wide - 0.3, seen), (0, seen)],
                       sides=32, material=STEEL)
    slot = block("slot", (-4, 4), (-0.55, 0.55), (-0.1, 1.3))
    bt.cut(steel, slot, inside="dark_metal")
    hole = bt.cylinder("bore", 1.0, 0.1, (0, 0, 0.45), sides=16, material="dark_inside")
    ring = bt.revolve("o-ring", [(wide - 0.9 + 0.95 * math.cos(a), neck - 0.55 + 0.62 * math.sin(a)) for a in (2 * math.pi * i / 10 for i in range(10))],
                      sides=32, material=ORING)
    core = bt.cylinder("core", wide - 0.45, long - neck + 0.6, (0, 0, neck - 0.6), sides=32, material=BLACK)
    return [steel, hole, ring, core]


# --- what goes up and down ---------------------------------------------------------------------------------------

def sleeve():
    r, long, end = v["sleeve diameter"] / 2, v["sleeve length"], LOW + LIFT + 1
    outline = [(r - 1.0, 0), (r - 0.45, 0), (r, 0.45), (r, long - 0.6), (r - 0.5, long), (r - 0.5, long + 3.2), (r, long + 3.6),
               (r, long + 5.2), (r - 0.8, long + 5.8), (r - 0.8, end), (0, end), (0, 1.5), (r - 1.0, 1.5)]
    return [bt.revolve("sleeve", outline, sides=32, material=SLEEVE)]


def squeezer():
    """The fork that pushes the tip off, its two pins, and the motor and lever that squeeze the O-ring."""
    z = DRAWN
    x, y, r = v["squeezer motor from axis"], -2.3, v["squeezer motor diameter"] / 2
    low, high = v["squeezer motor bottom"], v["squeezer motor bottom"] + v["squeezer motor length"]
    fork = bt.extrude("fork", [(-4.2, -2.6), (-2.6, -4.2), (2.6, -4.2), (18, -3.0), (18.8, -2.2), (18.8, 2.2), (18, 3.0), (2.6, 4.2), (-2.6, 4.2), (-4.2, 2.6)],
                      2.8, (0, 0, z), edge=0.4, material=BLACK)
    pieces = [fork, rod("pin", 2.0, z + 2.8, LOW + 1.5, 15.6), rod("pin foot", 2.6, z + 2.4, z + 3.6, 15.6), rod("guide pin", 1.6, z + 2.8, LOW + 1.5, 9.4, 2.2),
              rod("spindle end", 1.5, LOW - 8, LOW + 10, x - 1.6, y, edge=0.5, sides=16),
              bt.pipe("wire", [(20, 1, LOW + 1), (20, 1, LOW - 5), (30, 1, LOW - 6.5), (30, 1, LOW + 1)], 0.38, sides=6, bend=2.0, material=WIRE)]
    # lever and its holder, bent sheet
    pieces += [sheet("holder", [(8, LOW + 5.5), (41, LOW + 5.5), (41, LOW + 8.5), (29, LOW + 9), (20, LOW + 13), (8, LOW + 13)], (-6.4, -5.2)),
               sheet("lever", [(7, LOW + 0.6), (9, LOW), (41, LOW - 0.4), (42.4, LOW + 1), (42.4, LOW + 5), (9, LOW + 5.6), (7, LOW + 4.6)], (-8.2, -6.4), material=STEEL),
               bt.cylinder("nut", 2.7, 0.7, (x, -8.1, LOW + 2.4), axis="-y", edge=0.2, sides=20, material=LABEL),
               bt.screw((10.4, -8.2, LOW + 2.8), "-y", 1.7, 0.45)]
    # the motor: gear below, can with a label above, and the gold strip on which its wires end
    pieces += [rod("flange", r + 0.2, low - 2, low - 0.2, x, y, SHEET, sides=32), rod("gear", r, low, low + 11, x, y, CAN, sides=32),
               rod("seam", r - 0.35, low + 11, low + 12, x, y, "dark_inside", 0, 32), rod("can", r, low + 12, high, x, y, CAN, 0.6, 32),
               rod("cap", r - 1.2, high, high + 2.6, x, y, BLACK, 0.4, 24), rod("shaft", 0.8, LOW + 4, low - 1, x, y, STEEL, 0, 10)]
    label = bt.tube("motor label", r + 0.12, r - 0.3, 15, (x, y, low + 14.5), sides=32, start=-168, end=-60, material=LABEL)
    marks = [bt.tube("print", r + 0.2, r, h, (x, y, low + z0), sides=32, start=a, end=b, material="print_black")
             for z0, h, a, b in ((16, 11, -150, -147), (16, 8, -138, -136), (16, 12, -124, -122), (16, 9, -117, -115), (16, 6, -104, -100))]
    pieces += [label, *marks]
    pieces += [sheet("gold strip", [(31.4, high + 3), (41.8, high + 3), (41.8, high + 13.5), (31.4, high + 13.5)], (BOARD - 0.5, BOARD + 0.1), GOLD, 0),
               bt.screw((x, BOARD - 0.5, high + 8), "-y", 1.7, 0.8), washer(x, high + 8, 2.6, 1.6, BOARD - 0.45, STEEL)]
    for dx in (-3.4, 3.4):
        pieces.append(bt.pipe("terminal", [(x + dx, y, high + 1), (x + dx * 0.9, BOARD - 0.5, high + 4.5)], 0.9, sides=6, material=GOLD))
    for k, colour in enumerate(("red_plastic", "print_black", "yellow_plastic")):
        pieces.append(bt.pipe("lead", [(x - 3 + k, y - 1, high + 2), (x - r - 0.9, y - 1.5 + 0.9 * k, high - 2), (x - r - 0.9, y - 1.5 + 0.9 * k, high - 14)],
                              0.42, sides=6, bend=2.0, material=colour))
    return pieces


def guide():
    """The steel guide on which the module goes up and down, with its screws."""
    half, long = v["guide width"] / 2, TOP - 6 - v["guide bottom"]
    rail = bt.extrude("guide", [(-half, 5), (-half, 2.2), (-half + 0.8, 1.6), (-half + 0.8, 0.4), (-half, -0.2), (-half + 0.35, -1), (half - 0.35, -1), (half, -0.2),
                                (half - 0.8, 0.4), (half - 0.8, 1.6), (half, 2.2), (half, 5)], long, (GUIDE, 0, v["guide bottom"]), material=STEEL)
    pieces = [rail]
    step, z = v["guide hole distance"], v["guide bottom"] + 6.5
    while z < TOP - 8:
        pieces += [bt.tube("rim", 3.1, 2.75, 0.12, (GUIDE, -0.95, z), axis="-y", sides=16, material="dark_metal"),
                   bt.cylinder("hole", 2.8, 0.08, (GUIDE, -0.97, z), axis="-y", sides=16, material="dark_inside"),
                   bt.tube("bolt", 1.7, 0.8, 0.12, (GUIDE, -0.99, z), axis="-y", sides=12, material="dark_metal")]
        z += step
    return pieces


def module():
    """Base plate, black column over the tube, frame behind the circuit board, back cover with its window, belt."""
    window = (v["squeezer motor from axis"] - 7.6, v["squeezer motor from axis"] + 7.6)
    base = block("base", (6.6, EDGE - 1.5), (5, 8.2), (LOW, TOP), 0.4)
    back = bt.extrude("cover", [(6.6, LOW + 5), (11, LOW), (EDGE, LOW), (EDGE, TOP), (6.6, TOP)], BACK - 8.2, (0, 8.2, 0), axis="y", edge=0.25, material=COVER)
    hole = block("window", window, (3, 12), (v["squeezer motor bottom"] - 3, v["squeezer motor bottom"] + 41))
    for thing in (base, back):
        bt.cut(thing, hole, inside="dark_inside", keep=True)
    bt.delete(hole)
    fold = block("fold", (20.6, 21.2), (BACK - 0.35, BACK + 0.03), (LOW + 1, TOP - 1), material="dark_inside")
    column = block("column", (-5.2, 6.3), (-4.35, 4.35), (LOW, v["column top"]), 2.4, edges="z")
    strip = bt.join("strip", [block("strip", (-4.4, -1.0), (4.25, 4.42), (LOW + 1, v["column top"] - 4), material=STRIP),
                              block("strip", (-5.36, -5.1), (-2.6, 3.6), (LOW + 1, v["column top"] - 4), material=STRIP)])
    z = LOW + 5
    while z < v["column top"] - 14:                         # its slots
        strip = bt.join("strip", [strip, block("slot", (-3.6, -1.7), (4.36, 4.44), (z + 1, z + 9.5), material="dark_inside"),
                                  block("slot", (-5.4, -5.3), (-0.9, 2.0), (z + 1, z + 9.5), material="dark_inside")])
        z += 15
    frame = bt.extrude("frame", [(6.6, LOW + 14), (28.8, LOW + 14), (28.8, 121), (43.8, 121), (43.8, v["board top"] + 2), (26, v["board top"] + 2), (26, 219), (6.6, 219)],
                       7.2, (0, -2, 0), axis="y", edge=0.3, material=BLACK)
    foot = block("foot", (6.6, 43.8), (0, 5), (LOW, LOW + 14), 0.6)
    spine = block("spine", (44.6, 49), (2.2, 5), (LOW + 4, TOP), 0.3)
    pieces = [base, back, fold, column, strip, frame, foot, spine,
              bt.screw((0.8, 0, v["column top"]), "z", 2.4, 3.0, up="y"),
              bt.cylinder("corner screw", 2.2, 0.12, (8.8, BACK - 0.1, 80.5), axis="y", sides=20, material=STEEL),
              bt.cylinder("socket", 0.8, 0.04, (8.8, BACK + 0.02, 80.5), axis="y", sides=6, material="dark_metal"),
              block("belt clamp", (57.5, 63.2), (-3.9, 5), (TOP - 7.5, TOP), 0.3, SHEET), block("belt clamp", (62.5, 65), (3.35, 5), (TOP - 7.5, TOP), 0.3, SHEET),
              block("belt clamp", (64.1, 65), (-3.9, 3.6), (TOP - 7.5, TOP), 0.2, SHEET), bt.screw((61, -3.9, TOP - 3.7), "-y", 1.6, 0.8)]
    for x, z in ((10.5, 87), (11.5, 108), (10.5, 130), (13, 144), (12, 175), (12, 215), (12, 255), (12, 300), (12, 345), (12, 383), (57.5, 107), (57.5, 168), (57.5, 235), (57.5, 300), (57.5, 365)):
        pieces += [bt.cylinder("small screw", 1.25, 0.12, (x, BACK - 0.1, z), axis="y", sides=12, material=STEEL),
                   bt.cylinder("socket", 0.45, 0.04, (x, BACK + 0.02, z), axis="y", sides=6, material="dark_metal")]
    return pieces


def piston_motor():
    x, y, r = v["piston motor from axis"], -0.75, v["piston motor diameter"] / 2
    low, high = v["piston motor bottom"], v["piston motor bottom"] + v["piston motor length"]
    pieces = [rod("motor", r, low + 5.5, high - 8, x, y, MOTOR, 0.3, 40), rod("band", r - 0.15, low, low + 5.5, x, y, CAN, 0.3, 40),
              rod("collar", r - 0.8, low - 2.6, low, x, y, BLACK, 0.3, 32), rod("cap seam", r - 0.5, high - 8.6, high - 7.4, x, y, "dark_inside", 0, 32),
              rod("cap", r + 0.1, high - 7.6, high, x, y, BLACK, 1.0, 40), rod("neck", 3.4, low - 14, low, x, y, "dark_metal", 0, 20),
              block("clamp", (x - 4.2, x + 2.6), (-5.4, 1), (low - 11.5, low - 3), 0.4, SHEET), bt.screw((x - 0.8, -5.4, low - 8), "-y", 2.0, 1.0)]
    words = [bt.text(line, 2.0, (x + dx, y - r, low + 27), "-y", up="-x", thick=0.2, material="print_white", detail=1)
             for dx, line in ((-1.8, "maxon motor"), (1.2, "218447"))]
    flat = bt.move(bt.join("print", words), (-x, 0, 0))
    pieces.append(bt.move(bt.wrap(bt.move(flat, (0, -y, 0)), r), (x, y, 0)))
    side = x + r + 0.7                                      # its flat cable: one pink wire and three white ones
    for k, colour in enumerate((SEAL, CABLE, CABLE, CABLE)):
        tone = bt.paint("wire_pink", (0.62, 0.16, 0.13), roughness=0.6) if k == 0 else colour
        pieces.append(bt.pipe("flat cable", [(x + r - 1, y - 2.2 + 0.9 * k, high - 3), (side + 0.6, y - 2.2 + 0.9 * k, high - 6), (side, y - 2.2 + 0.9 * k, low + 13),
                                             (side + 1.6, y - 2.2 + 0.9 * k, low + 9), (side + 7, y - 2.2 + 0.9 * k, v["board top"] - 1)], 0.45, sides=6, bend=2.0, material=tone))
    return pieces


def board():
    """The circuit board with what a person sees on it."""
    right, low, top = v["board right edge from axis"], v["board bottom"], v["board top"]
    left, face = 6.9, BOARD
    plate = sheet("board", [(14.6, low), (29.2, low), (29.2, 118.2), (right, 118.2), (right, top - 2), (right - 2, top), (26, top), (26, 219), (left, 219), (left, 129), (14.6, 129)],
                  (face, face + 1.6), GREEN, 0.1)
    pieces = [plate]
    # small parts: a chip with its legs, the label, rings of gold, screws
    chip = block("chip", (10, 18.6), (face - 2.3, face - 0.2), (175, 193), 0.25, "black_plastic")
    pieces.append(chip)
    for k in range(14):
        for x in (8.8, 18.6):
            pieces.append(block("leg", (x, x + 1.2), (face - 0.5, face), (175.5 + 1.27 * k, 176.05 + 1.27 * k), material=STEEL))
    pieces += [bt.panel("label", 8.6, 24, (35.2, face, 218.5), "-y", thick=0.12, corner=0.8, edge=0, material=LABEL),
               bt.text("PN:173304/07", 1.7, (37.4, face - 0.12, 218.5), "-y", up="-x", thick=0.1, detail=1),
               bt.text("LP-LEVEL SENSOR BOARD TADM", 1.6, (42.1, face, 182), "-y", up="-x", thick=0.1, detail=1, material=PRINT)]
    pieces += [washer(11, 199, 1.6, 0.8), dot(11, 199, 0.8, material="dark_inside"), washer(28, 199, 1.6, 0.8), dot(28, 199, 0.8, material="dark_inside"),
               washer(12, 160, 3.4, 1.5), bt.screw((12, face, 160), "-y", 1.7, 0.7), washer(24.5, 134, 1.4, 0.7), dot(24.5, 134, 0.7, material="dark_inside"),
               washer(40.6, 256.4, 2.4, 1.3, material="dark_metal"), dot(40.6, 256.4, 1.4, material="dark_inside")]
    for x, z in ((14, 212), (12.4, 171), (11.2, 135)):
        pieces.append(bt.screw((x, face, z), "-y", 2.0, 1.2))
    for x, z in [(31 + 2.54 * i, 247 - 2.54 * j) for i in range(3) for j in range(2)] + [(32.4 + 2.54 * i, 133) for i in range(4)] + \
            [(25.6, 118 - 2.54 * i) for i in range(4)] + [(27, 246), (23.5, 180), (25.6, 176), (25.6, 172), (25.6, 168), (28.5, 165.5), (31.5, 165.5), (27, 126)]:
        pieces.append(dot(x, z, 0.55))
    for path in ([(29, 243), (29, 226), (28, 222), (28, 206)], [(43, 240), (43, 206), (38, 201), (38, 170), (34, 166)], [(19.6, 212), (25, 212), (27, 208), (31, 208)],
                 [(20.6, 188), (24, 186), (27, 182), (27, 168)], [(33, 199), (33, 181), (29, 177)], [(20, 178), (22, 172), (22, 146), (18, 140)],
                 [(39, 163), (39, 142), (35, 138)], [(24.5, 160), (31, 160), (36, 155), (36, 140)], [(17, 132), (17, 110), (20, 106), (20, 94)]):
        for (x0, z0), (x1, z1) in zip(path, path[1:]):
            long, angle = math.hypot(x1 - x0, z1 - z0), math.degrees(math.atan2(z1 - z0, x1 - x0))
            track = bt.box("track", (long, 0.06, 0.45), (x0, face - 0.05, z0 - 0.22), material=TRACK)
            pieces.append(bt.turn(track, -angle, "y", (x0, face, z0)))
    # the yellow sign: biological danger
    centre, low_z = 27.2, 144
    for size, colour, out in ((15.4, WARN, 0.10), (13.2, "print_black", 0.16), (11.6, WARN, 0.22)):
        shift = (15.4 - size) * 0.29
        pieces.append(sheet("sign", [(centre - size / 2, low_z + shift), (centre + size / 2, low_z + shift), (centre, low_z + shift + size * 0.866)], (face - out, face), colour, 0))
    for angle in (90, 210, 330):                            # three rings that are open to the outside, and a small one in the middle
        x, z = centre + 1.75 * math.cos(math.radians(angle)), low_z + 4.6 + 1.75 * math.sin(math.radians(angle))
        pieces.append(sheet("claw", arc(x, z, 1.95, 1.25, angle + 38, angle + 322), (face - 0.28, face - 0.2), "print_black", 0))
    pieces.append(sheet("claw", arc(centre, low_z + 4.6, 1.2, 0.85, 0, 359), (face - 0.3, face - 0.2), "print_black", 0))
    # steel strip at its lower left corner
    pieces += [sheet("strip", [(6.9, 98), (14.2, 98), (14.2, 128.6), (6.9, 128.6)], (face - 0.6, face + 2), SHEET), bt.screw((10.4, face - 0.6, 107.5), "-y", 1.7, 1.0),
               bt.screw((10.4, face - 0.6, 124.5), "-y", 1.7, 1.0), block("strip foot", (6.9, 14.2), (face + 0.4, 0), (LOW + 13, 98.5), 0.2)]
    # flat cable that goes up to the rest of the electronics
    pieces.append(block("plug", (28.4, 42), (0, 4.6), (top + 1.5, top + 8), 0.4, LABEL))
    pieces.append(block("ribbon", (29.4, 41), (3.2, 3.8), (top + 7, TOP - 6), material=CABLE))
    pieces += [block("line", (30.2 + 1.27 * k, 30.35 + 1.27 * k), (3.14, 3.3), (top + 8, TOP - 7), material="mid_grey") for k in range(9)]
    return pieces


# --- what goes only to the front and to the back: the carriage. Heights from the underside of the arm --------------

def carriage(place):
    """`place`: which of the two places the motor has. In the other one is a hole for the motor of the next channel."""
    rails, low, mid, top = v["rails of the arm from axis"], v["plate bottom"], v["plate top"], v["plate lug top"]
    (mx, mz), (hx, hz) = v["y motor places"][place], v["y motor places"][1 - place]
    plate = sheet("plate", [(43.6, low), (80, low), (80, top), (71, top), (71, mid + 4), (68.5, mid), (43.6, mid)], (FRONT, FRONT + 3.8), BRONZE, 0.35)
    for x0, x1, z in ((63, 81, 114), (64, 81, 103), (66, 81, 86)):                # milled pockets
        bt.cut(plate, block("pocket", (x0, x1), (-12, FRONT + 1.2), (z, z + 6.5), 2.0, edges="y"), inside=BRONZE)
    pieces = [plate, block("side", (76, 81), (FRONT + 3.6, BACK), (low, 126), 0.4, BRONZE)]
    for z in (91, 107):
        pieces += [bt.screw((x, FRONT, z), "-y", 2.3, 0.05) for x in (46.6, 61.4)]
    pieces += [part for x, z in ((74, 98), (75.4, 123.4)) for part in (bt.cylinder("washer", 3.9, 0.05, (x, FRONT + (0 if z > 110 else 0), z), axis="-y", sides=20, material=SHEET),)]
    # the bearing that holds the guide of the module
    bearing = block("bearing", (GUIDE - 9.6, GUIDE + 6.6), (FRONT + 3.8, 1.6), (low + 2, low + 32), 0.4, "dark_metal")
    bt.cut(bearing, block("track", (GUIDE - 5, GUIDE + 5), (-1.6, 9), (0, 200)), inside="dark_inside")
    pieces.append(bearing)
    # two bearings on the rails of the arm, with red seals
    for z in v["height of the rails"]:
        for y0, y1, colour in ((FRONT + 0.4, FRONT + 1.8, SEAL), (FRONT + 1.8, BACK - 1.8, STEEL), (BACK - 1.8, BACK - 0.4, SEAL)):
            piece = block("rail bearing", (81, 91.2), (y0, y1), (z - 9.6, z + 9.6), 0.3, colour)
            bt.cut(piece, block("rail", (rails - 0.4, 99), (-20, 20), (z - 4.9, z + 4.9)), inside="dark_inside")
            pieces.append(piece)
    # the nut on the spindle, driven by a belt
    x, z, r = v["spindle from axis"], v["spindle height"], v["spindle pulley diameter"] / 2
    left, right = v["bracket edges"]
    bottom = v["bracket bottom"]
    pulley = bt.revolve("pulley", [(5.2, 0), (r - 3, 0), (r - 2.5, 0.8), (r, 0.8), (r, 1.5), (r - 0.8, 1.6), (r - 0.8, 3.6), (r, 3.7), (r, 4.2), (5.2, 4.2)], (x, FRONT + 4.4, z), axis="-y",
                        sides=40, material=BLACK)
    pieces += [pulley, bt.tube("nut", 10, 5.2, 12, (x, FRONT + 4.4, z), axis="y", edge=0.4, sides=32, material=BLACK),
               bt.tube("nut ring", 7.6, 5.4, 0.2, (x, FRONT + 0.2, z), axis="-y", sides=32, material="dark_metal")]
    holder = sheet("holder", [(left, bottom + 2), (left + 2, bottom), (right - 2, bottom), (right, bottom + 2), (right, 70), (right - 14, 80), (left, 80)], (FRONT + 4.4, FRONT + 5.9), BRACKET, 0.15)
    bt.cut(holder, bt.cylinder("nest", v["y motor diameter"] / 2 + 1.6, 40, (hx, -20, hz), axis="y", sides=48), inside=BRACKET)
    bt.cut(holder, bt.cylinder("nut hole", 9, 40, (x, -20, z), axis="y", sides=32), inside=BRACKET)
    pieces += [holder, block("fold", (left + 1.5, right - 1.5), (FRONT + 4.4, BACK - 0.6), (bottom, bottom + 1.5), 0.2, BRACKET),
               block("link", (left, 82), (FRONT + 4.4, 4), (76, low + 6), 0.4, BRONZE)]
    # flat motor behind it, with its bright can, and the small pulley in front
    m = v["y motor diameter"] / 2
    y0 = FRONT + 6
    pieces += [bt.cylinder("motor foot", m - 2, 4, (mx, y0, mz), axis="y", edge=0.3, sides=48, material="dark_metal"),
               bt.revolve("motor can", [(0, 4), (m - 0.6, 4), (m, 4.6), (m, 17), (m - 1.4, 18.6), (m - 3.2, 18.6), (m - 3.6, 17.8), (6, 17.8), (5.6, 18.4), (0, 18.4)], (mx, y0, mz), axis="y",
                          sides=48, material=CAN),
               bt.tube("groove", m - 5, m - 5.6, 0.12, (mx, y0 + 17.78, mz), axis="y", sides=40, material="dark_metal"),
               bt.cylinder("hub", 2.2, 0.8, (mx, y0 + 18.3, mz), axis="y", edge=0.2, sides=20, material="dark_metal")]
    small = 4.6
    pieces += [bt.cylinder("small pulley", small, 4.6, (mx, FRONT + 4.6, mz), axis="-y", edge=0.3, sides=24, material=STEEL),
               bt.cylinder("small axle", 1.6, 4.55, (mx, FRONT + 4.6, mz), axis="-y", edge=0.2, sides=12, material="dark_metal")]
    # belt: two straight pieces that touch both wheels
    dx, dz = mx - x, mz - z
    apart, heading = math.hypot(dx, dz), math.atan2(dz, dx)
    big = r - 0.2
    lean = math.asin((big - small) / apart)
    for sign in (1, -1):
        a = heading + sign * (math.pi / 2 - lean)
        ends = [(x + big * math.cos(a), z + big * math.sin(a)), (mx + (small + 0.4) * math.cos(a), mz + (small + 0.4) * math.sin(a))]
        n = (math.cos(a) * 0.55, math.sin(a) * 0.55)
        outline = [(ends[0][0] - n[0], ends[0][1] - n[1]), (ends[0][0] + n[0], ends[0][1] + n[1]), (ends[1][0] + n[0], ends[1][1] + n[1]), (ends[1][0] - n[0], ends[1][1] - n[1])]
        pieces.append(sheet("belt", outline if sign < 0 else outline[::-1], (FRONT + 0.9, FRONT + 2.8), "rubber", 0))
    tension = (x + dx * 0.55 - dz / apart * 9, z + dz * 0.55 + dx / apart * 9)
    pieces.append(bt.cylinder("tension wheel", 3, 3.4, (tension[0], FRONT + 4.6, tension[1]), axis="-y", edge=0.3, sides=20, material="dark_metal"))
    away = 1 if mx > hx else -1
    pieces.append(bt.pipe("motor lead", [(mx + away * (m - 4), 0, mz - 4), (mx + away * (m + 1.4), 2, mz + 2), (mx + away * (m - 2), 3, mz + m * 0.75), (mx + away * 4, 4, 81)], 1.3, sides=6,
                          bend=3.0, material=COPPER))
    # drive for up and down: wheel with the belt, motor across the arm
    lower, upper, wx = 147.5, v["belt wheel top"], 70.3
    pieces += [part for z in (lower, upper) for part in (
        bt.cylinder("belt wheel", 6.4, 7.4, (wx, -3.7, z), axis="y", edge=0.3, sides=32, material="dark_metal"),
        bt.cylinder("wheel rim", 7.4, 0.9, (wx, -3.8, z), axis="-y", edge=0.2, sides=32, material=SHEET),
        bt.cylinder("wheel rim", 7.4, 0.9, (wx, 3.8, z), axis="y", edge=0.2, sides=32, material=SHEET), bt.screw((wx, -4.7, z), "-y", 2.6, 0.6),
        bt.tube("belt", 7.0, 6.3, 6.4, (wx, 3.2, z), axis="-y", sides=32, start=0 if z == lower else 180, end=180 if z == lower else 360, material=CREAM))]
    pieces += [block("belt", (x0, x0 + 0.7), (-3.2, 3.2), (lower, upper), material=CREAM) for x0 in (wx - 7.0, wx + 6.3)]
    pieces += [
               block("motor block", (77, 84), (FRONT + 0.3, BACK - 0.3), (134, 156), 0.6, BRONZE),
               bt.cylinder("z motor", 8, 52, (84, 0, 146), axis="x", edge=0.4, sides=40, material=MOTOR),
               bt.cylinder("z motor band", 8.1, 3.4, (86, 0, 146), axis="x", edge=0.2, sides=40, material=CAN),
               bt.cylinder("z motor cap", 7.6, 9, (136, 0, 146), axis="x", edge=0.8, sides=40, material=BLACK)]
    # cover of the electronics, teal, with the maker's name in raised letters
    c0, c1 = v["cover board height"]
    pieces += [block("cover", (26.6, 76), (FRONT + 0.1, FRONT + 1.5), (c0, c1), 0.5, TEAL), block("cover rim", (74.4, 76), (FRONT + 1, FRONT + 6), (c0, c1), 0.3, TEAL),
               block("cover plate", (64.5, 88), (5.2, BACK - 0.2), (c0 + 1.5, upper + 10), 0.5, COVER), block("cover side", (80, 88), (FRONT + 1.6, 5.4), (c0 + 1.5, upper + 10), 0.5, COVER),
               block("cover front", (64.5, 82), (FRONT + 1.6, -5.4), (c1 + 1, upper + 10), 0.4, COVER),
               bt.text("HAMILTON", 5.6, (51.3, FRONT + 0.1, c0 + 7), "-y", thick=0.12, material=TEAL_DARK, detail=2, bold=0.3)]
    for i in range(9):
        for k in range(16):
            if (i + k) % 2 == 0:
                cx, cz = 32.5 + 4.7 * i, c0 + 18 + 7 * k
                pieces.append(sheet("raised", [(cx - 2.6, cz), (cx, cz - 2.0), (cx + 2.6, cz), (cx, cz + 2.0)], (FRONT, FRONT + 0.2), TEAL_DARK, 0))
    return pieces


def spindle():
    """The fixed screw along the arm, on which the nuts of four channels run. Drawn from y = 0, height as the carriage."""
    r, x, z, turn, long = v["spindle diameter"] / 2, v["spindle from axis"], v["spindle height"], 3.0, 628.0
    profile = [(0, 0), (r - 1.2, 0), (r - 1.2, 12)]
    for k in range(int((long - 24) / turn)):
        profile += [(r - 0.55, 12 + turn * k), (r, 12 + turn * (k + 0.5))]
    profile += [(r - 1.2, long - 12), (r - 1.2, long), (0, long)]
    return [bt.revolve("spindle", profile, (x, 40, z), axis="y", sides=10, material=BLACK)]


def heavy(things, name):
    """Which pieces have the most triangles, for the print-out only."""
    count = {}
    for thing in things:
        key = thing.name.split(".")[0]
        count[key] = count.get(key, 0) + bt.triangles(thing)
    print(name, sorted(count.items(), key=lambda pair: -pair[1])[:12])


def other_side(things):
    """The same part on the left rail: turned by half a turn about the axis of the tube."""
    return [bt.turn(bt.copy(thing), 180) for thing in things]


CORNER = (-HALF, -HALF, 0)
shown = {}
disc = stop_disc()
shown["disc"] = bt.export("stop_disc", disc, HERE / "stop_disc.glb", origin=(-3.5, -3.5, 0))
moving = sleeve() + [bt.move(thing, (0, 0, LIFT)) for thing in squeezer() + guide() + module() + piston_motor() + board()]
heavy(moving, "CHANNEL")
heavy(carriage(0), "CARRIAGE")
for side, turned in (("right", False), ("left", True)):
    shown[side] = bt.export(f"channel_{side}", other_side(moving) if turned else moving, HERE / f"channel_{side}.glb", origin=CORNER)
    for place in (0, 1):
        fixed = carriage(place)
        name = f"carriage_{side}_{place + 1}"
        shown[name] = bt.export(name, other_side(fixed) if turned else fixed, HERE / f"{name}.glb", origin=CORNER)
screw = spindle()
shown["spindle"] = bt.export("spindle", screw, HERE / "spindle.glb", origin=(v["spindle from axis"] - 6, 40, v["spindle height"] - 6))

if "--render" in bt.arguments():
    out = HERE / "preview"
    down = 8 + 106                                           # so far below the arm the sleeve ends in these pictures

    def one(side, place, y, low):
        return [bt.move(bt.copy(shown[side]), (0, y, -low)), bt.move(bt.copy(shown["disc"]), (0, y, -low - 8)),
                bt.move(bt.copy(shown[f"carriage_{side}_{place}"]), (0, y, 0))]

    alone = one("right", 1, 0, down)
    bt.render(out / "channel_front.png", (0, 4), alone, width=700, height=1000)
    bt.render(out / "channel_corner.png", (-32, 14), alone, width=700, height=1000)
    back = one("left", 1, 0, down)
    bt.render(out / "channel_back_side.png", (18, 6), back, width=700, height=1000)
    row = [thing for k in range(8) for thing in one("left" if k % 2 else "right", 1 + k // 2 % 2, -9 * k, down)]
    print("neighbours cut each other:", [(i, k) for i in range(0, 24, 3) for k in range(i + 3, 24, 3)
                                         for a in (0, 2) for b in (0, 2) if bt.overlaps(row[i + a], row[k + b])])
    print("module cuts its carriage at heights:", [low for low in range(-8, 228, 4) for part in [one("right", 1, 0, low)] if bt.overlaps(part[0], part[2])])
    bt.render(out / "row_front.png", (-24, 6), row, width=1100, height=1000)
    bt.render(out / "lower_end.png", (-20, 8), alone, width=900, height=1000, around=[(-8, -9, -118), (62, 9, -118), (-8, -9, 60), (62, 9, 60)])
    bt.render(out / "row_below.png", (8, -28), row, width=1100, height=1000, lens=35)
