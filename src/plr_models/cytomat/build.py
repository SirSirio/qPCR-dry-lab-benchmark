"""Builds the GLB files of the Cytomat 2 C450-LiN and of its cold sister C425-LiN from spec.json. Start it with Blender, see
../common/README.md. `--render` makes the previews. motion_check.py looks for parts that cut each other.

People's side (door, display) = front, y = 0. The plate station of the robot stands behind the rear wall, y = 511.
Handler, lift, arm and shovel are drawn at the plate station: arm to the back, shovel in, its top at the seat of a plate.
"""

import json
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "common"))
import blender_tools as bt

spec = bt.load_spec(HERE)
v = spec["values"]
WIDE, DEEP, TOP, FOOT = v["width"], v["depth without station"], v["height with feet"], v["foot height"]
MAIN, FRONT = v["main cabinet x"][1], v["cabinet front y"]
STATION_X, STATION_Y, SEAT = v["station plate centre x, y, z"]
PIVOT_Y = v["handler pivot y"]
PLATE_LONG, PLATE_SHORT = 127.76, 85.48      # mm, the standard plate

bt.start()
# The light of PyLabRobot's viewer stands still in the room and falls mostly on faces that look to +y, which is our rear side. The same
# paint would be blown out there and grey at the front, so the rear side has a darker white.
WHITE = bt.paint("cabinet_white", (0.76, 0.765, 0.77), roughness=0.55, shine=0.6)
REAR = bt.paint("cabinet_white_rear", (0.55, 0.555, 0.56), roughness=0.6, shine=0.4)
UPPER = bt.paint("cabinet_white_top", (0.65, 0.655, 0.66), roughness=0.6, shine=0.4)
WORD = bt.paint("cover_word", bt.from_hex("#5b7fbd"), roughness=0.7)
REAR_PLASTIC = bt.paint("white_plastic_rear", (0.56, 0.56, 0.555), roughness=0.6, shine=0.5)
GAP = bt.paint("gap", (0.05, 0.052, 0.055), roughness=0.9, shine=0.0)
RIBBON = bt.paint("ribbon_blue", bt.from_hex("#a3bbdd"), roughness=0.5)
RIB = bt.paint("ribbon_rib", bt.from_hex("#8fa9cf"), roughness=0.5)
PRINT_BLUE = bt.paint("print_blue", bt.from_hex("#7f9ccb"), roughness=0.7)
STRIP = bt.paint("display_strip", bt.from_hex("#2e2e30"), roughness=0.5)
SCREEN_WHITE = bt.paint("screen_white", (0.74, 0.76, 0.80), roughness=0.3, glow=0.25)
SCREEN_BLUE = bt.paint("screen_blue", bt.from_hex("#1c54d8"), roughness=0.3, glow=0.25)
SIGN_BLUE = bt.paint("sign_blue", bt.from_hex("#12358c"), roughness=0.6)
SIGN_YELLOW = bt.paint("sign_yellow", bt.from_hex("#f7b52c"), roughness=0.6)
PRINT_GREY = bt.paint("print_grey", bt.from_hex("#55626d"), roughness=0.7)
BAND = bt.paint("cover_band", bt.from_hex("#b4b8bd"), roughness=0.5)
RED = bt.paint("print_red", bt.from_hex("#d92b2b"), roughness=0.7)
HOSE = bt.paint("hose_grey", bt.from_hex("#45484b"), roughness=0.6)
CHAMBER = bt.paint("chamber_steel", (0.20, 0.21, 0.22), metallic=0.8, roughness=0.32)
SEAL = bt.paint("seal_grey", (0.42, 0.43, 0.45), roughness=0.7)
LINER = bt.paint("door_liner", (0.80, 0.80, 0.81), roughness=0.45)
STATION = bt.paint("station_grey", bt.from_hex("#56575b"), roughness=0.5)
SILICONE = bt.paint("gate_silicone", bt.from_hex("#7a2422"), roughness=0.8)
CABLE_BLUE = bt.paint("cable_blue", bt.from_hex("#243c78"), roughness=0.5)
PANEL = bt.paint("connector_panel", (0.36, 0.37, 0.38), roughness=0.6)
LABEL = bt.paint("type_plate", bt.from_hex("#93a2ae"), roughness=0.6)
HEAD = bt.paint("tower_head", (0.76, 0.77, 0.78), metallic=0.3, roughness=0.32)       # bright machined aluminium
BAR = bt.paint("dark_brushed", (0.27, 0.275, 0.28), metallic=0.5, roughness=0.5)
ALU = bt.paint("light_aluminium", (0.56, 0.58, 0.60), metallic=0.3, roughness=0.45)      # full metal looks nearly black in the viewer
GATE = bt.paint("gate_steel", bt.from_hex("#b9bab6"), metallic=0.65, roughness=0.16)
STACKER = bt.paint("stacker_steel", (0.55, 0.56, 0.57), metallic=0.4, roughness=0.4)


def block(name, x, y, z, material=WHITE, radius=0.0, **more):
    """A box between two values on every axis."""
    return bt.box(name, (x[1] - x[0], y[1] - y[0], z[1] - z[0]), (x[0], y[0], z[0]), radius, material=material, **more)


def sheet(name, x, y, z, corner, material=WHITE, axis="y", edge=0.0, segments=6):
    """The same with round corners in its plane."""
    return bt.plate(name, (x[1] - x[0], y[1] - y[0], z[1] - z[0]), (x[0], y[0], z[0]), corner, edge, axis, segments, material)


def screw(at, normal, radius=4.0, head=1.0, material="brushed_steel", up="z"):
    """The head of a screw with few triangles and no hidden faces: there are a hundred of them."""
    ring = [(math.cos(k * math.pi / 5), math.sin(k * math.pi / 5)) for k in range(10)]
    hexagon = [(math.cos(k * math.pi / 3), math.sin(k * math.pi / 3)) for k in range(6)]

    def piece(name, points, faces, colour):
        mesh = bt.bpy.data.meshes.new(name)
        mesh.from_pydata(points, [], faces)
        made = bt.bpy.data.objects.new(name, mesh)
        bt.bpy.context.scene.collection.objects.link(made)
        return bt.set_material(made, colour)
    rim = piece("rim", [(radius * a, radius * b, -0.3) for a, b in ring] + [(radius * 0.88 * a, radius * 0.88 * b, head) for a, b in ring],
                [(k, (k + 1) % 10, 10 + (k + 1) % 10, 10 + k) for k in range(10)] + [tuple(range(10, 20))], material)
    socket = piece("socket", [(radius * 0.45 * a, radius * 0.45 * b, head + 0.12) for a, b in hexagon], [tuple(range(6))], "dark_inside")
    return bt.on_surface(bt.join("screw", [rim, socket]), at, normal, up)


def rear_white(thing):
    """The darker whites for all faces that look to the back or up."""
    names = [m.name for m in thing.data.materials]
    for colour in (REAR, UPPER):
        thing.data.materials.append(bt.material(colour))
    for face in thing.data.polygons:
        if names[min(face.material_index, len(names) - 1)] == WHITE and max(face.normal.y, face.normal.z) > 0.7:
            face.material_index = len(names) + (face.normal.z > 0.7)
    return thing


def seen_from(thing, normal):
    """Keep only the faces that look along `normal`: enough for print and labels on a wall."""
    way = bt.AXES[normal]
    b = bt.bmesh.new()
    b.from_mesh(thing.data)
    bt.bmesh.ops.delete(b, geom=[f for f in b.faces if f.normal.dot(way) < 0.5], context="FACES")
    b.to_mesh(thing.data)
    b.free()
    return thing


def without_hidden(things, hidden):
    """Take away faces that lie wholly inside a wall. `hidden` says for a point if it is in there."""
    for thing in things:
        b = bt.bmesh.new()
        b.from_mesh(thing.data)
        bt.bmesh.ops.delete(b, geom=[f for f in b.faces if all(hidden(v.co) for v in f.verts)], context="FACES")
        b.to_mesh(thing.data)
        b.free()
    return things


def text(words, height, at, normal="-y", **more):
    """Print on a surface. Small print is flat: only the side that is seen, with simpler curves."""
    made = bt.text(words, height, at, normal, **{"detail": 2 if height > 7.5 else 1, "font": "Inter.woff2" if height > 3.5 else None, **more})
    return made if height > 20 else seen_from(made, normal)


def frame(name, x, z, wide, y, corner, material):
    """A flat ring that looks to the front or to the back, `wide` mm broad, inside the rectangle x, z."""
    ring = sheet(name, x, y, z, corner, material)
    hole = sheet("hole", (x[0] + wide, x[1] - wide), (y[0] - 5, y[1] + 5), (z[0] + wide, z[1] - wide), max(corner - wide, 1))
    return bt.cut(ring, hole, inside=material)


