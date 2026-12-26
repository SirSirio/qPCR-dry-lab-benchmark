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

# The viewer adds much light and has nothing to mirror: white burns out there, and a real mirror turns black. So: greyer, and half metal.
bt.paint("liner", (0.56, 0.57, 0.57), 0.35, 0.45)           # stainless sheet
bt.paint("alu", (0.66, 0.67, 0.68), 0.55, 0.45)             # clear anodised profile
bt.paint("floor_alu", (0.44, 0.45, 0.46), 0.30, 0.70)
bt.paint("rail_white", (0.62, 0.62, 0.62), 0.0, 0.50)       # a little under the usual white, so that seams stay visible on the flat top
bt.paint("board", (0.40, 0.41, 0.42), 0.0, 0.60)            # compact laminate, light grey
bt.paint("ral7035", bt.from_hex("#CBD0CC"), 0.0, 0.50)
bt.paint("unit_blue", (0.012, 0.020, 0.075), 0.0, 0.45)     # housing of the refrigeration unit, from the maker's picture
bt.paint("foam", (0.66, 0.62, 0.50), 0.0, 0.9)
bt.paint("green_plastic", (0.02, 0.30, 0.06), 0.0, 0.4)


# ------------------------------------------------------------------------------------------------ profiles
def outline(size, opening, inside, lip, depth, radius):
    """Cross-section of a square profile with a T-slot on each side, counter-clockwise, corner at 0, 0."""
    half, o, i = size / 2, opening / 2, inside / 2
    slope = depth - lip - (i - o)                           # the slot narrows at 45 degrees towards its ground
    side = [(-o, -half), (-o, -half + lip), (-i, -half + lip), (-i, -half + lip + slope), (-o, -half + depth)]
    side = side + [(-a, b) for a, b in reversed(side)]
    side += [(half - radius + radius * math.sin(t), -half + radius - radius * math.cos(t)) for t in (0, math.pi / 4, math.pi / 2)]
    points = []
    for quarter in range(4):
        c, s = [(1, 0), (0, 1), (-1, 0), (0, -1)][quarter]
        points += [(half + c * a - s * b, half + s * a + c * b) for a, b in side]
    return [p for n, p in enumerate(points) if p != points[n - 1]]


PROFILE = {
    POST: outline(POST, V["post slot opening"], V["post slot width inside"], V["post slot lip"], V["post slot depth"], V["post corner radius"]),
    STRUT: outline(STRUT, V["strut slot opening"], V["strut slot width inside"], V["strut slot lip"], V["strut slot depth"], V["strut corner radius"]),
}


def profile(size, length, at, axis):
    return bt.extrude("profile", PROFILE[size], length, at, axis, material="alu")


def post(size):
    """A 45 x 45 upright: levelling foot, cover cap, profile, cover cap."""
    high, cap, foot = size[2], 4, V["foot height"]
    middle, r = POST / 2, V["foot diameter"] / 2
    return [bt.revolve("foot", [(0, 0), (r, 0), (r, 4), (r * 0.8, 10), (7, 15), (0, 15)], (middle, middle, 0), sides=24, material="brushed_steel"),
            bt.cylinder("spindle", 6, foot - 15, (middle, middle, 15), sides=12, material="brushed_steel"),
            bt.cylinder("nut", 10.4, 8, (middle, middle, 18), sides=6, material="brushed_steel"),
            bt.box("cap", (POST, POST, cap), (0, 0, foot), 1, 1, "dark_grey"),
            profile(POST, high - foot - 2 * cap, (0, 0, foot + cap), "z"),
            bt.box("cap", (POST, POST, cap), (0, 0, high - cap), 1, 1, "dark_grey")]


def strut(size):
    length = max(size)
    return [profile(STRUT, length, (0, 0, 0), "xyz"[size.index(length)])]


def frame_of_struts(wide, deep, z, step=420):
    """Front and back strut, and cross struts between them not more than `step` apart."""
    fields = max(1, math.ceil((wide - STRUT) / step))
    cross = [profile(STRUT, deep - 2 * STRUT, (i * (wide - STRUT) / fields, STRUT, z), "y") for i in range(fields + 1)]
    return [profile(STRUT, wide, (0, 0, z), "x"), profile(STRUT, wide, (0, deep - STRUT, z), "x"), *cross]


def board(wide, deep, z, material="board"):
    return bt.plate("board", (wide, deep, BOARD), (0, 0, z), 3, 0.8, segments=2, material=material)


