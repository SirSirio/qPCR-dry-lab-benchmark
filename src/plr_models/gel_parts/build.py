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
PLASTIC = {"pink": "#f5547c", "green": "#005d38"}       # both seen in the owner's timelapse, colours corrected by its white label
MADE = {}
PROUD = 0.03       # mm that a printed or engraved line stands over its surface, so that the two do not flicker
DARK = 14          # steps of blue between the gel and the dark bands beside its wells


def colours():
    for name, code in PLASTIC.items():
        bt.paint(name, bt.from_hex(code), roughness=0.55, shine=0.6)
        for part, keep in (("print", 0.34), ("hole", 0.42), ("deep", 0.12)):        # an engraved number; the wall of a hole; its floor. The viewer has no
            bt.paint(f"{name}_{part}", [c * keep for c in bt.from_hex(code)], roughness=0.85, shine=0.1)       # shadow in a hole
    bt.paint("gap", (0.022, 0.003, 0.007), roughness=1.0, shine=0.0)
    bt.paint("turquoise", bt.from_hex("#0e93b8"), roughness=0.35, shine=0.8)
    bt.paint("turquoise_floor", bt.from_hex("#0b7aa3"), roughness=0.5, shine=0.3)
    # Few kinds of see-through: things of one kind are drawn together, and each new one costs time
    bt.paint("clear_plastic", (0.50, 0.52, 0.52), roughness=0.2, opacity=0.20)
    bt.paint("clear_rim", (0.42, 0.43, 0.42), roughness=0.25, opacity=0.50, shine=0.7)
    bt.paint("milky", (0.38, 0.36, 0.345), roughness=0.5, opacity=0.68, shine=0.5)
    bt.paint("tray_plastic", (0.72, 0.82, 0.84), roughness=0.08, opacity=0.06)
    bt.paint("tray_edge", (0.42, 0.62, 0.64), roughness=0.15, opacity=0.60)
    # The gel is clear in truth. Several clear things one behind the other are sorted wrongly by the viewer, so it has the colour that one sees:
    # the blue stand through 6 mm of gel. The bands beside the wells are darker, step by step.
    seen, dark = bt.from_hex("#3f8299"), bt.from_hex("#0b4a96")
    bt.paint("agarose", seen, roughness=0.18, shine=0.7)
    for step in range(1, DARK + 1):
        bt.paint(f"agarose_{step}", [g + (d - g) * step / DARK for g, d in zip(seen, dark)], roughness=0.25, shine=0.4)
    bt.paint("agarose_slit", bt.from_hex("#5aa9c0"), roughness=0.5, shine=0.2)
    bt.paint("filter", (0.30, 0.31, 0.31), roughness=0.9, shine=0.2)
    bt.paint("rack_black", (0.010, 0.010, 0.011), roughness=0.42, shine=0.35)
    bt.paint("hole_black", (0.002, 0.002, 0.002), roughness=0.9, shine=0.0)
    bt.paint("bin_black", (0.008, 0.008, 0.009), roughness=0.30, shine=0.5)
    for step in range(5):                                                       # brushed sheet: stripes of nearly the same grey
        grey = 0.45 + 0.016 * step
        bt.paint(f"brushed_{step}", (grey, grey, grey * 0.985), metallic=0.40, roughness=0.36)      # all metal is black in PyLabRobot's plain viewer
    bt.paint("brushed_edge", (0.70, 0.70, 0.69), metallic=0.35, roughness=0.35)


def save(name, things, origin=(0, 0, 0)):
    MADE[name] = bt.export(name, things, HERE / f"{name}.glb", origin)


def two_colours(name, make):
    for colour in PLASTIC:
        save(f"{name}_{colour}", make(colour))


