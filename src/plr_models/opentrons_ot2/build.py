"""Builds the GLB files of the Opentrons OT-2 from spec.json. Start it with Blender, see ../common/README.md.

    blender --background --factory-startup --python-exit-code 1 --python build.py -- [--render] [--check]

Frame of the machine: x = 0 is the left side, y = 0 the front of the closed door, z = 0 the table. The deck starts at
(0, 4.8, 63) and is exactly PyLabRobot's OTDeck. The gantry is drawn at home: right, back, both mounts up.
All sizes that can be seen or touched come from spec.json; numbers here are only roundings, small gaps and hidden things.
"""

import json
import math
import pathlib
import struct
import sys
import zlib

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "common"))
import blender_tools as bt
import bpy
import numpy as np
from mathutils import Matrix, Vector

spec = bt.load_spec(HERE)
v = spec["values"]
W, DEEP, TOP = spec["size"]
FRONT, DECK = v["frame front"], v["deck height"]                    # front of the metal frame, upper face of the deck
SLOT_X, SLOT_Y = v["slot 1 corner on the deck"][0], v["slot 1 corner on the deck"][1] + FRONT
MOVES = {motion["part"]: motion for motion in spec["motions"]}
RIGHT = MOVES["carriage"]["drawn_at"]                               # x of the nozzles on the right mount, at home
LEFT = RIGHT + v["left mount from right mount"]
MIDDLE = (LEFT + RIGHT) / 2
ROW = MOVES["beam"]["drawn_at"] + FRONT                             # y of the middle of the eight nozzles, at home

bt.start()
BLACK = bt.paint("frame_black", (0.021, 0.021, 0.022), roughness=0.55, shine=0.45)
POST = bt.paint("post_black", (0.012, 0.012, 0.0125), roughness=0.6, shine=0.3)
# Warm grey, not white: in the photos of the real machine the deck has 126 to 181 of 255. Metal shows the bright ceiling, so its own colour must be darker.
SATIN = bt.paint("satin_aluminium", bt.from_hex("#a3a19c"), metallic=0.85, roughness=0.34)     # deck, cover, beam, strips: it gets the grain
ALU = DECKALU = COVER = SATIN
RIDGE = bt.paint("ridge_aluminium", (0.62, 0.61, 0.59), metallic=0.8, roughness=0.26)
PLATE = bt.paint("plate_aluminium", (0.46, 0.455, 0.44), metallic=0.85, roughness=0.36)     # small pieces, without grain
STEEL = bt.paint("bright_steel", (0.62, 0.63, 0.64), metallic=0.8, roughness=0.28)          # not wholly metal: on a slow computer the viewer takes the
DARK = bt.paint("black_steel", (0.10, 0.10, 0.105), metallic=0.6, roughness=0.42)          # reflections away, and pure metal turns black
SHADE = bt.paint("inner_aluminium", (0.36, 0.363, 0.37), metallic=0.9, roughness=0.5)
MILLED = bt.paint("milled_aluminium", (0.13, 0.127, 0.12), metallic=0.5, roughness=0.6)      # the floors of the numbers: rough from the cutter, and in shade
SPRING = bt.paint("spring_steel", (0.62, 0.61, 0.60), metallic=0.85, roughness=0.22)
GAP = bt.paint("spring_gap", (0.02, 0.02, 0.02), roughness=0.5)
PIPETTE = bt.paint("pipette_black", (0.016, 0.016, 0.017), roughness=0.5, shine=0.4)
PIPETTE2 = bt.paint("pipette_label", (0.026, 0.026, 0.027), roughness=0.35, shine=0.5)
NOZZLE = bt.paint("nozzle_black", (0.010, 0.010, 0.011), roughness=0.35, shine=0.6)
CLEAR = bt.paint("polycarbonate", (0.16, 0.175, 0.18), roughness=0.06, opacity=0.045)
EDGE = bt.paint("polycarbonate_edge", (0.60, 0.68, 0.71), roughness=0.2, opacity=0.40)
RIBBON = bt.paint("ribbon_cable", (0.66, 0.665, 0.67), roughness=0.55)
HOLDER = bt.paint("clear_holder", (0.72, 0.76, 0.78), roughness=0.15, opacity=0.38)
BLUE = bt.paint("ring_blue", (0.05, 0.30, 0.85), roughness=0.3, glow=1.0)
DISC = bt.paint("disc_blue", (0.045, 0.19, 0.42), roughness=0.35)
INK = bt.paint("print_dark", (0.022, 0.022, 0.023), roughness=0.6, shine=0.4)
PRINT = bt.paint("print_light", (0.62, 0.62, 0.62), roughness=0.7)
YELLOW = bt.paint("sign_yellow", (0.80, 0.55, 0.01), roughness=0.5)
STRIP = bt.paint("led_strip", (0.58, 0.57, 0.52), roughness=0.5)
LIGHT = bt.paint("led_light", (0.80, 0.80, 0.76), roughness=0.4, glow=1.0)
# Without a picture on the material Blender would not write where it lies on the faces. A single point stands in for the grain until `give_grain`.
stand_in = bpy.data.images.new("stand-in", 4, 4)
stand_in.pack()
tree = bt.material(SATIN).node_tree
node = tree.nodes.new("ShaderNodeTexImage")
node.image = stand_in
tree.links.new(node.outputs["Color"], next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"])
boxes = {}                                                          # file -> corners of what was drawn, for spec.json
done = {}                                                           # name -> what was exported, for pictures and checks


def grain_png():
    """The satin grain of the aluminium: 256 x 256 points, 72 mm, made here from random numbers. Low contrast, and it fits to itself on all sides."""
    noise = np.random.default_rng(2).normal(size=(256, 256))
    noise = sum(np.roll(noise, (a, b), (0, 1)) * w for a, b, w in ((0, 0, 1), (0, 1, 0.6), (1, 0, 0.35), (0, 2, 0.25)))    # a little longer than wide
    grey = np.clip(240 + 3.6 * noise / noise.std(), 226, 254)
    grey = (np.round(grey / 2) * 2).clip(0, 255).astype(np.uint8)                       # few steps: a small file
    return png(grey, 0)


def png(pixels, kind):
    """A PNG file. `kind`: 0 = grey, 4 = grey and how much covers."""
    rows = b"".join(b"\0" + row.tobytes() for row in pixels)

    def piece(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
    head = struct.pack(">IIBBBBB", pixels.shape[1], pixels.shape[0], 8, kind, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + piece(b"IHDR", head) + piece(b"IDAT", zlib.compress(rows, 9)) + piece(b"IEND", b"")


def give_grain(path):
    """Hang the grain on the satin material of a finished GLB: as colour, as roughness and as metal, one picture for all three."""
    data = path.read_bytes()
    long, = struct.unpack("<I", data[12:16])
    scene, binary = json.loads(data[20:20 + long]), data[28 + long:]
    picture = grain_png()
    binary += b"\0" * (-len(binary) % 4)
    scene["bufferViews"].append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(picture)})
    binary += picture + b"\0" * (-len(picture) % 4)
    scene["buffers"][0]["byteLength"] = len(binary)
    scene["images"] = [{"name": "satin grain", "mimeType": "image/png", "bufferView": len(scene["bufferViews"]) - 1}]
    scene["samplers"] = [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}]
    scene["textures"] = [{"source": 0, "sampler": 0}]
    satin = next(m for m in scene["materials"] if m["name"] == SATIN)
    colour, metallic, roughness, *_ = bt.PALETTE[SATIN]
    middle = 240 / 255                                                   # the grain on average
    satin["pbrMetallicRoughness"] = {"baseColorFactor": [*(c / middle ** 2.2 for c in colour), 1], "baseColorTexture": {"index": 0},
                                     "metallicFactor": metallic, "roughnessFactor": roughness / middle, "metallicRoughnessTexture": {"index": 0}}
    write_glb(path, scene, binary)


def film_png(shine):
    """64 x 64 points of white light: `shine(across, up)` from 0 to 1 says how strong, 0 to 1 from the left and from below."""
    strong = np.array([[shine((x + 0.5) / 64, 1 - (y + 0.5) / 64) for x in range(64)] for y in range(64)])
    pixels = np.stack([np.full((64, 64), 250), np.round(strong * 255)], axis=2).clip(0, 255).astype(np.uint8)
    return png(pixels, 4)