# ==================================================================================================== cabinet
def cabinet(cold):
    """The standing body with all that does not move inside it."""
    out = []
    inside_x, inside_y, inside_z = v["chamber inside x"], v["chamber inside y"], v["chamber inside z"]
    open_x, open_z, corner = v["chamber opening x"], v["chamber opening z"], v["chamber opening corner radius"]
    gate_x, gate_low, gate_top = v["gate opening x"], v["gate opening bottom z"], v["gate opening top z"]

    main = block("main cabinet", (0, MAIN), (FRONT, DEEP), (FOOT, TOP), radius=1.5)
    left, right, front = v["top seam x, y"]
    for a, b in (((left, DEEP + 2), (left, front)), ((left, front), (right, front)), ((right, front), (right, DEEP + 2)),
                 ((0, FRONT), (left, front)), ((MAIN, FRONT), (right, front))):
        bt.seam(main, (*a, TOP), (*b, TOP), "z", 1.5, 1.2, GAP)
    bt.cut(main, sheet("chamber", inside_x, inside_y, inside_z, 32), inside=CHAMBER)
    bt.cut(main, sheet("front opening", open_x, (FRONT - 10, inside_y[0] + 5), open_z, corner), inside=CHAMBER)
    bt.cut(main, sheet("gate opening", gate_x, (inside_y[1] - 5, DEEP + 10), (gate_low, gate_top), 24), inside=CHAMBER)
    out.append(rear_white(main))
    x0, x1, z0, z1 = v["front gasket x, z"]
    out.append(frame("front gasket", (x0, x1), (z0, z1), 9, (FRONT - 2.4, FRONT + 0.5), 40, SEAL))
    for x in (127, 328):
        for z in (z0 - 9, z1 + 9):
            out.append(screw((x, FRONT, z), "-y", 2.6, 1.0))
    for z in (119, 425, 722):
        for x in (x0 - 8, x1 + 8):
            out.append(screw((x, FRONT, z), "-y", 2.6, 1.0))
    out.append(block("door switch", (213, 243), (FRONT - 2, FRONT + 0.5), (817, 827), "white_plastic", 1))

    # side cabinet with the electronics and the water tank
    side_front = v["side cabinet front y"]
    side = block("side cabinet", v["side cabinet x"], (side_front, DEEP), (FOOT, TOP), radius=1.5)
    x0, x1, z0, z1 = v["water tank door x, z"]
    bt.seam_frame(side, x1 - x0, z1 - z0, ((x0 + x1) / 2, side_front, (z0 + z1) / 2), corner=3, gap=1.5, depth=2, inside=GAP)
    out.append(rear_white(side))
    x0, x1, z0, z1 = v["water tank handle x, z"]
    out.append(bt.extrude("tank handle", [(side_front + 1, z0), (side_front - 9, z0), (side_front - 12, z0 + 4), (side_front - 11, z0 + 13),
                                          (side_front - 4, z1), (side_front + 1, z1)], x1 - x0, (x0, 0, 0), "x", 0.8, ALU))
    y0, y1 = v["side vents y"]
    for z0, z1 in v["side vents z"]:                # a perforated sheet, drawn as a dark field with thin bars
        out.append(block("vent field", (WIDE - 1, WIDE + 0.15), (y0, y1), (z0, z1), "dark_grey"))
        for i in range(47):
            y = y0 + (y1 - y0) * i / 46
            out.append(seen_from(block("bar", (WIDE - 1, WIDE + 0.45), (y - 0.95, y + 0.95), (z0, z1), WHITE), "x"))
        for i in range(13):
            z = z0 + (z1 - z0) * i / 12
            out.append(seen_from(block("bar", (WIDE - 1, WIDE + 0.45), (y0, y1), (z - 0.95, z + 0.95), WHITE), "x"))

    # upper end of the hose with the cables of the display, body halves of the hinges, feet
    y0, y1, z0, z1 = v["hose upper elbow y, z"]
    out += elbow((MAIN, v["hose outer x"]), (y0, y1), (z0, z1), "down")
    pin_x, pin_y = v["door hinge pin x, y"]
    for z0, z1 in v["hinge heights"]:
        out.append(block("hinge leaf", (MAIN, MAIN + 4), (pin_y + 3, 113), (z0, z1), "black_plastic", 1))
        for z in (z0 + 10, z1 - 10):
            out.append(screw((MAIN + 4, 101, z), "x", 4, 0.8, "dark_metal"))
        for i in (0, 2):
            third = (z1 - z0) / 4
            out.append(bt.cylinder("knuckle", 5.4, third - 0.3, (pin_x, pin_y, z0 + i * third), sides=20, material="black_plastic"))
            out.append(block("knuckle web", (MAIN + 1, pin_x), (pin_y, pin_y + 5), (z0 + i * third, z0 + (i + 1) * third - 0.3), "black_plastic"))
    out += [bt.cylinder("foot", v["foot diameter"] / 2, FOOT + 1, (x, y, 0), sides=20, material="rubber") for x in v["foot places x"] for y in v["foot places y"]]
    out.append(block("bottom strip", (60, 396), (241, 443), (4.5, FOOT + 1), "light_grey"))

    # screws of the sheets, places from the drawing
    for z in (43, 252, 462, 671, 877):
        out.append(screw((WIDE, 142, z), "x", 4, 0.8))
    for y in (165, 323, 481):
        for z in (16, 899):
            out.append(screw((WIDE, y, z), "x", 4, 0.8))
    for y, z in ((497, 864), (497, 478), (143, 881), (143, 655), (490, 896), (315, 896), (160, 896)):
        out.append(screw((0, y, z), "-x", 4, 0.8))
    for x, y in ((62, 450), (395, 450), (62, 204), (395, 204), (79, 151), (228, 151), (380, 151)):
        out.append(screw((x, y, TOP), "z", 4, 0.8, up="y"))
    for x in (10, 562):
        for z in (30, 244, 458, 672, 888):
            out.append(screw((x, DEEP, z), "y", 4, 1.0))
    for x in (58, 228, 396, 480, 546):
        for z in (17, 898):
            out.append(screw((x, DEEP, z), "y", 4, 1.0))

    out += without_hidden(back(cold), lambda p: p.y <= DEEP + 0.01)
    out += chamber(cold)
    return out


def elbow(x, y, z, way):
    """Black corner piece of the hose on a side wall. The hose leaves it downwards or upwards."""
    middle_x, middle_y, r = x[1] - 15, (y[0] + y[1]) / 2, (y[1] - y[0]) / 2 - 1
    low, high = z
    flange = high - 15 if way == "down" else low + 15
    return [bt.cylinder("elbow foot", r, middle_x - x[0], (x[0] - 0.5, middle_y, flange), "x", 1, 24, material=HOSE),
            bt.cylinder("elbow", r, high - low, (middle_x, middle_y, low), "z", 5, 24, material=HOSE),
            bt.tube("elbow collar", r + 1.0, r - 3, 9, (middle_x, middle_y, low if way == "down" else high - 9), edge=0.8, sides=20, material=HOSE)]


# ==================================================================================================== rear side
def on_back(x, z, wide, high, material, thick=1.0, corner=2.0, edge=0.3):
    return bt.panel("panel", wide, high, (x, DEEP, z), "y", thick=thick, corner=corner, edge=edge, material=material)


def on_cover(name, x, z, y, thick, material):
    return block(name, x, (y - 0.2, y + thick), z, material)


def back(cold):
    """Everything on the rear wall: covers, gate frame, plate station, connectors."""
    out = []

    def gap(x, z, wide=1.6):                        # the dark line around a cover; without it white on white has no edge in the viewer
        out.append(block("gap", (x[0] - wide, x[1] + wide), (DEEP - 0.2, DEEP + 0.2), (z[0] - wide, z[1] + wide), GAP))
    gap((MAIN + 0.4, MAIN + 0.4), (FOOT + 2, TOP - 2), 1.0)
    x0, x1, z0, z1 = v["rear upper cover x, z"]
    n0, n1, low = v["rear upper cover narrow part x, z"]
    gap((x0, x1), (z0, z1))
    gap((n0, n1), (low, z0 + 5))
    outline = [(n0, low), (n1, low), (n1, z0), (x1, z0), (x1, z1), (x0, z1), (x0, z0), (n0, z0)]
    out.append(bt.extrude("upper cover", outline, 2.0, (0, DEEP - 0.5, 0), "y", 0.4, REAR))
    for x, z in ((x0 + 10, z1 - 34), (x1 - 10, z1 - 34), (x0 + 10, z0 + 48), (x1 - 10, z0 + 48), (n0 + 16, low + 10), (n1 - 16, low + 10)):
        out.append(screw((x, DEEP + 1.5, z), "y", 4, 1.0))

    # cover over the open gate: two boxes at the sides, a flat part between them, hollow below
    (x0, x1), (z0, z1) = v["gate cover x"], v["gate cover z"]
    gap((x0, x1), (z0 + 2, z1))
    far, near = DEEP + v["gate cover sides stand out"], DEEP + v["gate cover middle stands out"]
    m0, m1 = v["gate cover middle x"]
    cover = bt.extrude("gate cover", [(x0, DEEP - 0.5), (x1, DEEP - 0.5), (x1, far), (m1, far), (m1, near), (m0, near), (m0, far), (x0, far)],
                       z1 - z0, (0, 0, z0), "z", 0.8, WHITE)
    bt.cut(cover, block("room for the gate", (x0 + 28, x1 - 28), (DEEP - 5, near - 2.5), (z0 - 5, z1 - 1.8)),
           block("left hollow", (x0 + 2, m0 - 2), (DEEP - 5, far - 2), (z0 - 5, z1 - 4)),
           block("right hollow", (m1 + 2, x1 - 2), (DEEP - 5, far - 2), (z0 - 5, z1 - 4)), inside="light_grey")
    out.append(rear_white(cover))
    band0, band1 = v["gate cover band z"]
    out.append(on_cover("band", (m0 + 0.6, m1 - 0.6), (band0, band1), near, 0.4, BAND))
    a, b, c, d = v["gate cover word x, z"]
    word = text("CYTOMAT", d - c, ((a + b) / 2, near + 0.6, (c + d) / 2), "y", bold=1.8, material=WORD, detail=4)
    (left, _, _), (right, _, _) = bt.bounds(word)
    slant = 0.2 * (d - c)
    bt.scale(word, ((b - a - slant) / (right - left), 1, 1), ((left + right) / 2, 0, 0))
    for vertex in word.data.vertices:               # slanted to the right for somebody behind the machine: towards -x
        vertex.co.x -= 0.2 * (vertex.co.z - (c + d) / 2)
    out.append(word)
    a, b, c, d = v["gate cover sign x, z"]
    out += warning_triangle(((a + b) / 2, near, c), b - a, "y", "hand")
    for z in (453, 341):
        for x, normal in ((x0, "-x"), (x1, "x")):
            out.append(screw((x, DEEP + 22, z), normal, 4, 0.8))

    # frame of the gate: two aluminium profiles, the rubber around the opening, the strip below
    (x0, x1), low, stand = v["gate frame x"], v["gate frame bottom z"], v["gate frame stands out"]
    for a, b, side in ((x0, x0 + 21, 1), (x1 - 21, x1, -1)):
        profile = block("gate profile", (a, b), (DEEP - 0.5, DEEP + stand), (low, z0 + 6), ALU, 0.6)
        for i in (1, 2):
            at = a + 7 * i if side > 0 else b - 7 * i
            bt.seam(profile, (at, DEEP + stand, low), (at, DEEP + stand, z0 + 7), "y", 1.2, 1.2, "dark_metal")
        out.append(profile)
        out.append(screw(((a + b) / 2, DEEP + stand, 208), "y", 4.4, 1.2))
        inner = (b, b + 15) if side > 0 else (a - 15, a)
        out.append(block("guide", inner, (DEEP - 0.5, DEEP + 2.5), (low + 4, z0 + 6), "brushed_steel"))
    open_x, open_low, open_top = v["gate opening x"], v["gate opening bottom z"], v["gate opening top z"]
    out.append(frame("gate rubber", (open_x[0] - 9, open_x[1] + 9), (open_low - 9, open_top + 9), 9, (DEEP - 0.5, DEEP + 3), 32, SEAL))
    out.append(block("gate strip", (118, 340), (DEEP - 0.5, DEEP + 2.5), (154, 164), "brushed_steel", 0.5))

    out += station()

    # connectors on the side of the electronics
    x0, x1, z0, z1 = v["connector panel x, z"]
    gap((x0, x1), (z0, z1), 1.0)
    out.append(on_back((x0 + x1) / 2, (z0 + z1) / 2, x1 - x0, z1 - z0, PANEL, 1.2, 2))
    out += legend_plate()
    face = DEEP + 1.2
    for x, z in ((x0 - 5, z1 - 8), (x1 + 6, z1 - 8), (x0 - 5, 402), (x1 + 6, 402), (x0 - 5, z0 + 8), (x1 + 6, z0 + 8)):
        out.append(screw((x, DEEP, z), "y", 4, 1.0))
    for z in v["gas filter z"]:                     # CO2 below, N2/O2 above: round filters with a nipple
        out.append(bt.cylinder("gas filter", v["gas filter radius"], 10, (512, face - 0.3, z), "y", 1.5, 28, material=REAR_PLASTIC))
        out.append(bt.cylinder("nipple", 4, 16, (512, face + 9, z), "y", 0, 12, material=REAR_PLASTIC))
        out.append(bt.cylinder("nipple end", 3, 14, (512, face + 24, z), "y", 0, 12, material=REAR_PLASTIC))
    out.append(bt.panel("ethernet cover", 34, 27, (512, face, 417.5), "y", thick=0.8, corner=1.5, material=ALU))
    for x in (526.7, 496.2):
        out.append(bt.panel("RS232 cover", 18.5, 33, (x, face, 380.5), "y", thick=0.8, corner=1.5, material=ALU))
        for z in (393, 368):
            out.append(screw((x, face + 0.8, z), "y", 2.2, 0.8))
    out += plug((526.7, face, 341), "z", (526.7, 361))
    out.append(bt.cylinder("round socket", 11, 3, (496, face - 0.3, 335.5), "y", 0.5, 24, material="black_plastic"))
    out += plug((510, face, 302.5), "x", (487, 302.5))
    out.append(bt.cylinder("valve", 10, 4, (526.7, face - 0.3, 275), "y", 0.6, 24, material="black_plastic"))
    out.append(bt.panel("alarm port", 27.5, 17.5, (497, face, 277), "y", thick=2, corner=1, material="black_plastic"))
    out.append(bt.cylinder("small valve", 6, 4, (527, face - 0.3, 255.6), "y", 0.6, 20, material="black_plastic"))
    out.append(bt.cylinder("air inlet", 11, 4, (496, face - 0.3, 255.6), "y", 0.6, 24, material="black_plastic"))
    out.append(bt.panel("mains field", 52.5, 34.5, (512, face, 220.8), "y", thick=2, corner=2, material="black_plastic"))
    out.append(bt.panel("mains switch", 14, 24, (526, face + 2, 220.8), "y", thick=3, corner=1.5, material="dark_grey"))
    out.append(block("mains plug", (486, 505), (face + 1, face + 34), (206, 236), "black_plastic", 2.5))
    out.append(bt.pipe("mains cable", [(495.5, face + 24, 210), (495.5, face + 24, 164)], 4.5, 12, material="black_plastic"))
    out.append(bt.cylinder("cable sleeve", 7, 20, (495.5, face + 24, 188), "z", 1, 16, top_radius=8, material="black_plastic"))

    # lower part: type plate, overpressure opening, plug, the two ports for the cooling liquid
    x0, x1, z0, z1 = v["type plate x, z"]
    out.append(on_back((x0 + x1) / 2, (z0 + z1) / 2, x1 - x0, z1 - z0, LABEL, 0.4, 3, 0))
    out.append(text("Cytomat 2 C425-LiN" if cold else "Cytomat 2 C450-LiN", 5.2, ((x0 + x1) / 2, DEEP + 0.4, z1 - 12), "y", bold=0.1))
    for i, words in enumerate(("4 - 25 °C" if cold else "4 - 50 °C", "Made in Germany")):
        out.append(text(words, 4, ((x0 + x1) / 2, DEEP + 0.4, z1 - 26 - 12 * i), "y"))
    for z in (z0 + 8, z0 + 17):
        out.append(bt.panel("line", x1 - x0 - 12, 0.7, ((x0 + x1) / 2, DEEP + 0.4, z), "y", thick=0.2, corner=0, edge=0, material="print_black"))
    x, z = v["overpressure opening x, z"]
    out.append(bt.cylinder("overpressure disc", 24, 3, (x, DEEP - 0.3, z), "y", 0.6, 28, material=ALU))
    out.append(bt.cylinder("overpressure outlet", 12, 28, (x, DEEP + 2.5, z), "y", 1.5, 28, material=REAR_PLASTIC))
    out.append(bt.cylinder("overpressure filter", 6, 0.4, (x, DEEP + 30.4, z), "y", 0, 20, material=bt.paint("filter_sand", (0.5, 0.36, 0.2))))
    x, z = v["round plug x, z"]
    out.append(bt.cylinder("plug disc", 17, 3, (x, DEEP - 0.3, z), "y", 0.6, 24, material=ALU))
    out.append(bt.cylinder("plug", 9, 14, (x, DEEP + 2.5, z), "y", 1.5, 24, material=REAR_PLASTIC))
    *ports, z = v["heat liquid ports x, z"]
    for x in ports:
        out.append(on_back(x, z, 55, 55, ALU, 2.0, 8))
        out.append(bt.cylinder("port", 11, 14, (x, DEEP + 1.8, z), "y", 1, 24, material="brushed_steel"))
        out.append(bt.cylinder("port end", 7, 5, (x, DEEP + 15, z), "y", 0, 12, material="brushed_steel"))
        if cold:                                    # the cooling hoses start here; where they run is up to the room
            out.append(bt.pipe("cooling hose", [(x, DEEP + 16, z), (x, DEEP + 52, z), (x, DEEP + 52, 9)], 12, 16, 26, "rubber"))
            out.append(bt.tube("hose clip", 13.4, 11, 9, (x, DEEP + 20, z), "y", 0.5, 24, material="brushed_steel"))
    return out