# ------------------------------------------------------------------------------------------------ printed parts
def raw(name, points, faces, material, facing=None):
    """A shape from corners and faces. `facing`: a direction; all faces look that way."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(p) for p in points], [], faces)
    mesh.update()
    if facing is not None:
        for face in mesh.polygons:
            if face.normal.dot(Vector(facing)) < 0:
                face.flip()
        mesh.update()
    thing = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(thing)
    return bt.set_material(thing, material)


def turned(name, profile, at, sides, material, phase=0.0):
    """An open skin from (radius, height) pairs, seen from the left of its way: no lids, nothing that nobody sees."""
    points, faces = [], []
    for r, z in profile:
        points += [(at[0] + r * math.cos(phase + 2 * math.pi * k / sides), at[1] + r * math.sin(phase + 2 * math.pi * k / sides), at[2] + z) for k in range(sides)]
    for j in range(len(profile) - 1):
        for k in range(sides):
            a, b = j * sides + k, j * sides + (k + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    return raw(name, points, faces, material)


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


def hole(x, y, colour, radius, floor, top, sides=14):
    """A cutter for a round hole that gets darker downwards: the viewer has no shadow in there. Its soft rim, 0.5, is left out: the tube covers it."""
    cutter = bt.revolve("hole", [(0, floor), (radius, floor), (radius, top + 1), (0, top + 1)], (x, y, 0), sides=sides, material=f"{colour}_hole")
    cutter.data.materials.append(bt.material(f"{colour}_deep"))
    for face in cutter.data.polygons:
        face.material_index = int(face.center.z < floor + 0.01)
    return cutter


def letters(name, place, out, colour):
    """The engraved letters as flat dark faces on the surface. As cuts they were 40 000 triangles on this deck, and nobody sees the difference."""
    pieces = []
    for outline, *inner in ENGRAVED[name]:
        curve = bpy.data.curves.new("letter", "CURVE")
        curve.dimensions, curve.fill_mode = "2D", "FRONT"
        for ring in (outline, *inner):
            line = curve.splines.new("POLY")
            line.points.add(len(ring) - 1)
            for point, (a, b) in zip(line.points, ring):
                point.co = (a, b, 0, 1)
            line.use_cyclic_u = True
        flat = bt._from_curve("letter", curve, colour)
        faces = [f for f in flat.data.polygons if abs(f.normal.z) > 0.9]
        pieces.append(raw("letter", [place(v.co.x, v.co.y, PROUD) for v in flat.data.vertices], [tuple(f.vertices) for f in faces], colour, out))
        bt.delete(flat)
    return bt.join("letters", pieces)


def line(start, end, out, colour, width=0.5):
    """A groove as a flat dark face."""
    start, end = Vector(start), Vector(end)
    aside = (end - start).normalized().cross(Vector(out)) * width / 2
    return raw("line", [start + aside, end + aside, end - aside, start - aside], [(0, 1, 2, 3)], colour, out)


def strip_rack(numbers, colour):
    size, z = V["rack size"], V["rack size"][2]
    body = rack_body(size, colour, slope=True)
    ink = f"{colour}_print"
    radius, floor = V["rack hole"]
    strips = V["rack holes, front one of each strip"]
    holes = [hole(x, y + 9 * k, colour, radius, floor, z) for x, y in strips for k in range(8)]
    bt.cut(body, bt.join("holes", holes))
    whole(body, size)
    out, up = Vector((2, 0, 1)).normalized(), Vector((-1, 0, 2)).normalized()       # of the slope, which is 2 high for 1 wide
    zero = out * Vector((size[0], 0, V["rack slope"][2])).dot(out)                  # on the slope, where "way up" is 0

    def slope(a, b, h=PROUD):
        return Vector((0, a, 0)) + zero + up * b + out * h

    marks, r = [], V["rack number ring radius"]
    edge = Vector((size[0] - (z - V["rack slope"][2]) / V["rack slope"][1], 0, z))
    for (x, front), high in zip(strips, V["rack number rings"]):
        for k in range(8):
            y = front + 9 * k
            ring = [slope(y + q * math.cos(t), high + q * math.sin(t)) for q in (r - 0.25, r + 0.25) for t in (2 * math.pi * i / 14 for i in range(14))]
            marks.append(raw("ring", ring, [(i, (i + 1) % 14, 14 + (i + 1) % 14, 14 + i) for i in range(14)], ink, out))
            marks.append(line(slope(y, high + r), slope(y, (edge - zero).dot(up) - 0.35), out, ink))
            marks.append(line((x + radius, y, z + PROUD), (edge.x - 0.35, y, z + PROUD), (0, 0, 1), ink))
    return [body, *marks, letters(f"rack_{numbers}", slope, out, ink), gap(size)]


def gap(size):
    """The rack stands on the blocks of the plate adapter, and under it stays a gap of 2.35. It is dark in there, but the viewer has no shadow: so a
    dark wall stands behind the gap. It belongs to the rack, and reaches 2.3 below it."""
    x, y, _ = size
    back, low = 1.7, V["rack holder floor"] - V["first rack on the holder"][2] + 0.04
    corners = [(back, back), (x - back, back), (x - back, y - back), (back, y - back)]
    points = [(a, b, c) for c in (low, 0.3) for a, b in corners]
    under = [(a, b, -0.02) for a, b in ((0.6, 5.1), (x - 0.6, 5.1), (x - 0.6, y - 5.1), (0.6, y - 5.1))]
    return bt.join("gap", [raw("gap", points, [(k, (k + 1) % 4, 4 + (k + 1) % 4, 4 + k) for k in range(4)], "gap"), raw("under", under, [(3, 2, 1, 0)], "gap")])


def whole(body, size):
    """Blender's cut sometimes leaves only the cutters, and says nothing."""
    low, high = bt.bounds(body)
    if max(abs(h - l - s) for l, h, s in zip(low, high, size)) > 0.1:
        raise ValueError(f"a cut went wrong: {low} to {high}, not {size}")