def film(name, corners, shine):
    """A faint bright film over a surface that the lights shine on: one rectangle of four corners in mm (left low, right low, right high, left high).

    PyLabRobot's viewer has no lamps in a machine. The film stands 0.35 mm before the metal, and hides in it when the lights are off.
    """
    low = [round(min(c[i] for c in corners), 2) for i in range(3)]
    points = np.array([[(c[i] - low[i]) / 1000 for i in range(3)] for c in corners], "<f4")
    flat = np.cross(points[1] - points[0], points[3] - points[0])
    normals = np.array([flat / np.linalg.norm(flat)] * 4, "<f4")
    places = np.array([(0, 1), (1, 1), (1, 0), (0, 0)], "<f4")
    order = np.array([0, 1, 2, 0, 2, 3], "<u2")
    picture = film_png(shine)
    binary, views = b"", []
    for piece in (points.tobytes(), normals.tobytes(), places.tobytes(), order.tobytes(), picture):
        views.append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(piece)})
        binary += piece + b"\0" * (-len(piece) % 4)
    scene = {"asset": {"version": "2.0", "generator": "build.py"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": name, "mesh": 0}],
             "extensionsUsed": ["KHR_materials_unlit"],
             "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2}, "indices": 3, "material": 0}]}],
             "materials": [{"name": "light on metal", "alphaMode": "BLEND", "doubleSided": True, "extensions": {"KHR_materials_unlit": {}},
                            "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 0.4], "baseColorTexture": {"index": 0}, "metallicFactor": 0, "roughnessFactor": 1}}],
             "textures": [{"source": 0, "sampler": 0}], "images": [{"mimeType": "image/png", "bufferView": 4}],
             "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}],
             "accessors": [{"bufferView": 0, "componentType": 5126, "count": 4, "type": "VEC3", "min": points.min(axis=0).tolist(), "max": points.max(axis=0).tolist()},
                           {"bufferView": 1, "componentType": 5126, "count": 4, "type": "VEC3"}, {"bufferView": 2, "componentType": 5126, "count": 4, "type": "VEC2"},
                           {"bufferView": 3, "componentType": 5123, "count": 6, "type": "SCALAR"}],
             "bufferViews": views, "buffers": [{"byteLength": len(binary)}]}
    write_glb(HERE / f"{name}.glb", scene, binary)
    boxes[name + ".glb"] = [low, [round(max(c[i] for c in corners), 2) for i in range(3)]]
    print(f"FILM {name}.glb: {(HERE / f'{name}.glb').stat().st_size} bytes")


def write_glb(path, scene, binary):
    text = json.dumps(scene, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(binary)) + struct.pack("<I4s", len(text), b"JSON") + text
                     + struct.pack("<I4s", len(binary), b"BIN\0") + binary)


def lay_out(thing):
    """Where the grain lies on each face: from the side to which the face looks most, 72 mm for one picture."""
    places = thing.data.uv_layers.new(name="grain").data
    for face in thing.data.polygons:
        most = max(range(3), key=lambda i: abs(face.normal[i]))
        one, two = [i for i in range(3) if i != most]
        for corner in face.loop_indices:
            point = thing.data.vertices[thing.data.loops[corner].vertex_index].co
            places[corner].uv = (point[one] / 72, point[two] / 72)


def export(name, things, clear=(), corner=None, grain=False):
    """Write NAME.glb with its corner at the lowest x, y, z of what is drawn. That corner goes into spec.json as "at".

    `grain`: with the satin grain. The shared `bt.export` writes no places for pictures, so this does the same steps with them.
    """
    low, _ = bt.bounds(*things, *clear)
    at = corner or [round(c, 2) for c in low]
    path = HERE / f"{name}.glb"
    if not grain:
        done[name] = bt.export(name, [*things, *clear], path, origin=at)
        return done[name]
    bt.export(name, [*things, *clear], path, origin=at)
    whole = done[name] = bpy.data.objects[f"{name}_drawn"]
    lay_out(whole)
    out = whole.copy()
    out.data = whole.data.copy()
    out.name = out.data.name = name
    bpy.context.scene.collection.objects.link(out)
    out.data.transform(Matrix.Scale(0.001, 4) @ Matrix.Translation(-Vector(at)))
    bpy.ops.object.select_all(action="DESELECT")
    out.select_set(True)
    bpy.context.view_layer.objects.active = out
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=False, export_animations=False,
                              export_texcoords=True, export_materials="EXPORT", export_extras=False, export_draco_mesh_compression_enable=True,
                              export_draco_mesh_compression_level=7, export_draco_position_quantization=14, export_draco_normal_quantization=10,
                              export_draco_texcoord_quantization=12)
    bt.delete(out)
    give_grain(path)
    print(f"GRAIN {name}.glb: {path.stat().st_size} bytes")
    return whole


def both(things, at=W / 2):
    """The same things again on the other side."""
    return [*things, *[bt.mirror(thing, "x", at) for thing in things]]


def rounded(low_y, high_y, low_z, high_z, radius, steps=10):
    """The outline of a rounded rectangle in y, z."""
    points = []
    for cy, cz, first in ((high_y - radius, high_z - radius, 0), (low_y + radius, high_z - radius, 90),
                          (low_y + radius, low_z + radius, 180), (high_y - radius, low_z + radius, 270)):
        for step in range(steps + 1):
            angle = math.radians(first + 90 * step / steps)
            points.append((cy + radius * math.cos(angle), cz + radius * math.sin(angle)))
    return points


# ------------------------------------------------------------------------------------------- body: the two side frames
body, glass = [], []
wide, sheet, foot = v["side frame width"], v["side frame sheet"], v["side frame bottom"]
radius, window = v["side frame corner radius"], v["side window"]
side = bt.extrude("side frame", rounded(FRONT, DEEP, foot, TOP, radius), wide, (0, 0, 0), "x", material=BLACK)
bt.cut(side, bt.extrude("hollow", rounded(FRONT + sheet, DEEP - sheet, foot + sheet, TOP - sheet, radius - sheet), wide,
                        (sheet + 0.5, 0, 0), "x"), inside=POST)
bt.cut(side, bt.extrude("window", rounded(*window, v["side window corner radius"], 6), 20, (-5, 0, 0), "x"), inside=BLACK)
bt.soften(side, 0.7, 1, 50)
sides = [side]
front_y, back_y, low_z, high_z = v["side cover screws"]
for y in (front_y, back_y):
    for z in (low_z, high_z):
        sides.append(bt.screw((0.1, y, z), "-x", 2.2, 0.5, DARK))
outline = v["corner post outline"]
for turned in (False, True):                                        # the post in the front and in the back corner
    points = [(x, FRONT + y if not turned else DEEP - y) for x, y in outline]
    post = bt.extrude("corner post", points, v["front strip lower edge"] - DECK, (0, 0, DECK), "z", 0.0, POST)
    sides.append(post)
    for z in (199, 300):
        sides.append(bt.screw((24.5, FRONT + 32.5 if not turned else DEEP - 32.5, z), (0.56, 0.83 if not turned else -0.83, 0), 5.0, 2.2, DARK))
body += both(sides)


def bright_rim(pane, axis):
    """The cut edges of a clear pane shine a little."""
    pane.data.materials.append(bt.material(EDGE))
    for face in pane.data.polygons:
        if abs(face.normal["xyz".index(axis)]) < 0.5:
            face.material_index = 1
    return pane


a, b, c, d, up = v["side window cable cut"]                         # a gap at the lower edge for the cables of modules
low_z = DECK + 0.4
points = [(window[0] - 6, low_z), (a, low_z), (b, up), (c, up), (d, low_z), (window[1] + 6, low_z), (window[1] + 6, window[3] - 1), (window[0] - 6, window[3] - 1)]
glass += both([bright_rim(bt.extrude("side pane", points, 3, (2.6, 0, 0), "x", 0, CLEAR), "x")])

# ---------------------------------------------------------------------------- aluminium strips at the front and at the back
crest, strip_low, low = v["aluminium crest"], v["front strip lower edge"], v["aluminium bottom"]
roof_front, roof_back = v["roof window"]
inner = (wide + 0.4, W - 2 * wide - 0.8)
bend = 33


def hook(sign, y0, to_y, z0):
    """Bent sheet: up the front, round the corner, back along the top. sign = 1 front, -1 back."""
    outside = [(y0, z0), (y0, crest - bend)]
    outside += [(y0 + sign * bend * (1 - math.cos(math.radians(a))), crest - bend + bend * math.sin(math.radians(a))) for a in range(9, 91, 9)]
    outside.append((to_y, crest))
    inside = [(to_y, crest - 2), *[(y0 + sign * (2 + (bend - 2) * (1 - math.cos(math.radians(a)))),
                                   crest - bend + (bend - 2) * math.sin(math.radians(a))) for a in range(90, -1, -9)], (y0 + sign * 2, z0)]
    return outside + inside


alu_front = FRONT + 0.4
body.append(bt.extrude("top strip", hook(1, alu_front, roof_front + 6, strip_low), inner[1], (inner[0], 0, 0), "x", 0, ALU))
body.append(bt.extrude("back strip", hook(-1, DEEP - 0.6, roof_back - 6, 610), inner[1], (inner[0], 0, 0), "x", 0, ALU))
for y, sign in ((alu_front, 1), (DEEP - 0.6, -1)):                  # the aluminium below the deck, bent under the machine
    curve = [(y, DECK - 6.8), (y, low + bend)]
    curve += [(y + sign * bend * (1 - math.cos(math.radians(a))), low + bend - bend * math.sin(math.radians(a))) for a in range(9, 91, 9)]
    curve += [(y + sign * 60, low), (y + sign * 60, low + 2), (y + sign * bend, low + 2), (y + sign * 2.5, low + bend), (y + sign * 2.5, DECK - 6.8)]
    body.append(bt.extrude("bottom strip", curve, inner[1], (inner[0], 0, 0), "x", 0, ALU))
body.append(bt.box("bottom plate", (W - 2 * sheet - 2, DEEP - FRONT - 2 * bend, 2), (sheet + 1, FRONT + bend, low + 0.4), material="dark_grey"))
roof = bt.box("roof", (W - 2 * wide - 6, roof_back - roof_front, 3), (wide + 3, roof_front, crest - 1.9), material=CLEAR)
glass.append(roof)
for x in (wide + 4, W - wide - 16):
    for y in (roof_front + 6, roof_back - 14):
        body.append(bt.box("roof clip", (12, 8, 4), (x, y, crest + 0.6), 0.8, material=POST))

left, right, base, tall = v["print opentrons"]
word = bt.text("opentrons", tall * 0.98, (0, 0, 0), "z", up="y", align="left", bold=0.55, material=INK, font="Inter.woff2", detail=2)
(x0, y0, _), (x1, y1, _) = bt.bounds(word)
bt.scale(word, ((right - left) / (x1 - x0), 1, 1), (x0, 0, 0))
bt.move(word, (left - x0, tall / 2, 0))
for vertex in word.data.vertices:                                   # lay the word over the bend of the strip
    x, up, out = vertex.co
    z = base + up
    turn = math.asin(max(0.0, min(1.0, (z - (crest - bend)) / bend)))
    r = bend + out
    vertex.co = (x, alu_front + bend - r * math.cos(turn), crest - bend + r * math.sin(turn) if turn > 0 else z)
body.append(word)

# ---------------------------------------------------------------------------------------------------------------- deck
deck = []


def slot(x, y, z=0.0):
    """A place counted from the corner of slot 1, in the frame of the machine."""
    return SLOT_X + x, SLOT_Y + y, DECK + z


plate_z, thick = DECK - v["deck plate thickness"], v["deck plate thickness"]
fixed = bt.box("fixed deck", (W - 2 * sheet - 1.6, DEEP - FRONT - 2 * sheet - 1.2, thick), (sheet + 0.8, FRONT + sheet + 0.6, plate_z), material=DECKALU)
sliding = [(SLOT_X + x, SLOT_Y + y) for x, y in v["sliding deck outline"]]


def soft_corners(points, radius, steps=5):
    result = []
    for i, here in enumerate(points):
        before, after = points[i - 1], points[(i + 1) % len(points)]
        one = [(a - b) for a, b in zip(before, here)]
        two = [(a - b) for a, b in zip(after, here)]
        one = [c / math.hypot(*one) * radius for c in one]
        two = [c / math.hypot(*two) * radius for c in two]
        centre = [h + a + b for h, a, b in zip(here, one, two)]
        for step in range(steps + 1):
            t = math.radians(90 * step / steps)
            result.append(tuple(c - b * math.cos(t) - a * math.sin(t) for c, a, b in zip(centre, one, two)))
    return result


grow = [(-0.5, -4), (0.5, -4), (0.5, 0.5), (0.5, 0.5), (0.5, 0.5), (-0.5, 0.5)]
bt.cut(fixed, bt.extrude("gap", soft_corners([(x + a, y + b) for (x, y), (a, b) in zip(sliding, grow)], 5), 40, (0, 0, plate_z - 10), "z"), inside="dark_inside")
deck.append(fixed)
plate = bt.extrude("sliding deck", soft_corners(sliding, 5), thick, (0, 0, plate_z), "z", 0.5, DECKALU)
hx0, hy0, hx1, hy1 = v["deck handle"]
steep = 3.2                                                         # the wall of the pocket slopes, and its edge shines all round
pocket = bt.plate("handle", (hx1 - hx0, hy1 - hy0, 2 * 4.4), slot(hx0, hy0, -4.4), corner=14, edge=steep, segments=8)
bt.cut(plate, pocket, inside=RIDGE)
deck.append(plate)
for x, y in v["deck screws"]:
    deck.append(bt.cylinder("washer", 6.1, 0.5, slot(x, y, -0.2), edge=0.2, sides=24, material=RIDGE))
    deck.append(bt.screw(slot(x, y, 0.3), "z", 2.6, 0.5, DARK, "y"))

ridge, (long, short), high = v["ridge width"], v["ridge lengths"], v["ridge height"]
px, py = v["slot pitch"]
sx, sy = v["slot size"]
(gap0, gap1), (hole0, hole1) = v["clip from the right end of a ridge"], v["clip from the front end of a ridge"]
ridges, springs = [], []


def bar(size, x, y):
    ridges.append(bt.box("ridge", (*size, high + 0.2), slot(x, y, -0.2), 0.7, 1, RIDGE, edges="top"))


def along_x(x, y, spring):
    """The ridge in front of a slot, or behind the last one (without a spring)."""
    if not spring:
        return bar((long, ridge), x, y)
    bar((long - gap1, ridge), x, y)
    bar((gap0, ridge), x + long - gap0, y)
    springs.append(bt.box("spring", (gap1 - gap0 - 0.6, ridge * 0.62, high * 0.8), slot(x + long - gap1 + 0.3, y + 0.5, -0.1), 0, 1, GAP))


def along_y(x, y, spring):
    """The ridge beside a slot."""
    if not spring:
        return bar((ridge, short), x, y)
    bar((ridge, short - hole1), x, y + hole1)
    bar((ridge, hole0), x, y)
    springs.append(bt.box("spring", (ridge * 0.62, hole1 - hole0 - 0.6, high * 0.8), slot(x + 0.5, y + hole0 + 0.3, -0.1), 0, 1, GAP))


ends_x, ends_y = (sx - long) / 2, (sy - short) / 2
for row in range(5):
    for column in range(3):
        if row == 4 and column == 2:
            continue
        along_x(column * px + ends_x, row * py - ridge, row < 4 and not (row == 3 and column == 2))
for row in range(4):
    for column in range(4):
        if row == 3 and column == 3:
            continue
        along_y(column * px - ridge, row * py + ends_y, column > 0)
leaves = []                                                         # the steel leaf lies over a dark gap in the ridge
for spring in springs:
    low, up = bt.bounds(spring)
    leaves.append(bt.box("leaf", (up[0] - low[0] + 0.2, up[1] - low[1] + 0.9, 1.0), (low[0] - 0.1, low[1] - 0.45, DECK + high - 0.7), 0.4, 1, SPRING))
deck += [bt.join("ridges", ridges), bt.join("springs", springs), bt.join("leaves", leaves)]
# The numbers, drawn by ourselves in the blocky style of the real ones on a field of 20 x 31: the outline, then holes.
DIGITS = {
    "0": [[(4, 0), (16, 0), (20, 4), (20, 27), (16, 31), (4, 31), (0, 27), (0, 4)], [(7, 6), (13, 6), (13, 25), (7, 25)]],
    "1": [[(1, 0), (19, 0), (19, 5.5), (13.5, 5.5), (13.5, 31), (7.5, 31), (1, 27.5), (1, 22.5), (6.5, 24.5), (6.5, 5.5), (1, 5.5)]],
    "2": [[(0, 0), (20, 0), (20, 6), (9, 6), (20, 16.5), (20, 27), (16, 31), (4, 31), (0, 27), (0, 22), (7, 22), (7, 25), (13, 25), (13, 19), (0, 7)]],
    "3": [[(4, 0), (16, 0), (20, 4), (20, 13), (17.5, 15.5), (20, 18), (20, 27), (16, 31), (4, 31), (0, 27), (0, 22.5), (7, 22.5), (7, 25), (13, 25), (13, 18.5), (7, 18.5),
           (7, 12.5), (13, 12.5), (13, 6), (7, 6), (7, 8.5), (0, 8.5), (0, 4)]],
    "4": [[(10.5, 0), (17, 0), (17, 6), (20, 6), (20, 12), (17, 12), (17, 18), (10.5, 18), (10.5, 12), (7, 12), (12.5, 31), (5.5, 31), (0, 12), (0, 6), (10.5, 6)]],
    "5": [[(4, 0), (16, 0), (20, 4), (20, 16), (16, 20), (7, 20), (7, 25), (19, 25), (19, 31), (0, 31), (0, 14), (13, 14), (13, 6), (7, 6), (7, 9), (0, 9), (0, 4)]],
    "6": [[(4, 0), (16, 0), (20, 4), (20, 15), (16, 19), (7, 19), (7, 25), (18, 25), (18, 31), (4, 31), (0, 27), (0, 4)], [(7, 6), (13, 6), (13, 13), (7, 13)]],
    "7": [[(3.5, 0), (10.5, 0), (20, 25), (20, 31), (0, 31), (0, 25), (12.5, 25)]],
    "8": [[(4, 0), (16, 0), (20, 4), (20, 13), (17.5, 15.5), (20, 18), (20, 27), (16, 31), (4, 31), (0, 27), (0, 18), (2.5, 15.5), (0, 13), (0, 4)],
          [(7, 6), (13, 6), (13, 12.5), (7, 12.5)], [(7, 18.5), (13, 18.5), (13, 25), (7, 25)]]}
DIGITS["9"] = [[(20 - a, 31 - b) for a, b in line] for line in DIGITS["6"]]


def narrower(points, by):
    """The same outline (counter-clockwise) with every side moved inwards by `by`; outwards if `by` is negative."""
    result = []
    for k, (x, y) in enumerate(points):
        (ax, ay), (cx, cy) = points[k - 1], points[(k + 1) % len(points)]
        one, two = math.hypot(x - ax, y - ay), math.hypot(cx - x, cy - y)
        n1, n2 = (-(y - ay) / one, (x - ax) / one), (-(cy - y) / two, (cx - x) / two)
        share = by / (1 + n1[0] * n2[0] + n1[1] * n2[1])
        result.append((x + (n1[0] + n2[0]) * share, y + (n1[1] + n2[1]) * share))
    return result


def sloped(points, by, high, low):
    """A solid over an outline whose walls lean: at `low` it is narrower by `by`."""
    thing = bt.extrude("digit", points, high - low, (0, 0, low), "z", 0, RIDGE)
    under = narrower(points, by)
    for vertex in thing.data.vertices:
        if vertex.co.z < (high + low) / 2:
            near = min(range(len(points)), key=lambda k: math.hypot(points[k][0] - vertex.co.x, points[k][1] - vertex.co.y))
            vertex.co.x, vertex.co.y = under[near]
    return thing


cutters = []                                                        # milled 0.7 mm deep, with sloped walls that catch the light
for digit, x0, x1, y0, y1 in v["engraved numbers"]:
    lines = [[(slot(x0 + a / 20 * (x1 - x0), 0)[0], slot(0, y0 + b / 31 * (y1 - y0))[1]) for a, b in line] for line in DIGITS[digit]]
    cutter = sloped(lines[0], 1.7, DECK + 0.7, DECK - 0.7)
    for hole in lines[1:]:
        bt.cut(cutter, sloped(hole, -1.7, DECK + 0.9, DECK - 0.9))
    cutters.append(cutter)
bt.cut(plate, *cutters, inside=RIDGE)
plate.data.materials.append(bt.material(MILLED))
names = [m.name for m in plate.data.materials]
for face in plate.data.polygons:                                    # the walls shine, and the floors are darker: so one reads the numbers from the front, too
    if abs(face.normal.z) > 0.95:
        face.material_index = names.index(MILLED if DECK - 1 < face.center.z < DECK - 0.4 else DECKALU)
body += deck

a, b, c, d = v["door stop"]
stop = bt.box("door stop", (b - a, d - c, v["door stop height"]), (a, FRONT + c, DECK), 2.5, 2, POST)
body += both([stop, bt.box("switch", (8, 2, 7), (52.1, FRONT + 1.0, DECK + 6), 0.5, material=BLACK)])
body.append(bt.box("door sensor", (3.2, 0.5, 4.6), (54.5, FRONT + 0.7, DECK + 7), 0, material=BLUE))      # a small blue light, only on the left

x, y, z = 554, alu_front, 39                                        # the yellow sign on the front, seen on the real machine
sign = bt.extrude("sign", [(-9, -7.5), (9, -7.5), (0, 8.1)], 0.3, (x, y - 0.3, z), "y", 0, YELLOW)
rim = bt.extrude("sign", [(-10.4, -8.4), (10.4, -8.4), (0, 9.7)], 0.2, (x, y - 0.2, z), "y", 0, "print_black")
body += [rim, sign, bt.text("!", 8.5, (x, y - 0.3, z - 1.6), bold=0.7, detail=1)]

# ---------------------------------------------------------------------------- button, feet, window at the front, connectors
x, z, size = v["button"]
body += [bt.revolve("button ring", [(8.0, 0), (size / 2, 0), (size / 2, 1.4), (size / 2 - 1.8, 2.8), (10.2, 2.8), (9.6, 1.2), (8.0, 1.2)],
                    (x, FRONT, z), "-y", 36, material=STEEL),
         bt.revolve("button", [(0, 0), (8.2, 0), (8.2, 1.9), (7.6, 2.5), (4.0, 2.2), (0, 2.1)], (x, FRONT, z), "-y", 36, material=STEEL),
         bt.tube("button light off", 9.7, 8.2, 1.4, (x, FRONT, z), "-y", sides=36, material="lamp_off")]
feet = v["feet"]
body.append(bt.feet(feet, 14, foot + sheet + 1))
body.append(bt.join("foot screws", [bt.cylinder("rod", 5, 8, (x, y, foot - 5), sides=16, material=DARK) for x, y in feet]))

x0, x1, z0, z1 = v["window"]
glass_thick = v["window thickness"]


def pane_front(name, z_low, z_high, round_top, notch=None):
    """A clear pane in front of the machine, with a line of brighter plastic on its rim."""
    r = 11.0
    points = [(x0, z_low), (x1, z_low)] if not notch else [(x0, z_low), *notch, (x1, z_low)]
    if round_top:
        points += [(x1 - r + r * math.cos(math.radians(a)), z_high - r + r * math.sin(math.radians(a))) for a in range(0, 91, 15)]
        points += [(x0 + r + r * math.cos(math.radians(a)), z_high - r + r * math.sin(math.radians(a))) for a in range(90, 181, 15)]
    else:
        points += [(x1, z_high), (x0, z_high)]
    return bright_rim(bt.extrude(name, points, glass_thick, (0, 0.1, 0), "y", 0, CLEAR), "y")


glass.append(pane_front("window", z0 + 0.4, z1, True))
s0, s1, sz = v["window screws"]
for x in (s0, s1):
    body.append(bt.cylinder("washer", 6.2, 1.0, (x, 0.3, sz), "-y", 0.3, 24, material=RIDGE))
    body.append(bt.screw((x, -0.5, sz), "-y", 3.4, 0.9, STEEL))
h0, h1 = v["hinge x"]
hz0, hz1 = v["hinge z"]
axis_z, axis_y = MOVES["door"]["pivot"][2], MOVES["door"]["pivot"][1]


def hinge_leaf(z_low, z_high, knuckles):
    """One half of a hinge: a plate on the pane, its knuckles on the axis, two screws."""
    pieces = [bt.box("leaf", (h1 - h0, 3.4, z_high - z_low), (h0, -3.4, z_low), 0.8, 1, POST)]
    for first, last in knuckles:
        pieces.append(bt.cylinder("knuckle", 3.3, last - first, (first, axis_y, axis_z), "x", 0.4, 20, material=POST))
        near = z_low if z_low > axis_z else z_high
        pieces.append(bt.box("web", (last - first, 3.6 - axis_y - 3.4, abs(near - axis_z) + 0.5), (first, axis_y, min(near, axis_z) - (0 if near > axis_z else 0.5)), material=POST))
    middle = (z_low + z_high) / 2
    for x in (h0 + 6, h1 - 6):
        pieces.append(bt.screw((x, -3.3, middle), "-y", 3.3, 1.1, DARK))
    return pieces




def hinge_inside(z_low, z_high):
    """The other side of the pane: a black plate and two large bright nuts. With the door open they look to the front."""
    pieces = [bt.box("counter plate", (h1 - h0, 2.6, z_high - z_low), (h0, glass_thick + 0.1, z_low), 0.8, 1, POST)]
    for x in (h0 + 8, h1 - 8):
        at = (x, glass_thick + 2.6, (z_low + z_high) / 2)
        pieces += [bt.cylinder("washer", 5.6, 0.8, at, "y", 0.2, 20, material=RIDGE), bt.cylinder("nut", 4.4, 3.6, at, "y", 0.5, 6, material=RIDGE),
                   bt.cylinder("bolt", 2.4, 4.6, at, "y", 0.4, 12, material=STEEL)]
    return pieces


body += both([*hinge_leaf(axis_z + 5.2, hz1, [(h0, h0 + 9), (h1 - 9, h1)]), *hinge_inside(axis_z + 3.5, hz1 + 1)])

# the back: electronics box with vents at the top left, clear pane, connectors on the left side
e0, e1, ez = v["electronics box"]
inside_y, behind = DEEP - 10, v["electronics box behind the frame"]
box = bt.plate("electronics", (e1 - e0 + 1, behind + 10, crest - 41 - ez), (e0, inside_y, ez), corner=14, edge=2, axis="y", segments=6, material=POST)
vx0, vx1, vz0, vz1 = v["vents at the back"]                         # a field of slanted slots, each line broken into pieces
slots, steep = [], math.radians(54)
for number in range(-8, 14):
    for piece in range(-1, 5):
        begin = piece * 30.0 + (number % 3) * 10
        ends = []
        for along in (begin, begin + 25):                           # seen from behind the slots rise to the right, so to the left here
            ends.append((vx1 - number * 9.7 - along * math.cos(steep), vz0 + along * math.sin(steep)))
        (ax, az), (bx, bz) = ends
        t0, t1 = 0.0, 1.0                                           # only what lies in the field
        for a, b, low_end, high_end in ((ax, bx, vx0, vx1), (az, bz, vz0, vz1)):
            near, far = sorted(((low_end - a) / (b - a), (high_end - a) / (b - a)))
            t0, t1 = max(t0, near), min(t1, far)
        if (t1 - t0) * 25 < 4:
            continue
        mx, mz, long_slot = ax + (bx - ax) * (t0 + t1) / 2, az + (bz - az) * (t0 + t1) / 2, (t1 - t0) * 25
        slots.append(bt.turn(bt.box("vent", (long_slot, 6, 2.6), (mx - long_slot / 2, DEEP + behind - 3, mz - 1.3)), 54, "y", (mx, 0, mz)))
bt.cut(box, bt.join("vents", slots), inside="dark_inside")
body.append(box)
body.append(bt.box("usb hub", (116, 15, 25), (e0 + 30, inside_y - 14.5, ez - 6), 2.5, 2, POST))
for i in range(4):
    x = e0 + 50 + i * 25.2                                          # middle of a socket; they look down
    body.append(bt.box("usb", (13, 6, 0.4), (x - 6.5, inside_y - 11, ez - 6.2), material=DARK))
    body.append(bt.text(f"USB-{i + 1}", 2.8, (x, inside_y - 14.5, ez + 6), material=PRINT, detail=1))
    body.append(bt.extrude("arrow", [(-1.6, 1), (1.6, 1), (0, -1.6)], 0.2, (x, inside_y - 14.6, ez + 0.5), "y", 0, PIPETTE2))
body.append(bt.panel("lamp label", 15, 72, (e0, DEEP + 10.5, 539), "-x", thick=0.2, corner=1, edge=0, material=PIPETTE2))
for number, z in enumerate(v["status lamps"]):                      # power, network, wireless, heartbeat, not used
    at_y = DEEP + 13.5
    body.append(bt.cylinder("status lamp", 1.7, 0.7, (e0 - 0.1, DEEP + 5.5, z), "-x", 0.3, 14, material="lamp_green"))
    sign = [lambda: bt.tube("sign", 3.0, 2.3, 0.15, (0, 0, 0), "z", sides=16, start=110, end=430, material=PRINT),
            lambda: bt.join("sign", [bt.box("sign", (2, 2, 0.15), (x, y, 0), material=PRINT) for x, y in ((-1, 0.8), (-3.2, -3), (1.2, -3))] + [bt.box("sign", (4.6, 0.5, 0.15), (-2.3, -0.4, 0), material=PRINT)]),
            lambda: bt.join("sign", [bt.tube("sign", r, r - 0.7, 0.15, (0, -2.6, 0), "z", sides=24, start=45, end=135, material=PRINT) for r in (1.8, 3.6, 5.4)]),
            lambda: bt.join("sign", [bt.box("sign", (0.6, h, 0.15), (x, -h / 2, 0), material=PRINT) for x, h in ((-1.6, 2.4), (-0.3, 6), (1.0, 3.4))] + [bt.box("sign", (7, 0.5, 0.15), (-3.5, -0.25, 0), material=PRINT)]),
            lambda: bt.join("sign", [bt.cylinder("sign", 0.65, 0.15, (x, 0, 0), sides=8, material=PRINT) for x in (-2.2, 0, 2.2)])][number]()
    body.append(bt.on_surface(sign, (e0 - 0.2, at_y, z), "-x"))
lx, lz = v["label at the back"]                                     # a plain bar code and three lines, no real number
label = [bt.panel("type label", 36, 20, (lx, DEEP + behind, lz), "y", thick=0.2, corner=1, edge=0, material="white_plastic")]
label += [bt.box("line", (long_line, 0.2, 0.8), (lx + 14 - long_line, DEEP + behind + 0.15, z), material=DARK) for long_line, z in ((28, lz - 3.4), (22, lz - 5.6), (25, lz - 7.8))]
label += [bt.box("line", (0.5 + (i * 7 % 3) * 0.4, 0.2, 9), (lx - 14.5 + i * 1.75, DEEP + behind + 0.15, lz - 1), material="print_black") for i in range(17)]
body.append(bt.join("label", label))
back_pane = bt.box("back pane", (W - 2 * wide + 8, 3, 610 - DECK), (wide - 4, DEEP - 5.4, DECK), material=CLEAR)
bt.cut(back_pane, bt.box("away", (e1 - e0 + 20, 20, 300), (e0 - 20, DEEP - 15, ez + 6)))
# The real pane has a hole for cables ("hole in the back pane" in spec.json). It is not drawn: one hardly sees the pane, so its edge hung in the air as a bright ring.
glass.append(back_pane)
for z, size in ((205, (0.8, 13, 26)), (149, (0.8, 14, 14))):        # power switch and network on the left side, near the back
    body.append(bt.box("connector", size, (-0.35, 535 - size[1] / 2, z), 0.3, material="dark_grey" if z > 200 else "light_grey"))
body.append(bt.box("rocker", (0.9, 9, 20), (-0.45, 530.5, 208), 0.4, material=POST))
body.append(bt.box("network", (0.4, 10, 9), (-0.45, 530, 151), material="dark_inside"))
body.append(bt.tube("power", 8, 6.2, 0.45, (0.05, 535, 131), "-x", sides=32, material=DARK))
body.append(bt.cylinder("power", 6.2, 0.3, (0.05, 535, 131), "-x", sides=24, material="dark_inside"))

# ------------------------------------------------------------------------------- body: what carries the gantry on both sides
shelf_x, shelf_low, shelf_high = v["gantry shelf"]
rail_low, rail_high = v["gantry upper rail"]
panel_low, panel_high = v["side panel"]
y0, y1 = FRONT + 56, DEEP - 56
belt_z = v["drive shaft height"] + 7                                # the shaft on the beam drives both belts
rails = [bt.box("side panel", (1.5, DEEP - FRONT - 20, panel_high - panel_low), (6.2, FRONT + 10, panel_low), material=SHADE),
         bt.box("side panel, outside", (0.4, DEEP - FRONT - 20, panel_high - panel_low), (5.8, FRONT + 10, panel_low), material=COVER),
         bt.box("shelf", (shelf_x - 7.9, y1 - y0, 2.4), (7.9, y0, shelf_low), material=SHADE),
         bt.box("lip", (1.8, y1 - y0, shelf_high - shelf_low), (shelf_x - 1.8, y0, shelf_low), 0.4, 1, ALU),
         bt.box("ledge", (shelf_x - 9.9, y1 - y0, 2), (7.9, y0, rail_low), 0.4, 1, ALU),
         bt.box("ledge lip", (2, y1 - y0, rail_high - rail_low), (shelf_x - 4, y0, rail_low), 0.6, 1, ALU),
         bt.box("rail base", (12, y1 - y0, 14), (10.5, y0, rail_high + 1), 0.8, 1, SHADE),
         bt.box("steel rail", (7, y1 - y0, 7), (22.4, y0, rail_high + 5), 0.6, 1, STEEL),
         bt.box("bracket", (27, 3, 124), (7, y0 - 3, shelf_low), 1, material=POST),
         bt.box("bracket", (27, 3, 124), (7, y1, shelf_low), 1, material=POST),
         bt.box("belt", (6, y1 - y0 - 28, 1.5), (27.2, y0 + 14, belt_z - 8.3), material="rubber"),
         bt.box("belt", (6, y1 - y0 - 28, 1.5), (27.2, y0 + 14, belt_z + 6.8), material="rubber"),
         bt.cylinder("pulley", 7.6, 8, (26.2, y0 + 14, belt_z), "x", 0.6, 20, material=ALU),
         bt.cylinder("pulley", 7.6, 8, (26.2, y1 - 14, belt_z), "x", 0.6, 20, material=ALU),
         bt.extrude("strip carrier", [(shelf_x - 13, shelf_low), (shelf_x - 13, shelf_low - 8), (shelf_x - 8, shelf_low - 8), (shelf_x - 1, shelf_low - 2), (shelf_x - 1, shelf_low)],
                    y1 - y0 - 6, (0, y0 + 3, 0), "y", 0, ALU)]
loop_x = 26.5                                                       # middle of the flat cable
screws = [bt.cylinder("rail screw", 1.7, 0.3, (25.9, y0 + 20 + i * 40, rail_high + 11.95), sides=10, material=DARK) for i in range(11)]
rails.append(bt.join("rail screws", screws))
# the light strip lies on the slanted face, looks down and inwards, and shows its single lamps
tilt = (6 / math.hypot(6, 7), 0, -7 / math.hypot(6, 7))
strip_at = (shelf_x - 4.5, (y0 + y1) / 2, shelf_low - 5)
rails.append(bt.panel("light strip", 8.2, y1 - y0 - 14, strip_at, tilt, "y", 0.3, 0.5, 0, 0, STRIP))
body.append(bt.box("flat cable", (11, y1 - y0 - 34, 0.7), (loop_x - 5.5, y0 + 30, shelf_low + 2.45), material=RIBBON))      # its still part, on the shelf to the back
chips = [bt.panel("chip", 3.4, 4.6, (strip_at[0] + 0.3 * tilt[0], y0 + 14 + i * 16.4, strip_at[2] + 0.3 * tilt[2]), tilt, "y", 0.35, 0.3, 0, 0, "lamp_off") for i in range(27)]
body += both([*rails, bt.join("chips", chips)])
front_strip = v["front light strip"]                                # behind the aluminium at the top; it lights the beam, the cover and the deck
lean = (0, 0.6, -0.8)
body += [bt.box("front strip carrier", (inner[1] - 20, 9, 4), (inner[0] + 10, front_strip[0] - 5, front_strip[1] + 1), 0.6, 1, ALU),
         bt.panel("front light strip", 8, inner[1] - 30, (W / 2, *front_strip), lean, "x", 0.4, 0.5, 0, 0, STRIP)]
body.append(bt.box("camera", (26, 13, 17), (W / 2 - 13, FRONT + 4, strip_low - 5), 2, 2, POST))
body.append(bt.cylinder("lens", 4.2, 3, (W / 2, FRONT + 11, strip_low - 4.5), "-z", 0.6, 24, material="screen"))

glow = [bt.panel("glow", 7.8, y1 - y0 - 15, (strip_at[0] + 0.7 * tilt[0], strip_at[1], strip_at[2] + 0.7 * tilt[2]), tilt, "y", 0.3, 0.5, 0, 0, LIGHT)]
export("body", body, glass, (0, 0, 0), grain=True)
glow = both(glow) + [bt.panel("front glow", 7, inner[1] - 32, (W / 2, front_strip[0] + 0.6 * 0.6, front_strip[1] - 0.6 * 0.8), lean, "x", 0.3, 0.5, 0, 0, LIGHT)]
export("lights", glow)
edge_x, edge_y = sheet + 3, FRONT + 4
film("deck_light", [(edge_x, edge_y, DECK + 0.35), (W - edge_x, edge_y, DECK + 0.35), (W - edge_x, DEEP - 9, DECK + 0.35), (edge_x, DEEP - 9, DECK + 0.35)],
     lambda x, y: (0.03 + 0.45 * min(y / 0.62, 1) ** 1.4 * (1 - 0.35 * max(y - 0.75, 0) / 0.25)) * (0.75 + 0.5 * abs(2 * x - 1) ** 2) * min(1, 12 * y, 12 * (1 - y), 16 * x, 16 * (1 - x)))
x, z, _ = v["button"]
export("button_light", [bt.tube("ring", 10.0, 8.25, 0.4, (x, FRONT - 1.45, z), "-y", sides=36, material=BLUE)])

# ---------------------------------------------------------------------------------------------------------------- door
door_low = v["door bottom"]
door = [*both([*hinge_leaf(hz0, axis_z - 5.2, [(h0 + 9.4, h1 - 9.4)]), *hinge_inside(hz0 - 1, axis_z - 3.5)])]
c0, c1, cz0, cz1 = v["door corner piece"]
door += both([bt.box("corner piece", (c1 - c0, 3.2, cz1 - cz0), (c0, -3.1, cz0), 0.9, 1, POST)])
export("door", door, [pane_front("door", door_low, axis_z - 0.4, False, [tuple(p) for p in v["door handle notch"]])])

# ---------------------------------------------------------------------------------------------------------------- beam
bx0, bx1, bz0, bz1 = v["beam face"]
face_y = ROW + v["beam face behind the nozzles"]
deep = v["beam depth"]
beam = [bt.box("beam face", (bx1 - bx0, 2, bz1 - bz0), (bx0, face_y, bz0), 0.9, 2, COVER),
        bt.box("beam foot", (bx1 - bx0, 34, 2), (bx0, face_y, bz0), 0.9, 2, COVER),
        bt.box("beam", (bx1 - bx0 - 20, deep - 14, 40), (bx0 + 10, face_y + 6, bz0 + 24), 1.5, 1, SHADE),
        bt.box("beam groove", (bx1 - bx0 - 30, 6, 0.4), (bx0 + 15, face_y + 16, bz0 + 63.8), material="dark_inside"),
        bt.box("X rail", (bx1 - bx0 - 40, 8, 7), (bx0 + 20, face_y + 7, bz0 + 63.5), 0.6, 1, STEEL)]
for x in (bx0 - 0.5, bx1 - 2.5):                                    # black end pieces and the rollers on the side rails
    beam.append(bt.box("end piece", (3, deep - 8, bz1 - bz0 + 6), (x, face_y + 3, bz0 + 2.5), 1, 1, POST))
rail_z = rail_high + 5
arms = [bt.box("truck", (8.4, 32, 13), (23.4, face_y + 4, rail_z - 1.6), 1, 1, DARK),
        bt.box("arm", (16, 26, 4), (30.5, face_y + 7, rail_z + 6.9), 0.8, 1, POST)]
bt.cut(arms[0], bt.box("rail hole", (10, 60, 7.8), (19.9, face_y, rail_z - 0.4)), inside=POST)
arms.append(bt.box("arm", (3, 26, 26), (43.6, face_y + 7, bz1 - 16), 0.6, 1, POST))
beam += both(arms)
beam.append(bt.box("flat cable down", (0.8, 10, 40), (bx0 - 2.2, face_y + 6, bz0 + 12), 0, material=RIBBON))
m0, m1, mz0, mz1 = v["X motor"]
shaft_z, shaft_y = v["drive shaft height"] + 3, face_y + 46
beam += [bt.box("motor", (m1 - m0 - 14, 42, 42), (m0 + 6, shaft_y - 21, shaft_z - 14), 2, 1, "black_plastic"),
         bt.box("motor end", (6, 42, 42), (m0, shaft_y - 21, shaft_z - 14), 2, 1, ALU),
         bt.box("motor plate", (6, 44, 45), (m1 - 8, shaft_y - 22, shaft_z - 15), 1, 1, ALU),
         bt.cylinder("coupling", 9, 22, (m1 + 6, shaft_y, shaft_z + 4), "x", 1, 28, material=ALU),
         bt.cylinder("shaft", 4, bx1 - m1 - 30, (m1 - 2, shaft_y, shaft_z + 4), "x", 0.4, 20, material=STEEL),
         bt.box("bearing plate", (3, 26, 46), (bx1 - 34, shaft_y - 13, bz1 - 6), 1, 1, PLATE),
         bt.tube("bearing", 9.5, 4.1, 5, (bx1 - 37, shaft_y, shaft_z + 4), "x", 0.5, 24, material=STEEL)]
for x in (m1 + 12, m1 + 20):
    beam.append(bt.tube("coupling slit", 9.05, 8, 0.8, (x, shaft_y, shaft_z + 4), "x", sides=28, material="dark_inside"))
beam += [bt.box("X belt", (bx1 - bx0 - 60, 1.4, 6), (bx0 + 30, face_y + 21, bz0 + 66), material="rubber")]
beam.append(bt.box("flat cable", (11, 54, 0.8), (loop_x - 5.5, face_y - 46, (shelf_low + 2.4 + rail_low) / 2 + 21.2), material=RIBBON))        # the first piece of its upper part
export("beam", beam, grain=True)
film("beam_light", [(bx0 + 1, face_y - 0.35, bz0 + 2), (bx1 - 1, face_y - 0.35, bz0 + 2), (bx1 - 1, face_y - 0.35, bz1 - 0.6), (bx0 + 1, face_y - 0.35, bz1 - 0.6)],
     lambda x, z: 0.04 + 0.90 * max(z - 0.08, 0) ** 2.0)

# ------------------------------------------------------------------- flat cable along the left side; its bend goes half the way
# Three pieces lie on each other and slide apart: one on the beam, one that goes three quarters of its way, and the bend, which goes half of it.
loop_r, reach = 22.0, 86.0
zc = (shelf_low + 2.4 + rail_low) / 2
bend_y = face_y - 210.3


def bow(r):
    return [(bend_y - r * math.sin(math.radians(a)), zc + r * math.cos(math.radians(a))) for a in range(0, 181, 10)]


outline = [(bend_y + reach, zc + loop_r), *bow(loop_r), (bend_y + 60, zc - loop_r), (bend_y + 60, zc - loop_r + 0.8), *reversed(bow(loop_r - 0.8)), (bend_y + reach, zc + loop_r - 0.8)]
export("cable", [bt.extrude("flat cable", outline, 11, (loop_x - 5.5, 0, 0), "x", 0, RIBBON)])
export("cable_middle", [bt.box("flat cable", (11, reach, 0.8), (loop_x - 5.5, bend_y + reach - 4, zc + loop_r - 0.85), material=RIBBON)])

# ------------------------------------------------------------------------------------------------- carriage with its cover
half, cz_low, cz_top = v["carriage cover width"] / 2, v["carriage cover bottom"], v["carriage cover top"]
cover_y, cover_deep = ROW - v["carriage cover front before the nozzles"], v["carriage cover depth"]
shell = bt.box("cover", (2 * half, cover_deep, cz_top - cz_low), (MIDDLE - half, cover_y, cz_low), 4.0, 4, COVER, edges="z")
bt.cut(shell, bt.box("hollow", (2 * half - 3.2, cover_deep, cz_top - cz_low + 20), (MIDDLE - half + 1.6, cover_y + 1.4, cz_low - 10)), inside=SHADE)
# above the lower edge of the beam the cover ends in front of it
bt.cut(shell, bt.box("beam room", (2 * half + 10, 60, 400), (MIDDLE - half - 5, face_y - 1.4, bz0 - 5)), inside=SHADE)
carriage = [shell]
# The real cover carries the maker's sign. We draw no signs of others: a closed ring of the same size with a blue disc stands in its place.
middle_z, across = v["place of the maker's sign"]
carriage.append(bt.on_surface(bt.tube("ring", across / 2, across / 2 - 8.5, 0.3, (0, 0, -0.05), sides=64, material=INK), (MIDDLE, cover_y, middle_z)))
carriage.append(bt.cylinder("disc", 12.5, 0.3, (MIDDLE, cover_y + 0.05, middle_z), "-y", sides=40, material=DISC))
for side in (-1, 1):                                                # the screw at the lower back corner of the cover
    carriage.append(bt.screw((MIDDLE + side * half, cover_y + cover_deep - 4, cz_low + 9), "x" if side > 0 else "-x", 2.6, 1.6, STEEL))
roof_plate = bt.box("top plate", (2 * half - 8, 72, 3), (MIDDLE - half + 4, cover_y + 4, cz_top - 8), material=SHADE)
wall = bt.box("back plate", (2 * half - 8, 3, cz_top - 8 - bz1 - 14), (MIDDLE - half + 4, face_y - 6, bz1 + 14), material=SHADE)
carriage += [roof_plate, wall,
             bt.box("rail truck", (60, 15, 14), (MIDDLE - 30, face_y + 3.5, bz0 + 65), 1, 1, DARK)]
bt.cut(carriage[-1], bt.box("rail hole", (80, 8.8, 9), (MIDDLE - 40, face_y + 6.6, bz0 + 62.4)), inside=POST)
carriage.append(bt.box("carrier", (60, 22, 4), (MIDDLE - 30, face_y - 4, bz1 + 1), 0.6, 1, ALU))
for sign, x in ((-1, LEFT), (1, RIGHT)):                            # rails of the mounts, motors on top
    rail_x = x + sign * 35.2
    carriage.append(bt.box("Z rail", (4, 9, bz0 - 14 - cz_low + 90), (rail_x - 2, ROW + 30, cz_low + 8), 0.5, 1, STEEL))
    carriage.append(bt.box("Z rail base", (4.6, 16, bz0 - 14 - cz_low + 90), (x + sign * 40.6 - 2.3, ROW + 27, cz_low + 8), 0.6, 1, SHADE))
    carriage.append(bt.box("Z motor", (30, 36, 34), (x + sign * 28 - 15, ROW - 20, cz_top - 44), 2, 1, "black_plastic"))
export("carriage", carriage, grain=True)
film("cover_light", [(MIDDLE - half + 4.2, cover_y - 0.35, 420), (MIDDLE + half - 4.2, cover_y - 0.35, 420), (MIDDLE + half - 4.2, cover_y - 0.35, cz_top - 1), (MIDDLE - half + 4.2, cover_y - 0.35, cz_top - 1)],
     lambda x, z: 0.80 * z ** 1.7 * min(1, 14 * x, 14 * (1 - x)))

# ------------------------------------------------------------------------------- mounts: plate, black cover, flat cable, screws
mount_low = DECK + v["P20 nozzle heights"][1] + v["mount cover bottom over the P20 nozzles"]
thickness = v["mount cover thickness"]
top = DECK + v["P20 nozzle heights"][1] + v["P20 height"] - 6


def ribbon(path, thick, x, wide_x, colour=RIBBON):
    """A flat cable seen on its edge: it follows the points (y, z) and is `wide_x` wide."""
    left_side, right_side = [], []
    for k, (a, c) in enumerate(path):
        (a0, c0), (a1, c1) = path[max(k - 1, 0)], path[min(k + 1, len(path) - 1)]
        long = math.hypot(a1 - a0, c1 - c0)
        out = (-(c1 - c0) / long * thick / 2, (a1 - a0) / long * thick / 2)
        left_side.append((a + out[0], c + out[1]))
        right_side.append((a - out[0], c - out[1]))
    return bt.extrude("flat cable", left_side + right_side[::-1], wide_x, (x, 0, 0), "x", 0, colour)


def rounded_way(points, steps=5):
    """A soft curve through the points (Catmull-Rom)."""
    result = []
    for k in range(len(points) - 1):
        p0, p1, p2, p3 = points[max(k - 1, 0)], points[k], points[k + 1], points[min(k + 2, len(points) - 1)]
        for step in range(steps):
            t = step / steps
            result.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3) for a, b, c, d in zip(p0, p1, p2, p3)))
    return [*result, points[-1]]


