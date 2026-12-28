"""Makes all GLB files of the parts on the OT-2's deck. Runs in Blender:

    blender --background --factory-startup --python-exit-code 1 --python src/plr_models/gel_parts/build.py -- [--render] [--only rack_holder,tip]

Sizes are in spec.json, the engraved numbers in engraving.json; both come from the owner's own 3D files. The shapes are drawn again here and not
copied, because those files have 37 000 triangles for a rack. Every part is drawn in its own frame: origin left, front, bottom.
"""

import json
import math
import pathlib
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "common"))
import blender_tools as bt  # noqa: E402

V = bt.load_spec(HERE)["values"]
ENGRAVED = json.loads((HERE / "engraving.json").read_text(encoding="utf-8"))
PLASTIC = {"pink": "#f5547c", "green": "#078448"}       # both seen in the owner's timelapse, colours corrected by its white label
MADE = {}
BANDS = (0.80, 0.72, 0.56, 0.38, 0.22, 0.09)      # how dark the gel is beside a row of wells, from the wells to the right


def colours():
    for name, code in PLASTIC.items():
        bt.paint(name, bt.from_hex(code), roughness=0.55, shine=0.6)
        bt.paint(f"{name}_deep", [c * 0.42 for c in bt.from_hex(code)], roughness=0.8, shine=0.2)     # the floor of an engraving, a hole
    bt.paint("turquoise", bt.from_hex("#0e93b8"), roughness=0.35, shine=0.8)
    bt.paint("turquoise_floor", bt.from_hex("#0b7aa3"), roughness=0.5, shine=0.3)
    bt.paint("clear_plastic", (0.62, 0.64, 0.64), roughness=0.25, opacity=0.27)
    bt.paint("clear_edge", (0.60, 0.62, 0.61), roughness=0.3, opacity=0.42)
    bt.paint("tray_plastic", (0.72, 0.82, 0.84), roughness=0.08, opacity=0.16)
    bt.paint("tray_edge", (0.02, 0.17, 0.20), roughness=0.15, opacity=0.60)
    # The gel is clear in truth. Several clear things one behind the other are sorted wrongly by the viewer, so it has the colour that one sees:
    # the blue stand through 6 mm of gel. The bands beside the wells are darker, step by step.
    seen, dark = bt.from_hex("#3f8299"), bt.from_hex("#0b4a96")
    bt.paint("agarose", seen, roughness=0.18, shine=0.7)
    for step, part in enumerate(BANDS):
        bt.paint(f"agarose_{step}", [g + (d - g) * part for g, d in zip(seen, dark)], roughness=0.25, shine=0.4)
    bt.paint("agarose_slit", bt.from_hex("#5aa9c0"), roughness=0.5, shine=0.2)
    bt.paint("tip_plastic", (0.62, 0.64, 0.65), roughness=0.3, opacity=0.55)
    bt.paint("filter", (0.78, 0.78, 0.76), roughness=0.9)
    bt.paint("rack_black", (0.010, 0.010, 0.011), roughness=0.42, shine=0.35)
    bt.paint("hole_black", (0.002, 0.002, 0.002), roughness=0.9, shine=0.0)
    bt.paint("bin_black", (0.008, 0.008, 0.009), roughness=0.30, shine=0.5)


def save(name, things, origin=(0, 0, 0)):
    MADE[name] = bt.export(name, things, HERE / f"{name}.glb", origin)


def two_colours(name, make):
    for colour in PLASTIC:
        save(f"{name}_{colour}", make(colour))


# ------------------------------------------------------------------------------------------------ printed parts
def rounded(name, size, at, r, colour):
    return bt.box(name, size, at, radius=r, segments=2, material=colour)


def rack_holder(colour):
    x, y, z = V["rack holder size"]
    floor, deep, wide = V["rack holder floor"], V["rack holder block"][1], V["rack holder block"][0]
    base = bt.box("base", (x, y, floor), radius=0.5, material=colour)
    blocks = []
    middles = [k * V["racks apart"] for k in range(5)]
    for middle in middles:
        low, high = max(0, middle - wide / 2), min(x, middle + wide / 2)
        for front in (0, y - deep):
            blocks.append(bt.box("block", (high - low, deep, z - 0.4), (low, front, 0.4), radius=0.4, segments=1, material=colour))
    return [base, *blocks]