def disc(name, radius, at, sides, material):
    """One flat round face that looks up."""
    x, y, z = at

    def make(b):
        b.faces.new([b.verts.new((x + radius * math.cos(2 * math.pi * k / sides), y + radius * math.sin(2 * math.pi * k / sides), z)) for k in range(sides)])
    return bt._object(name, make, material)


def buffer_rack(colour):
    size, z = V["buffer rack size"], V["rack size"][2]
    body = rack_body(size, colour, slope=False)
    radius, floor = V["rack hole"]
    x, front = V["buffer rack hole, front one of the strip"]
    collar, bore, narrow = V["buffer rack collar"]
    tube_x, high = V["buffer rack tubes, x"], size[2]
    for y in V["buffer rack tubes, from the back"]:
        ring = bt.revolve("collar", [(0, z - 1), (collar + 0.5, z - 1), (collar + 0.5, z), (collar, z + 0.5),
                                     (collar, high - 0.5), (collar - 0.5, high), (0, high)], (tube_x, y, 0),
                          sides=28, material=colour)
        bt.fuse(body, ring)
    bt.cut(body, bt.join("holes", [hole(x, front + 9 * k, colour, radius, floor, z) for k in range(8)]))
    seat, step = V["buffer rack tube floor"], V["buffer rack tube step"]
    bt.cut(body, bt.join("bores", [bt.revolve("bore", [(0, seat), (narrow, seat), (narrow, step), (bore, step), (bore, high - 0.5),
                                                       (bore + 0.5, high), (bore + 0.5, high + 1), (0, high + 1)],
                                              (tube_x, y, 0), sides=24, material=colour) for y in V["buffer rack tubes, from the back"]]),
           inside=f"{colour}_hole")
    whole(body, size)
    words = letters("buffer_rack", lambda a, b, h: Vector((a, b, z + h)), (0, 0, 1), f"{colour}_print")
    return [body, words, gap(size)]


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
    cuts, seats = [], []
    for number in range(8):
        at = V["casting stand grooves, x"] + number * V["casting stand grooves apart"]
        for wall_at in (-1, y - deep):
            cuts.append(bt.box("groove", (wide, deep + 1, z), (at - wide / 2, wall_at, foot), material="turquoise"))
        crest = low if left < at < right else shoulder
        for wall_at in (-1, y - 0.6 * front):               # the bar of the comb lies in here
            seats.append(bt.box("seat", (wide + 0.5, 0.6 * front + 1, 5), (at - wide / 2 - 0.25, wall_at, crest - 1.1), material="turquoise"))
    for some in (cuts, seats):                              # one after the other: they touch
        bt.cut(body, bt.join("grooves", some), inside="turquoise")
    notch = V["gel adapter cube"][0] + 0.9
    bt.cut(body, bt.join("corners", [bt.box("notch", (notch + 1, notch + 1, 3.3), (a, b, -1)) for a in (-1, x - notch) for b in (-1, y - notch)]),
           inside="turquoise")
    whole(body, (x, y, z))
    inside = bt.box("floor", (x - 2 * side - 0.1, y - 2 * front - 0.1, 0.05), (side + 0.05, front + 0.05, floor), material="turquoise_floor")
    return [body, inside]