def shelf(size):
    wide, deep, high = size
    return [*frame_of_struts(wide, deep, high - BOARD - STRUT), board(wide, deep, high - BOARD)]


def stand(size):
    """A low table on four posts, or, if there is no room for posts, a frame on four pads."""
    wide, deep, high = size
    if high < 150:
        pads = [bt.cylinder("pad", 18, high - BOARD - STRUT, (x, y, 0), sides=20, material="rubber")
                for x in (20, wide - 20) for y in (20, deep - 20)]
        return [*pads, *shelf((wide, deep, high))]
    made = [board(wide, deep, high - BOARD)]
    for x in (0, wide - POST):
        for y in (0, deep - POST):
            made += [bt.move(t, (x, y, 0)) for t in post((POST, POST, high - BOARD))]
        made += [profile(POST, deep - 2 * POST, (x, POST, z), "y") for z in (100, high - BOARD - POST)]
    for y in (0, deep - POST):
        made += [profile(POST, wide - 2 * POST, (POST, y, z), "x") for z in (100, high - BOARD - POST)]
    return made


# ------------------------------------------------------------------------------------------------ plate places
def nest(size):
    return [bt.plate("nest", size, (0, 0, 0), 4, 1, segments=3, material="alu")]


def guides(size, material="black_plastic"):
    """Four corner pieces around a plate. They leave the middle of all four sides free for the jaws."""
    leg, thick = V["guide leg"] + V["guide thickness"], V["guide thickness"]
    (long, short), play = V["plate footprint"], V["guide play"]
    outer = (long + 2 * play + 2 * thick, short + 2 * play + 2 * thick)
    first = (size[0] / 2 - outer[0] / 2, size[1] / 2 - outer[1] / 2)
    corner = [(0, 0), (leg, 0), (leg, thick), (thick, thick), (thick, leg), (0, leg)]
    one = bt.extrude("guide", corner, V["guide height"], (*first, 0), "z", 1.2, material)
    two = bt.mirror(one, "x", size[0] / 2)
    return [one, two, bt.mirror(one, "y", size[1] / 2), bt.mirror(two, "y", size[1] / 2)]


# ------------------------------------------------------------------------------------------------ boxes
def cooler(size):
    """The Cytomat's thermostat: bath below, control head on top. Drawn with its front at y = 0, then turned to the rail."""
    wide, deep, high = size
    top, (head_w, head_d), (left, back) = V["cooler body height"], V["cooler head"], V["cooler head from the left and the back"]
    body = bt.box("body", (wide, deep, top - 10), (0, 0, 10), 5, 2, "white_steel")
    for normal, a, b in (("-y", (0, 0), (wide, 0)), ("x", (wide, 0), (wide, deep)), ("-x", (0, 0), (0, deep)), ("y", (0, deep), (wide, deep))):
        bt.seam(body, (*a, top - 40), (*b, top - 40), normal, 1.5, 2)
    bt.vents(body, 130, 150, 9, (wide / 2, deep, 150), "y")
    at = (left, deep - back - head_d, top - 1)
    head = bt.box("head", (head_w, head_d, high - top + 1), at, 5, 2, "light_grey")
    made = [body, head, bt.panel("display", 96, 34, (left + head_w / 2, at[1], high - 40), "-y", material="screen"),
            bt.text("20.0", 14, (left + head_w / 2, at[1] - 1, high - 40), "-y", material="lamp_green")]
    made += [bt.panel("key", 14, 9, (left + head_w / 2 + x, at[1], high - 80), "-y", corner=2, material="mid_grey") for x in (-30, -10, 10, 30)]
    for y in (deep - 140, deep - 165):
        made.append(bt.pipe("hose", [(left + head_w - 5, y, top + 60), (left + head_w + 28, y, top + 60), (left + head_w + 28, y, top + 5)],
                            7, 12, 18, "black_plastic"))
    made.append(bt.feet([(x, y) for x in (22, wide - 22) for y in (25, deep - 25)], 12, 11))
    return [bt.turn(t, 180, "z", (wide / 2, deep / 2, 0)) for t in made]


