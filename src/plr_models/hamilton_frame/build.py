"""Builds the frame of the STARlet, its deck and its waste block from spec.json. Start it with Blender, see ../common/README.md.

All that can be measured comes from spec.json; the numbers here are roundings, screws and what nobody sees.
"""

import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "common"))
import blender_tools as bt

SPEC = bt.load_spec(HERE)
v, PLACES = SPEC["values"], SPEC["resources"]
WIDE, DEEP, TALL = v["width"], v["depth"], v["height"]
UNDER, DECK, POST_TOP = v["under the body"], v["deck surface"], v["height"] - v["roof bar"][1]


def colours():
    """Read off the photos. Steel and aluminium mirror the room, so they need little colour of their own."""
    bt.paint("satin_silver", (0.42, 0.43, 0.435), metallic=0.45, roughness=0.42)
    bt.paint("roof_silver", (0.58, 0.58, 0.57), metallic=0.3, roughness=0.4)
    bt.paint("steel_sheet", (0.43, 0.435, 0.44), metallic=0.95, roughness=0.29)
    bt.paint("polished_edge", (0.74, 0.75, 0.76), metallic=1.0, roughness=0.16)
    bt.paint("black_paint", (0.018, 0.019, 0.021), roughness=0.5, shine=0.6)
    bt.paint("duct_paint", (0.032, 0.036, 0.042), roughness=0.42, shine=0.7)
    bt.paint("rubber_black", (0.012, 0.012, 0.013), roughness=0.6, shine=0.5)
    bt.paint("bronze", (0.27, 0.20, 0.122), metallic=0.5, roughness=0.42)
    bt.paint("bronze_inside", (0.14, 0.095, 0.05), metallic=0.3, roughness=0.6)
    bt.paint("milled", (0.66, 0.67, 0.69), metallic=0.8, roughness=0.34)
    bt.paint("maker_blue", (0.030, 0.105, 0.33), roughness=0.4, shine=0.7)
    bt.paint("header_white", (0.62, 0.64, 0.65), roughness=0.5)
    bt.paint("letter_silver", (0.74, 0.75, 0.76), metallic=0.4, roughness=0.3)
    bt.paint("letter_blue", (0.035, 0.09, 0.22), roughness=0.5)
    bt.paint("clear", (0.45, 0.50, 0.54), roughness=0.04, opacity=0.16)            # slightly grey, and it mirrors
    bt.paint("smoked", (0.10, 0.115, 0.13), roughness=0.05, opacity=0.40)
    bt.paint("smoked_case", (0.055, 0.065, 0.08), roughness=0.05, opacity=0.46)      # the case at the left is darker, see source K
    bt.paint("belt_plate", (0.045, 0.047, 0.05), metallic=0.4, roughness=0.42, shine=0.8)
    bt.paint("belt_sheet", (0.13, 0.135, 0.14), metallic=0.85, roughness=0.38)
    bt.paint("pin_black", (0.09, 0.09, 0.095), metallic=0.6, roughness=0.22)
    bt.paint("spring_steel", (0.35, 0.35, 0.36), metallic=0.95, roughness=0.3)
    bt.paint("bag", (0.78, 0.81, 0.84), roughness=0.25, opacity=0.42)
    bt.paint("label", (0.72, 0.72, 0.70), roughness=0.6)
    bt.paint("switch_green", (0.03, 0.50, 0.12), roughness=0.3, glow=0.6)
    bt.paint("scanner_red", (0.52, 0.022, 0.018), roughness=0.38, shine=0.8)
    bt.paint("laser_label", (0.78, 0.55, 0.02), roughness=0.5)
    bt.paint("warning", (0.80, 0.50, 0.01), roughness=0.5)


def box(name, x0, y0, z0, x1, y1, z1, material, **more):
    return bt.box(name, (x1 - x0, y1 - y0, z1 - z0), (x0, y0, z0), material=material, **more)