def gel_tray():
    x, y, z = V["gel tray size"]
    floor, wall = V["gel in the tray"][2], V["gel in the tray"][1] - 0.02
    r = 3.5                                                 # the upper corners of the two walls are round
    outline = [(0, 0), (x, 0), *[(x - r + r * math.cos(t), z - floor - r + r * math.sin(t)) for t in (math.pi / 8 * k for k in range(5))],
               *[(r - r * math.sin(t), z - floor - r + r * math.cos(t)) for t in (math.pi / 8 * k for k in range(5))]]
    base = bt.box("base", (x, y, floor), material="tray_plastic")
    walls = [bt.extrude("wall", outline, wall, (0, at, floor), "y", material="tray_plastic") for at in (0, y - wall)]
    edges = []
    for at in (0, y - wall):                                # the light collects in the edges
        rim = [(a, at + b, floor + c) for a, c in outline[1:] + outline[:1] for b in (0, wall)]
        edges.append(raw("edge", rim, [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(len(outline) - 1)], "tray_edge"))
    for at in (0.0, x):
        edges.append(raw("edge", [(at, 0, 0), (at, y, 0), (at, y, floor), (at, 0, floor)], [(0, 1, 2, 3)], "tray_edge", (at - 1, 0, 0)))
    return [base, *walls, *edges]


def gel():
    x, y, z = V["gel size"]
    wide, long, deep = V["gel well"]
    ladder = V["ladder well"][1]
    body = bt.box("gel", (x, y, z), material="agarose")
    front, band = V["front tooth of the comb in the gel"], V["dark band beside the wells"]
    teeth = [(front + 4.5 * k, long) for k in range(24)]
    teeth.append((teeth[-1][0] + V["ladder tooth behind the last one"], ladder))
    slits, dark = [], []
    ends = (0.0, 1.1, 2.4, 4.0, 6.0)                        # so soft the bands end at the front and the back
    rows = [*ends, *[y - e for e in reversed(ends)]]

    def shade(low, high, strong):
        for a, b in zip(rows, rows[1:]):
            middle = min((a + b) / 2, y - (a + b) / 2)
            step = round(DARK * strong * min(1, 0.15 + middle / 5.5))
            if step:
                dark.append(sheet("band", (high - low, b - a), (low, a, z + 0.01), f"agarose_{step}"))
    # Beside a comb the gel climbs up a little. There it mirrors no light, and one sees down to the blue floor: the dark bands in the photos.
    first, second = V["combs in the gel, x"]
    shade(0, first - wide / 2, 0.80)
    for middle in (first, second):
        for y0, length in teeth:
            slits.append(bt.box("slit", (wide, length, deep + 1), (middle - wide / 2, y0 - length / 2, z - deep)))
        for k in range(12):
            shade(middle + wide / 2 + band * k / 12, middle + wide / 2 + band * (k + 1) / 12, 0.80 * (1 - (k + 0.5) / 12) ** 1.4)
        if middle == second:
            for k in range(3):                              # a short soft edge on the other side, too
                shade(middle - wide / 2 - 0.9 + 0.3 * k, middle - wide / 2 - 0.6 + 0.3 * k, 0.15 + 0.17 * k)
        for (one, a), (two, b) in zip(teeth, teeth[1:]):
            dark.append(sheet("band", (wide, two - b / 2 - one - a / 2), (middle - wide / 2, one + a / 2, z + 0.01), f"agarose_{round(DARK * 0.7)}"))
    bt.cut(body, bt.join("slits", slits), inside="agarose_slit")
    return [body, *dark]