def cabinet(size):
    """Schneider Spacial SF: one plain door over the whole front, flat handle, screwed roof."""
    wide, deep, high = size
    door = 18
    body = bt.box("body", (wide, deep - door - 4, high), (0, door + 4, 0), 3, 2, "ral7035")
    bt.seam(body, (wide, door + 4, high - 32), (wide, deep, high - 32), "x", 2, 3)
    bt.seam(body, (0, door + 4, high - 32), (0, deep, high - 32), "-x", 2, 3)
    made = [body, bt.box("seal", (wide - 24, 5, high - 24), (12, door, 12), material="rubber"),
            bt.box("door", (wide - 4, door, high - 10), (2, 0, 5), 3, 2, "ral7035")]
    handle_x, handle_z = wide - 32, 1000
    made += [bt.plate("handle plate", (30, 3, 190), (handle_x - 15, -2.5, handle_z - 95), 8, 1, "y", material="black_plastic"),
             bt.box("handle", (20, 14, 130), (handle_x - 10, 0.0, handle_z - 85), 4, 2, "black_plastic")]
    made += [bt.cylinder("roof screw", 9, 3, (x, y, high - 3.2), sides=12, material="brushed_steel") for x in (30, wide - 30) for y in (55, deep - 30)]
    return [*made[:3], *[bt.move(t, (0, 2.5, 0)) if t.name.startswith("handle plate") else t for t in made[3:]]]


def bin(size):
    """An open plastic bin, wider at the top."""
    wide, deep, high = size
    def cone(name, off, bottom, material):
        thing = bt.box(name, (wide - 2 * off, deep - 2 * off, high - bottom + (20 if off else 0)), (off, off, bottom), 14, 3, material, "z")
        for v in thing.data.vertices:
            share = 0.88 + 0.12 * min(1, v.co.z / high)
            v.co.x, v.co.y = wide / 2 + (v.co.x - wide / 2) * share, deep / 2 + (v.co.y - deep / 2) * share
        return thing
    body = bt.cut(cone("bin", 5, 0, "mid_grey"), cone("inside", 8, 4, "mid_grey"))
    top = high
    for v in body.data.vertices:
        v.co.z = min(v.co.z, top)
    rim = bt.cut(bt.plate("rim", (wide, deep, 14), (0, 0, high - 14), 18, 2, material="mid_grey"),
                 bt.plate("hole", (wide - 16, deep - 16, 40), (8, 8, high - 30), 12, 0))
    return [body, rim]


# ------------------------------------------------------------------------------------------------ the arm's rail
def rail(size):
    """PreciseFlex linear rail, older kind: white end caps, black seal tapes in both sides, sockets at the end x = 0."""
    long, deep, high = size
    cap, (low, top), r = V["rail end cap"], V["rail seal band"], 7
    half = [(0, 0), (0, 14), (1, 14.5), (1, 15.5), (0, 16), (0, 40), (1, 40.5), (1, 41.5), (0, 42), (0, low), (4, low), (4, top), (0, top), (0, high - r),
            (r * 0.3, high - r * 0.3), (r, high)]
    body = bt.extrude("body", [*half, *[(deep - a, b) for a, b in reversed(half)]][::-1], long - 2 * cap, (cap, 0, 0), "x", material="rail_white")
    made = [body, *[bt.box("tape", (long - 2 * cap, 1.5, top - low), (cap, y, low), material="black_plastic") for y in (2.6, deep - 4.1)]]
    for x in (0, long - cap):
        made.append(bt.box("end cap", (cap, deep, high), (x, 0, 0), 4, 2, "rail_white"))
        made += [bt.screw((1 if x == 0 else long - 1, y, z), "-x" if x == 0 else "x", 3.5, 0.8) for y in (12, deep - 12) for z in (14, high - 14)]
    # the sockets, seen from outside: right is towards -y. Places from the maker's picture of the panel.
    stick = V["socket stick-out"]
    def socket(name, wide, tall, right, up, thick, material="black_plastic", corner=1.5):
        return bt.panel(name, wide, tall, (0, deep / 2 - right, up), "-x", thick=thick, corner=corner, material=material)
    made += [socket("network", 18, 26, 7, 68, 1.5, "mid_grey"), socket("network hole", 13, 11, 7, 64, 1.7, "dark_inside", 0.5),
             socket("digital I/O", 39, 9, 8, 43, stick, "brushed_steel", 3), socket("I/O holes", 35, 6, 8, 43, stick + 0.2),
             socket("emergency stop", 18, 8, 9, 20, stick, "brushed_steel", 3), socket("stop holes", 14, 5.5, 9, 20, stick + 0.2),
             socket("switch", 13, 20, 57, 72, 2.5, "green_plastic"), socket("mains", 27, 33, 57, 34, 1.5), socket("mains hole", 20, 14, 57, 41, 1.7, "dark_inside", 3),
             socket("type plate", 42, 30, -52, 27, 0.4, "light_grey", 2)]
    made += [bt.text(words, 3.2, (-0.05, deep / 2 - right, up), "-x") for words, right, up in
             (("ETHERNET", -18, 68), ("DIGITAL I/O", -30, 50), ("E-STOP", -14, 20), ("100-240 VAC", 57, 56))]
    return made