def legend_plate():
    """The blue-grey plate beside the connectors with their names: a ring or a frame for each, and lines of small print."""
    a, b, c, d = v["legend plate x, z"]
    out = [on_back((a + b) / 2, (c + d) / 2, b - a, d - c, LABEL, 0.5, 4, 0)]
    y = DEEP + 0.5

    def line(x, z, w):
        out.append(block("print", (x - w / 2, x + w / 2), (y - 0.1, y + 0.4), (z - 0.5, z + 0.5), PRINT_GREY))
    for x, z, r in ((441, 562, 14), (441, 487, 14), (452, 335, 6), (430, 335, 6), (452, 275, 5), (430, 255, 5)):
        ring = bt.tube("print", r, r - 0.9, 0.5, (x, y - 0.1, z), "y", sides=20, material=PRINT_GREY)
        out.append(ring)
        line(x, z + r + 5, 2 * r + 8)
        line(x, z + r + 8, 2 * r + 2)
    for x, z, w, h in ((441, 417, 26, 18), (452, 380, 13, 26), (430, 380, 13, 26), (441, 302, 26, 12), (441, 221, 34, 26)):
        out.append(bt.cut(block("print", (x - w / 2, x + w / 2), (y - 0.1, y + 0.4), (z - h / 2, z + h / 2), PRINT_GREY),
                          block("hole", (x - w / 2 + 0.8, x + w / 2 - 0.8), (y - 5, y + 5), (z - h / 2 + 0.8, z + h / 2 - 0.8)), inside=PRINT_GREY))
        line(x, z + h / 2 + 4, w)
    return out[:1] + [seen_from(thing, "y") for thing in out[1:]]


def plug(at, along, end):
    """A nine-pin plug that lies on its socket, with a short piece of its cable. `along` = the way the cable leaves."""
    x, y, z = at
    size = (17, 13, 32) if along == "z" else (32, 13, 17)
    pieces = [bt.box("plug", size, (x - size[0] / 2, y - 0.3, z - size[2] / 2), 2, material="light_grey")]
    pieces.append(bt.pipe("plug cable", [(x, y + 8, z), (end[0], y + 8, end[1]), (end[0], y + 26, end[1] + 6)], 3.2, 12, 10, REAR_PLASTIC))
    return pieces


def station():
    """The transfer station: a grey plate with four corners on an adjustable foot. The plate lies with its long side to the back."""
    out = []
    (x0, x1), (low, high) = v["station platform x"], v["station platform z"]
    long, wide = v["station nest size x, y"][1], v["station nest size x, y"][0]
    y0, y1 = STATION_Y - long / 2, STATION_Y + long / 2
    out.append(sheet("platform", (x0, x1), (y0 + 10.5, y1 - 11.5), (low, high), 5, STATION, "z", 0.5))
    cx, cy = v["station corner size x, y"]
    rim = v["station corner top z"]
    plate_x, plate_y = PLATE_SHORT / 2 + 0.5, PLATE_LONG / 2 + 0.5
    for sx in (-1, 1):
        for sy in (-1, 1):
            def spot(a, b):                         # a, b = distance from the outer corner of the station to its inside
                return STATION_X + sx * (wide / 2 - a), STATION_Y + sy * (long / 2 - b)
            shape = [spot(0, 11), spot(10, 0), spot(cx, 0), spot(cx, cy), spot(0, cy)]
            out.append(bt.extrude("corner", shape, SEAT - 0.05 - low, (0, 0, low), "z", 0.5, STATION))
            ax, ay = wide / 2 - plate_x, long / 2 - plate_y       # outside of the plate: a raised rim
            for ring in ([spot(0.2, 11), spot(ax, 9.5), spot(ax, cy), spot(0.2, cy)], [spot(10, 0.2), spot(cx, 0.2), spot(cx, ay), spot(9.0, ay)],
                         [spot(0.2, 11), spot(10, 0.2), spot(9.0, ay), spot(ax, ay), spot(ax, 9.5)]):
                out.append(bt.extrude("rim", ring, rim - SEAT + 0.5, (0, 0, SEAT - 0.5), "z", 0, STATION))
    for dy in (-7.5, 7.5):
        out.append(screw((STATION_X, STATION_Y + dy + 0.5, high - 0.6), "z", 6.5, 0.8, up="y"))
    # foot: a steel angle on a block that can be shifted
    low_z, high_z = v["station bracket z"]
    out.append(block("angle upright", (218, 287), (DEEP + 55, DEEP + 58), (low_z, low), "brushed_steel", 0.6))
    out.append(block("angle top", (218, 287), (DEEP + 55, STATION_Y + 26), (low - 2, low - 0.1), "brushed_steel"))
    out.append(block("side plate", (222, 283), (DEEP + 58, DEEP + 61), (100, 175), ALU, 1))
    out.append(block("foot block", (216, 289), (DEEP + 15, DEEP + 55), (low_z + 2, 131), ALU, 1.5))
    out.append(sheet("foot plate", (188, 318), (DEEP - 0.5, DEEP + 16), (60, high_z), 5, ALU, "y", 0.8))
    for x in (197, 309):
        for z in (72, 130):
            out.append(screw((x, DEEP + 16, z), "y", 4, 1.2))
    for x in (232, 273):
        for z in (112, 160):
            out.append(screw((x, DEEP + 61, z), "y", 4.5, 1.2))
    out.append(sheet("clamp plate", (108, 132), (DEEP - 0.5, DEEP + 2), (62, 134), 4, ALU, "y", 0.4))
    # the sensor that sees a plate on the station, below the corner next to the gate
    sensor_x, sensor_y = STATION_X - wide / 2 + 9, STATION_Y - long / 2 + 9
    out.append(bt.cylinder("plate sensor", 3.5, 36, (sensor_x, sensor_y, low - 36), "z", 0.5, 16, material="brushed_steel"))
    out.append(bt.pipe("sensor cable", [(sensor_x, sensor_y, low - 35), (sensor_x, sensor_y, 138), (sensor_x - 14, DEEP + 20, 128), (sensor_x - 24, DEEP + 3, 112)],
                       1.6, 8, 12, "mid_grey"))
    return out