def sheet(name, size, at, material):
    """One flat face that looks up."""
    x, y, z = at
    return bt._object(name, lambda b: b.faces.new([b.verts.new(p) for p in ((x, y, z), (x + size[0], y, z), (x + size[0], y + size[1], z), (x, y + size[1], z))]),
                      material)


# ------------------------------------------------------------------------------------------------ strips and tubes
def pcr_tube(at, alone=False):
    """One tube. In a strip it is only its inner wall and its rim: the outer wall stands in a hole of the rack, and nobody ever sees it."""
    height, inside, floor = V["PCR tube height"], V["PCR tube, inside"], V["PCR tube floor"]
    (_, _), (r1, h1), (r2, h2), (r3, h3) = inside
    skin = [turned("inside", [(r3, h3 + floor), (r2, h2 + floor), (r1, h1 + floor), (0.02, floor)], at, 12, "clear_plastic")]
    if alone:
        return [*skin, turned("outside", [(r1, 0), (r2 + 0.25, h2 + floor), (r3 + 0.25, height - V["PCR strip rim"])], at, 12, "clear_plastic")]
    r = r3 + 0.6
    return [*skin, turned("rim", [(r, height - V["PCR strip rim"]), (r, height), (r3, height)], at, 14, "clear_rim")]


def pcr_strip(caps):
    """8 tubes and, on one side of them, their caps: one milky ribbon with 8 round bumps, on 8 short broad hinges."""
    size, length, height = V["PCR strip width"], V["PCR strip length"], V["PCR tube height"]
    side, lean = (-1 if caps == "left" else 1), V["PCR caps lean"][caps]
    middle, places = size / 2, [length / 2 + (k - 3.5) * 9 for k in range(8)]
    things = [piece for y in places for piece in pcr_tube((middle, y, 0))]
    top = height - 0.25
    for y in places[:-1]:
        things.append(sheet("web", (3.0, 3.4), (middle - 1.5, y + 2.8, top), "clear_rim"))
    # The ribbon is drawn lying flat, with the hinge at x = 0, and then turned about the hinge.
    hinge = V["PCR tube, inside"][-1][0] + 0.6
    centre, r = V["PCR caps reach"] - hinge, 4.45
    outer, inner = [], []
    for y in places:
        outer += [(centre + r * math.cos(t), y + r * math.sin(t)) for t in (math.pi * (k / 7 - 0.5) * 0.93 for k in range(8))]
        inner += [(1.5, y - 3.1), (0, y - 2.7), (0, y + 2.7), (1.5, y + 3.1)]
    last = places[-1]
    tab = [(centre + 1.5, last + 7.2), (centre - 1.5, last + 7.2)]             # the little handle at the back end
    outline = [*outer, *tab, (1.5, last + 4.3), *reversed(inner), (1.5, places[0] - 4.3)]
    count, thick = len(outline), 0.9
    points = [(a, b, h) for h in (0, thick) for a, b in outline]
    ribbon = [raw("ribbon", points, [tuple(range(count, 2 * count))], "milky", (0, 0, 1)),
              raw("edge", points, [(k, (k + 1) % count, count + (k + 1) % count, count + k) for k in range(count)], "milky")]
    for y in places:                                                            # the plug of each cap looks up when the cap is open
        ribbon.append(turned("plug", [(2.75, thick), (2.6, 2.7), (1.9, 1.3)], (centre, y, 0), 12, "milky"))
    ribbon = bt.join("caps", ribbon)
    bt.turn(ribbon, -lean, "y")
    bt.move(ribbon, (hinge, 0, height - 0.9))
    if side < 0:
        bt.scale(ribbon, (-1, 1, 1))
    things.append(bt.move(ribbon, (middle, 0, 0)))
    tail = sheet("tab", (4.5, 1.2), (middle - 2.25, 0.05, top), "clear_rim")
    return [bt.join("strip", [*things, tail])]