def mount(name, x, sign):
    """sign = -1: the plate stands on the left of the pipette.

    As in the close-up of the maker's video: the black cover, over it a clear holder with round posts and screws, and the white flat cable that
    comes from above, hangs in one open loop and goes up again to its plug.
    """
    face = x + sign * 16.2                                          # the pipette ends 16 mm from its nozzles
    low = mount_low
    head = DECK + v["P20 nozzle heights"][1] + v["mount cover top over the P20 nozzles"]
    outward = "x" if sign > 0 else "-x"

    def at(depth, size=0.0):
        """x of something that begins `depth` mm outside of the pipette and is `size` thick."""
        return face + sign * depth if sign > 0 else face - depth - size
    inner = [(0, low), (4, low), (thickness - 4, low + 26), (thickness - 4, head), (0, head)]
    outer = [(thickness - 9, low + 1), (thickness - 6, low + 1), (thickness, low + 27), (thickness, head), (thickness - 9, head)]
    pieces = [bt.extrude("mount cover", [(face + sign * a, z) for a, z in inner], 46.5, (0, ROW - 22.5, 0), "y", 1.0, POST),
              bt.extrude("outer shell", [(face + sign * a, z) for a, z in outer], 37, (0, ROW - 13.5, 0), "y", 1.0, BLACK),
              bt.box("carrier", (5, 46.5, top - head + 2), (at(0, 5), ROW - 22.5, head - 2), 0.6, 1, SHADE)]
    for y in (-6, 14):
        pieces.append(bt.screw((face + sign * thickness, ROW + y, head - 60), outward, 2.8, 1, DARK))
    # a bright metal edge runs along the slope between the two shells and looks to the front
    pieces.append(bt.extrude("bright edge", [(face + sign * a, z) for a, z in ((4.3, low + 1.2), (6.2, low + 1.2), (thickness - 1.6, low + 26.5), (thickness - 1.6, low + 40), (thickness - 3.7, low + 40),
                                                                              (thickness - 3.7, low + 26.5))], 0.8, (0, ROW - 14.3, 0), "y", 0, PLATE))
    holder = [bt.plate("holder", (2, 45, 47), (at(9.5, 2), ROW - 22, head + 0.4), corner=5, edge=0, axis="x", segments=3, material=HOLDER)]
    for y, z, radius, long in ((8, 16, 7.0, 8.5), (16.5, 7, 4.2, 5.5), (-13, 7, 5.0, 10.5)):         # posts: y, height over the cover, radius, length
        holder.append(bt.cylinder("post", radius, long, (at(11.5), ROW + y, head + z), outward, 0.6, 20, material=HOLDER))
        pieces.append(bt.cylinder("screw", radius * 0.42, 1.0, (at(11.5 + (4 if radius > 6 else 1.2)), ROW + y, head + z), outward, 0.3, 12, material=RIDGE if radius > 6 else "dark_inside"))
    way = rounded_way([(ROW + 22, head + 66), (ROW + 22.6, head + 40), (ROW + 22, head + 18), (ROW + 15, head - 2), (ROW + 3, head - 9), (ROW - 8, head - 3), (ROW - 10.5, head + 9),
                       (ROW - 5, head + 21), (ROW + 6, head + 30), (ROW + 9, head + 40)])
    pieces.append(ribbon(way, 1.1, at(thickness + 4.2, 8), 8))
    pieces.append(bt.box("plug", (6, 15, 14), (at(12, 6), ROW - 19, head + 31), 1.5, 2, RIBBON))
    for k in range(4):                                              # the single wires between the cable and its plug
        pieces.append(ribbon(rounded_way([(ROW - 5, head + 43 - 3 * k), (ROW + 2, head + 41 - 3 * k), (ROW + 8.5, head + 41 - 1.2 * k)], 3), 1.2, at(12.6 + 0.9 * k, 1.2), 1.2))
    truck = bt.box("slider", (3.4, 17, 60), (at(15.2, 3.4), ROW + 24.4, low + 90), 0.6, 1, DARK)
    bt.cut(truck, bt.box("rail hole", (4.6, 10, 80), (x + sign * 35.2 - 2.3, ROW + 29.5, low + 80)), inside=POST)
    link = bt.box("link", (6, 6, 40), (at(9, 6), ROW + 20, low + 100), 0.6, 1, DARK)
    export(name, [*pieces, truck, link], holder)


