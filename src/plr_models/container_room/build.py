"""Builds one GLB for every stand of the room, for the container and for the rail, from the room files and spec.json.

    blender --background --factory-startup --python-exit-code 1 --python src/plr_models/container_room/build.py -- [g f ...] [--render]

Every function below draws one kind of piece in its own frame: left, front, bottom corner at 0, 0, 0, sizes in mm.
Which pieces make a stand, how big they are and where they stand is worked out in pieces.py.
"""

import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "common")]
import blender_tools as bt
import bmesh
import pieces

V = pieces.spec_values()
POST, STRUT, BOARD = V["post"], V["strut"], V["shelf board"]

# Quiet tones, one for each group of things, so that the white machines stand out. The viewer adds much light, so all are darker here than on
# the screen. Nothing is really metallic: a slow computer takes the reflections away, and then full metal turns black.
bt.paint("liner", (0.40, 0.44, 0.47), 0.15, 0.50)           # walls: stainless sheet, cool grey
bt.paint("trim", (0.52, 0.54, 0.55), 0.20, 0.50)            # strips, frames of doors and end wall
bt.paint("ceiling_white", (0.55, 0.56, 0.57), 0.0, 0.70)
bt.paint("panel_white", (0.60, 0.60, 0.58), 0.0, 0.60)
bt.paint("floor_bar", (0.22, 0.235, 0.25), 0.25, 0.60)      # floor: the darkest large thing
bt.paint("floor_gap", (0.075, 0.08, 0.086), 0.0, 0.90, shine=0.2)
bt.paint("alu", (0.36, 0.37, 0.385), 0.30, 0.45)            # clear anodised profile
bt.paint("groove", (0.045, 0.047, 0.05), 0.0, 0.70, shine=0.3)      # slots, cover caps, corner guides
bt.paint("board", (0.47, 0.445, 0.395), 0.0, 0.65)          # laminate, warm light grey
bt.paint("steel", (0.42, 0.43, 0.44), 0.30, 0.45)           # hinges, bars, sockets
bt.paint("ral7035", bt.from_hex("#BFC4C0"), 0.0, 0.50)
bt.paint("unit_blue", (0.012, 0.020, 0.075), 0.0, 0.45, shine=0.4)  # housing of the refrigeration unit, from the maker's picture
bt.paint("green_plastic", (0.02, 0.30, 0.06), 0.0, 0.4)
bt.paint("rail_white", (0.58, 0.58, 0.58), 0.0, 0.50)
bt.paint("shell_white", (0.47, 0.48, 0.48), 0.0, 0.55)      # outside of the container
bt.paint("cooler_white", (0.60, 0.61, 0.62), 0.0, 0.55)


# ------------------------------------------------------------------------------------------------ profiles
def outline(wide, deep, module, opening, depth):
    """Cross-section of a profile with a slot in every `module` of its sides, counter-clockwise from the corner at 0, 0.

    Only what one sees of a slot: its opening. The wider ground behind it (T-slot) stays out, it would double the triangles.
    """
    points = []
    for k, (length, start, along, inwards) in enumerate(((wide, (0, 0), (1, 0), (0, 1)), (deep, (wide, 0), (0, 1), (-1, 0)),
                                                         (wide, (wide, deep), (-1, 0), (0, -1)), (deep, (0, deep), (0, -1), (1, 0)))):
        side = [(2, 0)]
        for n in range(max(1, round(length / module))):
            middle = (n + 0.5) * module
            side += [(middle - opening / 2, 0), (middle - opening / 2, depth), (middle + opening / 2, depth), (middle + opening / 2, 0)]
        side.append((length - 2, 0))
        points += [(start[0] + a * along[0] + c * inwards[0], start[1] + a * along[1] + c * inwards[1]) for a, c in side]
    return points


def profile(size, at, axis=None):
    """A strut: size = (x, y, z) in mm, it runs along its longest side (or `axis`). Slots and the cover caps at its ends are dark."""
    index = size.index(max(size)) if axis is None else "xyz".index(axis)
    wide, deep = [size[i] for i in range(3) if i != index]
    big = max(wide, deep) % POST == 0 and min(wide, deep) >= POST
    module = POST if big else STRUT
    opening, lip = (V["post slot opening"], V["post slot lip"]) if big else (V["strut slot opening"], V["strut slot lip"] + 2)
    thing = bt.extrude("profile", outline(wide, deep, module, opening, lip), size[index], at, "xyz"[index], material="alu")
    thing.data.materials.append(bt.material("groove"))
    others = [i for i in range(3) if i != index]
    b = bmesh.new()
    b.from_mesh(thing.data)
    ends = [f for f in b.faces if abs(f.normal[index]) > 0.9]
    for face in b.faces:
        middle = face.calc_center_median()
        inside = min(min(middle[i] - at[i], at[i] + size[i] - middle[i]) for i in others)
        face.material_index = 1 if inside > 1.2 else 0
    bmesh.ops.delete(b, geom=ends, context="FACES")
    for level in (at[index], at[index] + size[index]):      # one plain square closes each end, like the cover caps of the maker
        corners = []
        for p, q in ((0, 0), (1, 0), (1, 1), (0, 1)):
            place = [0, 0, 0]
            place[index], place[others[0]], place[others[1]] = level, at[others[0]] + p * wide, at[others[1]] + q * deep
            corners.append(b.verts.new(place))
        end = b.faces.new(corners)
        end.material_index = 1
        end.normal_update()
        if (end.normal[index] > 0) != (level > at[index]):  # it must look outwards
            end.normal_flip()
    b.normal_update()
    b.to_mesh(thing.data)
    b.free()
    return thing


