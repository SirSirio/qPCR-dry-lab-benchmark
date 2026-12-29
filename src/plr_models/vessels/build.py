"""Builds the plates from their spec.json. Start it with Blender, see ../common/README.md:

    blender --background --factory-startup --python src/plr_models/vessels/build.py -- [names of folders] [--render]

The walls inside the wells come from shapes.py, where the volumes are worked out too: so the level in the picture fits the walls.
All sizes that can be seen or touched come from spec.json; the numbers here are only roundings.
"""

import importlib.util
import math
import pathlib
import sys

import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "common"))
import blender_tools as bt

loader = importlib.util.spec_from_file_location("shapes", HERE / "shapes.py")       # without the package, which needs PyLabRobot
shapes = sys.modules["shapes"] = importlib.util.module_from_spec(loader)
loader.loader.exec_module(shapes)

SIDES = 24                  # of a well. A number that 8 divides: the deck around it needs points in the corners
SIDES_OUTSIDE = 12          # of its outside, which one sees only through the plate
ROUND = 5                   # points of a corner
CORNERS = ("H1", "H12", "A12", "A1")        # front left, front right, back right, back left


def colours():
    """Over 0.5 the viewer does not take a thing for window glass and shows it from above, too. So the edges are over it and the walls below."""
    bt.paint("clear_wall", (0.72, 0.77, 0.80), roughness=0.12, opacity=0.24)
    bt.paint("clear_edge", (0.78, 0.82, 0.84), roughness=0.18, opacity=0.62)
    bt.paint("clear_sheet", (0.72, 0.77, 0.80), roughness=0.12, opacity=0.52)
    bt.paint("milky", (0.70, 0.75, 0.785), roughness=0.35, opacity=0.62)
    bt.paint("milky_edge", (0.76, 0.80, 0.82), roughness=0.4, opacity=0.86)
    bt.paint("black_ps", (0.013, 0.013, 0.014), roughness=0.32, shine=0.5)
    bt.paint("black_edge", (0.05, 0.05, 0.053), roughness=0.3, shine=0.7)
    bt.paint("print", (0.10, 0.10, 0.11), roughness=0.6)
    for name in ("clear_wall", "clear_edge", "clear_sheet", "milky", "milky_edge"):
        bt.material(name).use_backface_culling = True       # one skin for each side of a wall is enough


class Skin:
    """Points and faces, collected for one material."""

    def __init__(self):
        self.points, self.faces = [], []

    def add(self, points):
        self.points += points
        return list(range(len(self.points) - len(points), len(self.points)))

    def between(self, one, other):
        """A closed strip. Its front is where `one` lies to the right when one goes along it, seen from outside."""
        n = len(one)
        self.faces += [(one[i], one[(i + 1) % n], other[(i + 1) % n], other[i]) for i in range(n)]

    def thing(self, name, material):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.points, [], self.faces)
        mesh.validate()
        thing = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(thing)
        return bt.set_material(thing, material)


def circle(x, y, r, z, sides=SIDES):
    return [(x + r * math.cos(2 * math.pi * k / sides), y + r * math.sin(2 * math.pi * k / sides), z) for k in range(sides)]


def outline(box, z, radius, cut=0.0, cuts=()):
    """Counter-clockwise around a box (x0, y0, x1, y1); its corners are round, or cut off if they stand in `cuts`."""
    x0, y0, x1, y1 = box
    points = []
    for name, x, y, turn in zip(CORNERS, (x0, x1, x1, x0), (y0, y0, y1, y1), (180, 270, 0, 90)):
        inward = (1 if x == x0 else -1, 1 if y == y0 else -1)
        for k in range(ROUND):
            share = k / (ROUND - 1)
            if name in cuts:
                along = (cut * share, cut * (1 - share)) if turn in (180, 0) else (cut * (1 - share), cut * share)
                points.append((x + inward[0] * along[0], y + inward[1] * along[1], z))
            else:
                a = math.radians(turn + 90 * share)
                points.append((x + inward[0] * radius + radius * math.cos(a), y + inward[1] * radius + radius * math.sin(a), z))
    return points