def warning_triangle(at, size, normal, sign):
    """A yellow warning triangle with a black rim. `at` = middle of its lower edge."""
    x, y, z = at
    h = size * math.sqrt(3) / 2
    side = -1 if normal == "-y" else 1
    out = []
    for k, thick, colour in ((1.0, 0.4, "print_black"), (0.86, 0.8, SIGN_YELLOW)):
        s, t = size * k, h * k
        base = z + (h - t) / 3
        low = y if side > 0 else y - thick
        out.append(bt.extrude("sign", [(x - s / 2, base), (x + s / 2, base), (x, base + t)], thick, (0, low, 0), "y", 0, colour))
    if sign == "hand":                              # a hand under an arrow: the gate can crush a hand
        for shape in ([(-0.02, 0.62), (0.02, 0.62), (0.02, 0.46), (0.055, 0.46), (0, 0.36), (-0.055, 0.46), (-0.02, 0.46)],
                      [(-0.24, 0.12), (0.2, 0.12), (0.24, 0.17), (0.2, 0.21), (0.02, 0.21), (0.12, 0.26), (0.1, 0.3), (-0.02, 0.29), (-0.13, 0.27), (-0.24, 0.24)]):
            out.append(bt.extrude("hand", [(x + side * -a * size, z + b * h) for a, b in shape], 0.5, (0, y + 0.7 if side > 0 else y - 1.2, 0), "y", 0, "print_black"))
    else:                                           # hot surface: three waves over a line
        for i in (-1, 0, 1):
            wave = [(x + i * size * 0.13 + size * 0.03 * math.sin(a), y + side * 0.7, z + h * (0.24 + 0.055 * a)) for a in range(0, 7)]
            out.append(bt.pipe("wave", wave, 0.75, 8, material="print_black"))
        out.append(block("line", (x - size * 0.22, x + size * 0.22), (y - 1.2, y - 0.7), (z + h * 0.15, z + h * 0.2), "print_black"))
    return out


# ==================================================================================================== inside
def chamber(cold):
    """What stands in the chamber: the shelf plate on its frame, the drives of the towers or two plain stackers, cables."""
    out = []
    (x0, x1), (y0, y1), (z0, z1) = v["shelf plate x"], v["shelf plate y"], v["shelf plate z"]
    shelf = block("shelf plate", (x0, x1), (y0, y1), (z0, z1), ALU, 1.0)
    out.append(shelf)
    for x in (x1 - 40, x1 - 75):
        for y in (y0 + 25, y1 - 25):
            out.append(bt.cylinder("hole", 3, 0.3, (x, y, z1 - 0.1), sides=14, material="dark_inside"))
    (f0, f1), (b0, b1) = v["shelf frame x"], v["shelf beam z"]
    beam = block("beam", (f0 - 2, f1 + 2), (y0 + 14, y0 + 19), (b0, b1 - 0.1), ALU, 0.6)
    for i, x in enumerate(v["shelf beam holes x"]):
        bt.cut(beam, bt.cylinder("hole", 10, 20, (x, y0 + 6, 159), "y", sides=24), inside=ALU)
    out.append(beam)
    for x in (f0 - 8, f1 + 2):
        out.append(block("side frame", (x, x + 6), (y0 + 14, y1), (78, b1 - 0.1), ALU, 0.8))
    out.append(block("floor beam", (f0 - 2, f1 + 2), (300, 360), (72, 82), ALU, 0.8))
    for x in (f0 - 8, f1 + 2):
        out.append(block("frame end", (x, x + 6), (y1 - 1, 362), (72, 104), ALU, 0.8))
    for x, way in ((f0 - 8, -1), (f1 + 8, 1)):      # clamps that hold the frame between the walls
        out.append(bt.cylinder("clamp rod", 4, 34, (x, y0 + 40, 142), "x" if way > 0 else "-x", 0, 12, material="brushed_steel"))
        out.append(block("clamp", (x + way * 22 - 7, x + way * 22 + 7), (y0 + 30, y0 + 50), (130, 154), "brass" if cold else "brushed_steel", 1.5))
    s0, s1 = v["spindle x"]
    out.append(bt.cylinder("spindle", 6, s1 - s0 + 40, (s0 - 20, 330, v["spindle z"]), "x", 0.5, 20, material="brushed_steel"))
    for i in range(18):
        out.append(bt.cylinder("thread", 7, 3, (s0 - 1 + i * 8, 330, v["spindle z"]), "x", sides=8, material="dark_metal"))
    out.append(bt.cylinder("spindle motor", 19, 74, (109, 288, 118), "x", 1.5, 24, material="brushed_steel"))
    out.append(bt.cylinder("motor cap", 19.2, 12, (150, 288, 118), "x", 0.5, 24, material="black_plastic"))
    out.append(block("floor heater", (110, 325), (150, 250), (inside_low() - 0.5, inside_low() + 16), ALU, 3))
    for i in range(4):
        out.append(bt.cylinder("slot", 4, 0.3, (130 + i * 58, 149.8, inside_low() + 8), "-y", sides=16, material="dark_inside"))

    # right wall and ceiling: the round connectors and their cables
    ceiling = v["chamber inside z"][1]
    out.append(block("connector plate", (300, 385), (150, 210), (ceiling - 34, ceiling - 31), "brushed_steel", 0.8))
    out.append(block("plate hanger", (300, 303), (150, 210), (ceiling - 34, ceiling + 1), "brushed_steel"))
    for y in (165, 195):
        out.append(bt.cylinder("round connector", 8.5, 36, (343, y, ceiling - 70), "z", 1, 24, material="brushed_steel"))
        for i in range(3):
            out.append(bt.cylinder("grip ring", 9.6, 4, (343, y, ceiling - 66 + i * 9), "z", sides=14, material="brushed_steel"))
        out.append(bt.cylinder("cable neck", 4.2, 40, (343, y, ceiling - 110), "z", 0, 12, top_radius=8, material="black_plastic"))
    if cold:
        out += plain_stackers()
        a, b, c, d = v["C425 box in front of the spindle x, z"]
        out.append(block("spindle cover", (a, b), (258, 266), (c, d), ALU, 1.5))
        out.append(bt.panel("type label", 62, 17, (a + 36, 258, d - 11), "-y", thick=0.2, corner=0.5, edge=0, material="print_white"))
        out.append(text("Thermo Scientific", 3.4, (a + 36, 257.8, d - 8), "-y", thick=0.2))
        for i in range(4):
            out.append(screw((a + 14 + i * 64, 258, c + 5), "-y", 2.5, 0.8))
        out.append(bt.cylinder("sensor socket", 15, 24, (220, 200, ceiling - 24), "z", 1, 20, material="white_plastic"))
        out.append(bt.cylinder("sensor nut", 13, 14, (220, 200, ceiling - 38), "z", 1, 8, material="white_plastic"))
        out.append(bt.cylinder("sensor", 4.5, 40, (220, 200, ceiling - 77), "z", 1, 14, material="white_plastic"))
        out.append(bt.cylinder("fan pipe", 28, 40, (120, 230, ceiling - 40), "z", 1, 28, material="brushed_steel"))
        for i in range(4):
            out.append(bt.tube("fan guard", 34, 32.6, 1.4, (120, 230, ceiling - 38 + i * 9), "z", sides=28, material="brushed_steel"))
    else:
        out += tower_drives(ceiling)
        out += fans(y0, z0)
    return out


def inside_low():
    return v["chamber inside z"][0]


def fans(y0, z0):
    """Two small fans under the front edge of the shelf plate. They cool the drives of the shakers."""
    out = [block("fan tray", (142, 232), (y0 - 22, y0 + 14), (z0 - 8, z0 - 6), "brushed_steel", 0.4)]
    for x in (146, 190):
        out.append(block("fan", (x, x + 38), (y0 - 20, y0 + 12), (z0 - 26, z0 - 9), "black_plastic", 2))
        for a in (5, 33):
            out.append(bt.cylinder("fan screw", 1.8, 28, (x + a, y0 - 16, z0 - 30), "z", sides=10, material="brushed_steel"))
    out.append(bt.pipe("fan cable", [(150, y0 - 20, z0 - 18), (160, y0 - 24, z0 - 22), (200, y0 - 23, z0 - 13)], 1.3, 8, 6, "red_plastic"))
    out.append(bt.pipe("fan cable", [(170, y0 - 4, z0 - 26), (172, y0, 110), (150, y0 + 6, 98), (82, y0 + 10, 96)], 2, 8, 12, "black_plastic"))
    out.append(bt.cylinder("cable plug", 6, 26, (56, y0 + 10, 96), "x", 0.8, 18, material="brushed_steel"))
    return out


def tower_outline(half, y0, y1, slope=8):
    """Seen from above: a block whose front falls back on both sides of a narrow flat strip."""
    bar = v["front bar width"] / 2 + 3
    return [(-half, y0 + slope), (-bar, y0), (bar, y0), (half, y0 + slope), (half, y1), (-half, y1)]


