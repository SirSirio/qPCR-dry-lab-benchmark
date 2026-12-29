"""Builds the GLB files of a pipetting channel of the STARlet from spec.json. Start it with Blender, see ../common/README.md.

Everything is drawn for a channel that hangs on the RIGHT rail of the arm, with the axis of its tube at x = 0, y = 0. The channel on the
left rail is the same one, turned by 180 degrees: that is how the real machine gets 9 mm from tube to tube with modules 18 mm thick.
Every piece exists twice: `fine` for the two channels in front, which one sees whole, and plain for the six behind and between them, of which one
sees edges. All that is as small as a screw is a flat picture of itself: eight channels have thousands of them.
Two frames, see spec.json: what goes up and down is measured from the lower end of the black sleeve, the carriage from the underside of the arm.
"""

import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "common")]
import blender_tools as bt
from one_paint import export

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
SLEEVE = bt.paint("sleeve_black", (0.098, 0.098, 0.102), metallic=1.0, roughness=0.22)
MOTOR = bt.paint("motor_black", (0.070, 0.070, 0.073), metallic=1.0, roughness=0.22)
STRIP = bt.paint("strip_grey", (0.17, 0.175, 0.18), metallic=0.3, roughness=0.45)
BRACKET = bt.paint("bracket_steel", (0.155, 0.155, 0.16), metallic=0.8, roughness=0.27)
STEEL = bt.paint("ground_steel", (0.50, 0.50, 0.49), metallic=0.75, roughness=0.34)
SHEET = bt.paint("sheet_steel", (0.40, 0.40, 0.40), metallic=0.65, roughness=0.42)
CAN = bt.paint("motor_can", (0.55, 0.55, 0.54), metallic=0.8, roughness=0.27)
HOLLOW = bt.paint("can_hollow", (0.075, 0.075, 0.08), metallic=0.8, roughness=0.27)
GREEN = bt.paint("board_green", (0.018, 0.105, 0.050), roughness=0.40, shine=0.7)
TRACK = bt.paint("board_track", (0.032, 0.165, 0.082), roughness=0.45, shine=0.5)
TEAL = bt.paint("cover_teal", (0.010, 0.170, 0.110), roughness=0.55, shine=0.5)
TEAL_DARK = bt.paint("cover_teal_dark", (0.007, 0.120, 0.078), roughness=0.55, shine=0.5)
BRONZE = bt.paint("anodised_bronze", (0.300, 0.190, 0.090), metallic=0.45, roughness=0.42)
GOLD = bt.paint("gold", (0.62, 0.36, 0.07), metallic=0.6, roughness=0.35)
COPPER = bt.paint("copper", (0.52, 0.19, 0.08), metallic=0.5, roughness=0.4)
SEAL = bt.paint("seal_red", (0.16, 0.022, 0.018), roughness=0.5, shine=0.6)
PINK = bt.paint("wire_pink", (0.62, 0.16, 0.13), roughness=0.6)
CREAM = bt.paint("belt_cream", (0.52, 0.44, 0.24), roughness=0.7, shine=0.4)
CABLE = bt.paint("cable_grey", (0.48, 0.48, 0.47), roughness=0.65, shine=0.4)
WIRE = bt.paint("wire_red", (0.30, 0.045, 0.025), roughness=0.6, shine=0.5)
LABEL = bt.paint("label_white", (0.72, 0.72, 0.70), roughness=0.6)
WARN = bt.paint("warning_yellow", (0.75, 0.42, 0.015), roughness=0.5)
PRINT = bt.paint("board_print", (0.66, 0.58, 0.16), roughness=0.7)
fine = True                                 # set by `both` below


def rod(name, radius, low, high, x, y=0.0, material=STEEL, edge=0.3, sides=24):
    return bt.cylinder(name, radius, high - low, (x, y, low), edge=edge if fine else 0, sides=sides if fine else max(8, sides // 3), material=material)


def flat(name, outline, y, material, back=False):
    """One face without thickness, seen from the front or from the back: outline in (x, z)."""
    turn = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1])) > 0
    ring = outline if turn != back else outline[::-1]
    return bt._object(name, lambda b: b.faces.new([b.verts.new((x, y, z)) for x, z in ring]), material)


def spot(x, z, radius, y, material=STEEL, sides=8, back=False):
    return flat("spot", [(x + radius * math.cos(2 * math.pi * (i + 0.5) / sides), z + radius * math.sin(2 * math.pi * (i + 0.5) / sides)) for i in range(sides)], y, material, back)