def shrunk(box, by):
    return box[0] + by, box[1] + by, box[2] - by, box[3] - by


def middles(v):
    """Middle of every well, from A1 in the back left corner."""
    (x, y), (columns, rows) = v["A1"], v["count"]
    return [(x + c * v["pitch"], y - r * v["pitch"]) for c in range(columns) for r in range(rows)]


def sheet(skin, z, edge, holes, pitch, up):
    """A flat face with round holes: a square with a hole around each well, and a frame from there to `edge`."""
    half = pitch / 2
    for x, y, r in holes:
        ring = skin.add(circle(x, y, r, z))
        square = []
        for k in range(SIDES):
            c, s = math.cos(2 * math.pi * k / SIDES), math.sin(2 * math.pi * k / SIDES)
            far = half / max(abs(c), abs(s))
            square.append((x + far * c, y + far * s, z))
        skin.between(*((skin.add(square), ring) if up else (ring, skin.add(square))))
    xs, ys = [h[0] for h in holes], [h[1] for h in holes]
    field = [(min(xs) - half, min(ys) - half, z), (max(xs) + half, min(ys) - half, z), (max(xs) + half, max(ys) + half, z), (min(xs) - half, max(ys) + half, z)]
    flat(skin, [edge, field], up)


def flat(skin, loops, up):
    """A flat face inside the first loop and outside the others."""
    points = [p for loop in loops for p in loop]
    index = skin.add(points)
    for face in tessellate_polygon([[Vector(p) for p in loop] for loop in loops]):
        a, b, c = (Vector(points[i]) for i in face)
        turned = (b - a).cross(c - a).z
        if abs(turned) > 1e-9:
            skin.faces.append(tuple(index[i] for i in (face if (turned > 0) == up else reversed(face))))


def radii(pieces, steps=4):
    """The wall inside as (height, radius) from the lowest point up. A sphere becomes some steps; a bend that nobody can see is left out."""
    found = [(0.0, 0.0)]
    for piece in pieces:
        for k in range(steps + 1):
            share = 1 - math.cos(math.pi / 2 * k / steps) if isinstance(piece, shapes.Sphere) else k // steps
            height = piece.low + (piece.high - piece.low) * share
            if (height, piece.radius(height)) != found[-1]:
                found.append((height, piece.radius(height)))
    flat_floor = found[1:2] if found[1][0] == 0 else []
    return found[:1] + flat_floor + _simpler(found[len(flat_floor):])[1:]


def _simpler(line, seen=0.1):
    """The same line with fewer points: none of those left out was more than `seen` mm beside it."""
    (z0, r0), (z1, r1) = line[0], line[-1]
    long = math.hypot(z1 - z0, r1 - r0)
    beside = [abs((z1 - z0) * (r - r0) - (r1 - r0) * (z - z0)) / long for z, r in line]
    worst = max(range(len(line)), key=beside.__getitem__)
    return [line[0], line[-1]] if beside[worst] <= seen else _simpler(line[:worst + 1], seen)[:-1] + _simpler(line[worst:], seen)