def ring_bar(wide, deep, z, height, bar, radius, material):
    """The bar around the roof: flat inside and below, round outside."""
    pieces = [(0.0, 0.0), (0.0, 0.18), (0.06, 0.5), (0.25, 0.79), (0.55, 0.95), (0.85, 1.0)]         # inwards and upwards, of `bar` and of `height`
    import bmesh
    import bpy
    mesh = bpy.data.meshes.new("ring")
    b = bmesh.new()

    def loop(inset, level):
        r = max(radius - inset, 3.0)
        points = []
        for cx, cy, first in ((inset + r, inset + r, 180), (wide - inset - r, inset + r, 270), (wide - inset - r, deep - inset - r, 0), (inset + r, deep - inset - r, 90)):
            for k in range(6):
                a = math.radians(first + 18 * k)
                points.append(b.verts.new((cx + r * math.cos(a), cy + r * math.sin(a), z + level)))
        return points

    loops = [loop(a * bar, c * height) for a, c in pieces] + [loop(bar, height), loop(bar, 0)]
    for one, other in zip(loops, loops[1:] + loops[:1]):
        for i in range(len(one)):
            j = (i + 1) % len(one)
            b.faces.new((one[i], one[j], other[j], other[i]))
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    b.to_mesh(mesh)
    b.free()
    thing = bpy.data.objects.new("ring", mesh)
    bpy.context.scene.collection.objects.link(thing)
    return bt.set_material(thing, material)


def screw(x, y, z, normal="-y", radius=4.0):
    return bt.screw((x, y, z), normal, radius=radius, head=1.8, material="polished_edge")


def slide_block(x, y, z):
    """Black, like a small boat upside down: pointed at both ends, as on the photos."""
    wide, long, high = v["slide block"]
    import bpy
    import bmesh
    mesh = bpy.data.meshes.new("slide")
    b = bmesh.new()
    rows = [(0.0, 0.16, 0.12), (0.14, 0.62, 0.62), (0.36, 1.0, 1.0), (0.64, 1.0, 1.0), (0.86, 0.62, 0.62), (1.0, 0.16, 0.12)]      # along, width, height
    lines = []
    for along, w, h in rows:
        half, top = wide / 2 * w, high * h
        lines.append([b.verts.new((x + dx, y + along * long, z + dz)) for dx, dz in ((-half, 0), (-half * 0.92, top * 0.55), (-half * 0.4, top), (half * 0.4, top), (half * 0.92, top * 0.55), (half, 0))])
    for one, other in zip(lines, lines[1:]):
        for i in range(5):
            b.faces.new((one[i], other[i], other[i + 1], one[i + 1]))
    b.faces.new(lines[0])
    b.faces.new(lines[-1][::-1])
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    b.to_mesh(mesh)
    b.free()
    thing = bpy.data.objects.new("slide", mesh)
    bpy.context.scene.collection.objects.link(thing)
    return bt.set_material(thing, "rubber_black")


# ------------------------------------------------------------------------------------------------ the housing
def housing():
    out = [bt.move(ring_bar(WIDE, DEEP, 0, v["roof bar"][1], v["roof bar"][0], 45, "roof_silver"), (0, 0, POST_TOP))]
    line = v["post outline"]
    for mirrored in (False, True):
        side = (lambda x: WIDE - x) if mirrored else (lambda x: x)
        post = bt.extrude("post", [(side(x), y) for x, y in line], POST_TOP - UNDER, (0, 0, UNDER), material="satin_silver")
        inner = v["post inner"]
        x0, x1 = sorted((side(3.0), side(inner[0])))
        out += [post, box("post inner", x0, 14, UNDER, x1, inner[1], POST_TOP, "satin_silver")]
        out += [screw(side(78), 7, z) for z in (120, 215, 380, 470)]
        # the arm drives past here into the housing at the left, so at that side the post is only what lies behind the arm
        x0, x1 = sorted((side(0.0), side(33.0)))
        deep = v["behind the arm"] if not mirrored else 739.8
        out.append(box("back post", x0, deep, UNDER, x1, DEEP, POST_TOP, "satin_silver", radius=3, edges="z"))
    # what one sees through: behind, at the right, and over the hinge. The left side is open to the housing beside it
    y0, y1 = v["back sheet"]
    out.append(box("back sheet", 33, y0, 180, WIDE - 33, y1, POST_TOP, "clear"))
    x0, x1, a, b, z0, z1 = v["side sheet"]
    out.append(box("side sheet", x0, a, z0, x1, b, z1, "clear"))
    for x in v["back uprights"]:
        out.append(box("upright", x - 13, v["behind the arm"], 180, x + 13, y0 - 0.5, POST_TOP, "satin_silver", radius=1.5, edges="z"))
        out += [screw(x, v["behind the arm"] + 0.6, z, radius=3) for z in range(300, 860, 110)]
    # header
    x0, x1, z0, z1 = v["header"]
    out.append(box("header", x0, 0.4, z0, x1, 4, z1, "header_white"))
    begin, end, left, right = v["header wave"]
    w, h = x1 - x0, z1 - z0
    wave = [(x0, z1), (x0, z1 - left * h), (x0 + begin * w, z1 - left * h)]
    wave += [(x0 + (begin + (end - begin) * t) * w, z1 - (left + (right - left) * (3 * t * t - 2 * t ** 3)) * h) for t in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)]
    wave += [(x0 + end * w, z1 - right * h), (x1, z1 - right * h), (x1, z1)]
    out.append(bt.extrude("wave", wave, 0.5, (0, 0, 0), axis="y", material="maker_blue"))
    out.append(bt.text("HAMILTON", 33, (x1 - 20, 0, z1 - 0.42 * h), align="right", bold=1.6, material="letter_silver", thick=0.6, detail=3))
    out.append(bt.text("MICROLAB STAR", 20, (x0 + 32, 0.4, z0 + 0.37 * h), align="left", material="letter_blue", thick=0.5, detail=3))
    out.append(bt.text("LET", 10, (x0 + 252, 0.4, z0 + 0.33 * h), align="left", material="letter_blue", thick=0.5, detail=1))
    out += [screw(x, 0, z1 - 14, radius=5) for x in (x0 + 12, (x0 + x1) / 2, x1 - 12)]
    out.append(box("upper window", x0, 0.5, v["hinge"] + 10, x1, 5, z0, "clear"))
    # the switch on the left post
    x, z = v["switch"]
    out += [bt.box("switch frame", (28, 6, 28), (x - 14, -0.5, z - 14), radius=2, material="black_paint"), box("switch", x - 8, -2, z - 7, x + 8, 1, z + 7, "switch_green")]
    return out