def bolt(x, z, radius, y, high=0.0, back=False):
    """The head of a screw: a disc with a dark hole. `high`: how far it stands proud."""
    way = 1 if back else -1
    parts = [spot(x, z, radius, y + way * (high + 0.1), sides=10 if fine else 6, back=back)]
    if fine:
        parts.append(spot(x, z, radius * 0.42, y + way * (high + 0.24), "dark_metal", 6, back))
        if high:
            parts.append(bt.tube("rim", radius, radius - 0.05, high, (x, y, z), axis="y" if back else "-y", sides=10, material=STEEL))
    return parts


def block(name, x, y, z, radius=0.0, material=BLACK, edges="all", segments=1):
    """A box from pairs (from, to)."""
    return bt.box(name, (x[1] - x[0], y[1] - y[0], z[1] - z[0]), (x[0], y[0], z[0]), radius=radius if fine or edges != "all" else 0, segments=segments,
                  material=material, edges=edges)


def sheet(name, outline, y, material=SHEET, edge=0.2):
    """A flat piece, seen from the front: outline in (x, z), from y[0] to y[1]."""
    return bt.extrude(name, outline, y[1] - y[0], (0, y[0], 0), axis="y", edge=edge if fine else 0, material=material)


def arc(x, z, outer, inner, first, last, steps=14):
    """Part of a ring as an outline in (x, z), from one angle to the other."""
    angles = [math.radians(first + (last - first) * i / steps) for i in range(steps + 1)]
    return [(x + outer * math.cos(a), z + outer * math.sin(a)) for a in angles] + [(x + inner * math.cos(a), z + inner * math.sin(a)) for a in reversed(angles)]


# --- the stop disc: what goes into the tip. z = 0 is its lower end ----------------------------------------------

def stop_disc():
    """Without a tip one sees only its steel end: the sleeve reaches down over the O-ring. With a tip all of it is inside the tip."""
    long, wide, slim = v["stop disc length"], v["stop disc diameter"] / 2, v["stop disc lower diameter"] / 2
    seen = v["steel seen below the sleeve"]
    steel = bt.revolve("disc", [(0, 0), (slim - 0.5, 0), (slim, 0.6), (slim, seen * 0.45), (wide, seen * 0.45 + 0.2), (wide, long), (0, long)], sides=14, material=STEEL)
    hole = bt._object("bore", lambda b: b.faces.new([b.verts.new((1.1 * math.cos(-a), 1.1 * math.sin(-a), -0.1)) for a in (2 * math.pi * i / 8 for i in range(8))]), "dark_metal")
    return [steel, hole]


def sleeve_end():
    """The lowest part of the sleeve. A tip pushes it up into the rest of it: see SleeveEnd in channels.py. z = 0 is its lower end."""
    r = v["sleeve diameter"] / 2 - 0.02
    return [bt.revolve("sleeve end", [(v["stop disc diameter"] / 2 + 0.02, 0), (r - 0.4, 0), (r, 0.4), (r, 8.5), (v["stop disc diameter"] / 2 + 0.02, 8.5)], sides=24, material=SLEEVE)]


# --- what goes up and down ---------------------------------------------------------------------------------------

def sleeve():
    r, long, end = v["sleeve diameter"] / 2, v["sleeve length"], LOW + LIFT + 1
    outline = [(0, 0.4), (r - 0.9, 0.4), (r - 0.9, 0), (r - 0.4, 0), (r, 0.4), (r, long), (r - 0.7, long), (r - 0.7, end), (0, end)]
    return [bt.revolve("sleeve", outline, sides=24 if fine else 14, material=SLEEVE)]