def rack_body(size, colour, slope):
    """The block with its four notches; `slope` cuts the side with the numbers."""
    x, y, _ = size
    z = V["rack size"][2]
    top = x - (z - V["rack slope"][2]) / V["rack slope"][1] if slope else x
    outline = [(0, 0), (x, 0), (x, V["rack slope"][2]), (top, z), (0, z)] if slope else [(0, 0), (x, 0), (x, z), (0, z)]
    body = bt.extrude("body", outline, y, axis="y", material=colour)
    side, high = V["rack notch"]
    notches = [bt.box("notch", (side + 1, side + 1, high + 1), (a, b, -1)) for a in (-1, x - side) for b in (-1, y - side)]
    bt.cut(body, bt.join("notches", notches), inside=colour)
    return bt.soften(body, 0.5, 2, 30)


def hole(x, y, colour, radius, floor, top, rim=0.5, sides=16):
    """A round hole with a soft rim, and a darker floor."""
    return bt.revolve("hole", [(0, floor), (radius, floor), (radius, top - rim), (radius + rim * 0.3, top - rim * 0.3), (radius + rim, top),
                               (radius + rim, top + 1), (0, top + 1)], (x, y, 0), sides=sides, material=colour)


def letters(name, depth, place, colour):
    """Prisms in the outline of the engraved letters. `place` puts (a, b, height above the surface) into the part."""
    pieces = []
    for number, (outline, *inner) in enumerate(ENGRAVED[name]):
        curve = bpy.data.curves.new("letter", "CURVE")
        curve.dimensions, curve.fill_mode, curve.extrude = "2D", "BOTH", (depth + 0.6) / 2
        for ring in (outline, *inner):
            line = curve.splines.new("POLY")
            line.points.add(len(ring) - 1)
            for point, (a, b) in zip(line.points, ring):
                point.co = (a, b, 0, 1)
            line.use_cyclic_u = True
        piece = bt._from_curve("letter", curve, colour)
        for vertex in piece.data.vertices:
            a, b, h = vertex.co
            vertex.co = place(a, b, h + (0.6 - depth) / 2)
        clean = bmesh.new()
        clean.from_mesh(piece.data)
        bmesh.ops.remove_doubles(clean, verts=clean.verts, dist=1e-3)
        bmesh.ops.recalc_face_normals(clean, faces=clean.faces)
        clean.to_mesh(piece.data)
        clean.free()
        pieces.append(piece)
    return bt.join("letters", pieces)


def groove(path, width=0.5, deep=0.25, up=(0, 0, 1), closed=False):
    """A V-shaped cutter along a line that lies on a surface; `up` looks out of the surface."""
    up = Vector(up).normalized()
    points = [Vector(p) for p in path]
    rings = []
    count = len(points)
    for i, p in enumerate(points):
        before = points[i - 1] if i or closed else p
        after = points[(i + 1) % count] if i < count - 1 or closed else p
        aside = (after - before).normalized().cross(up)
        rings.append([p - up * deep, p + aside * width + up * (deep * 1.0), p - aside * width + up * (deep * 1.0)])

    def make(b):
        made = [[b.verts.new(v) for v in ring] for ring in rings]
        for i in range(count if closed else count - 1):
            one, two = made[i], made[(i + 1) % count]
            for k in range(3):
                b.faces.new((one[k], two[k], two[(k + 1) % 3], one[(k + 1) % 3]))
        if not closed:
            b.faces.new(made[0])
            b.faces.new(made[-1])
    return bt._object("groove", make, "white_steel")