def window():
    """The lower half of the front window, built shut and then folded up about its hinge."""
    x0, x1 = v["header"][0], v["header"][1]
    hinge, low, rail, bar = v["hinge"], v["window lower edge"], v["window rail"], v["hinge bar"]
    high, deep = v["handle"]
    out = [box("pane", x0 + rail - 4, 0, low + 10, x1 - rail + 4, 4, hinge - 12, "smoked")]
    out += [box("rail", a, -2, low + 6, a + rail, 10, hinge - 4, "black_paint", radius=2) for a in (x0, x1 - rail)]
    out.append(box("top rail", x0, -3, hinge - bar - 4, x1, 9, hinge - 4, "black_paint", radius=2))
    grip = [(0, 0), (9, 0), (11, 6), (10, high), (-3, high), (-deep * 0.45, high - 8), (-deep + 10, 9), (-deep + 9, 2)]
    out.append(bt.extrude("handle", [(y, low + z) for y, z in grip], x1 - x0 + 8, (x0 - 4, 0, 0), axis="x", edge=1.0, material="black_paint"))
    # what one sees of the handle from below when it is open: a lighter strip, with its screws
    out.append(box("strip", x0 + 90, 9.5, low + 12, x1 - 90, 11.6, low + 25, "mid_grey"))
    out += [screw(x, 10.5, low + 19, "y", radius=3) for x in (x0 + 24, x0 + 60, x1 - 60, x1 - 24)]
    first, pitch = v["first slide block"], v["track pitch"]
    for k in range(v["slide blocks"]):
        out.append(box("tick", first + pitch * k - 0.5, -deep * 0.45 - 3.6, low + 9, first + pitch * k + 0.5, -deep * 0.45 + 2, low + 21, "print_white"))
    for x in (x0 + 66, x1 - 66):
        out.append(bt.extrude("sign", [(x - 19, low + 48), (x + 19, low + 48), (x, low + 81)], 0.6, (0, -0.8, 0), axis="y", material="warning"))
        out.append(bt.text("!", 18, (x, -0.8, low + 60), bold=0.8, detail=1))
    out += [box("lock", x0 + rail + 14, 4, low + 38, x0 + rail + 46, 20, low + 64, "dark_metal", radius=2)]
    # three hinges: two plates, each with two bolts, the lower one goes with the window
    for x in v["hinges"]:
        out.append(bt.box("hinge", (54, 9, 30), (x - 27, 8.5, hinge - bar - 14), radius=2.5, material="black_paint"))
        out += [bt.cylinder("bolt", 5.5, 6, (x + side, 17, hinge - bar + 1), "y", edge=1, sides=16, material="polished_edge") for side in (-15, 15)]
    turned = [bt.turn(thing, -v["window angle"], "x", (0, 0, hinge)) for thing in out]
    # what stays on the post: the hinge bar with its two ends, the other half of the hinges, and the gas springs
    turned += [box("hinge bar", x0, 3, hinge - 4, x1, 10, hinge + bar - 6, "black_paint", radius=2), bt.cylinder("axis", 5.5, x1 - x0, (x0, 0, hinge), "x", sides=12, material="black_paint")]
    for x in v["hinges"]:
        turned.append(bt.box("hinge", (54, 7, 26), (x - 27, -3.5, hinge + 1), radius=2.5, material="black_paint"))
        turned += [bt.cylinder("bolt", 5.5, 5, (x + side, -3, hinge + 14), "-y", edge=1, sides=16, material="polished_edge") for side in (-15, 15)]
    for x in (x0 - 2, x1 - 16):
        turned.append(box("hinge plate", x, -4, hinge - 48, x + 18, 5, hinge + 14, "black_paint", radius=2))
    a = math.radians(v["window angle"])
    along = v["gas spring head"]
    head = (-math.sin(a) * along, hinge - math.cos(a) * along)
    tube, rod = v["gas spring"]
    x, y, z = v["gas spring foot"]
    for at in (x, WIDE - x):
        foot, top = (at, y - 26, z), (at, head[0], head[1])
        part = lambda t: tuple(p + (q - p) * t for p, q in zip(foot, top))
        turned += [bt.pipe("rod", [foot, part(0.52)], rod / 2, sides=8, material="polished_edge"), bt.pipe("tube", [part(0.48), part(0.985)], tube / 2, sides=16, material="black_paint")]
        turned += [bt.cylinder("ball", 6, 26, (at, foot[1] - 4, z), "y", sides=12, material="polished_edge"), bt.cylinder("ball", 5, 12, (at - 6, *top[1:]), "x", sides=12, material="polished_edge")]
    return turned


