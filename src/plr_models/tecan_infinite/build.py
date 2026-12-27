"""Builds the GLB files of the Tecan Infinite M Plex from spec.json. Start it with Blender, see ../common/README.md.

The front is one curved surface with an arrow pressed into it. The front panel, the small door and the flap are pieces of that
same surface, so the arrow runs on over the gaps, as on the real machine. `surface` gives its depth at every place.
The tray is drawn inside the machine; it slides to the front (-y).
"""

import json
import math
import pathlib
import sys

import bmesh
import bpy

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "common"))
import blender_tools as bt

spec = bt.load_spec(HERE)
v = spec["values"]
motion = {m["part"]: m for m in spec["motions"]}
WIDE, DEEP, TOP, FOOT = v["width"], v["depth"], v["body top"], v["foot height"]
MIDDLE = (TOP + FOOT) / 2
GAP, RIM, PANEL = v["gap around the panels"], v["rim of the housing"], v["panel thickness"]
LEFT, RIGHT = v["opening left right"]
LOW, HIGH = v["opening bottom top"]
DOOR_RIGHT, DOOR_TOP = v["door opening right top"]

bt.start()
FRONT = bt.paint("front_black", (0.020, 0.021, 0.024), roughness=0.55, shine=0.35)
UPPER = bt.paint("front_black_upper", (0.040, 0.041, 0.045), roughness=0.50, shine=0.35)      # the sides of the arrow catch the light differently;
LOWER = bt.paint("front_black_lower", (0.014, 0.0145, 0.017), roughness=0.55, shine=0.35)     # own colours also keep the edges between them sharp
INNER = bt.paint("front_black_inner", (0.0185, 0.0195, 0.022), roughness=0.55, shine=0.35)
PULL_DARK = bt.paint("finger_pull_upper", (0.0095, 0.0098, 0.011), roughness=0.55, shine=0.2)
PULL_LIGHT = bt.paint("finger_pull_lower", (0.060, 0.061, 0.066), roughness=0.45, shine=0.35)
EDGE = bt.paint("lit_edge", (0.062, 0.063, 0.068), roughness=0.32)          # the rounded rims shine: they make this black machine readable
PANEL_EDGE = bt.paint("lit_edge_of_the_front", (0.040, 0.041, 0.045), roughness=0.36, shine=0.7)
COVER_EDGE = bt.paint("lit_edge_of_the_cover", (0.052, 0.053, 0.057), roughness=0.40, shine=0.6)
SEAM = bt.paint("seam_black", (0.0015, 0.0015, 0.0016), roughness=0.95, shine=0.0)
METAL = bt.paint("dull_metal", (0.11, 0.11, 0.115), metallic=0.3, roughness=0.5)
GOLD = bt.paint("contact_gold", (0.42, 0.30, 0.10), metallic=0.3, roughness=0.45)
COVER = bt.paint("cover_black", (0.030, 0.031, 0.034), roughness=0.62, shine=0.35)
TRAY = bt.paint("tray_black", (0.022, 0.022, 0.024), roughness=0.50, shine=0.35)
HOOD = bt.paint("tray_hood_black", (0.028, 0.028, 0.030), roughness=0.42, shine=0.35)
BLACK, DARK = bt.paint("matt_black", (0.012, 0.012, 0.013), roughness=0.65, shine=0.2), "dark_inside"
WHITE = bt.paint("corner_white", (0.72, 0.73, 0.74), roughness=0.45)
YELLOW = bt.paint("warning_yellow", (0.78, 0.62, 0.02), roughness=0.5)
ZINC = bt.paint("zinc", (0.42, 0.42, 0.41), metallic=0.15, roughness=0.45)          # bright metal turns black in the viewer
RED = bt.paint("dot_red", (0.60, 0.03, 0.03), roughness=0.5)

# ---------------------------------------------------------------------------------------------------- the front surface
z_out_low, z_in_low, z_in_high, z_out_high = v["arrow at the left edge"]
at_edge, at_corner = v["arrow depth"]
corner, tip = tuple(v["arrow inner corner"]), tuple(v["arrow tip"])
ARROW = {       # three facets, each a triangle or four corners: (x, z, depth)
    UPPER: [(0, z_out_high, 0), (0, z_in_high, at_edge), (*corner, at_corner), (*tip, 0)],
    LOWER: [(0, z_out_low, 0), (*tip, 0), (*corner, at_corner), (0, z_in_low, at_edge)],
    INNER: [(0, z_in_low, at_edge), (*corner, at_corner), (0, z_in_high, at_edge)],
}
pull_top, pull_tip, pull_low = (tuple(p) for p in v["finger pull"])
PULL_DEEP = (pull_top[0], pull_tip[1])      # the deepest point of the finger pull, at the left edge of the small door
PULL = {        # what is seen of it: the upper half dark, a lit line along its lower edge, the lower half light
    PULL_LIGHT: [pull_top, pull_tip, pull_low],
    PULL_DARK: [(pull_top[0] + 0.1, pull_top[1] - 1.1), (pull_tip[0] - 3.2, pull_tip[1] + 0.35), (pull_top[0] + 0.1, pull_tip[1] + 0.35)],
}


def side(p, a, b):
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def inside(p, points):
    signs = [side(p, a, b) for a, b in zip(points, points[1:] + points[:1])]
    return all(s > -1e-6 for s in signs) or all(s < 1e-6 for s in signs)


def on_triangle(p, a, b, c):
    """Depth at p of the plane through three corners (x, z, depth)."""
    area = side(c, a, b)
    return (a[2] * side(p, b, c) + b[2] * side(p, c, a) + c[2] * side(p, a, b)) / area