def wells(v, wall, edge, own_floor=True, floor_thick=None):
    """The wells: their inside, their rim, and what is seen of them from outside."""
    inside = radii(shapes.piled(v["inside"]))
    top, floor = v["height"], v["well floor"]
    outside = [(d / 2, top + z) for d, z in v["well outside"]]
    if own_floor and floor_thick is not None:                   # a flat plate with a floor of its own for each well
        outside = [*outside[:-1], (outside[-1][0], floor - floor_thick)]
        outside[-2] = (outside[-2][0], floor - floor_thick + 0.6)
    deck = top - v["deck recess"] if "deck recess" in v else v["frame top"]
    for x, y in middles(v):
        rings = [wall.add(circle(x, y, r, floor + h)) for h, r in inside if r > 0]
        if own_floor:
            if inside[1][0] == 0:                               # a flat floor
                wall.faces.append(tuple(rings[0]))
            else:
                lowest = wall.add([(x, y, floor)])[0]
                wall.faces += [(lowest, rings[0][i], rings[0][(i + 1) % SIDES]) for i in range(SIDES)]
        for low, high in zip(rings, rings[1:]):
            wall.between(high, low)                             # one looks at it from the middle
        if outside[0][0] < v["pitch"] / 2 - 0.05:               # a rim of its own that stands over the deck
            r_in, r_out = inside[-1][1], outside[0][0]
            lines = [edge.add(circle(x, y, r, z)) for r, z in ((r_in, top), (r_out - 0.15, top), (r_out, top - 0.15), (r_out, deck)) if "frame top" not in v or z != top - 0.15]
            for inner, outer in zip(lines, lines[1:]):
                edge.between(outer, inner)
        lines = [wall.add(circle(x, y, r, z, SIDES_OUTSIDE)) for r, z in outside if z < deck - 0.3]
        first = wall.add(circle(x, y, outside[1][0] if len(lines) else outside[0][0], min(deck - 0.3, outside[1][1]) if "frame top" in v else deck - v["deck thickness"], SIDES_OUTSIDE))
        lines = [first, *lines]
        for high, low in zip(lines, lines[1:]):
            wall.between(low, high)
        if own_floor:
            wall.faces.append(tuple(reversed(lines[-1])))


def letters(v, material, z, thick, row_x, column_y, size):
    (x, y), (columns, rows) = v["A1"], v["count"]
    out = [bt.text("ABCDEFGH"[r], size, (row_x, y - r * v["pitch"], z), normal="z", up="y", thick=thick, material=material, detail=1) for r in range(rows)]
    return out + [bt.text(str(c + 1), size, (x + c * v["pitch"], column_y, z), normal="z", up="y", thick=thick, material=material, detail=1) for c in range(columns)]


def shell(v, body, edge):
    """The body of a plate that stands on a flange: outside, rim, deck, and the hollow below."""
    x, y = v["shift"]
    box = (x, y, x + v["length"], y + v["width"])
    step, draft, rim, top, flange = v["flange step"], v["draft"], v.get("rim width", 0), v["height"], v["flange height"]
    looks = dict(cut=v["corner cut"], cuts=v["cut corners"])
    foot, round_ = outline(box, 0, 3.0), 2.0
    lines = [foot, outline(box, flange - 0.25, 3.0), outline(shrunk(box, 0.25), flange, 2.8)]
    lines += [outline(shrunk(box, step), flange, round_, **looks), outline(shrunk(box, step + draft), top - 0.2, round_, **looks)]
    index = [body.add(line) for line in lines]
    for low, high in zip(index, index[1:]):
        body.between(low, high)
    return box, looks, index[0], index[-1], lines[-1]


def microplate(v, wall_colour, edge_colour, print_colour, sheet_below=False, floor_thick=None):
    body, edge = Skin(), Skin()
    box, looks, foot, _, last = shell(v, body, edge)
    step, draft, rim, top, deck = v["flange step"], v["draft"], v["rim width"], v["height"], v["height"] - v["deck recess"]
    inner = outline(shrunk(box, step + draft + rim), deck, 1.2, **looks)
    if v["deck recess"]:
        rims = [edge.add(line) for line in (last, outline(shrunk(box, step + draft + 0.2), top, 1.9, **looks), outline(shrunk(box, step + draft + rim), top, 1.2, **looks), inner)]
        for low, high in zip(rims, rims[1:]):
            edge.between(low, high)
        holes, hole = middles(v), v["well outside"][0][0] / 2
        surface = body
    else:
        rims = [edge.add(line) for line in (last, outline(shrunk(box, step + draft + 0.2), top, 1.9, **looks))]
        edge.between(*rims)
        inner = outline(shrunk(box, step + draft + 0.2), top, 1.9, **looks)
        holes, hole = middles(v), shapes.piled(v["inside"])[-1].r_high
        surface = edge
    sheet(surface, deck, inner, [(x, y, hole) for x, y in holes], v["pitch"], up=True)
    # the hollow below: under the deck, down the shell, out over the flange, down to the foot
    thick, below = 0.98, deck - v["deck thickness"]
    hollow = [outline(shrunk(box, step + draft + thick), below, 1.0, **looks), outline(shrunk(box, step + thick), v["flange height"] - 1.1, 1.0, **looks),
              outline(shrunk(box, thick), v["flange height"] - 1.1, 2.0), outline(shrunk(box, thick), 0, 2.0)]
    sheet(body, below, hollow[0], [(x, y, min(v["well outside"][1][0] / 2, v["pitch"] / 2 - 0.02)) for x, y in holes], v["pitch"], up=False)
    index = [body.add(line) for line in hollow] + [foot]
    for high, low in zip(index, index[1:]):
        body.between(high, low)
    wells(v, body, edge, own_floor=not sheet_below, floor_thick=floor_thick)
    things = [body.thing("body", wall_colour), edge.thing("edge", edge_colour)]
    if sheet_below:
        xs, ys = zip(*holes)
        things.append(bt.box("sheet", (max(xs) - min(xs) + 9.4, max(ys) - min(ys) + 9.4, v["floor thickness"]), (min(xs) - 4.7, min(ys) - 4.7, v["well floor"] - v["floor thickness"]), material="clear_sheet"))
    row_x = box[0] + (step + draft + rim + v["A1"][0] - v["well outside"][0][0] / 2) / 2 - box[0] / 2 + 0.3
    column_y = (box[3] - step - draft - rim + v["A1"][1] + v["well outside"][0][0] / 2) / 2
    return things + letters(v, print_colour, deck, 0.3 if v["deck recess"] else 0.12, row_x, column_y, 2.0)