def tower_drives(ceiling):
    """The standing parts of the Tower Shakers: magnet drive below and above, joined by the bar at the front."""
    out = []
    (y0, y1), half = v["tower y"], v["tower width"] / 2
    b0, b1 = v["tower base z"]
    head = v["tower head z"]
    for number, x in enumerate(v["tower centres x"], 1):
        def shape(name, low, high, outline):
            return bt.extrude(name, [(x + a, b) for a, b in outline], high - low, (0, 0, low), "z", 0.7, HEAD)
        out.append(shape("tower base", b0 + 0.05, b1, tower_outline(half, y0, y1)))
        out.append(shape("tower base step", b1 - 1, b1 + 7, tower_outline(half - 12, y0 + 12, y1 - 6)))
        for low, high in zip(head, head[1:]):
            out.append(shape("tower head", low, high - 1.4, tower_outline(half, y0, y1)))
            out.append(block("tower joint", (x - half + 1.5, x + half - 1.5), (y0 + 9, y1 - 1), (high - 1.6, high + 0.2), "dark_metal"))
        out.append(block("head strip", (x - 13.5, x + 13.5), (y0 - 0.3, y0 + 1), (head[0], head[-1] - 0.8), BAR))
        low, high = v["front bar z"]
        w = v["front bar width"] / 2
        out.append(sheet("front bar", (x - w, x + w), (y0 - 2.5, y0 + 0.5), (low, high), 3, BAR, "y", 0.4))
        for z in (low + 6, high - 6):
            for side in (-1, 1):
                out.append(screw((x + side * 6, y0 - 2.5, z), "-y", 2.3, 0.8))
        out.append(bt.panel("tower label", 16, 44, (x, y0 - 2.5, 236), "-y", thick=0.4, corner=0.5, edge=0, sink=0.1, material="print_white"))
        out.append(text("Tower-Shaker", 3, (x - 4, y0 - 3.2, 236), "-y", up="-x", thick=0.2, material="print_black"))
        out.append(text("16 Pitch 23", 2.4, (x + 1.5, y0 - 3.2, 236), "-y", up="-x", thick=0.2, material="print_black"))
        # screwed against the ceiling with a rubber foot, so that nothing rings
        middle = (y0 + y1) / 2 - 20
        out.append(bt.cylinder("ceiling screw", 3.6, ceiling - head[-1] - 20, (x, middle, head[-1] - 1), "z", sides=16, material="brushed_steel"))
        out.append(bt.cylinder("ceiling nut", 8, 8, (x, middle, ceiling - 36), "z", 0.5, 6, material="brushed_steel"))
        out.append(bt.cylinder("ceiling foot", 27, 14, (x, middle, ceiling - 28), "z", 2, 28, material="rubber"))
        out.append(bt.cylinder("ceiling disc", 20, 15, (x, middle, ceiling - 14.5), "z", 0, 24, material="black_plastic"))
        start = x + 38
        y = 165 if number == 1 else 195
        neck = ceiling - 109
        out.append(bt.pipe("tower cable", [(start, 200, head[-1] - 1), (start + 4, 200, ceiling - 38), (318, y, ceiling - 42), (326, y, neck - 60),
                                          (343, y, neck - 60), (343, y, neck)], 4, 8, 34, CABLE_BLUE))
    return out


def plain_stackers():
    """Two stackers without a shaker: two walls with ledges, a floor, a lid with two long holes, and a bar at the front."""
    out = []
    wide, high = v["stacker size x, z"]
    y0, y1, floor = 135, 268, v["shelf plate z"][1]
    for x in v["tower centres x"]:
        a, b = x - wide / 2, x + wide / 2
        out.append(block("stacker floor", (a, b), (y0, y1), (floor + 0.05, floor + 7), ALU, 0.6))
        out.append(sheet("stacker lid", (a, b), (y0, y1), (floor + high - 6, floor + high), 4, ALU, "z", 0.5))
        for side in (-1, 1):
            out.append(bt.plate("lid hole", (22, 74, 0.3), (x + side * 22 - 11, y0 + 30, floor + high - 0.1), 11, 0, material="dark_inside"))
            wall = x + side * (wide / 2 - 1)
            for y in (y0, y0 + 56, y1 - 14):        # the wall is a sheet with windows: three uprights and a ledge at every slot
                out.append(block("upright", (wall - 1, wall + 1), (y, y + 14), (floor + 6, floor + high - 5), STACKER))
            out.append(block("front post", (wall - 4 if side > 0 else wall - 1, wall + 1 if side > 0 else wall + 4), (y0 - 1, y0 + 3), (floor + 1, floor + high), STACKER, 0.5))
            for i in range(v["stacker slots"]):
                z = floor + v["stacker first slot above base"] + i * v["tower pitch"]
                out.append(block("ledge", tuple(sorted((x + side * 34, wall))), (y0 + 1, y1), (z - 1.2, z - 0.05), STACKER))
        out.append(block("front bar", (x - 13, x + 13), (y0 - 3, y0 - 1), (floor + 1, floor + high), BAR, 0.4))
        for z in (floor + 8, floor + high - 8):
            for side in (-1, 1):
                out.append(screw((x + side * 7, y0 - 3, z), "-y", 2.3, 0.8))
        for k in (0.28, 0.6, 0.9):
            out.append(bt.cylinder("bar hole", 2, 0.2, (x, y0 - 3, floor + high * k), "-y", sides=12, material="dark_inside"))
    return out


# ==================================================================================================== doors and gate
def front_door(cold):
    """The people's door with display, blue ribbon, signs, handle, lower end of the hose, and its inner side."""
    y1 = v["door slab y"][1]
    slab = block("door", (0, MAIN - 0.4), (0, y1), (FOOT, TOP), radius=2)
    h0, h1, z0, z1 = v["door handle recess y, z"]
    for x in (-10, MAIN - 9):                       # a black grip on both sides; the right one is for a door hinged on the left
        bt.cut(slab, sheet("grip", (x, x + 19), (h0, h1), (z0, z1), 3, axis="x"), inside="black_plastic")
    out = [rear_white(slab)]
    for x, normal in ((0, "-x"), (MAIN - 0.4, "x")):
        rim = sheet("grip rim", (-0.6, 0.4) if normal == "-x" else (MAIN - 0.8, MAIN), (h0 - 2, h1 + 2), (z0 - 2, z1 + 2), 4, "black_plastic", "x")
        out.append(bt.cut(rim, sheet("hole", (x - 9, x + 9), (h0, h1), (z0, z1), 3, axis="x"), inside="black_plastic"))
    out[-2] = bt.move(out[-2], (0.6, 0, 0))         # flush, so that the outer width stays the published one

    # inner side: a white frame, a sunk liner with two round dimples for the knob of the glass door, the grey seal
    liner = sheet("liner", (6, MAIN - 6), (y1 - 0.5, v["door liner back y"]), (FOOT + 6, TOP - 6), 8, LINER, "y", 0.5)
    field = sheet("field", (30, MAIN - 32), (y1 + 4, 100), (22, 838), 30)
    bt.cut(liner, field, inside=LINER)
    out.append(liner)
    knob_x, knob_z = v["glass knob x, z"]
    for x in (knob_x, MAIN - knob_x - 6):
        out.append(bt.tube("dimple", 24, 21.5, 0.8, (x, y1 + 3.8, knob_z), "y", 0.3, 24, material=LINER))
        out.append(bt.cylinder("dimple floor", 21.5, 0.3, (x, y1 + 3.8, knob_z), "y", sides=24, material=SEAL))
    out.append(frame("door seal", (7, MAIN - 7), (FOOT + 7, TOP - 7), 9, (v["door liner back y"] - 0.5, FRONT - 0.4), 12, SEAL))

    out += without_hidden(display(cold), lambda p: p.y >= -0.01)

    # the blue ribbon
    low_y, right = v["ribbon front y"], v["ribbon right edge x"]
    edge = v["ribbon left edge x, z"]
    (z0, z1) = v["ribbon z"]
    outline = [(right, z0), (right, z1), *[tuple(p) for p in edge]]
    out.append(bt.extrude("ribbon", outline, -low_y - 1.4, (0, low_y + 1.8, 0), "y", 0.6, RIBBON))

    def edge_at(z):
        for (xa, za), (xb, zb) in zip(edge, edge[1:]):
            if zb <= z <= za:
                return xb + (xa - xb) * (z - zb) / (za - zb)
        return edge[0][0]
    for i in range(int(v["ribbon rib count"])):
        z = v["ribbon highest rib z"] - i * v["ribbon rib pitch"]
        out.append(block("rib", (edge_at(z) + 1.2, right - 1.2), (low_y, low_y + 2.2), (z - 2.4, z + 2.4), RIB, 0.9, segments=1))

    # signs at the bottom
    x, z = v["read-the-manual sign x, z"]
    out.append(bt.cylinder("sign", 26, 0.45, (x, 0.05, z), "-y", sides=48, material=SIGN_BLUE))
    out.append(bt.cylinder("head", 5.2, 0.95, (x - 8, 0.05, z + 11.5), "-y", sides=24, material="print_white"))
    for shape in ([(-17, -14), (-17, 2), (-13, 5), (-5, 5), (5, -5), (9, -5), (9, -9), (2, -9), (-5, -4), (-5, -19)],
                  [(0, 7), (5, 10), (10, 7), (17, 11), (17, 2), (10, -2), (5, 1), (0, -2)]):
        out.append(bt.extrude("reader", [(x + a, z + b) for a, b in shape], 0.5, (0, -0.9, 0), "y", 0, "print_white"))
    x0, x1, z0, z1 = v["hot-surface sign x, z"]
    out += warning_triangle(((x0 + x1) / 2, 0, z0), x1 - x0, "-y", "hot")

    # hinges and lower end of the hose, both on the right side
    pin_x, pin_y = v["door hinge pin x, y"]
    for z0, z1 in v["hinge heights"]:
        out.append(sheet("hinge leaf", (MAIN - 0.5, MAIN + 4), (20.5, pin_y - 9), (z0, z1), 4, "black_plastic", "x", 0.6))
        for z in (z0 + 10, z1 - 10):
            out.append(screw((MAIN + 4, 45, z), "x", 4.4, 0.8, "dark_metal"))
        for i in (1, 3):
            third = (z1 - z0) / 4
            out.append(bt.cylinder("knuckle", 5.4, third - 0.3, (pin_x, pin_y, z0 + i * third), sides=20, material="black_plastic"))
            out.append(block("knuckle web", (MAIN + 0.5, pin_x), (pin_y - 10, pin_y - 1), (z0 + i * third, z0 + (i + 1) * third - 0.3), "black_plastic"))
    y0, y1, z0, z1 = v["hose lower elbow y, z"]
    out += elbow((MAIN - 0.4, v["hose outer x"]), (y0 + 8, y1 - 7), (z0, z1), "up")
    return out