def post(size):
    """A 45 x 45 upright on a levelling foot."""
    foot, r, middle = V["foot height"], V["foot diameter"] / 2, POST / 2
    return [bt.revolve("foot", [(0, 0), (r, 0), (r, 5), (7, 13), (7, foot), (0, foot)], (middle, middle, 0), sides=12, material="alu"),
            profile((POST, POST, size[2] - foot), (0, 0, foot), "z")]


def strut(size):
    return [profile(size, (0, 0, 0))]


def bracket(size):
    """A cast angle in the corner between a post (at x = 0) and the shelf above it."""
    wide, deep, high = size
    return [bt.extrude("bracket", [(0, 0), (6, 0), (wide, high - 6), (wide, high), (0, high)], deep, axis="y", material="alu")]


def frame_of_struts(wide, deep, z, step=560):
    """Front and back strut with slots, and plain cross struts between them not more than `step` apart."""
    fields = max(1, math.ceil((wide - STRUT) / step))
    cross = [bt.box("cross", (STRUT, deep - 2 * STRUT, STRUT), (i * (wide - STRUT) / fields, STRUT, z), material="alu") for i in range(fields + 1)]
    return [profile((wide, STRUT, STRUT), (0, 0, z), "x"), profile((wide, STRUT, STRUT), (0, deep - STRUT, z), "x"), *cross]


def board(wide, deep, z):
    return bt.box("board", (wide, deep, BOARD), (0, 0, z), 1.2, 1, "board")


def shelf(size):
    wide, deep, high = size
    return [*frame_of_struts(wide, deep, high - BOARD - STRUT), board(wide, deep, high - BOARD)]


def stand(size):
    """A low table on four posts, or, if there is no room for posts, a frame on four pads."""
    wide, deep, high = size
    if high < 150:
        pads = [bt.cylinder("pad", 18, high - BOARD - STRUT, (x, y, 0), sides=12, material="groove") for x in (20, wide - 20) for y in (20, deep - 20)]
        return [*pads, *shelf((wide, deep, high))]
    made = [board(wide, deep, high - BOARD)]
    for x in (0, wide - POST):
        for y in (0, deep - POST):
            made += [bt.move(t, (x, y, 0)) for t in post((POST, POST, high - BOARD))]
        made += [profile((POST, deep - 2 * POST, POST), (x, POST, z), "y") for z in (100, high - BOARD - POST)]
    for y in (0, deep - POST):
        made += [profile((wide - 2 * POST, POST, POST), (POST, y, z), "x") for z in (100, high - BOARD - POST)]
    return made


# ------------------------------------------------------------------------------------------------ plate places
def nest(size):
    return [bt.box("nest", size, (0, 0, 0), 1.5, 1, "alu")]


def guides(size, material="groove"):
    """Four corner pieces around a plate. They leave the middle of all four sides free for the jaws."""
    leg, thick = V["guide leg"] + V["guide thickness"], V["guide thickness"]
    (long, short), play = V["plate footprint"], V["guide play"]
    outer = (long + 2 * play + 2 * thick, short + 2 * play + 2 * thick)
    first = (size[0] / 2 - outer[0] / 2, size[1] / 2 - outer[1] / 2)
    corner = [(0, 0), (leg, 0), (leg, thick), (thick, thick), (thick, leg), (0, leg)]
    one = bt.extrude("guide", corner, V["guide height"], (*first, 0), "z", 0, material)
    two = bt.mirror(one, "x", size[0] / 2)
    return [one, two, bt.mirror(one, "y", size[1] / 2), bt.mirror(two, "y", size[1] / 2)]


def bolt(at, normal, radius=6, head=3, material="steel"):
    """A plain screw head with few corners."""
    return bt.on_surface(bt.cylinder("bolt", radius, head, sides=8, material=material), at, normal)


# ------------------------------------------------------------------------------------------------ boxes
def cooler(size):
    """The Cytomat's thermostat: bath below, control head on top. Drawn with its front at y = 0, then turned to the rail."""
    wide, deep, high = size
    top, (head_w, head_d), (left, back) = V["cooler body height"], V["cooler head"], V["cooler head from the left and the back"]
    at = (left, deep - back - head_d, top)
    made = [bt.box("bath", (wide, deep, top - 52), (0, 0, 10), 4, 1, "cooler_white"), bt.box("gap", (wide - 4, deep - 4, 4), (2, 2, top - 43), material="groove"),
            bt.box("lid", (wide, deep, 40), (0, 0, top - 40), 4, 1, "cooler_white"), bt.box("head", (head_w, head_d, high - top), at, 4, 1, "trim"),
            bt.panel("display", 96, 34, (left + head_w / 2, at[1], high - 40), "-y", corner=0, edge=0, material="groove"),
            bt.panel("keys", 80, 9, (left + head_w / 2, at[1], high - 80), "-y", corner=0, edge=0, material="groove")]
    made += [bt.box("vent", (130, 1.4, 6), (wide / 2 - 65, deep - 1, 90 + i * 18), material="groove") for i in range(8)]
    for y in (deep - 140, deep - 165):
        x = left + head_w
        made.append(bt.pipe("hose", [(x - 5, y, top + 60), (x + 28, y, top + 60), (x + 28, y, top - 2)], 7, 8, 0, "groove"))
    made += [bt.box("foot", (24, 24, 10), (x, y, 0), material="groove") for x in (8, wide - 32) for y in (8, deep - 32)]
    return [bt.turn(t, 180, "z", (wide / 2, deep / 2, 0)) for t in made]