def squeezer():
    """The fork that pushes the tip off, its two pins, and the motor and lever that squeeze the O-ring."""
    z = DRAWN
    x, y, r = v["squeezer motor from axis"], -2.3, v["squeezer motor diameter"] / 2
    low, high = v["squeezer motor bottom"], v["squeezer motor bottom"] + v["squeezer motor length"]
    fork = bt.extrude("fork", [(-4.2, -2.6), (-2.6, -4.2), (2.6, -4.2), (18, -3.0), (18.8, -2.2), (18.8, 2.2), (18, 3.0), (2.6, 4.2), (-2.6, 4.2), (-4.2, 2.6)],
                      2.8, (0, 0, z), edge=0.4, material=BLACK)
    pieces = [fork, rod("pin", 2.0, z + 2.4, LOW + 1.5, 15.6, sides=12, edge=0), rod("guide pin", 1.6, z + 2.4, LOW + 1.5, 9.4, 2.2, sides=10, edge=0),
              rod("spindle end", 1.5, LOW - 8, LOW + 1, x - 1.6, y, edge=0.4, sides=8)]
    if fine:
        pieces.append(bt.pipe("wire", [(20, 1, LOW + 1), (20, 1, LOW - 5), (30, 1, LOW - 6.5), (30, 1, LOW + 1)], 0.38, sides=4, material=WIRE))
    # lever and its holder, bent sheet
    pieces += [sheet("holder", [(8, LOW + 5.5), (41, LOW + 5.5), (41, LOW + 8.5), (29, LOW + 9), (20, LOW + 13), (8, LOW + 13)], (-6.4, -5.2)),
               sheet("lever", [(7, LOW + 0.6), (9, LOW), (41, LOW - 0.4), (42.4, LOW + 1), (42.4, LOW + 5), (9, LOW + 5.6), (7, LOW + 4.6)], (-8.2, -6.4), material=STEEL),
               bt.cylinder("nut", 2.7, 0.7, (x, -8.1, LOW + 2.4), axis="-y", sides=12 if fine else 6, material=LABEL),
               *bolt(10.4, LOW + 2.8, 1.7, -8.2)]
    # the motor: gear below, can with a label above, and the gold strip on which its wires end
    pieces += [rod("flange", r + 0.2, low - 2, low - 0.2, x, y, SHEET, 0, 24), rod("gear", r, low, low + 11, x, y, CAN, 0.3, 24),
               rod("seam", r - 0.35, low + 11, low + 12, x, y, "dark_inside", 0, 16), rod("can", r, low + 12, high, x, y, CAN, 0.5, 24),
               rod("cap", r - 1.2, high, high + 2.6, x, y, BLACK, 0, 16)]
    pieces.append(bt.tube("motor label", r + 0.12, r - 0.1, 15, (x, y, low + 14.5), sides=24 if fine else 12, start=-168, end=-60, material=LABEL))
    pieces.append(sheet("gold strip", [(31.4, high + 3), (41.8, high + 3), (41.8, high + 13.5), (31.4, high + 13.5)], (BOARD - 0.4, BOARD), GOLD, 0))
    pieces += bolt(x, high + 8, 1.9, BOARD - 0.4)
    if fine:
        pieces += [bt.tube("print", r + 0.3, r + 0.1, h, (x, y, low + z0), sides=24, start=a, end=b, material="print_black")
                   for z0, h, a, b in ((16, 11, -150, -147), (16, 8, -138, -136), (16, 12, -124, -122), (16, 9, -117, -115), (16, 6, -104, -100))]
        pieces += [bt.pipe("terminal", [(x + dx, y, high + 1), (x + dx * 0.9, BOARD - 0.5, high + 4.5)], 0.9, sides=4, material=GOLD) for dx in (-3.4, 3.4)]
        pieces += [bt.pipe("lead", [(x - 3 + k, y - 1, high + 2), (x - r - 0.9, y - 1.5 + 0.9 * k, high - 2), (x - r - 0.9, y - 1.5 + 0.9 * k, high - 14)],
                           0.42, sides=4, material=colour) for k, colour in enumerate(("red_plastic", "print_black", "yellow_plastic"))]
    return pieces


def guide():
    """The steel guide on which the module goes up and down, with its screws."""
    half, long = v["guide width"] / 2, TOP - 6 - v["guide bottom"]
    rail = bt.extrude("guide", [(-half, 5), (-half, 2.2), (-half + 0.8, 1.6), (-half + 0.8, 0.4), (-half, -1), (half, -1), (half - 0.8, 0.4), (half - 0.8, 1.6), (half, 2.2), (half, 5)], long, (GUIDE, 0, v["guide bottom"]), material=STEEL)
    pieces = [rail]
    step, z = v["guide hole distance"], v["guide bottom"] + 6.5
    while z < TOP - 8:
        pieces.append(spot(GUIDE, z, 2.9, -1.2, "dark_inside", 10 if fine else 6))
        if fine:
            pieces.append(spot(GUIDE, z, 1.6, -1.4, "dark_metal", 6))
        z += step
    return pieces