def strip_rack(numbers, colour):
    size, z = V["rack size"], V["rack size"][2]
    body = rack_body(size, colour, slope=True)
    deep = f"{colour}_deep"
    radius, floor = V["rack hole"]
    strips = V["rack holes, front one of each strip"]
    holes = [hole(x, y + 9 * k, colour, radius, floor, z) for x, y in strips for k in range(8)]
    bt.cut(body, bt.join("holes", holes), inside=colour)
    out, up = Vector((2, 0, 1)).normalized(), Vector((-1, 0, 2)).normalized()       # of the slope, which is 2 high for 1 wide
    foot = Vector((size[0], 0, V["rack slope"][2]))
    zero = out * foot.dot(out)                                                      # on the slope, where "way up" is 0

    def slope(a, b, h=0.0):
        return Vector((0, a, 0)) + zero + up * b + out * h

    rings, down, flat = [], [], []
    ring, r = V["rack number rings"], V["rack number ring radius"]
    edge = Vector((size[0] - (z - V["rack slope"][2]) / 2, 0, z))
    for (x, front), high in zip(strips, ring):
        for k in range(8):
            y = front + 9 * k
            around = [slope(y + r * math.cos(t), high + r * math.sin(t)) for t in (2 * math.pi * (i + 0.37) / 16 for i in range(16))]
            rings.append(groove(around, up=out, closed=True))
            down.append(groove([slope(y, high + r - 0.05), slope(y, (edge - zero).dot(up) + 0.3)], up=out))
            flat.append(groove([(x + radius - 0.4, y, z), (edge.x + 0.1, y, z)]))
    for lines in (rings, down, flat):                   # one after the other: they touch
        bt.cut(body, bt.join("lines", lines), inside=deep)
    bt.cut(body, letters(f"rack_{numbers}", 0.5, slope, deep), inside=deep)
    whole(body, size)
    return [body, *floors([(x, y + 9 * k) for x, y in strips for k in range(8)], radius, floor, deep)]


def whole(body, size):
    """Blender's cut sometimes leaves only the cutters, and says nothing."""
    low, high = bt.bounds(body)
    if max(abs(h - l - s) for l, h, s in zip(low, high, size)) > 0.1:
        raise ValueError(f"a cut went wrong: {low} to {high}, not {size}")


def floors(places, radius, z, colour):
    """Dark discs just above the floor of the holes: the viewer has no shadow in a hole."""
    return [disc("floor", radius - 0.05, (x, y, z + 0.02), 12, colour) for x, y in places]


def disc(name, radius, at, sides, material):
    """One flat round face that looks up."""
    x, y, z = at

    def make(b):
        b.faces.new([b.verts.new((x + radius * math.cos(2 * math.pi * k / sides), y + radius * math.sin(2 * math.pi * k / sides), z)) for k in range(sides)])
    return bt._object(name, make, material)


def buffer_rack(colour):
    size, z = V["buffer rack size"], V["rack size"][2]
    deep = f"{colour}_deep"
    body = rack_body(size, colour, slope=False)
    radius, floor = V["rack hole"]
    x, front = V["buffer rack hole, front one of the strip"]
    collar, bore, narrow = V["buffer rack collar"]
    tube_x, high = V["buffer rack tubes, x"], size[2]
    for y in V["buffer rack tubes, from the back"]:
        ring = bt.revolve("collar", [(0, z - 1), (collar + 0.5, z - 1), (collar + 0.5, z), (collar + 0.15, z + 0.15), (collar, z + 0.5),
                                     (collar, high - 0.5), (collar - 0.15, high - 0.15), (collar - 0.5, high), (0, high)], (tube_x, y, 0),
                          sides=40, material=colour)
        bt.fuse(body, ring)
    bt.cut(body, bt.join("holes", [hole(x, front + 9 * k, colour, radius, floor, z) for k in range(8)]), inside=colour)
    seat, step = V["buffer rack tube floor"], V["buffer rack tube step"]
    bt.cut(body, bt.join("bores", [bt.revolve("bore", [(0, seat), (narrow, seat), (narrow, step), (bore, step), (bore, high - 0.5),
                                                       (bore + 0.15, high - 0.15), (bore + 0.5, high), (bore + 0.5, high + 1), (0, high + 1)],
                                              (tube_x, y, 0), sides=32, material=colour) for y in V["buffer rack tubes, from the back"]]),
           inside=colour)
    whole(body, size)
    bt.cut(body, letters("buffer_rack", 0.5, lambda a, b, h: Vector((a, b, z + h)), deep), inside=deep)
    return [body, *floors([(x, front + 9 * k) for k in range(8)], radius, floor, deep)]