def display(cold):
    """The control panel: white wings, a dark strip, the maker's name as plain text, and the touch screen."""
    out = []
    (x0, x1), (z0, z1), y = v["display housing x"], v["display housing z"], v["display housing front y"] + 1.7
    s0, s1 = v["display strip x"]
    wing = bt.extrude("display housing", [(x0, 0.5), (x0, -4), (x0 + 14, -9.5), (s0, y + 1), (s1, y + 1), (x1 - 14, -9.5), (x1, -4), (x1, 0.5)],
                      z1 - z0, (0, 0, z0), "z", 0, WHITE)
    for vertex in wing.data.vertices:               # the outer edges are 8.5 mm shorter at both ends
        inwards = max(s0 - vertex.co.x, vertex.co.x - s1, 0) / (s0 - x0)
        vertex.co.z += (8.5 if vertex.co.z < (z0 + z1) / 2 else -8.5) * inwards ** 1.4
    out.append(bt.soften(wing, 0.8, 2, 50))
    out.append(sheet("strip", (s0, s1), (y + 0.2, 0), (z0 + 1.2, z1 - 1.2), 1.0, STRIP, "y", 0.3))
    front = y + 0.2                                 # screen, fields and letters lie half a millimetre apart: closer layers flicker in the viewer
    a, b, c, d = v["maker label x, z"]
    out.append(sheet("maker label", (a, b), (front - 0.6, front + 0.5), (c, d), 5, "print_white"))
    out.append(text("thermo", 11.5, ((a + b) / 2, front - 0.75, c + 28), "-y", thick=0.4, bold=0.25, material=RED))
    out.append(text("scientific", 11.5, ((a + b) / 2, front - 0.75, c + 12.5), "-y", thick=0.4, material="mid_grey"))
    n0, n1, n2, n3 = v["model name x, z"]
    name = text("CYTOMAT 2", n3 - n2, (n0, 0, (n2 + n3) / 2), "-y", align="left", bold=0.5, material=PRINT_BLUE)
    (left, _, _), (right, _, _) = bt.bounds(name)
    bt.scale(name, ((n1 - n0) / (right - left), 1, 1), (left, 0, 0))
    for vertex in name.data.vertices:               # slanted letters
        vertex.co.x += 0.2 * (vertex.co.z - (n2 + n3) / 2)
    out.append(name)

    z0, z1 = v["screen z"]
    on = front - 0.4
    out.append(sheet("screen", (s0 + 1, s1 - 1), (on, front + 0.5), (z0, z1), 0.8, SCREEN_WHITE))

    def field(x, z, w, h, colour):
        return seen_from(bt.panel("field", w, h, (x, on, z), "-y", thick=0.45, corner=1.2, edge=0, sink=0.05, material=colour), "-y")

    def words(what, height, x, z, colour="print_black", align="centre", **more):
        return text(what, height, (x, on - 0.6, z), "-y", thick=0.24, align=align, material=colour, **more)
    middle, left, right = (s0 + s1) / 2, s0 + 4, s1 - 4
    out.append(field(middle, z1 - 3, s1 - s0 - 3, 6, SCREEN_BLUE))
    out.append(words("Cytomat 2 C425-LiN" if cold else "Cytomat 2 C450-LiN", 2.6, left, z1 - 3, "print_white", "left"))

    def value(x, z, w, big, small, unit, wanted):
        out.append(field(x, z, w, 15, SCREEN_BLUE))
        out.append(seen_from(bt.panel("field", w - 4, 12, (x, on - 0.45, z), "-y", thick=0.4, corner=1, edge=0, sink=0.05, material=SCREEN_WHITE), "-y"))
        out.append(text(big, 8, (x, on - 0.9, z), "-y", thick=0.24))
        out.append(text(small, 2.6, (x - w / 2 + 4, on - 0.9, z - 3), "-y", thick=0.24, align="left"))
        out.append(text(unit, 3.6, (x + w / 2 - 4, on - 0.9, z - 2), "-y", thick=0.24, align="right"))
        out.append(text(wanted, 2, (x + w / 2 - 4, on - 0.9, z + 4), "-y", thick=0.24, align="right"))
    top, below = z1 - 18, z1 - 38
    value(middle, top, right - left, "4.0" if cold else "37.0", "Temp.", "°C", "4.0" if cold else "37.0")
    if not cold:
        half = (right - left) / 2 - 2
        value(left + half / 2, below, half, "95", "rH", "%", "95")
        value(right - half / 2, below, half, "5.0", "CO2", "%", "5.0")
    low = z0 + 13
    for x, what in ((left + 18, "Incubator"), (right - 18, "PSS")):
        out.append(field(x, low, 36, 10, SCREEN_BLUE))
        out.append(seen_from(bt.panel("field", 34, 8, (x, on - 0.45, low), "-y", thick=0.4, corner=1, edge=0, sink=0.05, material=SCREEN_WHITE), "-y"))
        out.append(text(what, 4, (x, on - 0.9, low), "-y", thick=0.24))
    out.append(bt.cylinder("menu ring", 9.5, 0.5, (middle, on + 0.05, low), "-y", sides=24, material=SCREEN_BLUE))
    out.append(bt.cylinder("menu", 8.3, 0.9, (middle, on + 0.05, low), "-y", sides=24, material=SCREEN_WHITE))
    out.append(text("menu", 3.4, (middle, on - 0.9, low), "-y", thick=0.24))
    return out


def hose():
    """The hose between door and cabinet, drawn hanging straight down from the upper elbow; resource.py leans it."""
    x, y = v["hose outer x"] - 15, sum(v["hose upper elbow y, z"][:2]) / 2
    top, long = HOSE_TOP, 196
    profile = [(5, -long)]
    ribs = 24
    for i in range(ribs):
        z = -long + long * i / ribs
        step = long / ribs
        profile += [(8.6, z + 0.1 * step), (10.4, z + 0.3 * step), (10.4, z + 0.65 * step), (8.6, z + 0.85 * step)]
    profile.append((5, 0))
    return [bt.revolve("hose", profile, (x, y, top), sides=10, material=HOSE)]


HOSE_TOP = v["hose upper elbow y, z"][2] + 16       # the point about which the hose leans, inside the elbow


def glass_door():
    """The inner door of clear glass. It keeps the climate while somebody looks in."""
    x0, x1, z0, z1 = v["glass door x, z"]
    pin_x, pin_y = v["glass door hinge pin x, y"]
    pane = sheet("pane", (x0, x1), (FRONT - 7.2, FRONT - 2.8), (z0, z1), 46, "glass", "y", 0.5, 8)
    out = [pane]
    for z in (147, 752):
        out.append(block("hinge plate", (pin_x - 27, pin_x + 2), (FRONT - 9, FRONT - 7.3), (z - 19, z + 19), "brushed_steel", 0.5))
        out.append(block("hinge back", (pin_x - 27, pin_x - 9), (FRONT - 2.7, FRONT - 2.5), (z - 19, z + 19), "brushed_steel"))
        out.append(bt.cylinder("hinge pin", 4, 38, (pin_x, pin_y, z - 19), "z", 0, 12, material="brushed_steel"))
        out.append(bt.cylinder("hinge screw", 5, 3, (pin_x - 16, FRONT - 9, z), "-y", 0, 12, material="brushed_steel"))
    x, z = v["glass plug x, z"]
    out.append(bt.cylinder("glass plug", 9, 4, (x, FRONT - 7.1, z), "-y", 1, 20, material="white_plastic"))
    out.append(bt.box("plug tongue", (5, 2, 22), (x - 2.5, FRONT - 10.5, z), 1, 1, material="white_plastic"))
    x, z = v["glass knob x, z"]
    out.append(bt.cylinder("knob disc", 15, 2.6, (x, FRONT - 7.1, z), "-y", 0.8, 24, material="white_plastic"))
    out.append(bt.box("knob wing", (7, 9, 26), (x - 3.5, FRONT - 18.5, z - 13), 2.5, material="white_plastic"))
    return out


def gate():
    """The automatic gate: a steel sheet with a red silicone pad, on two white side strips."""
    (x0, x1), (z0, z1) = v["gate plate x"], v["gate plate z closed"]
    out = [block("gate sheet", (x0, x1), (DEEP + 7, DEEP + 9), (z0, z1), GATE, 0.4)]
    out.append(sheet("pad", (x0 + 6, x1 - 6), (DEEP + 3.2, DEEP + 7), (z0 + 13, z1 - 3), 20, SILICONE, "y", 0.5))
    for a, b in ((x0 - 4, x0 + 10), (x1 - 10, x1 + 4)):
        strip = block("side strip", (a, b), (DEEP + 3.2, DEEP + 14), (z0 + 1, z1 - 1), REAR_PLASTIC, 1)
        out.append(strip)
        for z in (z0 + 14, z0 + 95):
            out.append(screw(((a + b) / 2, DEEP + 14, z), "y", 3, 0.8))
    return out


# ==================================================================================================== handler
def handler():
    """The column that slides from side to side. It is drawn with its turning axis at the plate station."""
    x = STATION_X
    c0, c1 = (x + a for a in v["lift column x from pivot"])
    z0, z1 = v["lift column z"]
    y0, y1 = PIVOT_Y - 25, PIVOT_Y + 25
    column = block("column", (c0, c1), (y0, y1), (z0, z1), ALU, 1)
    for face_y, normal in ((y0, "-y"), (y1, "y")):
        for a in (c0 + 14, c1 - 14):
            bt.seam(column, (a, face_y, z0 + 1), (a, face_y, z1 - 1), normal, 6, 5, "dark_metal")
    out = [column]
    out.append(block("carriage", (x - 19, c1), (314, y1), (z0 - 17, z0 - 0.1), ALU, 1.5))
    out.append(block("carriage bracket", (x - 14, x + 80), (309, 317), (89, z0 - 1), ALU, 2))
    nut = block("spindle nut", (x + 54, x + 86), (318, 342), (87, z0 - 16), "dark_metal", 1.5)
    out.append(bt.cut(nut, bt.cylinder("thread", 8.2, 60, (x + 40, 330, v["spindle z"]), "x", sides=20), inside="dark_inside"))
    # pulley with the steel rope of the lift, and the counterweight side of the rope
    middle = (c0 + c1) / 2 - 14
    out.append(block("pulley fork", (middle - 7, middle + 7), (PIVOT_Y - 6, PIVOT_Y + 6), (z1 - 1, z1 + 6), "brushed_steel"))
    out.append(bt.cylinder("pulley", 14, 8, (middle, PIVOT_Y - 4, z1 + 7), "y", 1.5, 24, material="white_plastic"))
    out.append(bt.cylinder("pulley pin", 4, 11, (middle, PIVOT_Y - 5.5, z1 + 7), "y", 0.5, 16, material="brushed_steel"))
    out.append(bt.pipe("rope", [(middle - 14.3, PIVOT_Y, z1 + 7), (middle - 14.3, PIVOT_Y - 0.1, z1 - 2)], 0.6, 8, material="brushed_steel"))
    out.append(bt.panel("maker plate", 26, 90, ((c0 + c1) / 2, y0, 290), "-y", thick=0.3, corner=1, edge=0, material="print_white"))
    out.append(text("Thermo Scientific", 4, ((c0 + c1) / 2 - 5, y0 - 0.3, 290), "-y", up="-x", thick=0.2))
    out.append(text("Plate Shuttle System", 3, ((c0 + c1) / 2 + 3, y0 - 0.3, 290), "-y", up="-x", thick=0.2))
    # cable chain: it follows the lift in reality; here it hangs beside the column
    chain = [(c1 + 8, PIVOT_Y - 8, 560), (c1 + 8, PIVOT_Y - 8, z0 + 20)]
    out.append(bt.pipe("cable chain", chain, 6.5, 8, material="rubber"))
    out += [bt.box("chain link", (15, 15, 8), (c1 + 0.5, PIVOT_Y - 15.5, z0 + 24 + i * 16), material="black_plastic") for i in range(27)]
    out.append(block("chain holder", (c1 - 1, c1 + 14), (PIVOT_Y - 16, PIVOT_Y), (556, 566), "brushed_steel", 0.8))
    return out