def strip_wedge():
    """Two tubes cut off a strip. The owner has stuck them between the gel adapter and the edge of the slot, plate upright, tubes to the front."""
    wide, thick, tall = V["wedge plate"]
    plate = bt.box("plate", (wide, thick, tall), material="clear_rim")
    tubes = []
    for x in (wide / 2 - 4.5, wide / 2 + 4.5):
        tube = bt.join("tube", pcr_tube((0, 0, -V["PCR tube height"]), alone=True))      # its upper edge at 0, hanging down
        bt.turn(tube, -90 + V["wedge tubes lean"], "x")
        tubes.append(bt.move(tube, (x, 0, tall / 2)))
        tubes.append(bt.move(bt.turn(turned("rim", [(3.3, 0), (3.3, 0.5), (2.72, 0.5)], (0, 0, 0), 16, "clear_rim"), -90, "x"), (x, thick, tall / 2)))
    whole_ = bt.join("wedge", [plate, *tubes])
    low, _ = bt.bounds(whole_)
    return [bt.move(whole_, (0, -low[1], -low[2]))]


def micro_tube():
    inside, height, floor = V["1.5 mL tube, inside"], V["1.5 mL tube height"], V["1.5 mL tube floor"]
    middle = inside[-1][0]
    r = 6.4
    body = [turned("outside", [(1.3, 0), (inside[2][0] + 0.75, inside[2][1] + floor), (middle + 0.75, height - 1.6)], (0, 0, 0), 24, "clear_plastic"),
            turned("inside", [(q, h + floor) for q, h in reversed(inside)] + [(0.02, floor)], (0, 0, 0), 24, "clear_plastic"),
            turned("rim", [(middle + 0.75, height - 1.6), (r, height - 1.5), (r, height), (middle, height)], (0, 0, 0), 24, "clear_rim")]
    lid = [turned("lid", [(0.02, 0), (r - 0.2, 0), (r, 0.3), (r, 1.5), (4.9, 1.5), (4.75, 5.0), (4.0, 5.0), (3.9, 1.3), (0.02, 1.3)], (0, 0, 0), 24, "milky"),
           bt.box("hinge", (6.0, 5.0, 0.6), (-10.8, -2.5, 0.4), material="milky")]
    lid = bt.join("lid", lid)
    reach, azimuth, lean = V["1.5 mL tube, open lid"]
    bt.move(lid, (reach, 0, 0))
    bt.turn(lid, -lean, "y", (6, 0, 0))
    bt.move(lid, (0, 0, height - 1.5))
    bt.turn(lid, azimuth, "z")
    return [bt.move(bt.join("micro_tube", [*body, lid]), (middle, middle, 0))]


# ------------------------------------------------------------------------------------------------ tips, tip rack, trash
def tip():
    middle, z = V["tip collar"] / 2, V["tip length"]
    end, at = V["tip end diameter"] / 2, (middle, middle, 0)
    return [turned("cone", [(end, 0), (1.62, z - 12.5), (2.4, z - 10.4)], at, 8, "clear_plastic"),
            turned("collar", [(2.4, z - 10.4), (middle, z)], at, 12, "clear_plastic"),
            turned("rim", [(middle, z), (1.75, z)], at, 12, "clear_rim"),
            turned("bore", [(1.75, z), (1.5, z - 10.5)], at, 8, "clear_plastic"),
            disc("filter", 1.5, (middle, middle, z - 10.6), 6, "filter")]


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
            rims.append(turned("rim", [(4.2, 0), (4.05, collar - plate + 0.3), (3.15, collar - plate + 0.3)], at, 14, "rack_black"))
            rims.append(disc("hole", 3.16, (at[0], at[1], collar - 0.06), 14, "hole_black"))
    print_ = [bt.panel("label", 44, 6.0, (x * 0.62, waist * 0.62, low * 0.62), "-y", thick=0.15, corner=0.8, edge=0, material="print_white"),
              bt.text("20 µL Filter Tip Rack", 2.4, (x * 0.62, waist * 0.62 - 0.2, low * 0.62), "-y", thick=0.1, detail=0, font="Inter.woff2"),
              bt.text("opentrons", 2.5, (x * 0.22, waist * 0.62 - 0.05, low * 0.62), "-y", thick=0.1, material="print_white", detail=0, font="Inter.woff2")]
    for words in print_:                                    # flat print: only what looks to the front
        faces = bmesh.new()
        faces.from_mesh(words.data)
        bmesh.ops.delete(faces, geom=[f for f in faces.faces if f.normal.y > -0.9], context="FACES_ONLY")
        faces.to_mesh(words.data)
        faces.free()
    return [base, lip, top, *rims, *print_]