def facet(p):
    """Material and depth of the arrow at (x, z); None outside of it."""
    for name, corners in ARROW.items():
        flat = [c[:2] for c in corners]
        if inside(p, flat):
            triangles = [corners[:3]] if len(corners) == 3 else ([corners[0], corners[1], corners[2]], [corners[0], corners[2], corners[3]])
            for triangle in triangles:
                if inside(p, [c[:2] for c in triangle]):
                    return name, on_triangle(p, *triangle)
    return None


def curve(x, z):
    return v["front curve sideways"] * (2 * x / WIDE - 1) ** 2 + v["front curve upwards"] * (2 * (z - MIDDLE) / (TOP - FOOT)) ** 2


def surface(x, z, arrow=True, pull=False):
    """How far the front lies behind its foremost point at (x, z)."""
    depth = curve(x, z)
    if arrow:
        depth += (facet((x, z)) or (None, 0))[1]
    if pull:
        for third in (pull_top, pull_low):
            triangle = [(*PULL_DEEP, v["finger pull depth"]), (*pull_tip, 0), (*third, 0)]
            if inside((x, z), [c[:2] for c in triangle]):
                return depth + on_triangle((x, z), *triangle)
    return depth


ROUND = 1.8                 # radius of the rounded rims along the gaps
ROUND_AT = (0.15, 0.6, 1.8)                 # where the rim has its own lines, counted from the edge


def to_edge(x, z, rims):
    """Distance to the closest edge. rims: (box, True) = the piece ends at this box, (box, False) = an opening in the piece."""
    ways = [math.inf]
    for (x0, z0, x1, z1), piece in rims:
        if piece:
            ways.append(min(x - x0, x1 - x, z - z0, z1 - z))
        else:
            ways.append(math.hypot(max(x0 - x, 0, x - x1), max(z0 - z, 0, z - z1)))
    return max(0.0, min(ways))


def rim_depth(x, z, rims):
    """How far the face falls back close to an edge."""
    away = to_edge(x, z, rims)
    return ROUND - math.sqrt(ROUND ** 2 - (ROUND - away) ** 2) if away < ROUND else 0.0


def slab(name, box, arrow=True, pull=False, lift=0.0, back=None, thick=PANEL, material=FRONT, steps=(18, 8), rims=(), lit=EDGE):
    """A plate whose face follows the front surface. box = (x0, z0, x1, z1). `back` = flat back at this y, or `thick` behind the face."""
    x0, z0, x1, z1 = shrink(box, -0.7) if rims else box         # `prism` then cuts the piece to its true size
    b = bmesh.new()
    b.faces.new([b.verts.new((x, 0, z)) for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))])
    lines = [((x0 + (x1 - x0) * i / steps[0], 0), (0, 1)) for i in range(1, steps[0])]
    lines += [((0, z0 + (z1 - z0) * i / steps[1]), (1, 0)) for i in range(1, steps[1])]
    edges = []
    if arrow:
        for corners in ARROW.values():
            edges += list(zip(corners, corners[1:] + corners[:1]))
    if pull:
        edges += [(a, c) for corners in PULL.values() for a, c in zip(corners, corners[1:] + corners[:1])]
    lines += [(a[:2], (c[0] - a[0], c[1] - a[1])) for a, c in edges if abs(c[0] - a[0]) > 1e-6]
    for rim, piece in rims:
        for away in ROUND_AT:
            out = away if piece else -away
            lines += [((x, 0), (0, 1)) for x in (rim[0] + out, rim[2] - out)] + [((0, z), (1, 0)) for z in (rim[1] + out, rim[3] - out)]
    for (px, pz), (dx, dz) in lines:
        length = math.hypot(dx, dz)
        bmesh.ops.bisect_plane(b, geom=[*b.verts, *b.edges, *b.faces], dist=0.02, plane_co=(px, 0, pz), plane_no=(-dz / length, 0, dx / length))
    slots = [material] + ([UPPER, LOWER, INNER] if arrow and material == FRONT else []) + ([PULL_DARK, PULL_LIGHT] if pull else []) + ([lit] if rims else [])
    for face in b.faces:
        middle = face.calc_center_median()
        found = facet((middle.x, middle.z)) if arrow and material == FRONT else None
        face.material_index = slots.index(found[0]) if found else 0
        if pull:
            for name_, corners in PULL.items():
                if inside((middle.x, middle.z), corners):
                    face.material_index = slots.index(name_)
        if rims and to_edge(middle.x, middle.z, rims) < ROUND * 0.95:
            face.material_index = slots.index(lit)
    bmesh.ops.triangulate(b, faces=b.faces)
    front = list(b.faces)
    depths = {vert: surface(vert.co.x, vert.co.z, arrow, pull) + rim_depth(vert.co.x, vert.co.z, rims) - lift for vert in b.verts}
    made = bmesh.ops.duplicate(b, geom=[*b.verts, *b.edges, *b.faces])
    pairs = {old: new for old, new in made["vert_map"].items() if old in depths}
    for old, new in pairs.items():
        old.co.y = depths[old]
        new.co.y = back if back is not None else surface(old.co.x, old.co.z, arrow, pull) + thick
    for face in made["geom"]:
        if isinstance(face, bmesh.types.BMFace):
            face.material_index = 0
    for edge in [e for face in front for e in face.edges if len(e.link_faces) == 1]:
        one, two = edge.verts
        if len(edge.link_faces) == 1:
            b.faces.new((one, two, pairs[two], pairs[one])).material_index = 0
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    mesh = bpy.data.meshes.new(name)
    b.to_mesh(mesh)
    b.free()
    for slot in slots:
        mesh.materials.append(bt.material(slot))
    thing = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(thing)
    return thing