# ------------------------------------------------------------------------------------------------ the deck
def deck():
    left, right = v["deck sides"]
    front, back = v["deck front"], v["duct back"]
    bx0, by0, bx1, by1 = v["bag opening"]
    low = DECK - v["deck sheet"]
    out = [box("deck", left, front + 3, low, bx0, back, DECK, "steel_sheet"), box("deck", bx0, front + 3, low, right, by0, DECK, "steel_sheet"),
           box("deck", bx0, by1, low, right, back, DECK, "steel_sheet"), box("deck", bx1, by0, low, right, by1, DECK, "steel_sheet")]
    out.append(bt.cylinder("front edge", 4.2, right - left, (left, front + 3.6, DECK - 4.2), "x", sides=16, material="polished_edge"))
    # the body below it, with the hole for the bag
    y0, y1, top = v["front box"]
    out += [box("body", 3, front, UNDER, bx0 - 16, 779.8, low - 0.1, "black_paint"), box("body", bx1, front, UNDER, WIDE - 1, 779.8, low - 0.1, "black_paint"),
            box("body", bx0 - 16, front, UNDER, bx1, by0, low - 0.1, "black_paint"), box("body", bx0 - 16, by1, UNDER, bx1, 779.8, low - 0.1, "black_paint"),
            box("front box", 13, y0, UNDER, WIDE - 9, y1 + 0.1, top, "black_paint")]
    out.append(box("bottom", bx0 - 17, by0 - 1, UNDER, bx1 + 1, by1 + 1, UNDER + 2, "mid_grey"))        # under the bag
    for x, y in v["feet"]:
        out += [bt.cylinder("foot", v["foot radius"], 15, (x, y, 0), edge=2, sides=24, material="rubber"), bt.cylinder("stem", 10.5, 29, (x, y, 14.5), sides=16, material="brushed_steel")]
    # duct at the back, with its niche, and the strip that the carriers stop at
    f, z1 = v["duct front"], v["duct top"]
    nx0, nx1, ny, nz = v["duct niche"]
    out += [bt.box("duct", (right - left, back - ny, z1 - DECK), (left, ny, DECK), material="duct_paint"),
            box("duct upper", left, f, nz, right, ny + 1, z1, "duct_paint", radius=1.5, edges="x"), box("duct left", left, f, DECK, nx0, ny + 1, nz + 1, "duct_paint"), box("duct right", nx1, f, DECK, right, ny + 1, nz + 1, "duct_paint")]
    out.append(box("duct edge", left, f - 0.6, z1 - 1.8, right, f + 1.2, z1 + 0.25, "polished_edge"))
    out += [screw(x, f, 251, radius=2.6) for x in range(60, 1100, 130)]
    sx0, sx1, sy, sz = v["stop strip"]
    out.append(box("stop strip", sx0, sy + 3, DECK, sx1, ny + 0.5, sz, "rubber_black"))
    c0, c1, cz = v["cable tray"]
    out.append(box("cable tray", left, c0, low - 0.2, right, c1, cz, "black_paint"))
    first, pitch = v["first slide block"], v["track pitch"]
    for k in range(v["slide blocks"]):
        for y in v["slide block rows"]:
            if first + k * pitch < v["block sides"][0] - 3 or not v["block outline"][0][0] - 5 < y < v["block outline"][1][0]:
                out.append(slide_block(first + k * pitch, y, DECK - 0.1))
    return out