def module():
    """Base plate, black column over the tube, frame behind the circuit board, back cover with its window, belt."""
    window = (v["squeezer motor from axis"] - 7.6, v["squeezer motor from axis"] + 7.6)
    base = block("base", (6.6, EDGE - 1.5), (5, 8.2), (LOW, TOP), 0.4)
    back = bt.extrude("cover", [(6.6, LOW + 5), (11, LOW), (EDGE, LOW), (EDGE, TOP), (6.6, TOP)], BACK - 8.2, (0, 8.2, 0), axis="y", edge=0.25 if fine else 0, material=COVER)
    hole = block("window", window, (3, 12), (v["squeezer motor bottom"] - 3, v["squeezer motor bottom"] + 41))
    for thing in (base, back):
        bt.cut(thing, hole, inside="dark_inside", keep=True)
    bt.delete(hole)
    fold = flat("fold", [(20.6, LOW + 1), (21.2, LOW + 1), (21.2, TOP - 1), (20.6, TOP - 1)], BACK + 0.15, "dark_inside", back=True)
    column = block("column", (-5.2, 6.3), (-4.35, 4.35), (LOW, v["column top"]), 2.4, edges="z", segments=3 if fine else 1)
    strip = [flat("strip", [(-4.4, LOW + 1), (-1.0, LOW + 1), (-1.0, v["column top"] - 4), (-4.4, v["column top"] - 4)], 4.42, STRIP, back=True),
             block("strip", (-5.36, -5.1), (-2.6, 3.6), (LOW + 1, v["column top"] - 4), material=STRIP)]
    z = LOW + 5
    while z < v["column top"] - 14:                         # its slots
        strip += [flat("slot", [(-3.6, z + 1), (-1.7, z + 1), (-1.7, z + 9.5), (-3.6, z + 9.5)], 4.55, "dark_inside", back=True),
                  bt._object("slot", lambda b, z=z: b.faces.new([b.verts.new((-5.5, y, h)) for y, h in ((2.0, z + 1), (-0.9, z + 1), (-0.9, z + 9.5), (2.0, z + 9.5))]), "dark_inside")]
        z += 15
    frame = bt.extrude("frame", [(6.6, LOW + 14), (28.8, LOW + 14), (28.8, 121), (43.8, 121), (43.8, v["board top"] + 2), (26, v["board top"] + 2), (26, 219), (6.6, 219)],
                       7.2, (0, -2, 0), axis="y", material=BLACK)
    foot = block("foot", (6.6, 43.8), (0, 5), (LOW, LOW + 14), 0.6)
    spine = block("spine", (44.6, 49), (2.2, 5), (LOW + 4, TOP), 0.3)
    pieces = [base, back, fold, column, *strip, frame, foot, spine, rod("column screw", 2.4, v["column top"], v["column top"] + 3, 0.8, sides=10, edge=0),
              *bolt(8.8, 80.5, 2.2, BACK, back=True),
              block("belt clamp", (57.5, 63.2), (-3.9, 5), (TOP - 7.5, TOP), material=SHEET), block("belt clamp", (62.5, 65), (3.35, 5), (TOP - 7.5, TOP), material=SHEET),
              block("belt clamp", (64.1, 65), (-3.9, 3.6), (TOP - 7.5, TOP), material=SHEET)]
    for x, z in ((10.5, 87), (11.5, 108), (10.5, 130), (13, 144), (12, 175), (12, 215), (12, 255), (12, 300), (12, 345), (12, 383), (57.5, 107), (57.5, 168), (57.5, 235), (57.5, 300), (57.5, 365)):
        pieces += bolt(x, z, 1.25, BACK, back=True)
    return pieces


def piston_motor():
    x, y, r = v["piston motor from axis"], -0.75, v["piston motor diameter"] / 2
    low, high = v["piston motor bottom"], v["piston motor bottom"] + v["piston motor length"]
    pieces = [rod("motor", r, low + 5.5, high - 8, x, y, MOTOR, 0, 32), rod("band", r - 0.15, low, low + 5.5, x, y, CAN, 0.3, 32),
              rod("collar", r - 0.8, low - 2.6, low, x, y, BLACK, 0, 24), rod("cap", r + 0.1, high - 7.6, high, x, y, BLACK, 1.0, 32),
              rod("cap seam", r - 0.5, high - 8.2, high - 7.4, x, y, "dark_inside", 0, 24), rod("neck", 3.4, low - 14, low - 2.6, x, y, "dark_metal", 0, 12),
              block("clamp", (x - 4.2, x + 2.6), (-5.4, 1), (low - 11.5, low - 3), 0.4, SHEET), *bolt(x - 0.8, low - 8, 2.0, -5.4)]
    side = x + r + 0.7                                      # its flat cable: one pink wire, the others white
    pieces += [block("flat cable", (side - 0.4, side + 0.5), (y - 2.6, y - 1.7), (low + 11, high - 4), material=PINK), block("flat cable", (side - 0.4, side + 0.5), (y - 1.7, y + 1), (low + 11, high - 4), material=CABLE)]
    if fine:
        words = [bt.text(line, 2.0, (x + dx, y - r, low + 27), "-y", up="-x", thick=0.02, material="print_white", detail=1) for dx, line in ((-1.8, "maxon motor"), (1.2, "218447"))]
        pieces.append(bt.move(bt.wrap(bt.move(bt.join("print", words), (-x, -y, 0)), r + 0.05), (x, y, 0)))
    return pieces