mount("mount_left", LEFT, -1)
mount("mount_right", RIGHT, 1)

# ----------------------------------------------- pipettes: the end of the back nozzle at 0, 0, 0; the plate looks to the left (-x)
PITCH = v["nozzle pitch"]
CENTRE = -3.5 * PITCH                                               # y of the middle of the eight nozzles
FACE = v["nozzles from the face"]
BODY_DEEP = v["pipette body"][1]


def pipette(model, high, bottom, seam, radii, plate_screws):
    """One 8-channel GEN2 pipette. All heights are over the end of the nozzles, as in the drawing of the white paper."""
    name, words = model, spec["pipettes"][model]["label"]
    stem, stem_deep = v["pipette stem height"], v["pipette stem depth"]
    shoulder = high - stem
    left = FACE - v["housing thickness"]                            # the housing goes from here to +16
    r_low, r_high = radii

    def stadium(inset, deep, z0, z1, label, colour=PIPETTE, round_r=11.0, edge=1.0):
        lo, hi = left + inset, FACE - inset
        d = deep / 2
        points = [(lo + 3, CENTRE - d), (hi - round_r, CENTRE - d)]
        points += [(hi - round_r + round_r * math.sin(math.radians(t)), CENTRE - d + round_r * (1 - math.cos(math.radians(t)))) for t in range(15, 91, 15)]
        points += [(hi - round_r + round_r * math.cos(math.radians(t)), CENTRE + d - round_r * (1 - math.sin(math.radians(t)))) for t in range(0, 91, 15)]
        points += [(lo + 3, CENTRE + d), (lo, CENTRE + d - 3), (lo, CENTRE - d + 3)]
        return bt.extrude(label, points, z1 - z0, (0, 0, z0), "z", edge, colour)

    upper = stadium(0, BODY_DEEP, seam + 0.5, shoulder, "housing")
    skirt = stadium(0.7, BODY_DEEP - 1.5, bottom, seam, "skirt")
    bt.cut(skirt, stadium(2.6, BODY_DEEP - 6, bottom - 5, bottom + 14, "pocket", round_r=9.5, edge=0), inside=NOZZLE)
    joint = stadium(1.4, BODY_DEEP - 3, seam - 1, seam + 1.5, "joint", "dark_inside")
    for shell, low, high_up in ((upper, seam - 5, shoulder - 6), (joint, seam - 5, seam + 9), (skirt, bottom + 16, seam + 5)):     # room for the plunger
        bt.cut(shell, stadium(3.6, BODY_DEEP - 9, low, high_up, "room", round_r=8, edge=0), inside=NOZZLE)
    neck = bt.box("stem", (31, stem_deep, stem + 4), (-15, CENTRE - stem_deep / 2, shoulder - 4), 2.4, 2, PIPETTE, edges="z")
    front = bt.box("stem front", (25, 1.0, stem - 3), (-12, CENTRE - stem_deep / 2 - 0.5, shoulder + 0.4), 0.4, 1, PLATE)
    cap = bt.box("cap", (31.6, stem_deep, 5), (-15.6, CENTRE - stem_deep / 2, high - 5), 1, 1, NOZZLE)
    pieces = [upper, skirt, joint, neck, front, cap]
    # the aluminium plate on the side of the mount, in two pieces with a step, and its screws
    thick = left + FACE                                             # from the housing to the outer face
    foot, step = v["pipette plate"]["foot"], v["pipette plate"][model]
    low_plate = bt.extrude("plate", [(-FACE, foot + 2.5), (-FACE + 2, foot), (left + 0.4, foot), (left + 0.4, step), (-FACE + 1.4, step), (-FACE, step - 2.5)], 42, (0, CENTRE - 21, 0), "y", 0.8, PLATE)
    high_plate = bt.box("plate", (thick - 1.2, 42, high - step - 12), (-FACE + 1.2, CENTRE - 21, step + 0.4), 0.8, 1, PLATE)
    pieces += [low_plate, high_plate]
    for y, z in plate_screws:
        pieces.append(bt.cylinder("screw hole", 2.3, 0.4, (-FACE + 0.1 + (1.2 if z > step else 0), CENTRE + y, z), "-x", sides=20, material=DARK))
        pieces.append(bt.cylinder("screw hole", 1.4, 0.2, (-FACE - 0.25 + (1.2 if z > step else 0), CENTRE + y, z), "-x", sides=6, material="dark_inside"))
    lw, lh, under = v["pipette label"]
    label_z = shoulder - under
    pieces.append(bt.panel("label", lw, lh, (FACE, CENTRE, label_z), "x", thick=0.3, corner=1.2, material=PIPETTE2))
    number, generation = words.split()
    for at, normal, scale in (((FACE + 0.3, CENTRE, label_z), "x", 1.0), ((left - 0.02, CENTRE, bottom + 3.4), "-x", 0.72)):
        side_sign = 1 if normal == "x" else -1
        for word, tall, side in ((number, 5.0, -1), (generation, 3.6, 1)):
            print_ = bt.text(word, tall * scale, (0, 0, 0), "z", up="y", align="right" if side < 0 else "left", material=PRINT, bold=0.12, detail=2, font="Inter.woff2")
            bt.scale(print_, (0.92, 1, 1))                           # the real letters are narrow
            bt.move(print_, (side * 0.7, 0 if side < 0 else -0.7 * scale, 0))
            pieces.append(bt.on_surface(print_, at, normal))
    nozzles = []
    for i in range(8):
        y = -i * PITCH
        nozzles.append(bt.revolve("nozzle", [(0, 0), (r_low - 0.3, 0), (r_low, 0.4), (r_low + 0.12, 2.4), (r_low - 0.25, 2.7), (r_low - 0.25, 3.4), (r_low + 0.15, 3.7),
                                             (r_high, bottom - 2.2), (r_high + 0.5, bottom - 2), (r_high + 0.5, bottom + 15), (0, bottom + 15)], (0, y, 0), sides=14, material=NOZZLE))
    pieces.append(bt.join("nozzles", nozzles))
    export(name, pieces)
    # ejector: the plate around the nozzles in the lower opening of the housing. It pushes the tips off.
    ejector = stadium(3.3, BODY_DEEP - 7.4, bottom + 0.6, bottom + 4.6, "ejector", PIPETTE2, 8.8, 0.5)
    bt.cut(ejector, bt.join("holes", [bt.cylinder("hole", r_high + 0.9, 20, (0, -i * PITCH, bottom - 5), sides=20) for i in range(8)]), inside=NOZZLE)
    export(name + "_ejector", [ejector, *[bt.cylinder("rod", 1.5, 9.0, (9.5, CENTRE + y, bottom + 4.2), sides=12, material=STEEL) for y in (-32, 32)]])
    # plunger: the bar with eight pistons that the motor in the stem moves. Hidden in the housing.
    pistons = [bt.cylinder("piston", 0.5 if r_high < 2.5 else 1.6, 14, (0, -i * PITCH, bottom + 46), sides=10, material=STEEL) for i in range(8)]
    export(name + "_plunger", [bt.box("bar", (13, 70, 6), (-4.2, CENTRE - 35, bottom + 58), 1, 1, PLATE), bt.cylinder("spindle", 3, 60, (0, CENTRE, bottom + 63), sides=16, material=STEEL), *pistons])