def pcr_plate(v):
    """Eppendorf: thin wells in a frame that three pairs of notches divide."""
    body, edge = Skin(), Skin()
    box = (0, 0, v["length"], v["width"])
    wide, deep, narrow = v["notch"]

    def frame(inset, z):
        points = outline(shrunk(box, inset), z, 1.0, cut=v["corner cut"], cuts=v["cut corners"])
        corner = {n: points[i * ROUND:(i + 1) * ROUND] for i, n in enumerate(CORNERS)}
        def cuts(y, inward, order):
            return [(m + side * w / 2, y + inward * d, z) for m in order for side, w, d in
                    ((-1, wide, 0), (-1, narrow, deep), (1, narrow, deep), (1, wide, 0))[::1 if inward > 0 else -1]]
        return corner["H1"] + cuts(inset, 1, v["notches"]) + corner["H12"] + corner["A12"] + cuts(v["width"] - inset, -1, v["notches"][::-1]) + corner["A1"]

    low, high = v["frame bottom"], v["frame top"]
    lines = [frame(0.0, low), frame(0.0, high - 0.25), frame(0.25, high)]
    index = [edge.add(line) for line in lines]
    for one, other in zip(index, index[1:]):
        edge.between(one, other)
    holes = [(x, y, v["well outside"][1][0] / 2 - 0.02) for x, y in middles(v)]
    sheet(edge, high, lines[-1], holes, v["pitch"], up=True)
    sheet(edge, low, lines[0], [(x, y, v["well outside"][2][0] / 2) for x, y, _ in holes], v["pitch"], up=False)
    wells(v, body, edge)
    return [body.thing("wells", "clear_wall"), edge.thing("frame", "clear_edge"), *letters(v, "print", high, 0.12, 5.0, 78.3, 1.9)]