def lift():
    """The piece that goes up and down on the column and carries the turning arm."""
    x, y, h = STATION_X, PIVOT_Y, SEAT
    c0 = x + v["lift column x from pivot"][0]
    out = [block("lift slide", (c0 - 5.5, c0 - 0.5), (y - 26, y + 26), (h - 60, h + 8), "black_plastic", 1)]
    out.append(block("lift arm", (x, c0 - 1), (y - 22, y + 22), (h - 60, h - 51), ALU, 1))
    out.append(bt.cylinder("bearing", 28, 9, (x, y, h - 60), "z", 1, 28, material=ALU))
    out.append(bt.cylinder("belt wheel", 24, 8.5, (x, y, h - 50.8), "z", 0.8, 28, material="dark_metal"))
    out.append(bt.tube("belt", 25.4, 24.1, 6, (x, y, h - 49.5), "z", sides=28, material=bt.paint("belt_brown", (0.12, 0.035, 0.02))))
    return out


def arm():
    """The turning housing of the shovel: floor, two side walls, rack, end sensors. It points to the station."""
    x, y, h = STATION_X, PIVOT_Y, SEAT
    reach = v["handler reach"]
    out = [bt.cylinder("turntable", 26, 14, (x, y, h - 42), "z", 1, 28, material="black_plastic")]
    out.append(block("floor", (x - 42, x + 42), (y - 26, y + reach - 8), (h - 28, h - 24), "black_plastic", 1))
    bevel = [(y - 26, h - 28), (y + 40, h - 28), (y + 52, h - 14.6), (y + reach, h - 14.6), (y + reach, h + 14), (y - 26, h + 14)]
    # the floor of the housing rises towards its end, because it has to pass over the sill of the gate
    bt.cut(out[-1], block("front", (x - 60, x + 60), (y + 40, y + 300), (h - 40, h)), inside="black_plastic")
    for side in (-1, 1):
        a = x + side * 46.5
        out.append(bt.extrude("side wall", bevel, 3, (a - 1.5, 0, 0), "x", 0.6, "black_plastic"))
        for yy in (y + 8, y + 62):
            out.append(screw((a + side * 1.5, yy, h - 10), "x" if side > 0 else "-x", 2.4, 0.8))
        out.append(block("rail", tuple(sorted((x + side * 31, x + side * 40))), (y - 24, y + reach - 6), (h - 12, h - 7), "dark_metal", 0.5))
    for yy in (y + 20, y + 74, y + reach - 12):
        out.append(block("cross bar", (x - 45, x + 45), (yy, yy + 6), (h - 14.5, h - 12.1), "black_plastic"))
    out.append(block("rack", (x - 30, x - 24), (y - 24, y + reach - 6), (h - 12, h - 8), "white_plastic"))
    out.append(block("plate sensor", (x + 33, x + 44.8), (y + reach - 10, y + reach - 1), (h - 6.9, h - 1), "red_plastic", 0.8))
    out.append(block("switch", (x + 48.1, x + 54), (y + 20, y + 44), (h - 22, h - 10), "black_plastic", 1))
    return out


def shovel():
    """The blade that carries the plate, with the block and the motor behind it. They slide together."""
    x, y, h = STATION_X, PIVOT_Y, SEAT
    half = v["shovel blade width"] / 2
    rear = v["plate centre from pivot"] - PLATE_LONG / 2     # rear edge of the plate, from the pivot
    tip, thick = rear + PLATE_LONG, v["shovel blade thickness"]
    # two narrow tips look out in front of the plate
    blade = [(x - half, y + rear - 6), (x + half, y + rear - 6), (x + half, y + tip - 12), (x + half - 4, y + tip - 7), (x + 23, y + tip - 7), (x + 21.5, y + tip + 2),
             (x + 18, y + tip + 2), (x + 16.5, y + tip - 7), (x - 16.5, y + tip - 7), (x - 18, y + tip + 2), (x - 21.5, y + tip + 2), (x - 23, y + tip - 7),
             (x - half + 4, y + tip - 7), (x - half, y + tip - 12)]
    out = [bt.extrude("blade", blade, thick, (0, 0, h - 0.05 - thick), "z", 0.3, "brushed_steel")]
    for side in (-1, 1):
        for yy in (y + rear + 12, y + tip - 18):
            out.append(bt.cylinder("pad", 3, 0.3, (x + side * (half - 6), yy, h - 0.25), sides=14, material="rubber"))
    back_y = y + rear - 4
    out.append(block("shovel block", (x - 36, x + 36), (back_y - 15, back_y), (h + 9, h + 26), ALU, 1.5))
    # below, it has to fit between the two corners of the station
    out.append(block("block foot", (x - 28, x + 28), (back_y - 15, back_y), (h - 6.9, h + 9.5), ALU, 0.8))
    for side in (-1, 1):
        out.append(bt.cylinder("cable clip", 4.5, 2, (x + side * 9, back_y - 0.1, h + 19), "y", 0.5, 14, material="black_plastic"))
    out.append(bt.pipe("shovel cable", [(x - 30, back_y - 5, h + 27), (x, back_y - 4, h + 29), (x + 30, back_y - 8, h + 26), (x + 33, back_y - 20, h + 10)], 2.6, 10, 12, CABLE_BLUE))
    out.append(bt.box("shovel motor", (38, 17, 36), (x - 19, back_y - 33, h - 5), 2, material="dark_metal"))
    out.append(bt.panel("motor label", 26, 22, (x, back_y - 33, h + 13), "-y", thick=0.2, corner=1, edge=0, material="print_white"))
    return out


# ==================================================================================================== tower cage
def cage(number):
    """The shaking part of a Tower Shaker with its 16 shelves. The plates go in and out at the back."""
    x = v["tower centres x"][number - 1]
    (y0, y1), half = v["tower y"], v["cage width"] / 2
    (z0, z1), (w0, w1) = v["cage z"], v["cage window z"]
    out = []

    def bar(name, low, high):
        inner = [(x + a, b) for a, b in tower_outline(half, y0 + 3.2, y1 - 2, 7)]
        ring = bt.extrude(name, inner, high - low, (0, 0, low), "z", 0.5, HEAD)
        return bt.cut(ring, block("way for the plate", (x - 44.5, x + 44.5), (y0 + 14, y1 + 10), (low - 5, high + 5)), inside=ALU)
    out += [bar("lower frame", z0, w0), bar("upper frame", w1, z1)]
    a0, a1 = v["cage window x from centre"]
    front = sheet("front frame", (x - a1, x + a1), (y0 + 1.6, y0 + 4.4), (z0 + 2, z1 - 2), 6, BAR, "y", 0.4)
    for side in (-1, 1):
        lo, hi = sorted((x + side * a0, x + side * (a1 + 20)))
        bt.cut(front, sheet("window", (lo, hi), (y0 - 5, y0 + 10), (w0 + 3, w1 - 3), 5), inside=BAR)
        out.append(screw((x + side * (a0 + 6), y0 + 1.6, z0 + 6), "-y", 2.2, 0.8))
        out.append(screw((x + side * (a0 + 6), y0 + 1.6, z1 - 6), "-y", 2.2, 0.8))
        # corner posts and the side wall that carries the shelves
        wall = x + side * (half - 1.5)
        lo, hi = sorted((x + side * a1, x + side * half))
        out.append(bt.extrude("front post", [(x + side * a1, y0 + 3.6), (x + side * half, y0 + 5.6), (x + side * half, y0 + 26), (x + side * (half - 4), y0 + 26),
                                             (x + side * (half - 6), y0 + 6.8), (x + side * a1, y0 + 6.4)], w1 - w0 + 2, (0, 0, w0 - 1), "z", 0.4, ALU))
        out.append(block("side wall", tuple(sorted((wall - side * 1.5, wall + side * 1.5))), (y0 + 26, y1 - 2), (w0 - 1, w1 + 1), ALU))
        out.append(block("rear post", tuple(sorted((x + side * (half - 9), x + side * half))), (y1 - 9, y1 - 2), (w0 - 1, w1 + 1), ALU, 0.6))
        for i in range(int(v["tower slots"])):
            z = v["first slot z"] + i * v["tower pitch"]
            out.append(block("shelf", tuple(sorted((x + side * 33, wall - side * 1.4))), (y0 + 9, y1 - 6), (z - 1.6, z - 0.05), "brushed_steel"))
            out.append(block("clamp", tuple(sorted((x + side * 44, wall - side * 1.4))), (y1 - 40, y1 - 28), (z + 1, z + 9), "black_plastic"))
        for yy in (y0 + 20, y1 - 12):               # four pins to the drives; the shaking comes from below and above
            out.append(bt.cylinder("pin", 4, 8, (x + side * 40, yy, z0 - 7.5), "z", sides=8, material="brushed_steel"))
            out.append(bt.cylinder("pin", 4, v["tower head z"][0] - z1 - 0.3, (x + side * 40, yy, z1 - 0.1), "z", sides=8, material="brushed_steel"))
    out.append(front)
    return out