def gel_adapter(colour):
    x, y, z = V["gel adapter size"]
    thick, step, under = V["gel adapter plate"]          # its thickness; from where it hangs over the edge of the slot; how high it is there
    lean = 0.45                                          # the sides lean in a little above 3.5
    outline = [(0, 0), (x, 0), (x, under), (x - lean, thick), (lean, thick), (0, under)]
    plate = bt.extrude("plate", outline, y, axis="y", material=colour)
    over = bt.extrude("over", [(step, -1), (y + 1, -1), (y + 1, under), (step + 1, under), (step, under - 1)], x + 2, (-1, 0, 0), "x")
    bt.cut(plate, over, inside=colour)
    bt.soften(plate, 0.25, 1, 40)
    wide, deep = V["gel adapter foot"]
    feet = [bt.box("foot", (wide, deep, under + 0.5), (at, y - deep, 0), radius=0.25, segments=1, material=colour) for at in V["gel adapter feet, x"]]
    side, inset = V["gel adapter cube"]
    cubes = [bt.box("cube", (side, side, z - thick + 0.3), (a, b, thick - 0.3), radius=0.2, segments=1, material=colour)
             for a in (inset, x - inset - side) for b in (0, y - side)]
    return [plate, *feet, *cubes]


# ------------------------------------------------------------------------------------------------ casting stand, tray, gel
def casting_stand():
    x, y, z = V["casting stand size"]
    floor = V["gel tray in the stand"][2]
    side, front = V["casting stand walls"]
    low, shoulder, wall = V["casting stand heights"]                # middle of the front, beside the corners, left and right
    left, right = V["casting stand shoulders, x"]
    body = bt.box("stand", (x, y, wall), radius=1.2, segments=2, edges="z", material="turquoise")
    bt.cut(body, bt.box("inside", (x - 2 * side, y - 2 * front, wall), (side, front, floor)), inside="turquoise")
    for at in (-1, y - front - 0.01):
        bt.cut(body, bt.box("low", (right - left, front + 1.01, wall), (left, at, low)), inside="turquoise")
        bt.cut(body, bt.box("shoulder", (x - 2 * side - 0.02, front + 1.01, wall), (side + 0.01, at, shoulder)), inside="turquoise")
    corners = [bt.box("post", (6.0, 5.6, z - 1), (a, b, 1), radius=1.1, segments=2, material="turquoise") for a in (0.05, x - 6.05) for b in (0.05, y - 5.65)]
    bt.fuse(body, *corners)
    bt.soften(body, 0.45, 1, 50)
    wide, deep, foot = V["casting stand groove"]
    cuts = []
    for number in range(8):
        at = V["casting stand grooves, x"] + number * V["casting stand grooves apart"]
        for wall_at in (-1, y - deep):
            cuts.append(bt.box("groove", (wide, deep + 1, z), (at - wide / 2, wall_at, foot), material="turquoise"))
        for wall_at in (front - 1.2, y - front - 0.2) if left + 2 < at < right - 2 else ():
            cuts.append(bt.cylinder("lip", 1.6, 1.4, (at, wall_at, low + 0.75), axis="y", sides=12, material="turquoise"))
    bt.cut(body, bt.join("grooves", cuts), inside="turquoise")
    notch = V["gel adapter cube"][0] + 0.9
    bt.cut(body, bt.join("corners", [bt.box("notch", (notch + 1, notch + 1, 3.3), (a, b, -1)) for a in (-1, x - notch) for b in (-1, y - notch)]),
           inside="turquoise")
    inside = bt.box("floor", (x - 2 * side - 0.1, y - 2 * front - 0.1, 0.05), (side + 0.05, front + 0.05, floor), material="turquoise_floor")
    return [body, inside]