pipette("p20_multi_gen2", v["P20 height"], *v["P20 housing bottom and seam"], v["P20 nozzle radii"], [(-12, 29), (0, 29), (12, 29), (-12, 59.5), (12, 59.5)])
pipette("p300_multi_gen2", v["P300 height"], *v["P300 housing bottom and seam"], v["P300 nozzle radii"], [(-12, 29), (0, 29), (12, 29), (-12, 59.5), (12, 59.5)])

boxes.update({name + ".glb": [[round(c, 2) for c in corner] for corner in bt.bounds(thing)] for name, thing in done.items()})
if "--boxes" in bt.arguments():
    pathlib.Path(bt.arguments()[bt.arguments().index("--boxes") + 1]).write_text(json.dumps(boxes, indent=1), encoding="utf-8")


# ------------------------------------------------------------------------------- check: does anything cut through anything?
def check():
    """Move every part in small steps through its whole way and look for faces that cut each other."""
    from mathutils import Matrix, Vector
    from mathutils.bvhtree import BVHTree

    def tree(thing, matrix=None):
        points = [matrix @ v.co for v in thing.data.vertices] if matrix else [v.co for v in thing.data.vertices]
        faces = [tuple(p.vertices) for p in thing.data.polygons]
        made = BVHTree.FromPolygons(points, faces)
        middles[id(made)] = made, [sum((points[i] for i in face), Vector()) / len(face) for face in faces]
        return made

    def shifted(name, x=0.0, y=0.0, z=0.0, first=None):
        shift = Matrix.Translation(Vector((x, y, z)))
        return tree(done[name], shift @ first if first else shift)

    pairs, found, middles = 0, {}, {}

    def compare(one, two, words):
        nonlocal pairs
        pairs += 1
        hits = one.overlap(two)
        if hits:
            key = words[0]
            spots = [middles[id(one)][1][a] for a, _ in hits]
            box = [[round(edge(p[k] for p in spots)) for k in range(3)] for edge in (min, max)]
            found.setdefault(key, []).append((words[1], len(hits), box))

    fixed = tree(done["body"])
    travel_x, travel_y = (MOVES[p]["to"] - MOVES[p]["from"] for p in ("carriage", "beam"))
    travel_z = MOVES["mount_left"]["to"]
    back = {"left": (LEFT, ROW + 3.5 * PITCH), "right": (RIGHT, ROW + 3.5 * PITCH)}
    turned = Matrix.Translation(Vector((0, 2 * CENTRE, 0))) @ Matrix.Rotation(math.pi, 4, "Z")
    kinds = {"left": "p20_multi_gen2", "right": "p300_multi_gen2"}

    def hanging(mount, dx, dy, up, what=""):
        kind = kinds[mount]
        x, y = back[mount]
        return shifted(kind + what, x + dx, y + dy, DECK + spec["pipettes"][kind]["lowest"] + up, turned if mount == "right" else None)

    # the whole gantry inside the frame: along the edges of its field and across it
    for i in range(25):
        dy = -travel_y * i / 24
        beam_now, cable_now = shifted("beam", y=dy), shifted("cable", y=dy / 2)
        compare(beam_now, fixed, ("beam and body", i))
        compare(cable_now, fixed, ("cable and body", i))
        compare(shifted("cable_middle", y=dy * v["middle piece of the cable"]), fixed, ("middle of the cable and body", i))
        for j in range(0, 13, 1 if i in (0, 24) else 4):
            dx = -travel_x * j / 12
            cover_now = shifted("carriage", dx, dy)
            compare(cover_now, fixed, ("carriage and body", (i, j)))
            compare(cover_now, beam_now, ("carriage and beam", (i, j)))
            compare(cover_now, cable_now, ("carriage and cable", (i, j)))
            for up in (0, travel_z):
                for mount in ("left", "right"):
                    compare(hanging(mount, dx, dy, up), fixed, (f"{mount} pipette and body", (i, j, up)))
                    compare(shifted(f"mount_{mount}", dx, dy, up - travel_z), fixed, (f"{mount} mount and body", (i, j, up)))
    # up and down in the carriage
    cover_now, beam_now = tree(done["carriage"]), tree(done["beam"])
    others = {mount: (shifted(f"mount_{mount}"), hanging(mount, 0, 0, travel_z)) for mount in back}
    for i in range(41):
        up = travel_z * i / 40
        for mount, other in (("left", "right"), ("right", "left")):
            slide, tool = shifted(f"mount_{mount}", z=up - travel_z), hanging(mount, 0, 0, up)
            for words, thing in (("carriage", cover_now), ("beam", beam_now), (f"{other} mount", others[other][0]), (f"{other} pipette", others[other][1])):
                compare(slide, thing, (f"{mount} mount and {words}", i))
                compare(tool, thing, (f"{mount} pipette and {words}", i))
            compare(slide, tool, (f"{mount} mount and its pipette", i))
    # inside the pipettes
    for kind in spec["pipettes"]:
        for what in ("ejector", "plunger"):
            for i in range(21):
                compare(shifted(f"{kind}_{what}", z=-v[f"{what} travel"] * i / 20), tree(done[kind]), (f"{kind} and its {what}", i))
    # the door
    pivot = Vector(MOVES["door"]["pivot"])
    for i in range(61):
        swing = Matrix.Translation(pivot) @ Matrix.Rotation(math.radians(-3 * i), 4, "X") @ Matrix.Translation(-pivot)
        compare(tree(done["door"], swing), fixed, ("door and body", 3 * i))
    print(f"CHECK {pairs} pairs of parts")
    for words, places in found.items():
        print(f"CUT {words}: {len(places)} places, first {places[0]}, last {places[-1]}")
    if not found:
        print("CHECK nothing cuts anything")


