"""Builds the X arm of the STARlet and its 96-head from spec.json. Start it with Blender, see ../common/README.md.

Frame: PyLabRobot's resource of the arm, in mm. x to the right, y to the back, z up; z = 0 is the underside of its front. The 96-head has its own
frame, that of PyLabRobot's resource: 160 x 120 mm, z = 0 is the plane from which its 96 shafts hang down 8 mm.
"""

import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "common")]
import blender_tools as bt
from one_paint import export

v = bt.load_spec(HERE)["values"]
bt.start()
PLATE = bt.paint("front_plate", (0.36, 0.35, 0.32), metallic=0.25, roughness=0.42)          # the light grey anodising of the STARlet
BEAM = bt.paint("beam_grey", (0.30, 0.30, 0.29), metallic=0.25, roughness=0.5)
DARK = bt.paint("arm_black", (0.026, 0.027, 0.030), roughness=0.45, shine=0.6)
MIRROR = bt.paint("polished_sheet", (0.34, 0.34, 0.35), metallic=0.85, roughness=0.18)
RAIL = bt.paint("rail_steel", (0.42, 0.42, 0.41), metallic=0.75, roughness=0.34)
STEEL = bt.paint("ground_steel", (0.50, 0.50, 0.49), metallic=0.75, roughness=0.34)
BRASS = bt.paint("clamp_brass", (0.40, 0.31, 0.17), metallic=0.75, roughness=0.36)
BOARD = bt.paint("led_board", (0.05, 0.22, 0.10), roughness=0.45)
LED = bt.paint("led_blue", (0.02, 0.16, 1.00), roughness=0.4, glow=1.0)
WARN = bt.paint("warning_yellow", (0.75, 0.42, 0.015), roughness=0.5)
SPINDLE = bt.paint("spindle_black", (0.022, 0.022, 0.024), roughness=0.40, shine=0.8)
SHELL = bt.paint("head_shell", (0.70, 0.69, 0.66), roughness=0.42)
BASE = bt.paint("head_base", (0.12, 0.125, 0.145), metallic=0.3, roughness=0.45)
BARREL = bt.paint("head_barrel", (0.27, 0.25, 0.23), roughness=0.5)
DEEP = v["arm depth"]
FRONT = v["front plate thickness"]


def block(name, x, y, z, material, radius=0.0, edges="all"):
    return bt.box(name, (x[1] - x[0], y[1] - y[0], z[1] - z[0]), (x[0], y[0], z[0]), radius=radius, segments=1, material=material, edges=edges)


def flat(name, points, material):
    """One face through points in space, seen from the side from which they go counter-clockwise."""
    return bt._object(name, lambda b: b.faces.new([b.verts.new(p) for p in points]), material)


def spot(x, y, z, radius, material, sides=8, towards="-y"):
    """A flat round patch that looks to `towards`."""
    ring = [(radius * math.cos(2 * math.pi * i / sides), radius * math.sin(2 * math.pi * i / sides)) for i in range(sides)]
    points = {"-y": [(x + a, y, z + b) for a, b in ring], "x": [(x, y + a, z + b) for a, b in ring], "-x": [(x, y - a, z + b) for a, b in ring],
              "-z": [(x - a, y + b, z) for a, b in ring], "z": [(x + a, y + b, z) for a, b in ring]}[towards]
    return flat("spot", points, material)


def rounded(corners, steps=4):
    """An outline with round corners, from [(x, z, radius), ...]."""
    out = []
    for i, (x, z, r) in enumerate(corners):
        if not r:
            out.append((x, z))
            continue
        before, after = corners[i - 1], corners[(i + 1) % len(corners)]
        a = [(p[0] - x, p[1] - z) for p in (before, after)]
        (ax, az), (bx, bz) = [(p[0] / math.hypot(*p), p[1] / math.hypot(*p)) for p in a]
        cx, cz = x + (ax + bx) * r, z + (az + bz) * r               # only for right angles, and that is all there is
        first, last = math.atan2(z + az * r - cz, x + ax * r - cx), math.atan2(z + bz * r - cz, x + bx * r - cx)
        turn = (last - first + math.pi) % (2 * math.pi) - math.pi
        out += [(cx + r * math.cos(first + turn * k / steps), cz + r * math.sin(first + turn * k / steps)) for k in range(steps + 1)]
    return out