def gel_tray():
    x, y, z = V["gel tray size"]
    floor, wall = V["gel in the tray"][2], V["gel in the tray"][1] - 0.02
    base = bt.box("base", (x, y, floor), radius=0.3, segments=1, material="tray_plastic")
    walls = [bt.box("wall", (x, wall, z - floor - 0.5), (0, at, floor), material="tray_plastic") for at in (0, y - wall)]
    rims = [bt.box("rim", (x, wall, 0.5), (0, at, z - 0.5), radius=0.2, segments=1, material="tray_edge") for at in (0, y - wall)]
    return [base, *walls, *rims]


def gel():
    x, y, z = V["gel size"]
    wide, long, deep = V["gel well"]
    body = bt.box("gel", (x, y, z - 0.02), (0, 0, 0.02), radius=0.4, segments=1, material="agarose")
    front, slits, bands = V["front tooth of the comb in the gel"], [], []
    for middle in V["combs in the gel, x"]:
        for k in range(25):
            slits.append(bt.box("slit", (wide, long, deep + 1), (middle - wide / 2, front + 4.5 * k - long / 2, z - deep)))
        # Beside a comb the gel climbs up a little. There it mirrors no light, and one sees down to the blue floor: the dark bands in the photos.
        width, start = V["dark band beside the wells"] / len(BANDS), middle + wide / 2
        for step in range(len(BANDS)):
            bands.append(sheet("band", (width, y - 1), (start + step * width, 0.5, z + 0.01), f"agarose_{step}"))
        for k in range(24):                             # between two teeth
            bands.append(sheet("band", (wide, 4.5 - long), (middle - wide / 2, front + 4.5 * k + long / 2, z + 0.01), "agarose_0"))
    bands.append(sheet("band", (V["combs in the gel, x"][0] - wide / 2 - 0.5, y - 1), (0.5, 0.5, z + 0.01), "agarose_0"))
    bt.cut(body, bt.join("slits", slits), inside="agarose_slit")
    return [body, *bands]


def sheet(name, size, at, material):
    """One flat face that looks up."""
    x, y, z = at
    return bt._object(name, lambda b: b.faces.new([b.verts.new(p) for p in ((x, y, z), (x + size[0], y, z), (x + size[0], y + size[1], z), (x, y + size[1], z))]),
                      material)


# ------------------------------------------------------------------------------------------------ strips and tubes
def shell(name, inside, wall, bottom, height, rim, at, sides, material="clear_plastic"):
    """A thin round vessel: `inside` = (radius, height) from its floor up, `rim` = (radius, thickness) of its upper edge."""
    outer = [(0, 0), (inside[0][0] * 0.8, 0), *[(r + wall, h + bottom * 0.6) for r, h in inside[2:-1]], (inside[-1][0] + wall, height - rim[1])]
    edge = [(rim[0], height - rim[1]), (rim[0], height), (inside[-1][0], height)]
    hollow = [(r, h + bottom) for r, h in reversed(inside[:-1])]
    return [bt.revolve(name, [*outer, *edge, *hollow, (0, bottom)], at, sides=sides, material=material)]