# ==================================================================================================== thermostat
def thermostat():
    """The outside cooling thermostat that belongs to the C425-LiN (and to a C450-LiN that has to cool)."""
    t = bt.load_spec(HERE / "thermostat")["values"]
    yellow = bt.paint("lauda_yellow", bt.from_hex("#f0a313"), roughness=0.5)
    silver = bt.paint("silver_panel", (0.42, 0.43, 0.45), metallic=0.5, roughness=0.45)
    wide, deep, high = t["width"], t["depth"], t["height with feet"]
    x0, x1 = t["body x"]
    top0, top1 = t["top sheet z"]
    a, b, c, d = t["vents x, z"]
    case = block("case", (x0, x1), (4, deep - 14), (12, top0), WHITE, 2)
    rows = int(t["vent rows"])
    pitch = (d - c) / rows
    for i in range(rows):
        z = c + (i + 0.5) * pitch
        for lo, hi in ((a, a + 43), (a + 45, b - 45), (b - 43, b)):
            out_box = block("slot", (lo, hi), (0, 8), (z - pitch * 0.33, z + pitch * 0.33))
            if lo == a + 45:                        # the middle slots dip in the middle, like waves
                bt.delete(out_box)
                points = [(lo, 0), (lo + 15, 0), (lo + 23, -4), ((lo + hi) / 2, -6.5), (hi - 23, -4), (hi - 15, 0), (hi, 0)]
                out_box = bt.extrude("slot", [(p, z + q - pitch * 0.33) for p, q in points] + [(p, z + q + pitch * 0.33) for p, q in reversed(points)], 8, (0, 0, 0), "y")
            bt.cut(case, out_box, inside="dark_grey")
    y0, y1 = t["side vents y"]
    for side_x, normal in ((x0, "-x"), (x1, "x")):
        bt.vents(case, y1 - y0, 150, 17, (side_x, (y0 + y1) / 2, 98), normal, slot=5, depth=3, inside="dark_grey")
    out = [case, block("top sheet", (0, wide), (0, deep), (top0 + 3, top1), "brushed_steel", 2), block("yellow line", (1.5, wide - 1.5), (1.5, deep - 10), (top0, top0 + 3.2), yellow)]
    out.append(bt.feet([(x, y) for x in (32, 168) for y in (32, deep - 45)], 15, 13))
    a, b, c, d = t["lid x, z"]
    out.append(bt.extrude("lid", [(70, top1 - 0.5), (112, top1 - 0.5), (112, top1 + 8), (108, top1 + 8), (100, d - 12), (72, d), (70, d - 5), (90, d - 16), (102, top1 + 8), (70, top1 + 8)], b - a, (a, 0, 0), "x", 1, ALU))
    (h0, h1), (z0, z1), (y0, y1) = t["head x"], t["head z"], t["head y"]
    out.append(block("head foot", (h0 + 2, h1 - 2), (y0 + 10, y1), (top1 - 0.5, z0 + 60), "dark_grey", 3))
    side = [(y0 + 14, z0 + 44), (y0, z0 + 60), (y0 + 6, z1 - 40), (y0 + 30, z1), (y0 + 74, z1 - 1), (y1 + 8, z1 - 16), (y1, z1 - 24), (y1, z0 + 44)]
    out.append(bt.extrude("head", side, h1 - h0, (h0, 0, 0), "x", 2.5, yellow))
    panel = [(-54, 170), (54, 170), (54, 62), (0, 36), (-54, 62)]
    middle = (h0 + h1) / 2
    face = [bt.extrude("head panel", [(middle + p, z0 + q) for p, q in panel], 1.6, (0, y0 - 1.0, 0), "y", 0.4, silver)]
    p0, p1, q0, q1 = t["screen x, z"]
    face.append(sheet("display", (p0, p1), (y0 - 1.6, y0), (q0, q1), 1, bt.paint("lcd_green", (0.10, 0.19, 0.14), roughness=0.3)))
    wx, wz = t["wheel x, z"]
    face.append(bt.cylinder("wheel", 14, 1.6, (wx, y0 - 0.9, wz), "-y", 0.4, 24, material="mid_grey"))
    face.append(bt.cylinder("wheel middle", 7, 2.2, (wx, y0 - 0.9, wz), "-y", 0.4, 24, material=silver))
    for k in range(4):
        tri = bt.extrude("arrow", [(wx - 7, wz + 16), (wx + 7, wz + 16), (wx, wz + 24)], 0.8, (0, y0 - 1.6, 0), "y", 0, "mid_grey")
        face.append(bt.turn(tri, 90 * k, "y", (wx, 0, wz)))
    face.append(text("ECO SILVER", 5, (middle, y0 - 1.0, z0 + 160), "-y", bold=0.1))
    lean = -math.degrees(math.atan2(6, z1 - z0 - 100))
    for piece in face:
        out.append(bt.turn(piece, lean, "x", (0, y0, z0 + 60)))
    out.append(text("LAUDA", 13, (22, 4, top0 - 52), "-y", align="left", bold=0.8, material="mid_grey"))
    out.append(text("RE 630", 7, (178, 4, top0 - 52), "-y", align="right", material="mid_grey"))
    z = sum(t["hose connector z"]) / 2
    for y in (y0 + 70, y0 + 106):
        out.append(bt.pipe("connector", [(h1 - 4, y, z - 6), (h1 + 14, y, z), (wide - 8, y, z)], 6, 14, 10, "brushed_steel"))
        out.append(bt.cylinder("nut", 10.5, 20, (wide - 8, y, z), "x", 1, 6, material="brushed_steel"))
        out.append(bt.cylinder("hose nipple", 8, 14, (wide + 12, y, z), "x", 1, 20, material="brushed_steel"))
    return out


# ==================================================================================================== files
bodies = {}
if "--thermostat" in bt.arguments():
    made = bt.export("body", thermostat(), HERE / "thermostat" / "body.glb")
    bt.render(HERE / "thermostat" / "preview" / "closed.png", (30, 14), [made])
    bt.measure(HERE / "thermostat")
    sys.exit()

made, boxes = {}, {}
for name, maker in (("body", lambda: cabinet(False)), ("body_cold", lambda: cabinet(True)), ("door", lambda: front_door(False)), ("door_cold", lambda: front_door(True)),
                    ("door_hose", hose), ("glass_door", glass_door), ("gate", gate), ("handler", handler), ("lift", lift), ("arm", arm), ("shovel", shovel),
                    ("tower_1", lambda: cage(1)), ("tower_2", lambda: cage(2))):
    pieces = maker()
    low, high = bt.bounds(*pieces)
    corner = (0, 0, 0) if name.startswith("body") else tuple(round(c, 2) for c in low)
    boxes[name] = (corner, [round(b - a, 2) for a, b in zip(low, high)])
    file = HERE / "c425" / f"{name[:-5]}.glb" if name.endswith("_cold") else HERE / f"{name}.glb"
    made[name] = bt.export(name.replace("_cold", ""), pieces, file, origin=corner)
    bt.delete(*pieces)


# Place and box of the parts follow from the shapes, and the slots from pitch and first slot: this script writes them into spec.json.
def slot_places(cold):
    y = v["plate centre in a tower y"]
    if cold:
        first, count, on = v["shelf plate z"][1] + v["stacker first slot above base"], int(v["stacker slots"]), None
        why, label = "Thermo software manual 50069763 p. 19: 21 slots of pitch 23, numbered from below, stacker 1 first; places as in the C450", "estimate"
    else:
        first, count, on = v["first slot z"], int(v["tower slots"]), "tower_{}"
        why, label = "Thermo flyer FL90654 (2021), photo of the Tower Shaker of pitch 23; numbers from below, tower 1 = left first (software manual 50069763 p. 19)", "measured"
    for tower, x in enumerate(v["tower centres x"], 1):
        for i in range(count):
            place = {"name": f"slot_{(tower - 1) * count + i + 1}", "at": [x, y, round(first + i * v["tower pitch"], 2)], "turn": 270, "highest": v["tallest plate in a slot"], "source": why, "label": label}
            if on:
                place["on"] = on.format(tower)
            yield place


for folder, cold in ((HERE, False), (HERE / "c425", True)):
    text = json.loads((folder / "spec.json").read_text(encoding="utf-8"))
    for part in text["parts"]:
        name = part["name"]
        part["at"], part["size"] = [list(b) if isinstance(b, tuple) else b for b in boxes[name + "_cold" if cold and name == "door" else name]]
        part["glb"] = f"../{name}.glb" if cold and name != "door" else f"{name}.glb"
    text["hand_over"] = [
        {"name": "station", "at": [STATION_X, STATION_Y, SEAT], "turn": 90, "label": "published",
         "source": next(f["source"] for f in spec["features"] if f["what"] == "station plate centre x, y, z")},
        {"name": "shovel_plate", "on": "shovel", "at": [STATION_X, PIVOT_Y + v["plate centre from pivot"], SEAT], "turn": 90, "label": "estimate",
         "source": "top of the shovel, see 'plate centre from pivot'"}, *slot_places(cold)]
    (folder / "spec.json").write_text(json.dumps(text, indent=1) + "\n", encoding="utf-8", newline="\n")

motion = {m["part"]: m for m in spec["motions"]}
T = (v["hose outer x"] - 15, sum(v["hose upper elbow y, z"][:2]) / 2, HOSE_TOP)


def posed(cold=False, door=0, glass=0, gate=0, x=252.5, h=222, turn=180, out=0, plate=False):
    """The machine with its parts at these places, for a picture or a check. Name -> thing."""
    things = {name: bt.copy(made[name]) for name in made if not name.startswith(("body", "door", "tower")) or name == "door_hose"}
    things["body"] = bt.copy(made["body_cold" if cold else "body"])
    things["door"] = bt.turn(bt.copy(made["door_cold" if cold else "door"]), door, "z", motion["door"]["pivot"])
    if not cold:
        things |= {name: bt.copy(made[name]) for name in ("tower_1", "tower_2")}
    bt.turn(things["glass_door"], glass, "z", motion["glass_door"]["pivot"])
    bt.move(things["gate"], (0, 0, gate))
    end = hose_end(door)
    down = bt.Vector((0, 0, -1)).rotation_difference(bt.Vector([a - b for a, b in zip(end, T)]))
    there = bt.Matrix.Translation(bt.Vector(T))
    things["door_hose"].data.transform(there @ down.to_matrix().to_4x4() @ there.inverted())
    if plate:
        things["plate"] = bt.box("plate", (85.48, 127.76, 14), (STATION_X - 42.74, PIVOT_Y + v["plate centre from pivot"] - 63.88, SEAT + 0.05), 1, material="glass")
        bt.move(things["plate"], (0, out, 0))
    bt.move(things["shovel"], (0, out, 0))
    for name in ("shovel", "arm", "plate"):
        if name in things:
            bt.turn(things[name], turn, "z", (STATION_X, PIVOT_Y, 0))
    for name in ("shovel", "arm", "lift", "plate"):
        if name in things:
            bt.move(things[name], (0, 0, h - SEAT))
    for name in ("shovel", "arm", "lift", "handler", "plate"):
        if name in things:
            bt.move(things[name], (x - STATION_X, 0, 0))
    return things


def hose_end(door):
    """Where the hose meets the elbow on the door."""
    y0, y1, z0, z1 = v["hose lower elbow y, z"]
    p = bt.Matrix.Rotation(math.radians(door), 4, "Z") @ bt.Vector((T[0] - motion["door"]["pivot"][0], (y0 + y1) / 2 + 0.5 - motion["door"]["pivot"][1], 0))
    return p.x + motion["door"]["pivot"][0], p.y + motion["door"]["pivot"][1], z1 - 12


if "--render" in bt.arguments():
    PREVIEW = HERE / "preview"
    for file, view, pose, leave in (
            ("closed", (22, 14), {}, ()), ("open", (-8, 10), {"door": 105, "glass": 100}, ()),
            ("back_hand_over", (155, 22), {"gate": 133, "turn": 0, "out": 158, "h": 222, "plate": True}, ()),
            ("handler_inside", (205, 25), {"x": 119, "turn": 180, "h": 420, "out": 80, "plate": True}, ("body", "door", "glass_door", "gate", "door_hose")),
            ("c425_open", (-8, 10), {"cold": True, "door": 105, "glass": 100}, ())):
        things = posed(**pose)
        bt.render(PREVIEW / f"{file}.png", view, [t for n, t in things.items() if n not in leave])
        bt.delete(*things.values())

for folder in (HERE, HERE / "c425"):
    bt.measure(folder)