# ------------------------------------------------------------------------------------------------ the waste block and what belongs to it
def waste_block():
    x0, x1 = v["block sides"]
    thick, lip = v["block lip"]
    step_x, step_z = v["block step"]
    outline = v["block outline"]
    hopper = (outline[7][0], outline[6][0])                             # y from, to
    body = bt.extrude("block", outline, x1 - x0, (x0, 0, 0), axis="x", edge=1.2, material="bronze")
    away = [box("step", step_x, hopper[0], step_z, x1 + 5, hopper[1], 320, "bronze")]
    y0, y1, z0, z1 = v["block pocket"]
    away.append(bt.plate("pocket", (22, y1 - y0, z1 - z0), (x0 + 12, y0, z0), corner=10, edge=0, axis="x", segments=4, material="bronze_inside"))
    for y, z in v["block bores"]:
        away.append(bt.cylinder("bore", v["bore radius"], 40, (x0 + 8, y, z), "x", sides=24, material="bronze_inside"))
        away.append(bt.plate("top hole", (16, 13, 24), (x0 + 5, y - 6.5, outline[9][1] - 20), corner=4, edge=0, axis="z", segments=4, material="bronze_inside"))
    ny0, ny1, shelf = v["needle holes"]
    top = outline[2][1]
    away.append(box("needle shelf", x0 + 6.5, ny0, shelf, x0 + 18, ny1, top + 5, "bronze_inside"))
    away += [bt.cylinder("needle hole", 3.7, 80, (x0 + 11.5, 563.3 + 9 * k, shelf - 70), sides=12, material="bronze_inside") for k in range(8)]
    for thing in away:
        body = bt.cut(body, thing)
    out = [body, box("lip", x0, hopper[0] - 1, 267, x0 + thick, hopper[1] + 1, lip, "bronze")]
    h0, h1 = v["hopper sheet"]                                          # bent steel: over the lip, and down to the bag
    sheet = [(x0 - 1.2, 288), (x0 - 1.2, lip + 1), (x0 + thick + 1.2, lip + 1), (x0 + thick + 1.2, 269.2), (912.8, 269.2), (928.8, 236.9), (927.6, 236.4), (912, 268), (x0 + thick, 268), (x0 + thick, lip), (x0, lip), (x0, 288)]
    out.append(bt.extrude("hopper", sheet, h1 - h0, (0, h0, 0), axis="y", material="steel_sheet"))
    out += [bt.screw((x0, y, z), "-x", radius=3.2, head=1.0, material="brushed_steel") for y, z in ((228, 200), (228, 240), (640, 200), (640, 240))]
    front = outline[0][0]                                               # the sign is on the narrow end that looks to the front
    out.append(bt.extrude("sign", [(-10, 226), (10, 226), (0, 243.5)], 0.4, ((x0 + x1) / 2, front - 0.4, 0), axis="y", material="warning"))
    out.append(bt.text("!", 9.5, ((x0 + x1) / 2, front - 0.4, 232.5), bold=0.4, thick=0.2, detail=1))
    # the ring that holds the bag, and the bag
    rx0, rx1, ry0, ry1, rz0, rz1 = v["bag ring"]
    out += [box("ring", rx0, ry0, rz0, rx1, ry0 + 2, rz1, "steel_sheet"), box("ring", rx0, ry1 - 2, rz0, rx1, ry1, rz1, "steel_sheet"), box("ring", rx1 - 2, ry0, rz0, rx1, ry1, rz1, "steel_sheet")]
    out.append(bag(rx0 + 5, rx1 + 1.5, ry0 - 1.5, ry1 + 1.5, rz1 + 1.5, v["bag"]))
    return out