def pcr_strip(caps):
    size, length = V["PCR strip width"], V["PCR strip length"]
    height, inside = V["PCR tube height"], V["PCR tube, inside"]
    web, lean = V["PCR strip rim"], V["PCR caps lean"][caps]
    side = -1 if caps == "left" else 1
    middle, things = size / 2, []
    for k in range(8):
        y = length / 2 + (k - 3.5) * 9
        things += shell("tube", inside, 0.25, V["PCR tube floor"], height, (inside[-1][0] + 0.55, web), (middle, y, 0), 12)
        if k < 7:
            things.append(bt.box("web", (2.2, 3.0, 0.8), (middle - 1.1, y + 3.0, height - web), material="clear_plastic"))
        cap = bt.revolve("cap", [(0, 0), (3.45, 0.1), (3.45, 1.0), (2.7, 1.0), (2.5, 2.9), (2.2, 0.9), (0, 0.9)], sides=12, material="clear_edge")
        hinge = bt.box("hinge", (5.4, 2.4, 0.45), (-8.4, -1.2, 0.1), material="clear_plastic")
        pair = bt.join("cap", [cap, hinge])
        reach = V["PCR caps reach"]
        bt.move(pair, (reach - 3.1, 0, 0))                              # the hinge is the origin now, the cap to the right
        bt.turn(pair, -lean, "y")
        bt.move(pair, (3.1, 0, height - 0.55))
        if side < 0:
            bt.scale(pair, (-1, 1, 1))
        things.append(bt.move(pair, (middle, y, 0)))
    tab = bt.box("tab", (4.5, 1.2, 0.8), (middle - 2.25, 0.05, height - web), material="clear_plastic")
    return [bt.join("strip", [*things, tab])]


def micro_tube():
    inside, height = V["1.5 mL tube, inside"], V["1.5 mL tube height"]
    middle = inside[-1][0]
    body = shell("tube", inside, 0.75, V["1.5 mL tube floor"], height, (6.4, 1.6), (0, 0, 0), 28)
    lid = bt.revolve("lid", [(0, 0), (6.2, 0), (6.4, 0.3), (6.4, 1.5), (4.9, 1.5), (4.75, 5.0), (4.0, 5.0), (3.9, 1.3), (0, 1.3)], sides=28, material="clear_edge")
    hinge = bt.box("hinge", (6.5, 5.0, 0.6), (-11.0, -2.5, 0.4), material="clear_edge")
    lid = bt.join("lid", [lid, hinge])
    reach, azimuth, lean = V["1.5 mL tube, open lid"]
    bt.move(lid, (reach, 0, 0))
    bt.turn(lid, -lean, "y", (6, 0, 0))
    bt.move(lid, (0, 0, height - 1.5))
    bt.turn(lid, azimuth, "z")
    return [bt.move(bt.join("micro_tube", [*body, lid]), (middle, middle, 0))]


# ------------------------------------------------------------------------------------------------ tips, tip rack, trash
def tip():
    middle, z = V["tip collar"] / 2, V["tip length"]
    end = V["tip end diameter"] / 2
    body = bt.revolve("tip", [(end, 0), (1.62, z - 12.5), (2.4, z - 10.4), (middle, z), (1.75, z), (1.5, z - 10.5), (0, z - 10.5)],
                      (middle, middle, 0), sides=10, material="tip_plastic")
    plug = bt.revolve("filter", [(1.4, z - 14.5), (1.48, z - 10.6), (0, z - 10.6)], (middle, middle, 0), sides=6, material="filter")
    return [body, plug]


def tip_rack():
    x, y, _ = V["tip rack size"]
    low, plate, collar = V["tip rack heights"]
    inset = 4.2
    base = bt.box("base", (x, y, low), radius=2.0, segments=2, edges="z", material="rack_black")
    waist = 0.8
    for v in base.data.vertices:                        # the walls lean in a little
        lean = waist * v.co.z / low
        v.co.x += lean * (1 - 2 * v.co.x / x)
        v.co.y += lean * (1 - 2 * v.co.y / y)
    bt.soften(base, 0.8, 1, 50)
    lip = bt.box("lip", (x - 0.6, y - 0.6, 1.6), (0.3, 0.3, low - 7.0), radius=0.5, segments=1, material="rack_black")
    top = bt.box("top", (x - 2 * inset, y - 2 * inset, plate - low + 0.5), (inset, inset, low - 0.5), radius=1.0, segments=1, material="rack_black")
    x0, y0, _ = V["tip A1 in the rack"]
    rims = []
    for column in range(12):
        for row in range(8):
            at = (x0 + 9 * column, y0 - 9 * row, plate - 0.3)
            rims.append(bt.revolve("rim", [(4.2, 0), (4.05, collar - plate + 0.3), (3.15, collar - plate + 0.3), (3.0, 0)], at, sides=10, material="rack_black"))
            rims.append(disc("hole", 3.05, (at[0], at[1], plate + 0.02), 10, "hole_black"))
    rims = bt.join("rims", rims)
    faces = bmesh.new()
    faces.from_mesh(rims.data)
    bmesh.ops.delete(faces, geom=[f for f in faces.faces if f.calc_center_median().z < plate - 0.25], context="FACES_ONLY")   # nobody sees them from below
    faces.to_mesh(rims.data)
    faces.free()
    print_ = [bt.panel("label", 44, 6.0, (x * 0.62, waist * 0.62, low * 0.62), "-y", thick=0.15, corner=0.8, edge=0, material="print_white"),
              bt.text("20 µL Filter Tip Rack", 2.4, (x * 0.62, waist * 0.62 - 0.2, low * 0.62), "-y", thick=0.1, detail=0, font="Inter.woff2"),
              bt.text("opentrons", 2.5, (x * 0.22, waist * 0.62 - 0.05, low * 0.62), "-y", thick=0.1, material="print_white", detail=0, font="Inter.woff2")]
    return [base, lip, top, rims, *print_]