def cabinet(size):
    """Schneider Spacial SF: one plain door over the whole front, handle, screwed roof. The handle is the foremost point."""
    wide, deep, high = size
    front, thick = 8, 18                                    # the door stands 8 mm behind the handle
    behind = front + thick + 4
    return [bt.box("body", (wide, deep - behind, high - 34), (0, behind, 0), 2, 1, "ral7035"), bt.box("roof", (wide, deep - behind, 30), (0, behind, high - 30), 2, 1, "ral7035"),
            bt.box("seal", (wide - 16, deep - behind - 8, high - 20), (8, behind - 5, 8), material="groove"),
            bt.box("door", (wide - 4, thick, high - 10), (2, front, 5), 2, 1, "ral7035"),
            bt.box("handle plate", (30, 4, 190), (wide - 47, front - 3, 905), 1, 1, "groove"), bt.box("handle", (18, 8, 130), (wide - 41, 0, 925), 2, 1, "trim")]


def bin(size):
    """An open plastic bin, wider at the top."""
    wide, deep, high = size

    def shell(name, off, bottom, top, outwards):
        """Four sloped sides and a bottom; the sides look outwards or inwards."""
        def make(b):
            rings = []
            for z in (bottom, top):
                share = 0.88 + 0.12 * z / high
                rings.append([b.verts.new((wide / 2 + p * (wide / 2 - off) * share, deep / 2 + q * (deep / 2 - off) * share, z))
                              for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
            for i in range(4):
                b.faces.new((rings[0][i], rings[0][(i + 1) % 4], rings[1][(i + 1) % 4], rings[1][i]))
            b.faces.new(rings[0])
        return bt._object(name, make, "mid_grey" if outwards else "groove")
    rim = [bt.box("rim", s, a, material="mid_grey") for s, a in (((wide, 8, 14), (0, 0, high - 14)), ((wide, 8, 14), (0, deep - 8, high - 14)),
                                                                  ((8, deep - 16, 14), (0, 8, high - 14)), ((8, deep - 16, 14), (wide - 8, 8, high - 14)))]
    return [shell("bin", 4, 0, high - 2, True), shell("inside", 8, 4, high - 4, False), *rim]


# ------------------------------------------------------------------------------------------------ the arm's rail
def rail(size):
    """PreciseFlex linear rail, older kind: white end caps, black seal tapes in both sides, sockets at the end x = 0.

    It stands in the room turned by 180 degrees: the arm looks towards the sockets.
    """
    long, deep, high = size
    cap, (low, top), r = V["rail end cap"], V["rail seal band"], 7
    half = [(0, 0), (0, 40), (1.2, 40.6), (1.2, 41.4), (0, 42), (0, low), (3, low), (3, top), (0, top), (0, high - r), (r * 0.3, high - r * 0.3), (r, high)]
    body = bt.extrude("body", [*half, *[(deep - a, b) for a, b in reversed(half)]][::-1], long - 2 * cap, (cap, 0, 0), "x", material="rail_white")
    made = [body, *[bt.box("tape", (long - 2 * cap, 1.5, top - low), (cap, y, low), material="groove") for y in (1.9, deep - 3.4)]]
    for x in (0, long - cap):
        made.append(bt.box("end cap", (cap - 1, deep, high), (x if x == 0 else x + 1, 0, 0), 3, 1, "rail_white"))
        made += [bolt((0.3 if x == 0 else long - 0.3, y, z), "-x" if x == 0 else "x", 3.5, 0.6, "groove") for y in (12, deep - 12) for z in (14, high - 14)]
    # the sockets, seen from outside: right is towards -y. Places from the maker's picture of the panel.
    stick = V["socket stick-out"]

    def socket(name, wide, tall, right, up, thick, material="groove"):
        return bt.box(name, (thick + 0.5, wide, tall), (-thick, deep / 2 - right - wide / 2, up - tall / 2), material=material)
    return [*made, socket("network", 18, 26, 7, 68, 1.5, "steel"), socket("network hole", 13, 11, 7, 64, 1.9),
            socket("digital I/O", 39, 9, 8, 43, stick, "steel"), socket("I/O holes", 35, 6, 8, 43, stick + 0.3),
            socket("emergency stop", 18, 8, 9, 20, stick, "steel"), socket("stop holes", 14, 5.5, 9, 20, stick + 0.3),
            socket("switch", 13, 20, 57, 72, 2.5, "green_plastic"), socket("mains", 27, 33, 57, 34, 1.5), socket("type plate", 42, 30, -52, 27, 0.5, "steel")]


def carriage(size):
    """A cover that grips over the rail: top plate, two skirts, and the two openings for the arm's cables (at +x and +y as drawn here)."""
    long, deep, high = size
    inner, floor = V["rail width"] + 4, V["rail height"] + 1.5 - V["carriage bottom"]
    wall = (deep - inner) / 2
    body = bt.extrude("carriage", [(0, 0), (wall, 0), (wall, floor), (deep - wall, floor), (deep - wall, 0), (deep, 0), (deep, high - 3),
                                   (deep - 3, high), (3, high), (0, high - 3)], long, axis="x", material="rail_white")
    (cover_x, cover_y), (along, across) = V["carriage cable cover"], V["carriage cable channels"]
    mx, my, line = long / 2, deep / 2, 1.5

    def cut(x0, y0, x1, y1):                                # a dark line on the top, sunk by a hair
        return bt.box("line", (x1 - x0, y1 - y0, 0.25), (x0, y0, high - 0.05), material="groove")
    lines = [cut(mx - cover_x / 2, my + s * cover_y / 2 - line / 2, mx + cover_x / 2, my + s * cover_y / 2 + line / 2) for s in (-1, 1)]
    lines += [cut(mx + s * cover_x / 2 - line / 2, my - cover_y / 2, mx + s * cover_x / 2 + line / 2, my + cover_y / 2) for s in (-1, 1)]
    lines += [cut(mx + s * across / 2 - line / 2, my + cover_y / 2, mx + s * across / 2 + line / 2, deep - 3) for s in (-1, 1)]
    lines += [cut(mx + cover_x / 2, my + s * along / 2 - line / 2, long, my + s * along / 2 + line / 2) for s in (-1, 1)]
    openings = [bt.box("opening", (across, 0.3, 12), (mx - across / 2, deep - 0.25, high - 17), material="groove"),
                bt.box("opening", (0.3, along, 12), (long - 0.25, my - along / 2, high - 17), material="groove")]
    holes = [bt.cylinder("hole", 3, 0.25, (mx + x, my + y, high - 0.05), sides=8, material="groove") for x in (-90, 90) for y in (-105, 105)]
    return [body, *lines, *openings, *holes]


# ------------------------------------------------------------------------------------------------ the container
def floor(size):
    """Insulated floor with aluminium bars along the room; air flows between them. Of the T-shape one sees only the head, the rest is dark."""
    long, wide, low = size
    bars, pitch, inside = V["floor bar height"], V["floor bar pitch"], ROOM["size"][1]
    edge, head = (wide - inside) / 2, pitch - V["floor bar gap"]
    made = [bt.box("slab", (long, wide, low - bars - 2), (0, 0, 0), material="shell_white"),
            bt.box("ground", (long, inside, 2), (0, edge, low - bars - 2), material="floor_gap")]
    count = int(inside // pitch)
    first = edge + (inside - (count - 1) * pitch) / 2
    for i in range(count):
        bar = bt.box("bar", (long - 25 - 100, head, bars), (100, first + i * pitch - head / 2, low - bars), material="floor_gap")
        bar.data.materials.append(bt.material("floor_bar"))
        for face in bar.data.polygons:
            face.material_index = 1 if face.normal.z > 0.9 else 0
        made.append(bar)
    return made


def wall(size, flat=False):
    """A long wall: steel outside, foam, stainless lining with upright beads, a cable duct. Drawn as the back wall: its inside is y = 0.

    `flat`: beads and guard are only lighter strips. Slanted sides could be seen from outside when one looks along the wall.
    """
    long, deep, high = size
    bars, bead, wide, pitch = V["floor bar height"], V["wall rib depth"], V["wall rib width"], V["wall rib pitch"]
    guard, top = bars + V["scuff liner height"], high - V["wall rib end below ceiling"]
    made = [bt.box("lining", (long, 2, high), (0, bead, 0), material="liner"),
            bt.box("wall", (long, deep - bead - 8, high), (0, bead + 2, 0), material="shell_white")]
    count = int((long - wide) // pitch)
    first = (long - count * pitch) / 2
    shape = [(-wide / 2, bead), (-wide * 0.08, 0), (wide * 0.08, 0), (wide / 2, bead)]      # flat slopes: from outside one never looks at them
    if flat:
        made += [bt.box("bead", (wide * 0.7, 1, top - guard - 20), (first + i * pitch - wide * 0.35, 0, guard + 20), material="trim") for i in range(count + 1)]
    else:
        made += [bt.extrude("bead", shape, top - guard - 20, (first + i * pitch, 0, guard + 20), "z", material="liner") for i in range(count + 1)]
    step, lines = V["scuff liner height"] / 6, []           # the aluminium guard at the foot: six flat bands with grooves between
    if flat:
        made += [bt.box("guard", (long, 1, step - 5), (0, 0, bars + i * step + 2.5), material="trim") for i in range(6)]
    else:
        for z in (i * step for i in range(6)):
            lines += [(3, z), (0, z + 2), (0, z + step - 4), (3, z + step - 2)]
        made.append(bt.extrude("guard", [(bead, 0), *lines, (bead, 6 * step)], long, (0, 0, bars), "x", material="trim"))
    count = int((long - 60) // V["outer rib pitch"])
    first = (long - count * V["outer rib pitch"]) / 2
    shape = [(-28, 0), (-16, 6), (16, 6), (28, 0)]
    made += [bt.extrude("outer bead", shape, high - 160, (first + i * V["outer rib pitch"], deep - 6, 80), "z", material="shell_white") for i in range(count + 1)]
    made += [bt.box("outer seam", (long, 2, 6), (0, deep - 7.5, z), material="mid_grey") for z in (50, high - 10)]
    for x in (long * 0.3, long * 0.72):                     # the red and white load-line labels of the photo, without words
        made += [bt.box("label", (60, 0.5, 67), (x - 30, bead - 0.5, high - 132), material="panel_white"),
                 bt.box("label head", (60, 0.5, 18), (x - 30, bead - 0.5, high - 65), material="red_plastic")]
    tall, thick, at = V["cable duct"][0], V["cable duct"][1], bars + V["cable duct height above the floor"]
    made.append(bt.box("duct", (long - 700, thick, tall), (350, bead - thick, at), 2, 1, "panel_white"))
    made += [bt.box("socket", (75, 0.6, 45), (x, bead - thick - 0.5, at + 8), material="groove") for x in range(600, int(long) - 500, 600)]
    return made


def ceiling(size):
    long, wide, high = size
    strip, inside = V["corner strip"], ROOM["size"][1]
    edge = (wide - inside) / 2
    made = [bt.box("roof", (long, wide, high - strip), (0, 0, strip), 2, 1, "shell_white"),
            bt.box("inside", (long, inside, 0.4), (0, edge, strip - 0.8), material="ceiling_white")]
    for side in (0, 1):
        shape = [(0, 0), (4, 0), (strip, strip - 4), (strip, strip), (0, strip)]
        if side:
            shape = [(-a, b) for a, b in reversed(shape)]
        made.append(bt.extrude("strip", shape, long, (0, edge + side * inside, 0), "x", material="trim"))
    wide_lamp, long_lamp = V["ceiling lamp"]
    made += [bt.box("lamp", (long_lamp, wide_lamp, 25), (x - long_lamp / 2, wide / 2 - wide_lamp / 2, strip - 26), material="lamp_white") for x in (long * 0.33, long * 0.74)]
    return made


def end_wall(size):
    """The end with the refrigeration unit: white panel towards the room, the gap for returning air above it, the unit outside."""
    deep, wide, high = size
    margin, gap, header, seam = V["end panel margin"], V["end panel gap at the top"], V["end panel header"], V["end panel seam below ceiling"]
    front = deep - 20
    case = bt.box("case", (front - 45, wide, high), (25, 0, 0), material="shell_white")
    bt.cut(case, bt.box("recess", (300, 1870, 1239), (0, 214, 231)), inside="light_grey")
    # black only behind the two gaps for the air, or it shows at the edge of the panel when the camera looks along it
    made = [case, *[bt.box("dark", (4, wide - 2 * margin, tall), (front - 21, margin, z), material="groove") for z, tall in ((1, 45), (high - gap - 5, gap - 5))],
            bt.box("left", (37, margin, high), (deep - 37, 0, 0), 1, 1, "trim"), bt.box("right", (37, margin, high), (deep - 37, wide - margin, 0), 1, 1, "trim"),
            bt.box("header", (37, wide - 2 * margin, header), (deep - 37, margin, high - header), 1, 1, "trim")]
    # two panels, with a slot for the supply air below them
    low, middle, top = 40, high - seam, high - gap
    for a, b in ((low, middle), (middle, top)):
        made.append(bt.box("panel", (20, wide - 2 * margin, b - a), (front, margin, a), 2, 1, "panel_white"))
        made += [bolt((deep - 2, margin + 40 + i * (wide - 2 * margin - 80) / 3, z), "x", 7, 1.5) for i in range(4) for z in (a + 25, b - 25)]
    # the joint of the panels is a dark line on them: through a real one, the camera would see the sky
    made.append(bt.box("dark", (0.6, wide - 2 * margin, 5), (deep - 0.3, margin, middle - 2.5), material="groove"))
    slot = gap - header
    made += [bt.box("grille", (16, wide - 2 * margin, 3), (front - 8, margin, top + (i + 0.5) * slot / 5), material="trim") for i in range(5)]
    # outside, from the maker's front view: blue housing with fan and control box, compressor and power box below
    blue = [(214, 654), (2084, 654), (2084, 1180), (1765, 1466), (533, 1466), (214, 1180)]
    made.append(bt.extrude("housing", blue, 200, (60, 0, 0), "x", 6, "unit_blue"))
    made.append(bt.box("housing line", (1, 5, 800), (59.5, 1112, 660), material="groove"))
    made += [bt.box("sticker", (1, w, 216), (59.4, y - w / 2, 833), material="panel_white") for y, w in ((739, 150), (544, 200))]
    fan_y, fan_z, r = 1465, 1041, 273
    made += [bt.cylinder("fan", r, 3, (60, fan_y, fan_z), "-x", sides=32, material="groove")]
    made += [bt.tube("ring", q + 4, q, 6, (57, fan_y, fan_z), "-x", sides=24, material="dark_grey") for q in (60, 130, 200, r - 4)]
    made += [bt.turn(bt.box("spoke", (5, 2 * r - 10, 6), (52, fan_y - r + 5, fan_z - 3), material="dark_grey"), a, "x", (0, fan_y, fan_z)) for a in (0, 45, 90, 135)]
    made += [bt.box("control box", (14, 320, 200), (46, 500, 1120), material="dark_grey"), bt.box("display", (1, 150, 60), (45.4, 615, 1225), material="groove"),
             bt.box("keys", (1, 120, 40), (45.4, 630, 1150), material="mid_grey"),
             bt.cylinder("compressor", 105, 330, (170, 581, 235), edge=12, sides=20, material="dark_grey"),
             bt.cylinder("receiver", 60, 360, (150, 880, 235), edge=12, sides=16, material="groove"),
             bt.box("power box", (150, 580, 215), (90, 1490, 235), 6, 1, "shell_white")]
    made += [bt.pipe("pipe", points, 11, 8, 0, "groove") for points in
             ([(150, 581, 560), (150, 581, 610), (150, 760, 610), (150, 760, 700)], [(150, 880, 590), (150, 880, 620), (150, 1010, 620), (150, 1010, 300), (220, 1010, 300)])]
    for y in (606, 1659):
        made += [bt.box("cover shadow", (2, 538, 428), (23.5, y - 269, 1796), material="mid_grey"), bt.box("cover", (12, 530, 420), (12, y - 265, 1800), 8, 1, "shell_white")]
        made += [bolt((12, y + a, 2010 + b), "-x", 8, 3, "mid_grey") for a in (-235, 0, 235) for b in (-180, 180)]
    rim = [(175 + i * 418 - 74, z) for i in range(6) for z in (105, 2230)] + [(y, 105 + i * 354) for i in range(1, 6) for y in (101, 2188)]
    made += [bolt((25, y, z), "-x", 11, 6, "mid_grey") for y, z in rim]      # they hold the unit in the end frame
    for thing in made:                                      # the open view leaves out what sits on the outside
        if thing.name.startswith("bolt") and bt.bounds(thing)[0][0] < front - 50:
            thing.name = "outer bolt"
    made.append(bt.tube("air vent", 120, 100, 6, (12, 1659, 2010), "-x", sides=24, material="mid_grey"))
    return made


def frame(size):
    """The steel frame at both ends: eight corner castings, posts, sills and headers, and the fixed half of the door hinges."""
    long, wide, high = size
    (cl, cw, ch), low = V["corner casting"], V["floor thickness"]
    side, white = (wide - ROOM["size"][1]) / 2, "shell_white"
    made = []
    for x in (0, long - cl):
        for y in (0, wide - cw):
            for z in (0, high - ch):
                made.append(bt.box("casting", (cl - 2, cw - 2, ch - 2), (x + 1, y + 1, z + 1), 4, 1, white))
                mx, my, mz = x + cl / 2, y + cw / 2, z + ch / 2
                made += [bt.box("hole", (1, 63, 80), (x if x == 0 else x + cl - 1, my - 31, mz - 40), material="groove"),
                         bt.box("hole", (63, 1, 80), (mx - 31, y if y == 0 else y + cw - 1, mz - 40), material="groove"),
                         bt.box("hole", (124, 63, 1), (mx - 62, my - 31, z if z == 0 else z + ch - 1), material="groove")]
    unit = long - V["door end depth"] - ROOM["size"][0]
    inner = unit + ROOM["size"][0]                          # the plane of the closed doors' inside
    post = V["door leaf thickness"] - 1                     # the hinge blades lie over the end of the post
    for y in (0, wide - side):
        made += [bt.box("front post", (cl, side, high - 2 * ch), (0, y, ch), 3, 1, white), bt.box("rear post", (post, side, high - 2 * ch), (inner, y, ch), 3, 1, white)]
    top = low + ROOM["size"][2]
    made += [bt.box("front sill", (cl - 3, wide - 2 * cw, low - 4), (3, cw, 2), 3, 1, white), bt.box("front header", (cl, wide - 2 * cw, high - top - 6), (0, cw, top), 3, 1, white),
             bt.box("rear sill", (post - 10, wide - 2 * cw, low - 6), (inner, cw, 4), 3, 1, white), bt.box("rear header", (post - 10, wide - 2 * cw, high - top - 6), (inner, cw, top), 3, 1, white),
             bt.box("threshold", (post - 10, wide - 2 * side, 3), (inner, side, low - 3), material="trim")]
    for y in (177, wide - 177 - 176):                       # the pockets at the foot of both end frames
        made += [bt.box("pocket", (6, 176, 70), (x, y, 3), material="groove") for x in (0, inner + post - 14)]
    pin_x, pin_y = HINGE[0] - ROOM["size"][0] + inner, HINGE[1] + side
    for z in V["hinge heights above the floor"]:
        for y in (pin_y, wide - pin_y):
            for up in (-62, 38):
                made += [bt.cylinder("knuckle", 13, 24, (pin_x, y, low + z + up), sides=12, material="steel"),
                         bt.box("lug", (pin_x - inner - post + 1, 18, 22), (inner + post - 1, y - 9, low + z + up + 1), material=white)]
    for off in V["bar distances from the middle"]:          # the keepers in which the bars turn
        made += [bt.box("keeper", (12, 90, 40), (inner + post - 11, y - 45, z), 2, 1, "steel") for y in (wide / 2 - off, wide / 2 + off) for z in (low - 48, top + 30)]
    return made


def door_front(size):
    """The door leaf next to the front wall: closed, lining at x = 0, bars and hinges outside."""
    deep, wide, high = size
    aside, below, above = pieces.HARDWARE
    thick, rim = V["door leaf thickness"], V["door gasket width"]
    z0, z1, middle = below + 10, high - above - 4, wide     # the last is the middle of the container
    y0, y1 = aside + 3, middle - 3
    gasket = [bt.box("gasket", s, a, material="groove") for s, a in (
        ((9, rim, z1 - z0 + 4), (thick - 9, y0 - 2, z0 - 2)), ((9, rim, z1 - z0 + 4), (thick - 9, y1 + 2 - rim, z0 - 2)),
        ((9, y1 - y0 + 4 - 2 * rim, rim), (thick - 9, y0 - 2 + rim, z0 - 2)), ((9, y1 - y0 + 4 - 2 * rim, rim), (thick - 9, y0 - 2 + rim, z1 + 2 - rim)))]
    made = [bt.box("leaf", (thick - 13, y1 - y0, z1 - z0), (4, y0, z0), 3, 1, "trim"), *gasket,
            bt.box("lining", (6, y1 - y0 - 2 * rim, z1 - z0 - 2 * rim), (0, y0 + rim, z0 + rim), 2, 1, "liner"),
            bt.box("skin", (9, y1 - y0 - 2 * rim, z1 - z0 - 2 * rim), (thick - 9, y0 + rim, z0 + rim), material="shell_white")]
    pin_x, pin_y = HINGE[0] - ROOM["size"][0], HINGE[1] + aside
    for z in V["hinge heights above the floor"]:
        z += below
        made += [bt.box("blade", (6, 210, 74), (thick, pin_y, z - 37), material="steel"), bt.box("ear", (pin_x - thick, 14, 70), (thick, pin_y - 7, z - 35), material="steel"),
                 bt.cylinder("knuckle", 13, 72, (pin_x, pin_y, z - 36), sides=12, material="steel")]
        made += [bolt((thick + 6, pin_y + a, z + b), "x", 7, 4, "trim") for a in (90, 140, 190) for b in (-20, 20)]
    r = V["bar diameter"] / 2
    x = thick + 8 + r
    for off in V["bar distances from the middle"]:
        y = middle - off
        made.append(bt.cylinder("bar", r, high - 30, (x, y, 15), sides=12, material="trim"))
        made += [bt.box("cam", (42, 56, 34), (deep - 46, y - 28, z), 5, 1, "steel") for z in (2, high - 36)]
        for z in (*V["bar guide heights above the floor"], V["hinge heights above the floor"][0], V["hinge heights above the floor"][-1]):
            made += [bt.box("guide", (2 * r + 14, 2 * r + 12, 44), (thick - 1, y - r - 6, z + below - 22), 5, 1, "steel"),
                     bt.box("foot", (4, 2 * r + 54, 40), (thick, y - r - 27, z + below - 20), material="steel")]
            made += [bolt((thick + 4, y + s * (r + 18), z + below), "x", 6, 4, "trim") for s in (-1, 1)]
        z = V["door handle height above the floor"] + below
        made += [bt.box("handle hub", (2 * r + 8, 2 * r + 8, 60), (x - r - 4, y - r - 4, z - 30), 4, 1, "steel"),
                 bt.box("handle", (9, 330, 32), (x + r - 5, y - r - 330, z - 16), 3, 1, "steel"),
                 bt.box("handle rest", (x + r - thick, 60, 70), (thick, y - r - 200, z - 60), 4, 1, "steel")]
    return made


def door_back(size):
    return [bt.mirror(t, "y", size[1] / 2) for t in door_front(size)]


# ------------------------------------------------------------------------------------------------ the open container
def only_facing(things, direction, least=0.05):
    """Keep only the faces that look in this direction (a tuple), and make them one-sided: from behind they are not drawn.

    A viewer that leaves out the backs of faces then looks through every wall that stands between the camera and the room.
    """
    for thing in things:
        for slot in thing.material_slots:
            name = f"{slot.material.name}_one_sided"
            if name not in bt.PALETTE:
                bt.PALETTE[name], bt.SHINE[name] = bt.PALETTE[slot.material.name], bt.SHINE.get(slot.material.name, 1.0)
            slot.material = bt.material(name)
            slot.material.use_backface_culling = True
        b = bmesh.new()
        b.from_mesh(thing.data)
        b.normal_update()
        away = [f for f in b.faces if sum(a * c for a, c in zip(f.normal, direction)) < least]
        bmesh.ops.delete(b, geom=away, context="FACES")
        b.to_mesh(thing.data)
        b.free()
    return [thing for thing in things if thing.data.polygons]


def cut_off(things, x):
    """Take away everything in front of the plane x."""
    for thing in things:
        b = bmesh.new()
        b.from_mesh(thing.data)
        bmesh.ops.bisect_plane(b, geom=[*b.verts, *b.edges, *b.faces], plane_co=(x, 0, 0), plane_no=(1, 0, 0), clear_inner=True)
        b.to_mesh(thing.data)
        b.free()
    return [thing for thing in things if thing.data.polygons]


def put(things, piece):
    """Shapes drawn in the frame of a piece -> their place in the room."""
    wide, deep, _ = piece.size
    x, y = {0: (0, 0), 90: (deep, 0), 180: (wide, deep)}[piece.turn]
    return [bt.move(bt.turn(t, piece.turn) if piece.turn else t, (piece.at[0] + x, piece.at[1] + y, piece.at[2])) for t in things]


INSIDE = {"wall_front": (0, 1, 0), "wall_back": (0, -1, 0), "ceiling": (0, 0, -1), "end_wall": (1, 0, 0), "door_front": (-1, 0, 0), "door_back": (-1, 0, 0)}
SEEN_INSIDE = {"wall": {"lining", "bead", "guard", "label", "label head", "duct", "socket"}, "ceiling": {"inside", "strip", "lamp"},
               "end_wall": {"dark", "left", "right", "header", "panel", "bolt", "grille"}, "door_front": {"leaf", "lining"}, "door_back": {"leaf", "lining"}}


def open_container(room):
    """What a person inside sees of the container, one-sided, on a cut floor. A wall between the camera and the room is not there at all."""
    (length, width, _), low = room["size"], V["floor thickness"]
    side, made = (V["outside width"] - width) / 2, []
    for piece in [*pieces.container(room), *pieces.doors(room)]:
        if piece.name in INSIDE:
            shapes = wall(piece.size, flat=True) if piece.kind == "wall" else DRAW[piece.kind](piece.size)
            seen = [t for t in shapes if t.name.split(".")[0] in SEEN_INSIDE[piece.kind]]
            sloped = [t for t in seen if t.name.split(".")[0] in ("strip", "bead")]
            # Of all others only what looks straight into the room. A rounded edge of 2 mm also looks a little upwards: seen from above the
            # wall, where the wall itself is not drawn, it would hang there as a thin bright line.
            sheets = only_facing(put(sloped, piece), INSIDE[piece.name]) + only_facing(put([t for t in seen if t not in sloped], piece), INSIDE[piece.name], 0.75)
            made += sheets if piece.name == "end_wall" else cut_off(sheets, 0)
    near, far = -37, length + V["door leaf thickness"]      # where the floor is cut
    ground = pieces.container(room)[0]
    made += cut_off(only_facing([t for t in put(floor(ground.size), ground) if t.name.split(".")[0] != "slab"], (0, 0, 1), -0.5), near)
    made.append(bt.box("slab", (far - near, V["outside width"], low - V["floor bar height"] - 2), (near, -side, -low), 2, 1, "shell_white"))
    made += [bt.box("edge", (far - near, side, V["floor bar height"] + 2), (near, y, -V["floor bar height"] - 2), material="shell_white") for y in (-side, width)]
    under = bt.box("dark", (2, width, V["floor bar height"] + 42), (near, 0, -V["floor bar height"]), material="groove")
    made += only_facing([under], (1, 0, 0))                 # or one would look out between the floor bars, below the end panel
    made.append(bt.box("threshold", (far - length + 25, width, V["floor bar height"]), (length - 25, 0, -V["floor bar height"] - 2), material="trim"))
    return made


def closed_container(room):
    """The whole container as it stands on a yard, without the two leaves of the door: those turn."""
    return [t for piece in pieces.container(room) for t in put(DRAW[piece.kind](piece.size), piece)]


# ------------------------------------------------------------------------------------------------ all together
DRAW = {"post": post, "shelf": shelf, "stand": stand, "strut": strut, "bracket": bracket, "nest": nest, "guides": guides,
        "guides_red": lambda size: guides(size, "red_plastic"), "cooler": cooler, "cabinet": cabinet, "bin": bin, "rail": rail, "carriage": carriage,
        "floor": floor, "wall": wall, "ceiling": ceiling, "end_wall": end_wall, "frame": frame, "door_front": door_front, "door_back": door_back}
ROOM = None                     # the room that is being drawn; only the container needs it
HINGE = next(m["pivot"] for m in bt.load_spec(HERE)["motions"] if m["part"] == "door_front")


def build(rooms):
    """All GLB files that these rooms need. Returns file name -> drawn thing, standing at its place in the room."""
    global ROOM
    folder, drawn = HERE / "glb", {}
    folder.mkdir(exist_ok=True)
    for room in rooms:
        ROOM, names = room, pieces.files(room)
        jobs = {"container_open": (lambda: open_container(room), (0, 0, 0)), "container_closed": (lambda: closed_container(room), (0, 0, 0))}
        for piece in [*pieces.doors(room), *pieces.rail(room)[:2]]:
            jobs[piece.name] = (lambda p=piece: put(DRAW[p.kind](p.size), p), piece.at)
        for one in pieces.stands(room):
            jobs[one.name] = (lambda s=one: [t for p in s.pieces for t in put(DRAW[p.kind](p.size), p)], one.at)
        for name, (draw, origin) in jobs.items():
            if names[name] not in drawn:
                drawn[names[name]] = bt.export(name, draw(), folder / names[name], origin)
    for old in folder.glob("*.glb"):
        if old.name not in drawn:
            old.unlink()
    return drawn


def picture_of_the_rail(room, drawn):
    """All other pictures come from PyLabRobot's viewer: only there one looks through the walls as intended."""
    names = pieces.files(room)
    carriage = bt.move(bt.copy(drawn[names["carriage"]]), (1000, 0, 0))
    bt.render(HERE / "preview" / "rail.png", (62, 28), [drawn[names["rail"]], carriage], 1200, 600)


if __name__ == "__main__":
    bt.start()
    names = [a for a in bt.arguments() if not a.startswith("--")] or ["g", "f"]
    rooms = [pieces.load_room(n) for n in names]
    made = build(rooms)
    bt.measure(HERE)
    if "--render" in bt.arguments():
        picture_of_the_rail(rooms[0], made)