def bag(x0, x1, y0, y1, top, low):
    """A clear plastic bag: folded over the ring, wide in the middle, with creases."""
    import bpy
    import bmesh
    mesh = bpy.data.meshes.new("bag")
    b = bmesh.new()
    cx, cy, a, c = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    loops, count = [], 40
    inside = [(low + over, part, 0.012 + 0.028 * (1 - over / 181)) for over, part in v["bag shape"]]        # waste.py lays the tips into the same shape
    for level, size, crease in [(top - 26, 1.012, 0.002), (top, 1.006, 0.0), (top, 0.985, 0.0), *inside[-2::-1]]:
        loop = []
        for k in range(count):
            t = 2 * math.pi * k / count
            p = 0.28                                    # nearly a rectangle
            x, y = math.copysign(abs(math.cos(t)) ** p, math.cos(t)), math.copysign(abs(math.sin(t)) ** p, math.sin(t))
            s = size * (1 + crease * math.sin(k * 2.4) + crease * 0.6 * math.sin(k * 5.1 + 1))
            loop.append(b.verts.new((cx + a * x * s, cy + c * y * s, level)))
        loops.append(loop)
    for one, other in zip(loops, loops[1:]):
        for i in range(count):
            b.faces.new((one[i], one[(i + 1) % count], other[(i + 1) % count], other[i]))
    b.faces.new(loops[-1])
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    b.to_mesh(mesh)
    b.free()
    thing = bpy.data.objects.new("bag", mesh)
    bpy.context.scene.collection.objects.link(thing)
    return bt.set_material(thing, "bag")


def gripper_holder():
    """In the frame of the holder. Two slots hold the grippers, two pockets make it lighter."""
    wide, long, high = v["holder"]
    upper, plate = v["holder parts"]
    low = 1.2
    body = bt.box("holder", (wide, long, upper), (0, 0, low + plate), radius=2.2, edges="z", material="milled")
    top = low + plate + upper
    away = []
    for y in (17.2 + 4.15, 43.8 - 4.15):                                # the middles of the two grippers
        away.append(bt.box("slot", (wide - 5, 9.4, 11), (2.5, y - 4.7, top - 10), radius=1.5, edges="z", material="milled"))
        away += [bt.cylinder("finger hole", 5.6, 11, (x, y, top - 9), sides=20, top_radius=7.0, material="milled") for x in (7.5, wide - 7.5)]
    away += [bt.box("pocket", (wide - 7, 6.5, 14), (3.5, y, top - 12), radius=2, edges="z", material="milled") for y in (3.2, long - 9.7)]
    for thing in away:
        body = bt.cut(body, thing)
    out = [body, bt.box("plate", (wide, long, plate - 0.3), (0, 0, low), radius=2.2, edges="z", material="bronze")]
    out.append(bt.panel("label", 21, 9, (wide / 2 - 7, 0, low + plate + 6), thick=0.4, corner=1.5, material="label"))
    out.append(bt.text("P/N 184089", 2.6, (wide / 2 - 7, -0.35, low + plate + 6), thick=0.15, detail=1))
    return out


# ------------------------------------------------------------------------------------------------ before and beside the robot
def tray():
    x0, y0, z0, x1, y1, z1 = v["tray"]
    top = bt.box("tray", (x1 - x0, y1 - y0, 2), (x0, y0, z1 - 2), material="steel_sheet")
    for x, y in v["tray slots"]:
        top = bt.cut(top, box("slot", x, y, z1 - 6, x + 17, y + 11, z1 + 4, "black_paint"))
    out = [top, box("front", x0, y0, z0, x1, y0 + 2, z1 - 1.9, "steel_sheet"), box("back", x0, y1 - 2, z0, x1, y1, z1 - 1.9, "steel_sheet"),
           box("left", x0, y0 + 2, z0, x0 + 2, y1 - 2, z1 - 1.9, "steel_sheet"), box("right", x1 - 2, y0 + 2, z0, x1, y1 - 2, z1 - 1.9, "steel_sheet")]
    out.append(bt.cylinder("front edge", 2.2, x1 - x0, (x0, y0 + 1.9, z1 - 2.1), "x", sides=12, material="polished_edge"))
    for side in (60, 700):                                              # the two consoles that carry it
        out.append(bt.extrude("console", [(y1 - 3, z0 + 4), (y1 - 3, 4), (y1 - 40, 4), (60, z0 + 4)], 4, (side, 0, 0), axis="x", material="black_paint"))
    return out + [slide_block(v["tray first block"] + k * v["track pitch"], v["tray block row"], z1 - 0.1) for k in range(v["slide blocks"])]