def trash():
    """An aluminium box with a black bin in it. Its front left corner is missing below the rim: seen in the timelapse and in Opentrons' drawing."""
    x, y, z = V["trash size"]
    rim, over = V["trash rim"]
    a, b = V["trash ledge"]

    def corner(e):
        return [(e, y - e), (e, b + e - over), (a + e - over, b + e - over), (a + e - over, e), (x - e, e), (x - e, y - e)]
    body = bt.extrude("body", corner(over), z - rim, material="aluminium")
    bt.soften(body, 1.2, 2, 50)
    bt.cut(body, bt.extrude("inside", corner(over + 1.5), z, (0, 0, 2)), inside="dark_metal")
    lid = bt.plate("lid", (x, y, rim), (0, 0, z - rim), 12, 1.5, "z", 5, "bin_black")
    bt.cut(lid, bt.extrude("opening", corner(over + 4), rim + 4, (0, 0, z - rim - 2)), inside="bin_black")
    liner = bt.extrude("liner", corner(over + 3.9), z - 6, (0, 0, 4), material="hole_black")
    bt.cut(liner, bt.extrude("hollow", corner(over + 5), z, (0, 0, 6)), inside="hole_black")
    return [body, lid, liner]


def main():
    bt.start()
    colours()
    todo = {"rack_holder": lambda: two_colours("rack_holder", rack_holder), "gel_adapter": lambda: two_colours("gel_adapter", gel_adapter),
            "buffer_rack": lambda: save("buffer_rack_pink", buffer_rack("pink")),
            **{f"rack_{n}": lambda n=n: save(f"rack_{n}_pink", strip_rack(n, "pink")) for n in ("01_16", "17_32", "33_48")},
            "casting_stand": lambda: save("casting_stand", casting_stand()), "gel_tray": lambda: save("gel_tray", gel_tray()), "gel": lambda: save("gel", gel()),
            "pcr_strip": lambda: [save(f"pcr_strip_{side}", pcr_strip(side)) for side in ("left", "right")],
            "micro_tube": lambda: save("micro_tube", micro_tube()), "tip": lambda: save("tip", tip()), "tip_rack": lambda: save("tip_rack", tip_rack()),
            "trash": lambda: save("trash", trash())}
    said = bt.arguments()
    only = said[said.index("--only") + 1].split(",") if "--only" in said else list(todo)
    for name in only:
        todo[name]()
    if "--render" in said:
        out = pathlib.Path(said[said.index("--render") + 1]) if len(said) > said.index("--render") + 1 else HERE / "preview"
        out.mkdir(exist_ok=True)
        for name, thing in MADE.items():
            bt.render(out / f"{name}.png", (35, 40) if "rack_" in name else (-30, 35), [thing], width=1000, height=750)
    if "--only" not in said:
        bt.measure(HERE)


main()