def board():
    """The circuit board with what a person sees on it."""
    right, low, top = v["board right edge from axis"], v["board bottom"], v["board top"]
    left, face = 6.9, BOARD
    plate = sheet("board", [(14.6, low), (29.2, low), (29.2, 118.2), (right, 118.2), (right, top - 2), (right - 2, top), (26, top), (26, 219), (left, 219), (left, 129), (14.6, 129)],
                  (face, face + 1.6), GREEN, 0.1)
    pieces = [plate, block("chip", (10, 18.6), (face - 2.3, face), (175, 193), 0, "black_plastic")]
    pieces += [flat("label", [(31, 206.5), (39.4, 206.5), (39.4, 230.5), (31, 230.5)], face - 0.25, LABEL),
               sheet("strip", [(6.9, 98), (14.2, 98), (14.2, 128.6), (6.9, 128.6)], (face - 0.6, face + 2), SHEET, 0), block("strip foot", (6.9, 14.2), (face + 0.4, 0), (LOW + 13, 98.5))]
    for x, z, radius, high in ((14, 212, 2.0, 1.0), (12.4, 171, 2.0, 1.0), (11.2, 135, 2.0, 1.0)):
        pieces += bolt(x, z, radius, face, high)
    pieces += bolt(10.4, 107.5, 1.7, face - 0.6, 0.8) + bolt(10.4, 124.5, 1.7, face - 0.6, 0.8)
    pieces += [spot(12, 160, 3.4, face - 0.2, GOLD, 12), spot(12, 160, 1.7, face - 0.4, STEEL), spot(11, 199, 1.6, face - 0.2, GOLD), spot(28, 199, 1.6, face - 0.2, GOLD)]
    # the yellow sign: biological danger
    centre, low_z = 27.2, 144
    for size, colour, out in ((15.4, WARN, 0.25), (13.2, "print_black", 0.5), (11.6, WARN, 0.75)):
        shift = (15.4 - size) * 0.29
        pieces.append(flat("sign", [(centre - size / 2, low_z + shift), (centre + size / 2, low_z + shift), (centre, low_z + shift + size * 0.866)], face - out, colour))
    if fine:
        for angle in (90, 210, 330):                        # three rings that are open to the outside, and a small one in the middle
            x, z = centre + 1.75 * math.cos(math.radians(angle)), low_z + 4.6 + 1.75 * math.sin(math.radians(angle))
            pieces.append(flat("claw", arc(x, z, 1.95, 1.25, angle + 38, angle + 322, 12), face - 0.95, "print_black"))
        pieces.append(flat("claw", arc(centre, low_z + 4.6, 1.2, 0.85, 0, 359, 10), face - 1.0, "print_black"))
        pieces += [spot(11, 199, 0.8, face - 0.4, "dark_inside"), spot(28, 199, 0.8, face - 0.4, "dark_inside"), spot(24.5, 134, 1.4, face - 0.2, GOLD), spot(24.5, 134, 0.7, face - 0.4, "dark_inside"),
                   spot(40.6, 256.4, 2.2, face - 0.2, "dark_inside", 12)]
        for k in range(14):
            pieces += [flat("leg", [(x, 175.5 + 1.27 * k), (x + 1.2, 175.5 + 1.27 * k), (x + 1.2, 176.05 + 1.27 * k), (x, 176.05 + 1.27 * k)], face - 0.3, STEEL) for x in (8.8, 18.6)]
        for k, long in enumerate((20, 17, 21, 12)):         # the print on the label, as lines
            pieces.append(flat("print", [(32.6 + 1.7 * k, 208), (33.2 + 1.7 * k, 208), (33.2 + 1.7 * k, 208 + long), (32.6 + 1.7 * k, 208 + long)], face - 0.45, "print_black"))
        pieces.append(bt.text("LP-LEVEL SENSOR BOARD TADM", 1.6, (42.1, face, 182), "-y", up="-x", thick=0.02, detail=1, material=PRINT))
        for x, z in [(31 + 2.54 * i, 247 - 2.54 * j) for i in range(3) for j in range(2)] + [(32.4 + 2.54 * i, 133) for i in range(4)] + \
                [(25.6, 118 - 2.54 * i) for i in range(4)] + [(27, 246), (23.5, 180), (25.6, 176), (25.6, 172), (25.6, 168), (28.5, 165.5), (31.5, 165.5), (27, 126)]:
            pieces.append(spot(x, z, 0.6, face - 0.3, sides=6))
        for path in ([(29, 243), (29, 226), (28, 222), (28, 206)], [(43, 240), (43, 206), (38, 201), (38, 170), (34, 166)], [(19.6, 212), (25, 212), (27, 208), (31, 208)],
                     [(20.6, 188), (24, 186), (27, 182), (27, 168)], [(33, 199), (33, 181), (29, 177)], [(20, 178), (22, 172), (22, 146), (18, 140)],
                     [(39, 163), (39, 142), (35, 138)], [(24.5, 160), (31, 160), (36, 155), (36, 140)], [(17, 132), (17, 110), (20, 106), (20, 94)]):
            for (x0, z0), (x1, z1) in zip(path, path[1:]):
                long = math.hypot(x1 - x0, z1 - z0)
                nx, nz = (z1 - z0) / long * 0.22, (x0 - x1) / long * 0.22
                pieces.append(flat("track", [(x0 - nx, z0 - nz), (x0 + nx, z0 + nz), (x1 + nx, z1 + nz), (x1 - nx, z1 - nz)], face - 0.15, TRACK))
    # flat cable that goes up to the rest of the electronics
    pieces.append(block("plug", (28.4, 42), (0, 4.6), (top + 1.5, top + 8), 0.4, LABEL))
    pieces.append(block("ribbon", (29.4, 41), (3.2, 3.8), (top + 7, TOP - 6), material=CABLE))
    pieces += [] if not fine else [block("line", (30.2 + 1.27 * k, 30.35 + 1.27 * k), (3.14, 3.3), (top + 8, TOP - 7), material="mid_grey") for k in range(9)]
    return pieces