def carriage(size):
    """A cover that grips over the rail: top plate, two skirts, and the opening for the arm's cables."""
    long, deep, high = size
    inner, floor = V["rail width"] + 4, V["rail height"] + 1.5 - V["carriage bottom"]
    wall = (deep - inner) / 2
    body = bt.extrude("carriage", [(0, 0), (wall, 0), (wall, floor), (deep - wall, floor), (deep - wall, 0), (deep, 0), (deep, high - 3),
                                   (deep - 3, high), (3, high), (0, high - 3)], long, axis="x", material="rail_white")
    (cover_x, cover_y), (along, across) = V["carriage cable cover"], V["carriage cable channels"]
    bt.seam_frame(body, cover_x, cover_y, (long / 2, deep / 2, high), "z", "y", 3, 1.2, 2)
    for a, b, n in (((long / 2 - across / 2, deep / 2 + cover_y / 2 + 3), (long / 2 - across / 2, deep + 1), 0),
                    ((long / 2 + across / 2, deep / 2 + cover_y / 2 + 3), (long / 2 + across / 2, deep + 1), 0),
                    ((long / 2 + cover_x / 2 + 3, deep / 2 - along / 2), (long + 1, deep / 2 - along / 2), 0),
                    ((long / 2 + cover_x / 2 + 3, deep / 2 + along / 2), (long + 1, deep / 2 + along / 2), 0)):
        bt.seam(body, (*a, high), (*b, high), "z", 1.2, 2)
    holes = [bt.cylinder("hole", 2.8, 0.3, (long / 2 + x, deep / 2 + y, high - 0.25), sides=12, material="dark_inside")
             for x in (-90, 90) for y in (-105, 105)]
    cover = [bt.cylinder("cover screw", 2.6, 0.3, (long / 2 + x * (cover_x / 2 - 7), deep / 2 + y * (cover_y / 2 - 7), high - 0.25), sides=10, material="brushed_steel")
             for x in (-1, 1) for y in (-1, 1)]
    return [body, *holes, *cover]