def prism(name, box, radius, y=(-30, 60), material=FRONT):
    """A block through the front with rounded corners, to cut or to keep a piece of it. The new walls get its material."""
    x0, z0, x1, z1 = box
    return bt.plate(name, (x1 - x0, y[1] - y[0], z1 - z0), (x0, y[0], z0), corner=radius, edge=0, axis="y", segments=5, material=material)


def shrink(box, by):
    return (box[0] + by, box[1] + by, box[2] - by, box[3] - by)


def on_front(thing, lift=0.35):
    """Bend something drawn flat at y = 0 onto the front surface."""
    for vertex in thing.data.vertices:
        vertex.co.y += surface(vertex.co.x, vertex.co.z) - lift + 0.05
    thing.data.update()
    return thing


def sheet(name, outline, material, lift=0.3, thick=0.8, steps=(18, 8)):
    """A thin label with this (x, z) outline on the front."""
    xs, zs = [p[0] for p in outline], [p[1] for p in outline]
    piece = slab(name, (min(xs) - 1, min(zs) - 1, max(xs) + 1, max(zs) + 1), lift=lift, thick=thick, material=material, steps=steps)
    return bt.common(piece, bt.extrude("outline", outline, 90, (0, -30, 0), "y", material=material))


def smooth(points, steps=5):
    """A curve through all points (Catmull-Rom)."""
    around = [points[0], *points, points[-1]]
    out = []
    for p0, p1, p2, p3 in zip(around, around[1:], around[2:], around[3:]):
        for k in range(steps):
            t = k / steps
            out.append(tuple(0.5 * (2 * p1[j] + (p2[j] - p0[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t * t
                                    + (3 * p1[j] - p0[j] - 3 * p2[j] + p3[j]) * t ** 3) for j in (0, 1)))
    return [*out, tuple(points[-1])]


def rounded(points, radius, steps=4):
    """The outline with round corners. radius: one number, or one for each corner."""
    radii = radius if isinstance(radius, (list, tuple)) else [radius] * len(points)
    out = []
    for i, p in enumerate(points):
        before, after, r = points[i - 1], points[(i + 1) % len(points)], radii[i]
        if r <= 0:
            out.append(tuple(p))
            continue
        one, two = ((q[0] - p[0], q[1] - p[1]) for q in (before, after))
        n1, n2 = math.hypot(*one), math.hypot(*two)
        half = math.acos(max(-1, min(1, (one[0] * two[0] + one[1] * two[1]) / n1 / n2))) / 2
        reach = min(r / math.tan(half), n1 * 0.49, n2 * 0.49)
        a, c = (p[0] + one[0] / n1 * reach, p[1] + one[1] / n1 * reach), (p[0] + two[0] / n2 * reach, p[1] + two[1] / n2 * reach)
        for k in range(steps + 1):
            t = k / steps
            out.append(tuple((1 - t) ** 2 * a[j] + 2 * t * (1 - t) * p[j] + t * t * c[j] for j in (0, 1)))
    return out


# ---------------------------------------------------------------------------------------------------- housing
body = []
seam_y = v["seam of the front frame"]
whole = (0, FOOT, WIDE, TOP)
tunnel_end = v["tray tunnel end"]
bay = (153, 95.5, 223.5, 178)               # room behind the small door
BAY_END = 72

frame = slab("front frame", whole, arrow=False, back=seam_y, material=COVER, rims=[(whole, True)], lit=COVER_EDGE)
bt.common(frame, prism("round", whole, 4, material=COVER))
bt.cut(frame, prism("room for the panel", shrink(whole, RIM), 3, material=COVER))
body.append(frame)

cover = bt.box("cover", (WIDE - 1.6, DEEP - 1 - seam_y - 0.6, TOP - 0.6 - FOOT), (0.8, seam_y + 0.6, FOOT), radius=3.5, segments=3, material=COVER,
               edges="y")
port = v["injector port"]
bt.cut(cover, bt.box("tunnel", (164, tunnel_end, 61.5), (152, 0, 30.5)), inside=DARK)
bt.cut(cover, bt.box("bay", (bay[2] - bay[0], BAY_END, bay[3] - bay[1]), (bay[0], 0, bay[1])), inside=BLACK)
bt.cut(cover, bt.cylinder("port", v["injector port radius"], 20, (*port, TOP - 8), sides=48), inside=DARK)
button = [tuple(p) for p in v["button corners"]]
bt.cut(cover, bt.extrude("button bed", rounded(button, 3), 20, (0, 0, TOP - 1.6)), inside=BLACK)
body.append(cover)
body.append(bt.box("seam", (WIDE - 3, 3, TOP - FOOT - 3), (1.5, seam_y - 1.5, FOOT + 1.5), material=DARK))
bt.cut(body[-1], bt.box("tunnel", (164, 60, 61.5), (152, 0, 30.5)), bt.box("bay", (70.5, 60, 82.5), (bay[0], 0, bay[1])), inside=BLACK)

openings = [(LEFT, LOW, RIGHT, HIGH), (LEFT, LOW + 20, DOOR_RIGHT, DOOR_TOP)]
panel_box = shrink(whole, RIM + 0.6)
panel = slab("front panel", panel_box, steps=(26, 12), rims=[(panel_box, True), *((opening, False) for opening in openings)], lit=PANEL_EDGE)
bt.common(panel, prism("round", panel_box, 2.4))
bt.cut(panel, prism("flap opening", openings[0], 2.5), prism("door opening", openings[1], 2.5), inside=SEAM)
body.append(panel)

# the black room behind the two openings: walls with a step around them, as far as somebody can look in
for low, high, back, outer in (((152, 30.5), (316, 92), 28, (145, 26, 324, 94)), ((bay[0], bay[1]), (bay[2], bay[3]), 28, (146, 93.6, 230, 186))):
    walls = bt.box("walls", (outer[2] - outer[0], back - 19, outer[3] - outer[1]), (outer[0], 19, outer[1]), material=SEAM)
    body.append(bt.cut(walls, bt.box("room", (high[0] - low[0], 60, high[1] - low[1]), (low[0], 0, low[1])), inside=SEAM))
# A frame with stepped corners stands a little behind the front. Its lit rim is what is seen of it; a plate must pass under it.
rim_left, rim_right = v["inner rim left right"]
rim_top, rim_y = v["inner rim top"], v["inner rim depth"]
way_of_flap = 47                            # below this height the open flap needs the room


def stepped(grow, low):
    """The outline of the frame, larger by `grow`."""
    x0, x1, z = rim_left - grow, rim_right + grow, rim_top + grow
    return [(x0, low), (x0, z - 6), (x0 + 3.5, z - 4), (x0 + 6, z), (x1 - 6, z), (x1 - 3.5, z - 4), (x1, z - 6), (x1, low)]


step = bt.box("step", (173, 2.6, 93 - way_of_flap), (147, 12.6, way_of_flap), material=SEAM)
body.append(bt.cut(step, bt.extrude("notched", stepped(0, 20), 40, (0, 0, 0), "y"), inside=SEAM))
rim_line = bt.extrude("rim of the step", stepped(0.6, way_of_flap), 5, (0, rim_y, 0), "y", material=bt.paint("step_rim", (0.042, 0.042, 0.045), roughness=0.45, shine=0.6))
body.append(bt.cut(rim_line, bt.extrude("notched", stepped(0, 20), 40, (0, 0, 0), "y"), inside=SEAM))
body.append(bt.box("window of a sensor", (33, 1.5, 3.4), (228, 20, 80), material=bt.paint("sensor_window", (0.055, 0.035, 0.028), roughness=0.4, shine=0.5)))
body += [bt.box("clip", (4, 3, 5), (x, 18.6, 79), material=BLACK) for x in (225, 260)]
body.append(bt.box("end of the tunnel", (166, 2, 63), (151, tunnel_end - 3, 30), material=DARK))

# print on the front
line = smooth([tuple(p) for p in v["white corner line"]])
top_z, right_x = line[0][1], line[-1][0]
body.append(sheet("white corner", [*line, (right_x, top_z - 3), (right_x - 0.9, top_z - 0.9), (right_x - 3, top_z)], WHITE))


def print_line(words, left, right, height, z, material, bold, font):
    """Text stretched to its true width, on the front."""
    letters = bt.text(words, height, (left, 0, z), align="left", bold=bold, material=material, font=font)
    (x0, _, _), (x1, _, _) = bt.bounds(letters)
    return bt.scale(letters, ((right - left) / (x1 - x0), 1, 1), (x0, 0, 0))


body.append(on_front(print_line("INFINITE M PLEX", *v["name left right"], v["name height"], v["name centre height"], "print_white", 0.6, "Inter.woff2")))
x, z, r = v["name dot"]
body.append(on_front(bt.cylinder("dot", r, 0.3, (x, 0.05, z), "-y", sides=20, material=RED)))
body.append(on_front(print_line(bt.serif("TECAN"), *v["maker left right"], v["maker height"], v["maker centre height"], "print_black", -0.22, "NotoSansMath-Regular.woff2"), lift=0.6))
(lx, l_top), (_, l_low), (l_tip, l_mid) = v["light"]         # read at the round corners; 1.1 mm further out the straight sides meet
light = rounded([(lx, l_top + 1.1), (lx, l_low - 1.1), (l_tip + 1.1, l_mid)], 1.6)
body.append(sheet("unlit light", light, "lamp_off", lift=0.2, steps=(1, 1)))
bt.set_material(body[-1], bt.paint("light_unlit", (0.66, 0.68, 0.69), roughness=0.35))

# on top: button for the tray, port for the injectors with its dummy
flat = [(button[0][0] + 2.9, button[0][1] + 1.2), (button[1][0] - 1.2, button[1][1] + 1.2), (button[2][0] - 1.2, button[2][1] - 2.9)]
body.append(bt.extrude("button frame", rounded(flat, 2), 2.0, (0, 0, TOP - 2.3), edge=0.4, material=WHITE))
key = [(flat[0][0] + 11, flat[0][1] + 4.4), (flat[1][0] - 4.4, flat[1][1] + 4.4), (flat[2][0] - 4.4, flat[2][1] - 11)]
body.append(bt.extrude("button", rounded(key, 1.4), 1.0, (0, 0, TOP - 0.6), edge=0.4, material=bt.paint("button_grey", (0.62, 0.63, 0.64), roughness=0.4)))
gap = [(key[0][0] - 1.4, key[0][1] - 0.6), (key[1][0] + 0.6, key[1][1] - 0.6), (key[2][0] + 0.6, key[2][1] + 1.4)]
body.append(bt.extrude("gap of the button", rounded(gap, 1.8), 0.6, (0, 0, TOP - 0.55), material="mid_grey"))
kx, ky = key[1][0] - 6.5, key[1][1] + 6
body.append(bt.extrude("sign", [(kx - 2.2, ky + 1.2), (kx + 2.2, ky + 1.2), (kx, ky + 4.6)], 0.15, (0, 0, TOP + 0.38), material="mid_grey"))
body.append(bt.box("sign", (4.4, 0.9, 0.15), (kx - 2.2, ky - 0.6, TOP + 0.38), material="mid_grey"))
body.append(bt.cylinder("bed of the dummy", 19.6, 6, (*port, TOP - 8), edge=1.5, sides=48, material=COVER))
body.append(bt.cylinder("injector dummy", v["injector dummy radius"] - 2.2, 8 + v["injector dummy height"], (*port, TOP - 8), edge=0.9, sides=48, top_radius=v["injector dummy radius"], material=COVER))
body.append(bt.feet([(x, y) for x in v["feet sideways"] for y in v["feet front back"]], v["foot radius"], FOOT + 0.5))

# ---------------------------------------------------------------------------------------------------- back
back_y = DEEP - 1
plate_shape = rounded([tuple(p) for p in v["rear panel corners"]], [0, 0, 9, 9])
rear = bt.extrude("rear panel", plate_shape, 2, (0, back_y - 1, 0), "y", edge=0.3, material=COVER)
x0, x1, z0, z1 = v["rear slots"]
bt.vents(rear, x1 - x0, z1 - z0, 4, ((x0 + x1) / 2, DEEP, (z0 + z1) / 2), "y", slot=5, depth=1.7)
size = v["rear fan size"]
for x, z in v["rear fans"]:
    bt.cut(rear, bt.box("hole", (size - 7, 5, size - 13), (x - (size - 7) / 2, DEEP - 1.7, z - (size - 13) / 2)), inside=DARK)
body.append(rear)
for x, z in v["rear fans"]:
    for radius in (4.5, 9.5, 14.5):
        body.append(bt.tube("ring", radius + 0.8, radius - 0.8, 1.2, (x, DEEP - 1.2, z), "y", sides=32, material=ZINC))
    for turn in (45, 135):
        body.append(bt.turn(bt.box("arm", (size + 1.5, 0.9, 1.6), (x - (size + 1.5) / 2, DEEP - 1.2, z - 0.8), material=ZINC), turn, "y", (x, 0, z)))
    for dx in (-15, 15):
        for dz in (-15, 15):
            body.append(bt.cylinder("screw", 3, 0.95, (x + dx, DEEP - 1, z + dz), "y", 0.3, 14, material=ZINC))

x0, x1 = v["filter left right"]
z0, z1 = v["filter bottom top"]
deep, bar = v["filter depth"], 4.2
grid = bt.plate("filter", (x1 - x0, deep + 1, z1 - z0), (x0, back_y, z0), corner=4, edge=1.2, axis="y", segments=4, material=BLACK)
cx, cz, half = (x0 + x1) / 2, (z0 + z1) / 2, (x1 - x0) / 2 - 4
end_y = DEEP + deep
wells = []
for sx in (-1, 1):
    for sz in (-1, 1):          # in each quarter: a corner piece and a strip next to the middle star
        inner = [(1.8, 7), (7, 1.8), (22.5, 1.8), (1.8, 22.5)]
        outer = [(1.8, 27), (27, 1.8), (half, 1.8), (half, half - 6), (half - 6, half), (1.8, half)]
        for shape in (inner, outer):
            points = [(cx + sx * a, cz + sz * c) for a, c in shape]
            wells.append(bt.extrude("well", points, 8, (0, end_y - 4, 0), "y"))
bt.cut(grid, *wells, inside=bt.paint("filter_fleece", (0.22, 0.22, 0.21), roughness=0.95))
body.append(grid)

x0, x1, z0, z1 = v["mains inlet"]
mx = (x0 + x1) / 2
inlet = bt.plate("mains inlet", (x1 - x0, 2.6, z1 - z0), (x0, DEEP - 2.6 + 1.6, z0), corner=3, edge=0.6, axis="y", segments=4, material=BLACK)
bt.cut(inlet, bt.plate("socket", (25, 6, 15), (mx - 12.5, DEEP - 0.6, z0 + 3), corner=3, edge=0, axis="y"), inside=DARK)
body.append(inlet)
for dx, dz in ((-7, 1.5), (0, -1.5), (7, 1.5)):
    body.append(bt.box("pin", (2, 1.4, 4), (mx + dx - 1, DEEP - 0.8, z0 + 8.5 + dz), material=ZINC))
body.append(bt.box("switch", (22, 2.2, 10.5), (mx - 11, DEEP + 1, z1 - 15), 0.8, 1, material="dark_grey"))
body.append(bt.box("on", (0.8, 0.1, 5), (mx + 5, DEEP + 3.2, z1 - 12.3), material="print_white"))
body.append(bt.tube("off", 2.4, 1.7, 0.1, (mx - 5.5, DEEP + 3.2, z1 - 9.8), "y", sides=16, material="print_white"))


def label(box, material="white_plastic"):
    a, c, low, high = box
    return bt.panel("label", c - a, high - low, ((a + c) / 2, DEEP, (low + high) / 2), "y", thick=0.15, corner=0.8, edge=0, material=material)


def small_print(words, height, x, z, align="left", bold=0.0, material="print_black"):
    return bt.text(words, height, (x, DEEP + 0.15, z), "y", align=align, bold=bold, material=material, detail=1, thick=0.1)


plate_box = v["name plate"]
right, high = plate_box[1] - 4, plate_box[3]
body += [label(plate_box), label(v["option plate"], "light_grey")]
body += [small_print("MODEL  INFINITE 200 PRO", 1.9, right, high - 12.5, bold=0.15),
         small_print("AC 100-120 / 220-240, 50/60 Hz", 1.6, right - 5, high - 26), small_print("150 VA", 1.6, right - 5, high - 21.5),
         small_print("Made in Austria", 1.5, right - 28, high - 30.5)]
def grey_line(long, height, x, z, material="light_grey"):
    """A line of print that cannot be read: no text of the maker's in this file."""
    return bt.box("print", (long, 0.1, height), (x - long, DEEP + 0.15, z - height / 2), material=material)


body += [grey_line(long, 1.0, right - 6, high - 3.5 - 2 * i, "mid_grey") for i, long in enumerate((22, 18, 20))]
for i in range(16):                         # a bar code that says nothing
    body.append(bt.box("bar", (0.7 + 0.5 * (i * 7 % 3), 0.1, 4), (plate_box[0] + 4 + 1.9 * i, DEEP + 0.15, high - 7), material="print_black"))
x, z, r = v["injector socket"]
body.append(bt.tube("injector socket", r, r - 1.6, 2, (x, DEEP - 1, z), "y", 0.3, 32, material=METAL))
body.append(bt.cylinder("socket", r - 1.6, 1.15, (x, DEEP - 1, z), "y", sides=32, material=DARK))
for angle in range(0, 360, 60):
    body.append(bt.cylinder("contact", 0.6, 0.3, (x + 3.4 * math.cos(math.radians(angle)), DEEP + 0.1, z + 3.4 * math.sin(math.radians(angle))), "y", sides=8, material=GOLD))
x0, x1, z0, z1 = v["usb socket"]
body.append(bt.box("usb", (x1 - x0, 1.8, z1 - z0), (x0, DEEP - 1, z0), 0.5, 1, material=ZINC))
body.append(bt.box("usb hole", (x1 - x0 - 3, 0.2, z1 - z0 - 5), (x0 + 1.5, DEEP + 0.75, z0 + 2.5), material=DARK))
for words, box in zip(("INJECTOR", "USB"), v["socket labels"]):
    body += [label(box), small_print(words, 2.0, (box[0] + box[1]) / 2, (box[2] + box[3]) / 2, "centre", 0.1)]
x0, x1, z0, z1 = v["seal"]
body.append(label((x0, x1, z0, z1), "yellow_plastic"))
body.append(small_print("ATTENTION !", 4.2, (x0 + x1) / 2, z1 - 7, "centre", 0.2))
body += [grey_line(long, 1.6, (x0 + x1 + long) / 2, z1 - 14.5 - 4.6 * i, "dark_grey") for i, long in enumerate((52, 42, 44))]
for (x, z, r), colour in zip(v["test marks"], ("blue_paint", "lamp_orange")):
    body.append(bt.turn(bt.cylinder("mark", r, 0.15, (x, DEEP, z), "y", sides=8, material=colour), 22.5, "y", (x, 0, z)))
for x, z in v["rear screws"]:
    on_panel = v["rear panel corners"][0][0] < x < 349
    base = DEEP if on_panel else back_y
    body.append(bt.screw((x, base, z), "y", 3.0, 0.9, material=ZINC))

# ---------------------------------------------------------------------------------------------------- flap and small door
g = GAP
between = v["gap between door and flap"] / 2
flap_box = (LEFT + g, LOW + g - 0.6, RIGHT - g, HIGH + 0.4 - between)
flap_y = v["flap thickness"] + 1.0
flap = slab("flap plate", flap_box, back=flap_y, steps=(8, 4), rims=[(flap_box, True)])
bt.common(flap, prism("round", flap_box, 2.0))
inner = flap_box[2] - flap_box[0] - 2.2                     # the lip of the shut flap lies around the stepped frame
hollow = [bt.box("hollow", (inner / 3 - 2.2, 20, 40), (flap_box[0] + 1.1 + i * (inner + 2.2) / 3, 8.2, flap_box[1] + 9), 1.0, 1) for i in range(3)]
bt.cut(flap, *hollow, bt.box("room for the frame", (inner, 20, 9.4), (flap_box[0] + 1.1, 8.2, flap_box[3] - 13.0), 1.0, 1), inside=BLACK)
bt.cut(flap, *(bt.box("room for the frame", (3.4, 20, 40), (x, 8.2, flap_box[1] + 11)) for x in (flap_box[0] + 1.1, flap_box[2] - 4.5)), inside=BLACK)
flap = [flap]
for x in (flap_box[0] + 7.5, flap_box[2] - 8.5):            # two light brackets inside, one at each end
    flap.append(bt.box("bracket", (1.0, 3.2, 9), (x, 8.0, flap_box[1] + 17), 0.3, 1, material=METAL))
hinge_z = v["flap pivot"][1]
for x in (178, 226, 274):                   # the springs that shut the flap
    flap.append(bt.box("knuckle", (22, 1.5, 7), (x - 3, flap_y - 0.9, hinge_z - 5), material=DARK))
    flap += [bt.tube("coil", 2.3, 1.2, 1.5, (x + 2.6 * i, flap_y + 0.9, hinge_z - 1.5), "x", sides=12, material=ZINC) for i in range(6)]
flap.append(bt.cylinder("rod", 1.0, 130, (168, flap_y + 0.9, hinge_z - 1.5), "x", sides=10, material=ZINC))

door_box = (LEFT + g, HIGH + 0.4 + between, DOOR_RIGHT - g, DOOR_TOP - g)
door = slab("small door", door_box, pull=True, back=15, steps=(5, 5), rims=[(door_box, True)])
bt.common(door, prism("round", door_box, 2.0))
bt.cut(door, bt.box("hollow", (62, 20, 36), (door_box[0] + 9, 11.8, door_box[1] + 6), 1.5, 1),
       bt.box("hollow", (62, 20, 36), (door_box[0] + 9, 11.8, door_box[1] + 45), 1.5, 1), inside=BLACK)
door = [door, *(bt.box("hinge slot", (0.3, 2.2, 9), (door_box[2] - 0.1, 3.2, z), material=DARK) for z in (101, 116, 140, 160))]

# the holder for a cuvette, on a curved arm around the hinge of the small door
hx, hy = v["cuvette door pivot"]
reach, wide, tall = v["cuvette holder"]
foot_z = 100
rest = 130                                  # degrees around the hinge; 180 is to the left, along the front
holder_box = bt.box("holder", (wide, wide, tall), (reach - wide / 2, -wide / 2, foot_z), 1.0, 1, material=BLACK)
bt.cut(holder_box, bt.box("well", (12.8, 12.8, tall), (reach - 6.4, -6.4, foot_z + 4)), inside=DARK)
bt.cut(holder_box, bt.box("window", (3, 60, 22), (reach - 1.5, -30, foot_z + 8)), inside=DARK)
arm = bt.tube("arm", reach + 7, reach - 7, 8, (0, 0, foot_z), sides=72, start=-36, end=0, material=BLACK)
ridges = [bt.turn(bt.box("ridge", (12, 0.8, 0.6), (reach - 6, -0.4, foot_z + 7.8), material="dark_grey"), -a) for a in range(16, 36, 2)]
holder = [bt.move(bt.turn(thing, rest), (hx, hy, 0)) for thing in (holder_box, arm, *ridges)]

# ---------------------------------------------------------------------------------------------------- tray, drawn inside
travel = motion["tray"]["to"]
px, py = v["plate centre sideways"], travel - v["plate centre in front"]
seat, pin_high = v["plate seat height"], v["pin height"]
half, front, radius = v["tray half width"], v["tray front from plate centre"], v["tray front corner radius"]
thick, rim = v["tray thickness"], v["tray rim height"]
hood_half, hood_side, hood_mid, hood_end = v["tray hood"]
window_half, window_front, window_back = v["tray window"]


def tray_outline(inset=0.0, back=60.0):
    """The bow at the front and two round corners; seen from above, from the plate centre."""
    w, f = half - inset, front - inset
    bow = [(w * (1 - 2 * i / 12) * 0.78, -f + 2.6 * (1 - 2 * i / 12) ** 2) for i in range(13)]
    turn_right = [(w - radius * 0.9 * (1 - math.sin(math.radians(a))), -f + 2.4 + radius * 0.9 * (1 - math.cos(math.radians(a)))) for a in range(18, 91, 12)]
    right = [p for p in turn_right if p[0] > w * 0.78]
    return [(-w, back), *[(-x, y) for x, y in reversed(right)], *reversed(bow), *right, (w, back)]


base = bt.extrude("tray frame", tray_outline(), thick + rim, (0, 0, seat - thick), edge=0.8, material=TRAY)
bt.cut(base, bt.extrude("bed", tray_outline(4.5, 80), 20, (0, 0, seat)), inside=TRAY)
bt.cut(base, bt.plate("window", (2 * window_half, window_back - window_front, 60), (-window_half, window_front, seat - 30), 5, 0), inside=TRAY)
tray = [base]
lever = [tuple(p) for p in v["clamp lever"]]                   # it presses the plate into its corner; drawn as it stands with the tray out
wide = [(53.5, 53), (53.5, 43.2), (58.2, 41), (63.2, 28.4), (71.4, 28.4), (71.4, 53)]
bt.cut(base, bt.extrude("pocket of the clamp", wide, 20, (0, 0, seat - 4.5)), inside=SEAM)
tray.append(bt.extrude("clamp lever", rounded(lever, [0, 0, 2.5, 2.5, 3]), 4.2, (0, 0, seat - 4.4), edge=0.4, material=bt.paint("clamp_black", (0.040, 0.040, 0.043), roughness=0.4, shine=0.5)))
tray.append(bt.cylinder("clamp knob", 2.0, 3.4, (*v["clamp knob"], seat - 0.4), edge=0.6, sides=14, material=TRAY))
tray.append(bt.cylinder("second post", v["pin radius"], pin_high + 0.5, (*v["second post at the left"], seat - 0.5), edge=0.8, sides=16, material=TRAY))
hood = bt.extrude("hood", rounded([(-hood_half, hood_end), (-hood_half, hood_side), (-37, hood_side), (-26, hood_mid), (29, hood_mid), (36, hood_side),
                                   (hood_half, hood_side), (hood_half, hood_end)], [3, 0, 2, 2, 2, 2, 0, 3]), thick + v["tray hood height"], (0, 0, seat - thick), edge=0.5, material=HOOD)
r_left, r_right, r_back = v["recess of the hood"]
bt.cut(hood, bt.box("recess", (r_right - r_left, 60, 10), (r_left, r_back - 60, seat + v["tray hood height"] - 1.2)), inside=TRAY)
DARK_FROM = v["plate centre in front"]      # with the tray out, all behind this line is inside the housing
top = seat + v["tray hood height"]
for flip in (-1, 1):                        # two slanted faces that run from the sign to the pins
    points = [(flip * 3, 94), (flip * 9, 94), (flip * 21, 78.5), (flip * 43, 59.5), (flip * 46.6, 51.8), (flip * 44, 52.6), (flip * 9.8, 66.5), (flip * 3.5, 77)]
    tray.append(bt.extrude("slanted face", points if flip > 0 else points[::-1], 0.35, (0, 0, top - 0.05), material=bt.paint("hood_light", (0.058, 0.058, 0.062), roughness=0.4, shine=0.5)))
for x, y in v["pins from plate centre"]:
    high = v["rear pin height"] if y > 40 else pin_high
    for flip in (-1, 1):
        if y > 40:
            bt.cut(hood, bt.cylinder("notch", v["pin radius"] + 0.8, 30, (flip * x, y, seat), sides=24), inside=TRAY)
        tray.append(bt.cylinder("pin", v["pin radius"], high + 0.5, (flip * x, y, seat - 0.5), edge=0.8, sides=16, material=TRAY))
for x in (-15.4, 16.6):
    tray.append(bt.cylinder("small hole", 1.1, 0.1, (x, -46.5, seat), sides=12, material="mid_grey"))
hood_and_faces = [hood, *[t for t in tray if t.name.startswith("slanted face")]]
tray = [t for t in tray if t not in hood_and_faces]
for thing in hood_and_faces:
    behind = bt.common(bt.copy(thing), bt.box("behind", (200, 200, 60), (-100, DARK_FROM, seat - 20)))
    tray += [bt.cut(thing, bt.box("behind", (200, 200, 60), (-100, DARK_FROM, seat - 20)), inside=SEAM), *bt.shade([behind], 0.45)]
sign = [tuple(p) for p in v["warning triangle"]]
sx, sy = sum(p[0] for p in sign) / 3, sum(p[1] for p in sign) / 3
for factor, colour, z in ((1.0, "print_white", 0.10), (0.90, "print_black", 0.16), (0.82, YELLOW, 0.22)):
    tray.append(bt.extrude("warning", rounded([(sx + (x - sx) * factor, sy + (y - sy) * factor) for x, y in sign], 0.8), z + 0.1, (0, 0, top - 0.1), material=colour))
for angle in (90, 210, 330):                # a simple sign for biological danger
    a = math.radians(angle)
    tray.append(bt.tube("ring", 2.3, 1.55, 0.08, (sx + 2.0 * math.cos(a), sy - 0.9 + 2.0 * math.sin(a), top + 0.12), sides=20, start=angle - 128, end=angle + 128, material="print_black"))
tray.append(bt.tube("ring", 2.6, 2.1, 0.07, (sx, sy - 0.9, top + 0.12), sides=24, material="print_black"))
tray = [bt.move(thing, (px, py, 0)) for thing in tray]

lamp = [sheet("lit light", light, bt.paint("light_green", (0.10, 0.70, 0.20), roughness=0.3, glow=0.8), lift=0.5, thick=0.9, steps=(1, 1))]

# ---------------------------------------------------------------------------------------------------- files
made, boxes = {}, {}
for name, pieces in (("body", body), ("tray", tray), ("flap", flap), ("cuvette_door", door), ("cuvette_holder", holder), ("lamp_green", lamp)):
    low_corner, high_corner = bt.bounds(*pieces)
    corner_at = (0, 0, 0) if name == "body" else tuple(round(c, 2) for c in low_corner)
    boxes[name] = (corner_at, [round(b - a, 2) for a, b in zip(low_corner, high_corner)])
    made[name] = bt.export(name, pieces, HERE / f"{name}.glb", origin=corner_at)

# Place and box of the parts follow from the shapes, so this script writes them into spec.json itself.
text = json.loads((HERE / "spec.json").read_text(encoding="utf-8"))
for part in text["parts"]:
    name = "lamp_green" if part["name"] == "lamp" else part["name"]
    part["at"], part["size"] = list(boxes[name][0]), boxes[name][1]
    if part["name"] == "lamp":
        part["hide_by"] = [0, 40, 0]        # into the solid body behind the front
    else:
        part["glb"] = f"{name}.glb"
(HERE / "spec.json").write_text(json.dumps(text, indent=1) + "\n", encoding="utf-8", newline="\n")

bt.measure(HERE)                            # compares the numbers of spec.json with the finished files


def flap_angle(out):
    """As in resource.py: the tray opens the flap when it touches it."""
    y = travel - v["plate centre in front"] - front - out
    line = v["flap angle over tray front"]
    if y >= line[0][0]:
        return line[0][1]
    for (y1, a1), (y2, a2) in zip(line, line[1:]):
        if y >= y2:
            return a1 + (a2 - a1) * (y1 - y) / (y1 - y2)
    return line[-1][1]


def posed(out=0.0, door=0.0, holder=0.0, lit=True):
    """The machine with its parts in these positions, for a picture or a check."""
    things = [made["body"], bt.move(bt.copy(made["tray"]), (0, -out, 0))]
    things.append(bt.turn(bt.copy(made["flap"]), flap_angle(out), "x", motion["flap"]["pivot"]))
    things.append(bt.turn(bt.copy(made["cuvette_door"]), door, "z", motion["cuvette_door"]["pivot"]))
    things.append(bt.turn(bt.copy(made["cuvette_holder"]), holder, "z", motion["cuvette_holder"]["pivot"]))
    return things + ([bt.copy(made["lamp_green"])] if lit else [])


if "--check" in bt.arguments():
    for out in (*range(0, 88, 11), *range(88, 124, 2), *range(124, travel + 1, 9)):
        t = posed(out)
        print("CHECK tray", out, "flap", round(flap_angle(out)), "tray-body", bt.overlaps(t[1], t[0]), "tray-flap", bt.overlaps(t[1], t[2]), "flap-body",
              bt.overlaps(t[2], t[0]), "flap-door", bt.overlaps(t[2], t[3]), "tray-holder", bt.overlaps(t[1], t[4]))
        bt.delete(*t[1:])
    for angle in range(0, 96, 5):
        share = angle / 95 / 1.5                # as open_cuvette_port in resource.py
        t = posed(0, angle, 50 * max(0.0, share * 3 - 2))
        print("CHECK door", angle, "door-body", bt.overlaps(t[3], t[0]), "door-flap", bt.overlaps(t[3], t[2]), "door-holder", bt.overlaps(t[3], t[4]),
              "holder-body", bt.overlaps(t[4], t[0]))
        bt.delete(*t[1:])
    for angle in range(0, 51, 5):
        t = posed(0, 95, angle)
        print("CHECK holder", angle, "door", bt.overlaps(t[4], t[3]), "body", bt.overlaps(t[4], t[0]), "flap", bt.overlaps(t[4], t[2]))
        bt.delete(*t[1:])
if "--render" in bt.arguments():
    ready = travel
    for file, view, pose in (("closed", (-30, 18), {"lit": False}), ("open", (-28, 32), {"out": ready}), ("back", (150, 20), {}),
                             ("half_way", (18, 34), {"out": 100}), ("cuvette_port", (-35, 20), {"door": 95, "holder": 50})):
        things = posed(**pose)
        bt.render(HERE / "preview" / f"{file}.png", view, things)
        bt.delete(*things[1:])