def trough_plate(v):
    """NEST: one trough, a wide flat rim, and the small pits in the floor."""
    body, edge = Skin(), Skin()
    box, looks, foot, _, last = shell(v, body, edge)
    top, floor = v["height"], v["well floor"]
    middle = (v["A1"][0] - 4.5 + 54, v["A1"][1] + 4.5 - 36)
    span = lambda size, z: outline((middle[0] - size[0] / 2, middle[1] - size[1] / 2, middle[0] + size[0] / 2, middle[1] + size[1] / 2), z, 0.05)
    rim = outline(shrunk(box, v["flange step"] + v["draft"] + 0.2), top, 1.9, **looks)
    edge.between(edge.add(last), edge.add(rim))
    mouth = span(v["trough at the rim"], top)
    flat(edge, [rim, mouth], True)
    pits_top = floor + v["pit depth"]
    body.between(body.add(mouth), body.add(span(v["trough at the floor"], pits_top)))
    for piece in shapes.trough_with_pits(v["depth"], v["trough at the rim"], v["trough at the floor"], v["pit depth"], v["pit"], v["pit floor"], v["pitch"], v["count"])[:-1]:
        for (a, b), (c, d) in zip(piece.x_low, piece.x_high):
            for (e, f), (g, h) in zip(piece.y_low, piece.y_high):
                at = lambda x, y, z: (middle[0] + x, middle[1] + y, floor + z)
                below = edge.add([at(a, e, piece.low), at(b, e, piece.low), at(b, f, piece.low), at(a, f, piece.low)])
                edge.between(edge.add([at(c, g, piece.high), at(d, g, piece.high), at(d, h, piece.high), at(c, h, piece.high)]), below)
                if piece.low == 0:
                    edge.faces.append(tuple(below))
    # below and between the walls it is hollow, with ribs
    under = [span([s + 2 for s in v["trough at the rim"]], top - 1.2), span([s + 2 for s in v["trough at the floor"]], floor - v["floor thickness"])]
    outer = [outline(shrunk(box, v["flange step"] + v["draft"] + 1.2), top - 1.2, 1.0, **looks), outline(shrunk(box, v["flange step"] + 1.2), v["flange height"] - 1.2, 1.0, **looks),
             outline(shrunk(box, 1.2), v["flange height"] - 1.2, 2.0), outline(shrunk(box, 1.2), 0, 2.0)]
    index = [body.add(line) for line in outer] + [foot]
    for high, low in zip(index, index[1:]):
        body.between(high, low)
    body.between(body.add(under[1]), body.add(under[0]))
    flat(body, [outer[0], under[0]], False)
    flat(body, [under[1]], False)
    ribs = []
    long, wide = [(size - inner) / 2 - 1 - 2.8 for size, inner in zip((v["length"], v["width"]), v["trough at the rim"])]     # from wall to wall
    for k in range(1, 6):                           # as on the maker's pictures: five to a long side, about as wide apart on the short one
        x = box[0] + v["length"] * k / 6
        ribs += [bt.box("rib", (0.9, wide, top - 6), (x, y, 4.6), material="milky") for y in (2.9, v["width"] - 2.9 - wide)]
    for k in range(1, 5):
        y = box[1] + v["width"] * k / 5
        ribs += [bt.box("rib", (long, 0.9, top - 6), (x, y, 4.6), material="milky") for x in (2.9, v["length"] - 2.9 - long)]
    return [body.thing("body", "milky"), edge.thing("rim and pits", "milky_edge"), *ribs]


def build(folder):
    bt.start()
    colours()
    v = bt.load_spec(folder)["values"]
    glbs = {}
    if folder.name == "corning_96_flat":
        glbs["plate_clear.glb"] = microplate(v, "clear_wall", "clear_edge", "clear_edge", floor_thick=v["floor thickness, clear plate"])
        shown = bt.export("plate_clear", glbs["plate_clear.glb"], folder / "plate_clear.glb")
        pictures(folder, shown, "clear_")
        bt.start()
        colours()
        things = microplate(v, "black_ps", "black_edge", "black_edge", sheet_below=True)
    elif folder.name == "falcon_96_u":
        things = microplate(v, "clear_wall", "clear_edge", "clear_edge")
    elif folder.name == "axygen_96_v":
        things = microplate(v, "milky", "milky_edge", "milky_edge")
    elif folder.name == "eppendorf_96_pcr":
        things = pcr_plate(v)
    else:
        things = trough_plate(v)
    shown = bt.export("plate", things, folder / "plate.glb")
    pictures(folder, shown, "")
    bt.measure(folder)


def pictures(folder, shown, prefix):
    if "--render" in bt.arguments():
        bt.render(folder / "preview" / f"{prefix}corner.png", (-28, 40), [shown], lens=80)


names = [a for a in bt.arguments() if not a.startswith("--")] or [p.parent.name for p in sorted(HERE.glob("*/spec.json"))]
for name in names:
    build(HERE / name)