# ------------------------------------------------------------------------------------------------ the container
def floor(size):
    """Insulated floor with aluminium bars in the shape of a T along the room; air flows between them."""
    long, wide, low = size
    bars, pitch = V["floor bar height"], V["floor bar pitch"]
    inside = ROOM["size"][1]
    edge, top, web, head = (wide - inside) / 2, V["floor bar top thickness"], V["floor bar web"], pitch - V["floor bar gap"]
    end = long - 25
    made = [bt.box("slab", (long, wide, low - bars - 2), (0, 0, 0), material="light_grey"),
            bt.box("ground", (long, inside, 2), (0, edge, low - bars - 2), material="floor_alu")]
    count = int(inside // pitch)
    first = edge + (inside - (count - 1) * pitch) / 2
    tee = [(-web / 2, 0), (web / 2, 0), (web / 2, bars - top), (head / 2, bars - top), (head / 2, bars), (-head / 2, bars), (-head / 2, bars - top),
           (-web / 2, bars - top)]
    made += [bt.extrude("bar", tee, end - 100, (100, first + i * pitch, low - bars), "x", material="floor_alu") for i in range(count)]
    return made


def wall(size):
    """A long wall: steel outside, foam, stainless lining with upright beads. Drawn as the back wall: its inside is y = 0."""
    long, deep, high = size
    bars, bead, wide, pitch = V["floor bar height"], V["wall rib depth"], V["wall rib width"], V["wall rib pitch"]
    guard, top = bars + V["scuff liner height"], high - V["wall rib end below ceiling"]
    made = [bt.box("lining", (long, 2, high), (0, bead, 0), material="liner"),
            bt.box("wall", (long, deep - bead - 6, high), (0, bead + 2, 0), material="white_steel")]
    count = int((long - wide) // pitch)
    first = (long - count * pitch) / 2
    shape = [(-wide / 2, bead), (-wide * 0.3, 0), (wide * 0.3, 0), (wide / 2, bead)]
    made += [bt.extrude("bead", shape, top - guard - 20, (first + i * pitch, 0, guard + 20), "z", 2, "liner") for i in range(count + 1)]
    step, lines = V["scuff liner height"] / 6, []
    for i in range(6):                                      # the aluminium guard at the foot: six flat bands with grooves between
        z = i * step
        lines += [(3, z), (0, z + 2), (0, z + step - 4), (3, z + step - 2)]
    made.append(bt.extrude("guard", [(bead, 0), *lines, (bead, 6 * step)], long, (0, 0, bars), "x", material="aluminium"))
    pitch = V["outer rib pitch"]
    count = int((long - 60) // pitch)
    first = (long - count * pitch) / 2
    shape = [(-25, 0), (-15, 4), (15, 4), (25, 0)]
    made += [bt.extrude("outer bead", shape, high - 160, (first + i * pitch, deep - 4, 80), "z", material="white_steel") for i in range(count + 1)]
    for x in (long * 0.3, long * 0.72):                     # the red and white load-line labels of the photo, without words
        made += [bt.panel("label", 60, 85, (x, bead, high - 90), "-y", thick=0.4, corner=1, material="print_white"),
                 bt.panel("label head", 60, 18, (x, bead, high - 57), "-y", thick=0.6, corner=1, material="red_plastic")]
    return made


def ceiling(size):
    long, wide, high = size
    strip = V["corner strip"]
    inside = ROOM["size"][1]
    edge = (wide - inside) / 2
    made = [bt.box("roof", (long, wide, high - strip), (0, 0, strip), 2, 1, "white_steel")]
    for side in (0, 1):
        shape = [(0, 0), (4, 0), (strip, strip - 4), (strip, strip), (0, strip)]
        if side:
            shape = [(-a, b) for a, b in reversed(shape)]
        made.append(bt.extrude("strip", shape, long, (0, edge + side * inside, 0), "x", material="aluminium"))
    return made


def end_wall(size):
    """The end with the refrigeration unit: white panel towards the room, the gap for returning air above it, the unit outside."""
    deep, wide, high = size
    margin, gap, header, seam = V["end panel margin"], V["end panel gap at the top"], V["end panel header"], V["end panel seam below ceiling"]
    front = deep - 20
    case = bt.box("case", (front - 45, wide, high), (25, 0, 0), material="white_steel")
    recess = bt.box("recess", (300, 1870, 1239), (0, 214, 231), 60, 2, edges="x")
    bt.cut(case, recess, inside="light_grey")
    # black only behind the two gaps for the air, or it shows at the edge of the panel when the camera looks along it
    made = [case, *[bt.box("dark", (4, wide - 2 * margin, tall), (front - 21, margin, z), material="dark_inside") for z, tall in ((1, 45), (high - gap - 5, gap - 5))],
            bt.box("left", (37, margin, high), (deep - 37, 0, 0), 1, 1, "liner"), bt.box("right", (37, margin, high), (deep - 37, wide - margin, 0), 1, 1, "liner"),
            bt.box("header", (37, wide - 2 * margin, header), (deep - 37, margin, high - header), 1, 1, "liner")]
    # two panels, with a slot for the supply air below them
    low, middle, top = 40, high - seam, high - gap
    for a, b in ((low, middle - 1.5), (middle + 1.5, top)):
        made.append(bt.box("panel", (18, wide - 2 * margin - 4, b - a), (front, margin + 2, a), 2, 1, "white_plastic"))
        made += [bt.screw((deep - 2, margin + 40 + i * (wide - 2 * margin - 80) / 3, z), "x", 7, 1.5) for i in range(4) for z in (a + 25, b - 25)]
    slot = gap - header
    made += [bt.box("grille", (16, wide - 2 * margin, 3), (front - 8, margin, top + (i + 0.5) * slot / 5), material="brushed_steel") for i in range(5)]
    # outside, from the maker's front view: blue housing with fan and control box, compressor and power box below
    blue = [(214, 654), (2084, 654), (2084, 1180), (1765, 1466), (533, 1466), (214, 1180)]
    made.append(bt.extrude("housing", [(y, z) for y, z in blue], 200, (60, 0, 0), "x", 6, "unit_blue"))
    bt.seam(made[-1], (60, 1115, 660), (60, 1115, 1460), "-x", 3, 3)
    made += [bt.panel("sticker", w, 216, (60, y, 941), "-x", thick=0.6, material="print_white") for y, w in ((739, 150), (544, 200))]
    fan_y, fan_z, r = 1465, 1041, 273
    made += [bt.cylinder("fan", r, 3, (60, fan_y, fan_z), "-x", sides=48, material="dark_inside")]
    made += [bt.tube("ring", q + 4, q, 6, (57, fan_y, fan_z), "-x", sides=40, material="black_plastic") for q in (60, 115, 170, 225, r - 4)]
    made += [bt.turn(bt.box("spoke", (5, 2 * r - 10, 6), (52, fan_y - r + 5, fan_z - 3), material="black_plastic"), a, "x", (0, fan_y, fan_z)) for a in (0, 45, 90, 135)]
    made += [bt.panel("control box", 320, 200, (60, 660, 1220), "-x", thick=14, corner=10, material="black_plastic"),
             bt.panel("display", 150, 60, (46, 690, 1255), "-x", thick=1, material="screen"),
             bt.panel("keys", 120, 40, (46, 690, 1170), "-x", thick=1, material="mid_grey"),
             bt.cylinder("compressor", 105, 330, (170, 581, 235), edge=12, sides=32, material="dark_grey"),
             bt.cylinder("receiver", 60, 360, (150, 880, 235), edge=12, sides=24, material="black_plastic"),
             bt.box("power box", (150, 580, 215), (90, 1490, 235), 8, 2, "white_steel")]
    made += [bt.pipe("pipe", points, 11, 10, 40, "dark_metal") for points in
             ([(150, 581, 560), (150, 581, 610), (150, 760, 610), (150, 760, 700)], [(150, 880, 590), (150, 880, 620), (150, 1010, 620), (150, 1010, 300), (220, 1010, 300)])]
    for y in (606, 1659):
        made.append(bt.plate("cover", (14, 530, 420), (12, y - 265, 1800), 40, 3, "x", material="white_steel"))
        for a in (-235, 0, 235):
            for b in (-180, 180):
                made.append(bt.screw((12, y + a, 2010 + b), "-x", 8, 3))
                made[-1].name = "screw outside"
    rim = [(175 + i * 418 - 74, z) for i in range(6) for z in (105, 2230)] + [(y, 105 + i * 354) for i in range(1, 6) for y in (101, 2188)]
    for y, z in rim:                                        # the bolts that hold the unit in the end frame
        made.append(bt.cylinder("screw outside", 11, 6, (25, y, z), "-x", sides=10, material="mid_grey"))
    made.append(bt.tube("air vent", 120, 100, 6, (12, 1659, 2010), "-x", sides=32, material="light_grey"))
    return made


def frame(size):
    """The steel frame at both ends: eight corner castings, posts, sills and headers, and the fixed half of the door hinges."""
    long, wide, high = size
    cl, cw, ch = V["corner casting"]
    low, door = V["floor thickness"], V["door end depth"]
    side = (wide - ROOM["size"][1]) / 2
    made = []
    for x in (0, long - cl):
        for y in (0, wide - cw):
            for z in (0, high - ch):
                block = bt.box("casting", (cl, cw, ch), (x, y, z), 4, 1, "white_steel")
                out_x, out_y, up = (-1 if x == 0 else 1), (-1 if y == 0 else 1), (-1 if z == 0 else 1)
                mx, my, mz = x + cl / 2, y + cw / 2, z + ch / 2
                bt.cut(block, bt.panel("hole", 63, 80, (x if x == 0 else x + cl, my, mz), "x" if out_x > 0 else "-x", thick=2, sink=30, corner=30),
                       bt.panel("hole", 63, 80, (mx, y if y == 0 else y + cw, mz), "y" if out_y > 0 else "-y", thick=2, sink=30, corner=30),
                       bt.panel("hole", 63, 124, (mx, my, z if z == 0 else z + ch), "z" if up > 0 else "-z", "x", thick=2, sink=30, corner=30), inside="dark_inside")
                made.append(block)
    unit = long - door - ROOM["size"][0]
    inner = unit + ROOM["size"][0]                          # the plane of the closed doors' inside
    post = V["door leaf thickness"] - 1                     # the hinge blades lie over the end of the post
    for y in (0, wide - side):
        made.append(bt.box("front post", (cl, side, high - 2 * ch), (0, y, ch), 3, 1, "white_steel"))
        made.append(bt.box("rear post", (post, side, high - 2 * ch), (inner, y, ch), 3, 1, "white_steel"))
    top = low + ROOM["size"][2]
    made += [bt.box("front sill", (cl - 1, wide - 2 * cw, low - 4), (1, cw, 2), 3, 1, "white_steel"), bt.box("front header", (cl, wide - 2 * cw, high - top - 6), (0, cw, top), 3, 1, "white_steel"),
             bt.box("rear sill", (post - 10, wide - 2 * cw, low - 6), (inner, cw, 4), 3, 1, "white_steel"), bt.box("rear header", (post - 10, wide - 2 * cw, high - top - 6), (inner, cw, top), 3, 1, "white_steel"),
             bt.box("threshold", (post - 10, wide - 2 * side, 3), (inner, side, low - 3), material="floor_alu")]
    for y in (177, wide - 177 - 176):                       # the pockets at the foot of both end frames
        made += [bt.box("pocket", (6, 176, 70), (x, y, 2), material="dark_inside") for x in (0, inner + post - 15)]
    pin_x, pin_y = HINGE[0] - ROOM["size"][0] + inner, HINGE[1] + side
    for z in V["hinge heights above the floor"]:
        for y, way in ((pin_y, 1), (wide - pin_y, -1)):
            for up in (-62, 38):
                made.append(bt.cylinder("knuckle", 13, 24, (pin_x, y, low + z + up), sides=20, material="brushed_steel"))
                made.append(bt.box("lug", (pin_x - inner - post + 1, 18, 24), (inner + post - 1, y - 9, low + z + up), material="white_steel"))
    for off in V["bar distances from the middle"]:          # the keepers in which the bars turn
        for y in (wide / 2 - off, wide / 2 + off):
            for z in (low - 48, top + 30):
                made.append(bt.box("keeper", (12, 90, 40), (inner + post - 11, y - 45, z), 2, 1, "brushed_steel"))
    return made


def door_front(size):
    """The door leaf next to the front wall: closed, lining at x = 0, bars and hinges outside."""
    deep, wide, high = size
    aside, below, above = pieces.HARDWARE
    thick, rim = V["door leaf thickness"], V["door gasket width"]
    leaf_w, z0, z1 = wide - aside, below + 10, high - above - 4
    middle = aside + leaf_w                                 # the middle of the container
    y0, y1 = aside + 3, middle - 3
    leaf = bt.box("leaf", (thick - 8, y1 - y0, z1 - z0), (4, y0, z0), 3, 1, "white_steel")
    lining = bt.box("lining", (6, y1 - y0 - 2 * rim, z1 - z0 - 2 * rim), (0, y0 + rim, z0 + rim), 2, 1, "liner")
    gasket = bt.cut(bt.box("gasket", (9, y1 - y0 + 4, z1 - z0 + 4), (thick - 9, y0 - 2, z0 - 2), 2, 1, "rubber"),
                    bt.box("hole", (40, y1 - y0 + 4 - 2 * rim, z1 - z0 + 4 - 2 * rim), (thick - 25, y0 - 2 + rim, z0 - 2 + rim)))
    skin = bt.box("skin", (6, y1 - y0 - 2 * rim, z1 - z0 - 2 * rim), (thick - 6, y0 + rim, z0 + rim), material="white_steel")
    made = [leaf, lining, gasket, skin]
    pin_x, pin_y = HINGE[0] - ROOM["size"][0], HINGE[1] + aside
    for z in V["hinge heights above the floor"]:
        z += below
        made.append(bt.plate("blade", (6, 210, 74), (thick, pin_y, z - 37), 6, 1, "x", material="brushed_steel"))
        made.append(bt.box("ear", (pin_x - thick, 14, 70), (thick, pin_y - 7, z - 35), material="brushed_steel"))
        made.append(bt.cylinder("knuckle", 13, 72, (pin_x, pin_y, z - 36), sides=20, material="brushed_steel"))
        made += [bt.screw((thick + 6, pin_y + a, z + b), "x", 7, 4) for a in (90, 140, 190) for b in (-20, 20)]
    r = V["bar diameter"] / 2
    x = thick + 8 + r
    for off in V["bar distances from the middle"]:
        y = middle - off
        made.append(bt.cylinder("bar", r, high - 30, (x, y, 15), sides=20, material="light_grey"))
        made += [bt.box("cam", (42, 56, 34), (deep - 46, y - 28, z), 6, 2, "brushed_steel") for z in (2, high - 36)]
        for z in (*V["bar guide heights above the floor"], V["hinge heights above the floor"][0], V["hinge heights above the floor"][-1]):
            made.append(bt.box("guide", (2 * r + 14, 2 * r + 12, 44), (thick - 1, y - r - 6, z + below - 22), 5, 2, "brushed_steel"))
            made += [bt.screw((thick, y + s * (r + 18), z + below), "x", 6, 4) for s in (-1, 1)]
            made.append(bt.box("foot", (4, 2 * r + 54, 40), (thick, y - r - 27, z + below - 20), 1, 1, "brushed_steel"))
        z = V["door handle height above the floor"] + below
        made += [bt.box("handle hub", (2 * r + 8, 2 * r + 8, 60), (x - r - 4, y - r - 4, z - 30), 4, 1, "brushed_steel"),
                 bt.box("handle", (9, 330, 32), (x + r - 5, y - r - 330, z - 16), 4, 2, "brushed_steel"),
                 bt.box("handle rest", (x + r - thick, 60, 70), (thick, y - r - 200, z - 60), 4, 1, "brushed_steel")]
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
                bt.PALETTE[name] = bt.PALETTE[slot.material.name]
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


def open_container(room):
    """What a person inside sees of the container, one-sided, on a cut floor. The cut walls show their insulation from above."""
    (length, width, height), side = room["size"], (V["outside width"] - room["size"][1]) / 2
    made = []
    for piece in [*pieces.container(room), *pieces.doors(room)]:
        if piece.name in INSIDE:
            shapes = [(t.name.split(".")[0], t) for t in DRAW[piece.kind](piece.size)]
            seen = [t for name, t in shapes if (name in ("leaf", "lining") if piece.kind.startswith("door") else name not in OUTSIDE)]
            sheets = only_facing(put(seen, piece), INSIDE[piece.name])
            made += sheets if piece.name == "end_wall" else cut_off(sheets, 0)
    near, far = -40, length + V["door leaf thickness"]     # where the floor and the two end walls are cut
    ground = pieces.container(room)[0]
    slab = put(floor(ground.size), ground)
    cutter = bt.box("cut", (near - ground.at[0] + 50, 3000, 600), (ground.at[0] - 50, -300, -400))
    made += [t if t.name.startswith("bar") else bt.cut(t, cutter, keep=True) for t in slab]
    bt.delete(cutter)
    made.append(bt.box("threshold", (far - length, V["outside width"], V["floor thickness"] - 3), (length, -side, -V["floor thickness"]), 2, 1, "light_grey"))
    made = [t for thing in made for t in (cut_off([thing], near) if thing.name.startswith("bar") else [thing])]
    # The cut edge of each wall slopes up to the outside: so the edge of the wall in front of the camera is not in the way either.
    rims = []
    for turn, at, long, thick in ((0, (0, width, height), length, side), (180, (length, 0, height), length, side),
                                  (90, (0, 0, height), width, -near), (270, (length, width, height), width, far - length)):
        for low, high, material in ((0, 0.1, "white_steel"), (0.1, 0.9, "foam"), (0.9, 1, "white_steel")):
            low, high = low * thick, high * thick
            strip = bt.extrude("rim", [(low, low), (low + 0.1, low - 0.1), (high + 0.1, high - 0.1), (high, high)], long, axis="x", material=material)
            c, s = round(math.cos(math.radians(turn))), round(math.sin(math.radians(turn)))
            rims += only_facing([bt.move(bt.turn(strip, turn), at)], (0.7 * s, -0.7 * c, 0.7), 0.9)
    return made + rims


OUTSIDE = {"wall", "outer bead", "case", "housing", "sticker", "fan", "ring", "spoke", "control box", "display", "keys", "compressor", "receiver",
           "power box", "pipe", "cover", "screw outside", "air vent"}       # shapes of the walls that nobody sees from inside


def closed_container(room):
    """The whole container as it stands on a yard, without the two leaves of the door: those turn."""
    return [t for piece in pieces.container(room) for t in put(DRAW[piece.kind](piece.size), piece)]


# ------------------------------------------------------------------------------------------------ all together
DRAW = {"post": post, "shelf": shelf, "stand": stand, "strut_x": strut, "strut_y": strut, "strut_z": strut, "nest": nest, "guides": guides,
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


def pictures(room, drawn):
    """Rail and rack. The pictures of the whole room come from PyLabRobot's viewer: only there one looks through the walls as intended."""
    things = {name: drawn[file] for name, file in pieces.files(room).items()}
    carriage = bt.move(bt.copy(things["carriage"]), (1000, 0, 0))
    bt.render(HERE / "preview" / "rail.png", (-62, 28), [things["rail"], carriage], 1200, 600)
    bt.render(HERE / "preview" / "rack.png", (150, 20), [things["racks_ab"], things["cooler"]], 1000, 900)


if __name__ == "__main__":
    bt.start()
    names = [a for a in bt.arguments() if not a.startswith("--")] or ["g", "f"]
    rooms = [pieces.load_room(n) for n in names]
    made = build(rooms)
    if "--render" in bt.arguments():
        pictures(rooms[0], made)