def loader():
    """The sled of the loader, in its own frame: a black plate on the belt, two hooks for the carriers, and the barcode scanner on its stand."""
    wide, deep, _ = v["loader"]
    y0, y1, low, top = v["loader plate"]
    out = [bt.box("plate", (wide, y1 - y0, 5), (0, y0, top - 5), radius=1.5, edges="z", material="black_paint"),
           box("skirt", 0, y1 - 2, low, wide, y1, top - 1, "black_paint"), box("skirt", 0, y0, 58, wide, y0 + 2, top - 1, "black_paint")]
    out += [screw(x, y, top, "z", radius=2.8) for x in (10, 120, 268) for y in (y0 + 8, y1 - 8)]
    hx0, hx1, hz0, hz1 = v["loader hooks"]
    for y, sign in ((0.0, 1), (deep, -1)):                              # brass, bent upwards at the outer end
        out.append(bt.extrude("hook", [(y, hz0), (y + sign * 26, hz0 + 10), (y + sign * 26, hz0 + 14), (y + sign * 8, hz0 + 12), (y + sign * 4, hz1), (y, hz1)][::sign], hx1 - hx0, (hx0, 0, 0), axis="x", material="brass"))
    out.append(bt.box("hook drive", (30, 42, 16), (62, 34, top - 1), radius=2, material="dark_metal"))
    sx0, sx1, sy0, sy1, sz0, sz1 = v["scanner"]
    stand = [(sy0 + 8, top - 1), (sy1 + 20, top - 1), (sy1 + 20, sz0 + 18), (sy1 + 12, sz1 - 14), (sy1, sz1 - 8), (sy0 + 14, sz1 - 8), (sy0 + 14, sz0), (sy0 + 8, sz0 - 6)]
    out.append(bt.extrude("stand", stand, 24, (sx1 - 2, 0, 0), axis="x", edge=2.0, material="black_paint"))
    out.append(bt.box("foot", (sx1 - sx0 + 4, sy1 - sy0 + 4, sz0 - top - 2), (sx0 - 4, sy0 + 12, top - 1), radius=2, material="black_paint"))
    head = [bt.box("scanner", (sx1 - sx0, sy1 - sy0, sz1 - sz0), (sx0, sy0, sz0), radius=3.5, material="scanner_red")]
    head.append(bt.panel("window", 33, 50, (sx0 + 21, sy0, (sz0 + sz1) / 2), thick=0.6, corner=2, material="black_paint"))
    head.append(bt.panel("laser label", 28, 38, (sx0 + 60, sy0, sz0 + 42), thick=0.5, corner=1, material="laser_label"))
    head += [box("line", sx0 + 49, sy0 - 0.8, sz0 + 28 + 5 * k, sx0 + 49 + (22 if k % 2 else 18), sy0 - 0.5, sz0 + 29.4 + 5 * k, "print_black") for k in range(6)]
    head.append(bt.panel("type label", 28, 12, (sx0 + 60, sy0, sz0 + 13), thick=0.5, corner=1, material="label"))
    head += [box("lamp", sx0 + 10, sy0 - 1.1, sz0 + z, sx0 + 15, sy0 - 0.6, sz0 + z + 2.6, colour) for z, colour in ((34, "lamp_green"), (41, "lamp_orange"))]
    head += [screw(x, sy0, z, radius=2) for x, z in ((sx1 - 7, sz0 + 7), (sx1 - 7, sz1 - 7))]
    out += [bt.turn(thing, -v["scanner tilt"], "x", (0, sy0, sz0)) for thing in head]
    out.append(bt.pipe("cable", [(sx1 - 10, sy1 - 8, sz1 - 4), (sx1 + 8, sy1 - 4, sz1 + 8), (sx1 + 33, sy1 + 4, sz1 - 12), (sx1 + 33, sy1 + 14, top + 2)], 3.2, sides=10, bend=12, material="rubber_black"))
    return out