def screw(x, y, z, radius):
    return [bt.cylinder("screw", radius, 1.6, (x, y, z), axis="-y", sides=12, material=STEEL), spot(x, y - 1.63, z, radius * 0.5, "dark_inside", 6)]


# --- beams, rails, troughs ----------------------------------------------------------------------------------------

def beams():
    """Four hollow bars along the arm. In front one looks into them and sees the clamps that hold them."""
    pieces = []
    for x0, x1, z0, z1 in v["beams"]:
        pieces.append(block("beam", (x0, x1), (40, DEEP - 25), (z0, z1), BEAM))
        wall, outer = 3.5, [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
        inner = [(x0 + wall, z0 + wall), (x1 - wall, z0 + wall), (x1 - wall, z1 - wall), (x0 + wall, z1 - wall)]
        for k in range(4):                                          # the open end: rim, inner walls, outer walls
            (ax, az), (bx, bz), (cx, cz), (dx, dz) = outer[k], outer[(k + 1) % 4], inner[(k + 1) % 4], inner[k]
            pieces += [flat("rim", [(ax, 0, az), (bx, 0, bz), (cx, 0, cz), (dx, 0, dz)], PLATE), flat("wall", [(dx, 0, dz), (cx, 0, cz), (cx, 38, cz), (dx, 38, dz)], DARK),
                       flat("side", [(bx, 0, bz), (ax, 0, az), (ax, 40, az), (bx, 40, bz)], BEAM)]
        pieces.append(flat("end", [(x0, 38, z0), (x1, 38, z0), (x1, 38, z1), (x0, 38, z1)], "dark_inside"))
        middle = ((x0 + x1) / 2, (z0 + z1) / 2)
        clamp = bt.turn(block("clamp", (middle[0] - 2, middle[0] + 2), (8, 22), (z0 + 6, z1 - 6), BRASS), 40, "y", (middle[0], 0, middle[1]))
        pieces += [bt.move(clamp, (6, 0, 0)), bt.cylinder("bolt", 4.2, 9, (x0 + 11, 10, z0 + wall), sides=10, material=STEEL),
                   bt.turn(bt.cylinder("bolt", 4.6, 11, (middle[0] - 3, 9, middle[1] + 1), sides=10, material=STEEL), -50, "y", (middle[0] - 3, 9, middle[1] + 1))]
    return pieces


def rails():
    """The steel rails: two on each side for the channels, and over and under the left bars two for the 96-head."""
    pieces = []
    first, last = 26, DEEP - 28
    for x, towards in ((v["axis of the channels"] - v["rails of the arm from axis"], "x"), (v["axis of the channels"] + v["rails of the arm from axis"], "-x")):
        for z in v["height of the rails"]:
            beam = x - 5.5 if towards == "x" else x + 5.5
            pieces.append(block("rail", sorted((beam, x)), (first, last), (z - 4.5, z + 4.5), RAIL))
            pieces += [spot(x + (0.25 if towards == "x" else -0.25), first + 14 + 40 * k, z, 2.8, "dark_inside", 6, towards) for k in range(16)]
    for z0, z1, towards in ((122, 127.5, "z"), (0, 5.5, "-z")):
        pieces.append(block("rail", (7, 16), (first, last), (z0, z1), RAIL))
        pieces += [spot(11.5, first + 14 + 40 * k, z1 + 0.25 if towards == "z" else z0 - 0.25, 2.8, "dark_inside", 6, towards) for k in range(16)]
    return pieces


def troughs():
    """The two sheet troughs into which the flat cables of the channels roll, polished to the inside, with the blue lamps at their lower edge."""
    pieces = []
    for (x0, x1, top), inner in zip(v["troughs"], (1, -1)):
        near, far = (x1, x0) if inner == 1 else (x0, x1)            # near: the side to the channels
        pieces += [block("trough", sorted((near, near - inner * 1.5)), (FRONT, DEEP - 25), (14, top), MIRROR), block("trough", sorted((far, far + inner * 1.5)), (FRONT, DEEP - 25), (14, top), DARK),
                   block("trough", (x0, x1), (FRONT, DEEP - 25), (14, 15.5), DARK), block("lamp board", sorted((near, near + inner * 1.2)), (60, 640), (15, 25), BOARD)]
        face = near + inner * 1.25
        for k in range(8):
            y = 90 + 70 * k
            pieces.append(bt.cylinder("lamp", 3.0, 1.0, (face - inner * 0.1, y, 20), axis="x" if inner == 1 else "-x", sides=8, material=LED))
    pieces.append(block("outer sheet", (388.5, 390), (FRONT, DEEP - 60), (5, 82), DARK))
    return pieces


def spindles():
    """The two fixed screws that carry the nuts of the channels. The thread is too fine to be seen from where the page looks."""
    out, high, r = v["spindle from axis"], v["spindle height"], v["spindle diameter"] / 2
    return [part for x in (v["axis of the channels"] - out, v["axis of the channels"] + out) for part in (
        bt.cylinder("spindle", r, 640, (x, FRONT + 8, high), axis="y", sides=16, material=SPINDLE), bt.cylinder("bearing", 11, 9, (x, FRONT, high), axis="y", sides=16, material=DARK),
        bt.cylinder("bearing", 11, 10, (x, DEEP - 40, high), axis="y", sides=16, material=DARK))]


# --- front and back plate -------------------------------------------------------------------------------------------

def front_plate():
    low, high = v["cut-out low"], v["cut-out high"]
    left, right = v["cut-out"]
    outline = rounded([(39, 5, 0), (88, 5, 4), (88, low, 8), (left, low, 5), (left, high, 5), (right, high, 5), (right, low, 5), (357, low, 8), (357, 5, 4), (388, 5, 0), (400.5, 17, 0),
                       (400.5, 84, 3), (353.5, 84, 0), (353.5, 123, 0), (39, 123, 0)])
    plate = bt.extrude("front", outline, FRONT, (0, 0, 0), axis="y", edge=0.6, material=PLATE)
    holes = [bt.plate("slot", (15.5, 60, 62), (59.8, -20, 12), corner=7, edge=0, axis="y", segments=4), bt.plate("slot", (15.5, 60, 62), (371, -20, 12), corner=7, edge=0, axis="y", segments=4)]
    for x0, x1, z0, z1 in v["beams"]:
        if x0 > 39:                                                 # the inner bars go through the plate
            holes.append(block("hole", (x0, x1), (-5, 60), (z0, z1 + 5), DARK))
    for hole in holes:
        bt.cut(plate, hole, inside=DARK)
    for x in (82, 334):                                             # two shallow pockets
        bt.cut(plate, bt.plate("pocket", (27, 20, 25), (x, -12, 52), corner=6, edge=0, axis="y", segments=3), inside=PLATE)
    pieces = [plate, block("side piece", (0, 40), (2, FRONT), (43.5, 84), PLATE)]
    frame = bt.plate("handle", (36, 4, 81), (49.5, -4, 2), corner=3, edge=0.5, axis="y", segments=2, material=PLATE)
    pieces.append(bt.cut(frame, bt.plate("slot", (15.5, 60, 62), (59.8, -20, 12), corner=7, edge=0, axis="y", segments=4), inside=PLATE))
    for x, z in ((54, 78.5), (80.5, 78.5), (54, 6.8), (80.5, 6.8)):
        pieces += screw(x, -4, z, 3.6)
    for x in v["brass washers"]:
        pieces += [bt.cylinder("washer", 9.6, 4, (x, 0, 63), axis="-y", edge=0.5, sides=24, material=BRASS), *screw(x, -4, 63, 4.6)]
    pieces += [spot(x, -0.3, z, 4, "dark_inside", 12) for x, z in ((144.5, 113), (144.5, 93), (303, 113), (303, 93), (16, 70), (16, 57))]
    pieces += [flat("sign", [(cx - w / 2, y, 58 + d), (cx + w / 2, y, 58 + d), (cx, y, 58 + d + w * 0.866)], colour)
               for cx in (329,) for w, d, y, colour in ((11, 0, -0.4, "print_black"), (9, 0.6, -0.8, WARN))]
    pieces.append(flat("mark", [(328.4, -1.2, 60.4), (329.6, -1.2, 60.4), (329.9, -1.2, 64.2), (328.1, -1.2, 64.2)], "print_black"))
    return pieces


def back():
    """The plate at the back, and what runs on the rail behind the deck. Nobody sees much of it."""
    return [block("back plate", (1.5, 399.5), (DEEP - 25, DEEP), (5, 84), BEAM), block("back plate", (39, 353.5), (DEEP - 25, DEEP), (84, 123), BEAM),
            block("back wall", (46.5, 399.5), (675, DEEP), (-217, 5), BEAM), block("runner", (43.2, 109.7), (668, DEEP), (-239, -217), DARK), block("runner", (336.2, 402.7), (668, DEEP), (-239, -217), DARK)]


# --- the 96-head ----------------------------------------------------------------------------------------------------

def head():
    """White housing with its dark window, dark base, 96 barrels and stop discs. Between the outer rows nobody can look."""
    high = v["head top"]
    shell = bt.box("shell", (160, 122, high - 66), (0, -1, 66), radius=13, segments=4, material=SHELL)
    window = [(22, 120), (30, 108), (56, 108), (56, 296), (30, 296), (22, 284)]
    pieces = [shell, bt.extrude("window", window, 1.5, (0, -2.2, 0), axis="y", material=DARK),
              block("base", (-3, 163), (-4, 124), (36, 66), BASE, 1.0), block("lip", (4, 156), (2, 118), (28, 36), BASE)]
    x0, y0 = v["head first shaft"]
    frame = [(x0 - 12, y0 - 9 * 7 - 12), (x0 + 99 + 12, y0 + 12)]
    (l, f), (r, b) = frame
    pieces += [block("frame", (l, r), (f, f + 5), (4, 11), BASE), block("frame", (l, r), (b - 5, b), (4, 11), BASE), block("frame", (l, l + 5), (f, b), (4, 11), BASE), block("frame", (r - 5, r), (f, b), (4, 11), BASE),
               flat("shade", [(l + 5, f + 5, 9), (l + 5, b - 5, 9), (r - 5, b - 5, 9), (r - 5, f + 5, 9)], "dark_inside")]
    pieces += [bt.cylinder("post", 2, 22, (x, y, 8), sides=8, material=STEEL) for x in (l + 5, r - 5) for y in (f + 2.5, b - 2.5)]
    for i in range(12):
        for k in range(8):
            x, y = x0 + 9 * i, y0 - 9 * k
            outer = i in (0, 11) or k in (0, 7)
            if outer:
                pieces.append(bt.cylinder("barrel", 3.7, 18, (x, y, 11), sides=8, material=BARREL))
                pieces.append(bt.revolve("disc", [(0, -8), (2.6, -8), (2.95, -7.3), (2.95, -5), (3.45, -4.9), (3.45, -2.6), (3.0, -2.5), (3.0, 9), (0, 9)], (x, y, 0), sides=8, material=STEEL))
            else:
                pieces.append(bt.cylinder("disc", 3.2, 17, (x, y, -8), sides=6, material=STEEL))
    # what holds it on the bars of the arm
    pieces += [block("back sheet", (160, 172), (14, 106), (10, high - 40), DARK), block("runner", (172, 175), (24, 96), (-8, 118), DARK)]
    return pieces


def told(name, things, file, origin=(0, 0, 0)):
    print(name, sorted(((bt.triangles(*[t for t in things if t.name.split(".")[0] == kind]), kind) for kind in {t.name.split(".")[0] for t in things}), reverse=True)[:8])
    return export(name, things, HERE / file, origin=origin)


arm = told("arm", beams() + rails() + troughs() + spindles() + front_plate() + back(), "arm.glb")
head96 = told("head96", head(), "head96.glb")

bt.measure(HERE)                            # do the numbers of spec.json fit the finished files? See "probes" there

if "--render" in bt.arguments():
    out = HERE / "preview"
    whole = [arm, bt.move(bt.copy(head96), (-175.7, 300, 9.3))]
    bt.render(out / "arm_front.png", (-18, 8), whole, width=1200, height=800)
    bt.render(out / "head96.png", (-28, -12), [head96], width=700, height=900)