def pictures():
    """Previews of our own model: closed at home, at work with the door open, the pipettes, from behind."""
    tree.nodes.remove(node)                                         # the empty stand-in for the grain would make the metal black here
    folder = HERE / "preview"
    folder.mkdir(exist_ok=True)

    def scene(x, y, left_up, right_up, door):
        """The parts at a place. x, y = back nozzle of the left pipette in the machine; up = way of the mounts."""
        dx, dy = x - LEFT, y - ROW - 3.5 * PITCH
        shown = [bt.copy(done["body"]), bt.copy(done["button_light"]), bt.copy(done["lights"])]
        shown.append(bt.turn(bt.copy(done["door"]), -door, "x", MOVES["door"]["pivot"]))
        shown += [bt.copy(done["beam"], by=(0, dy, 0)), bt.copy(done["cable"], by=(0, dy / 2, 0)), bt.copy(done["cable_middle"], by=(0, dy * v["middle piece of the cable"], 0)), bt.copy(done["carriage"], by=(dx, dy, 0))]
        tools = []
        for mount, kind, up, at_x in (("left", "p20_multi_gen2", left_up, LEFT), ("right", "p300_multi_gen2", right_up, RIGHT)):
            shown.append(bt.copy(done[f"mount_{mount}"], by=(dx, dy, up - MOVES["mount_left"]["to"])))
            for what in ("", "_ejector", "_plunger"):
                thing = bt.copy(done[kind + what])
                if mount == "right":
                    bt.turn(thing, 180, "z", (0, CENTRE, 0))
                tools.append(bt.move(thing, (at_x + dx, y, DECK + spec["pipettes"][kind]["lowest"] + up)))
        return shown + tools, tools

    top = MOVES["mount_left"]["to"]
    for name, place, view, near in (("closed", (LEFT, ROW + 3.5 * PITCH, top, top, 0), (-24, 14), False),
                                    ("working", (280, 330, 30, top, 180), (24, 12), False),
                                    ("pipettes", (280, 330, 10, top, 180), (-52, 6), True),
                                    ("back", (280, 330, top, top, 0), (152, 20), False)):
        shown, tools = scene(*place)
        bt.render(folder / f"{name}.png", view, things=shown[7:] if near else shown, around=tools if near else None, width=1000, height=860, margin=1.02)
        bt.delete(*shown)


if "--render" in bt.arguments():
    pictures()
if "--check" in bt.arguments():
    check()
bt.measure(HERE)
print("BUILD DONE", sum(bt.triangles(t) for t in done.values()), "triangles")