# --- what goes only to the front and to the back: the carriage. Heights from the underside of the arm --------------

def carriage(place):
    """`place`: which of the two places the motor has. In the other one is a hole for the motor of the next channel."""
    rails, low, mid, top = v["rails of the arm from axis"], v["plate bottom"], v["plate top"], v["plate lug top"]
    (mx, mz), (hx, hz) = v["y motor places"][place], v["y motor places"][1 - place]
    many, some = (32, 16) if fine else (16, 8)                  # corners of large and of small round things
    plate = sheet("plate", [(43.6, low), (80, low), (80, top), (71, top), (71, mid + 4), (68.5, mid), (43.6, mid)], (FRONT, FRONT + 3.8), BRONZE, 0.35)
    if fine:
        for x0, x1, z in ((63, 81, 114), (64, 81, 103), (66, 81, 86)):                # milled pockets
            bt.cut(plate, block("pocket", (x0, x1), (-12, FRONT + 1.2), (z, z + 6.5), 2.0, edges="y"), inside=BRONZE)
    pieces = [plate, block("side", (76, 81), (FRONT + 3.6, BACK), (low, 126), material=BRONZE)]
    for x, z in ((46.6, 91), (61.4, 91), (46.6, 107), (61.4, 107), (73, 98), (75, 126)):
        pieces += bolt(x, z, 2.3 if x < 70 else 3.8, FRONT, 0.03)
    # the bearing that holds the guide of the module: a block with a groove, open to the back
    pieces += [block("bearing", (GUIDE - 9.6, GUIDE + 6.6), (FRONT + 3.8, -1.6), (low + 2, low + 32), material="dark_metal"),
               block("bearing", (GUIDE - 9.6, GUIDE - 5), (-1.6, 1.6), (low + 2, low + 32), material="dark_metal"), block("bearing", (GUIDE + 5, GUIDE + 6.6), (-1.6, 1.6), (low + 2, low + 32), material="dark_metal")]
    # two bearings on the rails of the arm, with red seals: seen along the arm each one is a U
    for z in v["height of the rails"]:
        u = [(81, z - 9.6), (91.2, z - 9.6), (91.2, z - 4.9), (rails - 0.4, z - 4.9), (rails - 0.4, z + 4.9), (91.2, z + 4.9), (91.2, z + 9.6), (81, z + 9.6)]
        pieces += [sheet("rail bearing", u, (FRONT + 0.4, BACK - 0.4), STEEL, 0), flat("seal", u, FRONT + 0.2, SEAL), flat("seal", u, BACK - 0.2, SEAL, back=True)]
    # the nut on the spindle, driven by a belt
    x, z, r = v["spindle from axis"], v["spindle height"], v["spindle pulley diameter"] / 2
    left, right = v["bracket edges"]
    bottom = v["bracket bottom"]
    pieces += [bt.tube("pulley", r, 4.9, 4.2, (x, FRONT + 4.4, z), axis="-y", edge=0.6 if fine else 0, sides=many, material=BLACK),
               bt.tube("nut", 10, 4.9, 12, (x, FRONT + 4.4, z), axis="y", sides=some, material=BLACK)]
    if fine:
        pieces.append(bt.tube("nut ring", 7.6, 5.6, 0.1, (x, FRONT + 0.2, z), axis="-y", sides=some, material="dark_metal"))
    holder = sheet("holder", [(left, bottom), (right, bottom), (right, 70), (right - 14, 80), (left, 80)], (FRONT + 4.4, FRONT + 5.9), BRACKET, 0)
    bt.cut(holder, bt.cylinder("nest", v["y motor diameter"] / 2 + 1.6, 40, (hx, -20, hz), axis="y", sides=many), inside=BRACKET)
    bt.cut(holder, bt.cylinder("nut hole", 9, 40, (x, -20, z), axis="y", sides=some), inside=BRACKET)
    pieces += [holder, block("fold", (left + 1.5, right - 1.5), (FRONT + 4.4, BACK - 0.6), (bottom, bottom + 1.5), material=BRACKET),
               block("link", (left, 82), (FRONT + 4.4, 4), (76, low + 6), material=BRONZE)]
    # flat motor behind it, with its bright can, and the small pulley in front
    m, y0 = v["y motor diameter"] / 2, FRONT + 6
    can = [(0, 0), (m - 2, 0), (m - 2, 4), (m - 0.6, 4), (m, 4.6), (m, 17), (m - 1.4, 18.6), (m - 3.2, 18.6), (m - 3.6, 17.8), (0, 17.8)] if fine else [(0, 0), (m, 3), (m, 17), (m - 1.4, 18.6), (0, 18.2)]
    pieces.append(bt.revolve("motor can", can, (mx, y0, mz), axis="y", sides=many, material=CAN))
    for outer, inner, colour in ((m - 3.4, m - 9, HOLLOW), (m - 9, m - 9.9, STEEL), (m - 9.9, 4.4, HOLLOW), (4.4, 3.4, STEEL)) if fine else ((m - 3.4, 4.4, HOLLOW),):
        pieces.append(bt.tube("ring in the can", outer, inner, 0.1, (mx, y0 + (17.95 if fine else 18.5), mz), axis="y", sides=many, material=colour))
    small = 4.6
    pieces.append(bt.cylinder("small pulley", small, 4.4, (mx, FRONT + 4.6, mz), axis="-y", sides=some, material=STEEL))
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
    pieces.append(bt.cylinder("tension wheel", 3, 3.4, (tension[0], FRONT + 4.6, tension[1]), axis="-y", sides=some, material="dark_metal"))
    away = 1 if mx > hx else -1
    pieces.append(bt.pipe("motor lead", [(mx + away * (m - 4), 0, mz - 4), (mx + away * (m + 1.4), 2, mz + 2), (mx + away * (m - 2), 3, mz + m * 0.75), (mx + away * 4, 4, 81)], 1.3, sides=4, material=COPPER))
    # drive for up and down: wheel with the belt, motor across the arm
    lower, upper, wx = 147.5, v["belt wheel top"], 70.3
    for z in (lower, upper):
        pieces += [bt.cylinder("wheel rim", 7.4, 0.9, (wx, -3.8, z), axis="-y", sides=some, material=SHEET), bt.cylinder("wheel rim", 7.4, 0.9, (wx, 3.8, z), axis="y", sides=some, material=SHEET),
                   bt.tube("belt", 7.0, 6.3, 6.4, (wx, 3.2, z), axis="-y", sides=some, start=0 if z == lower else 180, end=180 if z == lower else 360, material=CREAM), *bolt(wx, z, 2.6, -4.7, 0.3)]
    pieces += [block("belt", (x0, x0 + 0.7), (-3.2, 3.2), (lower, upper), material=CREAM) for x0 in (wx - 7.0, wx + 6.3)]
    pieces += [block("motor block", (77, 84), (FRONT + 0.3, BACK - 0.3), (134, 156), material=BRONZE),
               bt.cylinder("z motor", 8, 53, (84, 0, 146), axis="x", edge=0.8 if fine else 0, sides=many, material=MOTOR), bt.cylinder("z motor band", 8.1, 3.4, (86, 0, 146), axis="x", sides=many, material=CAN)]
    # cover of the electronics, teal, with the maker's name in raised letters
    c0, c1 = v["cover board height"]
    pieces += [block("cover", (26.6, 76), (FRONT + 0.1, FRONT + 1.5), (c0, c1), 0.4, TEAL), block("cover plate", (64.5, 88), (5.2, BACK - 0.2), (c0 + 1.5, upper + 10), material=COVER),
               block("cover side", (80, 88), (FRONT + 1.6, 5.4), (c0 + 1.5, upper + 10), material=COVER), block("cover front", (64.5, 82), (FRONT + 1.6, -5.4), (c1 + 1, upper + 10), material=COVER)]
    if fine:
        pieces.append(bt.text("HAMILTON", 5.6, (51.3, FRONT + 0.1, c0 + 7), "-y", thick=0.36, material=TEAL_DARK, detail=1, bold=0.3))
        for i in range(9):
            for k in range(16):
                if (i + k) % 2 == 0:
                    cx, cz = 32.5 + 4.7 * i, c0 + 18 + 7 * k
                    pieces.append(flat("raised", [(cx - 2.6, cz), (cx, cz - 2.0), (cx + 2.6, cz), (cx, cz + 2.0)], FRONT - 0.08, TEAL_DARK))
    # the flat cable that rolls into the trough of the arm: up over its edge, and down into it, in one round loop
    steps = 14 if fine else 11
    bow = [(118.5 - 31.5 * math.cos(math.pi * k / steps), 160 + 31 * math.sin(math.pi * k / steps)) for k in range(steps + 1)] + [(151, 120), (151, 70)]
    pieces.append(sheet("ribbon", bow + [(118.5 + (x - 118.5) * 1.025, z + (0.8 if z > 160 else 0)) for x, z in reversed(bow)], (-6.5, 6.5), CABLE, 0))
    return pieces