def trash():
    """An aluminium box with a black bin in it. Its front left corner is missing below the rim: seen in the timelapse and in Opentrons' drawing."""
    x, y, z = V["trash size"]
    rim, over = V["trash rim"]
    a, b = V["trash ledge"]

    def corner(e):
        return [(e, y - e), (e, b + e - over), (a + e - over, b + e - over), (a + e - over, e), (x - e, e), (x - e, y - e)]
    body = bt.extrude("body", corner(over), z - rim, material="brushed_1")
    bt.soften(body, 1.2, 2, 50)
    bt.cut(body, bt.extrude("inside", corner(over + 1.5), z, (0, 0, 2)), inside="dark_metal")
    lid = bt.plate("lid", (x, y, rim), (0, 0, z - rim), 12, 1.5, "z", 5, "bin_black")
    bt.cut(lid, bt.extrude("opening", corner(over + 4), rim + 4, (0, 0, z - rim - 2)), inside="bin_black")
    liner = bt.extrude("liner", corner(over + 3.9), z - 6, (0, 0, 4), material="hole_black")
    bt.cut(liner, bt.extrude("hollow", corner(over + 5), z, (0, 0, 6)), inside="hole_black")
    stripes, outer = [], corner(over)
    for (ax, ay), (bx, by) in zip(outer, outer[1:] + outer[:1]):
        way, count = Vector((bx - ax, by - ay, 0)), max(3, round(math.dist((ax, ay), (bx, by)) / 7))
        aside = Vector((way.y, -way.x, 0)).normalized()
        if aside.x > 0.5 and ax < x / 2 or aside.y > 0.5 and ay < y / 2:
            aside = -aside
        for k in range(count):                              # brushed from top to bottom
            one, two = (Vector((ax, ay, 0)) + way * f + aside * 0.03 for f in (max(k / count, 1.3 / way.length), min((k + 1) / count, 1 - 1.3 / way.length)))
            up = Vector((0, 0, z - rim - 1))
            stripes.append(raw("stripe", [one + up * 0.02, two + up * 0.02, two + up, one + up], [(0, 1, 2, 3)], f"brushed_{(k * 7 + k * k * 3) % 5}", aside))
    # bent sheet: a light line runs down each of its edges
    lights = [bt.box("edge", (0.5, 0.5, z - rim - 4), (px - 0.25, py - 0.25, 2), material="brushed_edge") for px, py in corner(over)[1:5]]
    return [body, lid, liner, *lights, *stripes]


def main():
    bt.start()
    colours()
    todo = {"rack_holder": lambda: two_colours("rack_holder", rack_holder), "gel_adapter": lambda: two_colours("gel_adapter", gel_adapter),
            "buffer_rack": lambda: save("buffer_rack_pink", buffer_rack("pink")),
            **{f"rack_{n}": lambda n=n: save(f"rack_{n}_pink", strip_rack(n, "pink")) for n in ("01_16", "17_32", "33_48")},
            "casting_stand": lambda: save("casting_stand", casting_stand()), "gel_tray": lambda: save("gel_tray", gel_tray()), "gel": lambda: save("gel", gel()),
            "pcr_strip": lambda: [save(f"pcr_strip_{side}", pcr_strip(side)) for side in ("left", "right")],
            "strip_wedge": lambda: save("strip_wedge", strip_wedge()), "micro_tube": lambda: save("micro_tube", micro_tube()), "tip": lambda: save("tip", tip()), "tip_rack": lambda: save("tip_rack", tip_rack()),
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