def left_housing():
    wide, deep, tall = v["housing"]
    bar = v["housing bar"]
    out = []
    for z in (0, tall - bar):
        ring = ring_bar(2 * wide, deep, 0, bar, bar, 42, "roof_silver")
        ring = bt.cut(ring, box("half", wide, -5, -5, 2 * wide + 5, deep + 5, bar + 5, "roof_silver"))
        out.append(bt.move(ring, (0, 0, z)) if z else bt.move(bt.scale(ring, (1, 1, -1), (0, 0, bar / 2)), (0, 0, 0)))
    for y in (0, deep - bar):
        out.append(box("post", 0, y, bar - 1, bar, y + bar, tall - bar + 1, "satin_silver", radius=9, edges="z"))
    out += [box("side", 6, bar, bar, 10, deep - bar, tall - bar, "smoked_case"), box("front", bar, 6, bar, wide, 10, tall - bar, "smoked_case"), box("back", bar, deep - 10, bar, wide, deep - 6, tall - bar, "smoked_case"),
            box("roof", bar, bar, tall - 12, wide, deep - bar, tall - 8, "smoked_case")]
    return out


def belt():
    """The belt of the loader, in the frame of the deck: dark plates, black pins that lead the carriers, a spring beside each, bright screws."""
    x0, x1, y0, y1, top = v["belt"]
    first, a, b, radius = v["belt pins"]
    out = [box("belt front", x0, y0, top - 4, x1, -6, top, "belt_plate", radius=0.8), box("belt", x0, -5.6, top - 4, x1, y1, top - 0.4, "belt_sheet")]
    seam = first + 22.5 * 4.5
    out += [box("seam", seam + 22.5 * 5 * k - 0.4, y0 + 0.6, top - 1, seam + 22.5 * 5 * k + 0.4, -6.4, top + 0.12, "dark_inside") for k in range(6)]
    for k in range(v["slide blocks"]):
        x = first + 22.5 * k
        profile = [(0, 0), (radius * 0.55, 0.7), (radius * 0.9, 2.2), (radius, 4.5), (radius, b - a - 4.5), (radius * 0.9, b - a - 2.2), (radius * 0.55, b - a - 0.7), (0, b - a)]
        out.append(bt.revolve("pin", profile, (x, a, top + 3.6), "y", sides=12, material="pin_black"))
        out.append(box("foot", x - 1.6, a + 5, top - 0.5, x + 1.6, b - 5, top + 2, "pin_black"))
        if k < v["slide blocks"] - 1:
            out.append(bt.extrude("spring", [(a + 8, top), (a + 16, top + 3.6), (a + 20, top + 1.6), (a + 24, top + 3.2), (a + 23.4, top + 3.8), (a + 20, top + 2.4), (a + 16, top + 4.4), (a + 7.4, top + 0.7)], 5, (x + 8, 0, 0), axis="x", material="spring_steel"))
            if k % 2:
                out.append(bt.cylinder("screw", 2.9, 0.5, (x + 10.5, a + 1.5, top - 0.2), "z", sides=12, material="polished_edge"))
    out += [screw(x, y, top - 0.3, "z", radius=3) for x in (x0 + 14, 40, 830, 990) for y in (30, 70)]
    return out


def finished(name, things, origin=(0, 0, 0)):
    shown = bt.export(name, things, HERE / f"{name}.glb", origin)
    return shown


bt.start()
colours()
whole = finished("frame", housing() + window() + deck())
block = finished("waste_block", waste_block(), PLACES["waste_block"])
holder = finished("gripper_holder", gripper_holder())
loading = finished("tray", tray())
beside = finished("left_housing", left_housing())
sled = finished("loader", loader())
band = finished("belt", belt())
bt.measure(HERE)

if "--render" in bt.arguments():
    for thing, place in ((holder, "core_grippers"), (loading, "autoload_loading_tray"), (beside, "left_extension_housing"), (sled, "autoload_sled"), (band, "deck")):
        bt.move(thing, PLACES[place])
    everything = [whole, block, holder, loading, beside, sled, band]
    bt.render(HERE / "preview" / "front.png", (-22, 14), everything, lens=60, width=1100, height=850)
    bt.render(HERE / "preview" / "back.png", (150, 20), everything, lens=60)
    bt.render(HERE / "preview" / "waste_block.png", (-60, 32), [block, holder], lens=60)
    bt.render(HERE / "preview" / "deck.png", (-14, 30), [whole, block, holder, loading, sled, band], around=[(120, -200, 80), (1100, 700, 320)], lens=60)