def heavy(things, name):
    """Which pieces have the most triangles, for the print-out only."""
    count = {}
    for thing in things:
        key = thing.name.split(".")[0]
        count[key] = count.get(key, 0) + bt.triangles(thing)
    print(name, sum(count.values()), sorted(count.items(), key=lambda pair: -pair[1])[:12])


def other_side(things):
    """The same part on the left rail: turned by half a turn about the axis of the tube."""
    return [bt.turn(bt.copy(thing), 180) for thing in things]


def module_with_sleeve():
    return sleeve() + [bt.move(thing, (0, 0, LIFT)) for thing in squeezer() + guide() + module() + piston_motor() + board()]


CORNER = (-HALF, -HALF, 0)
shown = {"disc": export("stop_disc", stop_disc(), HERE / "stop_disc.glb", origin=(-3.5, -3.5, 0)),
         "end": export("sleeve_end", sleeve_end(), HERE / "sleeve_end.glb", origin=CORNER)}
for fine, name, make in ((True, "channel_{}", module_with_sleeve), (False, "channel_{}_plain", module_with_sleeve), (True, "carriage_{}", lambda: carriage(1)),
                         (False, "carriage_{}_plain_1", lambda: carriage(0)), (False, "carriage_{}_plain_2", lambda: carriage(1))):
    shape = make()
    heavy(shape, name)
    for side, things in (("right", shape), ("left", other_side(shape))):
        shown[name.format(side)] = export(name.format(side), things, HERE / f"{name.format(side)}.glb", origin=CORNER)

bt.measure(HERE)                            # do the numbers of spec.json fit the finished files? See "probes" there

if "--render" in bt.arguments():
    out = HERE / "preview"
    down = 8 + 106                                           # so far below the arm the sleeve ends in these pictures

    def one(side, place, y, low):                            # place: "" for a front channel, "_plain_1" and "_plain_2" for the others
        return [bt.move(bt.copy(shown[f"channel_{side}{place[:6]}"]), (0, y, -low)), bt.move(bt.copy(shown["disc"]), (0, y, -low - 8)),
                bt.move(bt.copy(shown["end"]), (0, y, -low - 8 + v["steel seen below the sleeve"])),
                bt.move(bt.copy(shown[f"carriage_{side}{place}"]), (0, y, 0))]

    alone = one("right", "", 0, down)
    bt.render(out / "channel_front.png", (0, 4), alone, width=700, height=1000)
    row = [thing for k in range(8) for thing in one("left" if k % 2 else "right", "" if k > 5 else f"_plain_{1 + k // 2 % 2}", -9 * k, down)]
    print("neighbours cut each other:", [(i, k) for i in range(0, 32, 4) for k in range(i + 4, 32, 4)
                                         for a in (0, 3) for b in (0, 3) if bt.overlaps(row[i + a], row[k + b])])
    print("module cuts its carriage at heights:", [low for low in range(-8, 228, 4) for part in [one("right", "", 0, low)] if bt.overlaps(part[0], part[3])])
    bt.render(out / "row_front.png", (-24, 6), row, width=1100, height=1000)
    bt.render(out / "row_below.png", (8, -28), row, width=1100, height=1000, lens=35)
