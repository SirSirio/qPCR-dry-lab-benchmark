"""Building blocks for the build.py of every machine. Runs only inside Blender 5.2.

Everything is in MILLIMETRES, in the frame of the machine: origin at its left, front, bottom corner, X to the
right, Y to the back, Z up. One Blender unit is one millimetre. Only `export` turns millimetres into metres.

Start of a build.py (Blender does not look in the script's own folder by itself):

    import pathlib, sys
    HERE = pathlib.Path(__file__).resolve().parent
    sys.path.insert(0, str(HERE.parent / "common"))
    import blender_tools as bt

    bt.start()
    door = bt.box("door", (300, 12, 200), at=(50, -12, 100), radius=4, material="white_steel")
    bt.export("door", [door], HERE / "door.glb", origin=(50, -12, 100))
"""

import hashlib
import json
import math
import pathlib
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

MM = 0.001                  # metres in a millimetre
SHARP = math.radians(32)    # an edge with a larger angle stays a visible edge
AXES = {"x": Vector((1, 0, 0)), "y": Vector((0, 1, 0)), "z": Vector((0, 0, 1)),
        "-x": Vector((-1, 0, 0)), "-y": Vector((0, -1, 0)), "-z": Vector((0, 0, -1))}

# ---------------------------------------------------------------------------------------------------------------
# Materials. Colours are linear, as a GLB stores them. The values follow PyLabRobot's STARlet: its white is 0.8, never
# 1.0, because the viewer adds a lot of light; its paint has metallic 0 and roughness 0.36 to 0.75; its glass has
# opacity 0.18. (name: (red, green, blue), metallic, roughness, opacity, glow)
# ---------------------------------------------------------------------------------------------------------------
PALETTE = {
    "white_steel":     ((0.80, 0.80, 0.80), 0.0, 0.45, 1.0, 0.0),
    "white_plastic":   ((0.76, 0.76, 0.75), 0.0, 0.60, 1.0, 0.0),
    "light_grey":      ((0.605, 0.605, 0.605), 0.0, 0.70, 1.0, 0.0),
    "mid_grey":        ((0.27, 0.28, 0.29), 0.0, 0.60, 1.0, 0.0),
    "dark_grey":       ((0.075, 0.078, 0.082), 0.0, 0.60, 1.0, 0.0),
    "black_plastic":   ((0.012, 0.012, 0.013), 0.0, 0.50, 1.0, 0.0),
    "dark_inside":     ((0.004, 0.004, 0.004), 0.0, 0.90, 1.0, 0.0),
    "rubber":          ((0.015, 0.015, 0.015), 0.0, 0.95, 1.0, 0.0),
    "glass":           ((0.82, 0.85, 0.88), 0.0, 0.12, 0.18, 0.0),
    "smoked_glass":    ((0.03, 0.032, 0.035), 0.0, 0.12, 0.55, 0.0),
    "screen":          ((0.006, 0.008, 0.012), 0.0, 0.15, 1.0, 0.0),
    "brushed_steel":   ((0.52, 0.53, 0.54), 1.0, 0.38, 1.0, 0.0),
    "aluminium":       ((0.70, 0.71, 0.72), 1.0, 0.45, 1.0, 0.0),
    "dark_metal":      ((0.12, 0.12, 0.125), 1.0, 0.45, 1.0, 0.0),
    "brass":           ((0.62, 0.45, 0.17), 1.0, 0.35, 1.0, 0.0),
    "blue_paint":      ((0.012, 0.045, 0.16), 0.0, 0.45, 1.0, 0.0),
    "red_plastic":     ((0.55, 0.012, 0.012), 0.0, 0.45, 1.0, 0.0),
    "yellow_plastic":  ((0.75, 0.48, 0.02), 0.0, 0.50, 1.0, 0.0),
    "print_black":     ((0.010, 0.010, 0.010), 0.0, 0.80, 1.0, 0.0),
    "print_white":     ((0.80, 0.80, 0.80), 0.0, 0.80, 1.0, 0.0),
    "lamp_off":        ((0.30, 0.31, 0.32), 0.0, 0.30, 1.0, 0.0),
    "lamp_white":      ((0.80, 0.80, 0.78), 0.0, 0.30, 1.0, 0.9),
    "lamp_green":      ((0.02, 0.62, 0.08), 0.0, 0.30, 1.0, 0.9),
    "lamp_blue":       ((0.02, 0.16, 0.80), 0.0, 0.30, 1.0, 0.9),
    "lamp_orange":     ((0.80, 0.24, 0.01), 0.0, 0.30, 1.0, 0.9),
    "lamp_red":        ((0.75, 0.015, 0.01), 0.0, 0.30, 1.0, 0.9),
}


SHINE = {}      # material -> 0 to 1: the small mirror effect that even plastic and paint have. Not listed = 1, the normal one


def shade(things, keep=0.3):
    """Colours for what lies INSIDE a housing: darker, matt, hardly metallic. Call it on the finished pieces, before `export`.

    PyLabRobot's viewer knows no shadow: its light shines through every wall, so steel in a black chamber looks white there.
    `keep` = how much of the colour stays, 0.3 for a deep chamber, 0.6 just behind an open door. Judge it in the viewer.
    """
    for thing in things if isinstance(things, (list, tuple)) else [things]:
        for slot, old in enumerate(thing.data.materials):
            name = f"{old.name}_inside{round(keep * 100)}"
            if name not in PALETTE:
                colour, metallic, roughness, opacity, glow = PALETTE[old.name]
                paint(name, [c * keep for c in colour], metallic * 0.25, max(roughness, 0.7), opacity, glow)
                SHINE[name] = 0.0
            thing.data.materials[slot] = material(name)
    return things


def paint(name, colour, metallic=0.0, roughness=0.5, opacity=1.0, glow=0.0, shine=1.0):
    """Add a colour of your own to the palette, for example a maker's blue read from a photo. Linear RGB, 0 to 0.8.

    `shine` below 1 for dark paint: in PyLabRobot's viewer the full mirror effect lies on dark blue and black like milk.
    """
    SHINE[name] = shine
    PALETTE[name] = (tuple(colour), metallic, roughness, opacity, glow)
    return name


def from_hex(code):
    """'#1b3a6b', as a colour picker shows it on a photo, as the linear RGB that `paint` needs."""
    code = code.lstrip("#")
    values = [int(code[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in values)


def material(name):
    """The Blender material with this palette name. Made once, then shared."""
    found = bpy.data.materials.get(name)
    if found:
        return found
    colour, metallic, roughness, opacity, glow = PALETTE[name]
    made = bpy.data.materials.new(name)
    if not made.node_tree:
        made.use_nodes = True
    made.use_backface_culling = False
    shader = next(n for n in made.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (*colour, 1)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Alpha"].default_value = opacity
    shader.inputs["Specular IOR Level"].default_value = 0.5 * SHINE.get(name, 1.0)
    if glow:
        shader.inputs["Emission Color"].default_value = (*(c * glow for c in colour), 1)
        shader.inputs["Emission Strength"].default_value = 1.0
    if opacity < 1:
        made.surface_render_method = "BLENDED"
    return made


def set_material(thing, name):
    """Give the whole object one material."""
    thing.data.materials.clear()
    thing.data.materials.append(material(name))
    for face in thing.data.polygons:
        face.material_index = 0
    return thing


# ---------------------------------------------------------------------------------------------------------------
# Scene and basic work with objects
# ---------------------------------------------------------------------------------------------------------------
def start():
    """An empty scene. Call it first."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "NONE"


def arguments():
    """What stands after `--` on the command line."""
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def load_spec(folder):
    """spec.json of the machine, plus "values": what -> value of every feature, so that build.py needs no numbers."""
    spec = json.loads((pathlib.Path(folder) / "spec.json").read_text(encoding="utf-8"))
    spec["values"] = {f["what"]: f["value"] for f in spec["features"]}
    return spec


def _object(name, mesh_maker, material_name):
    mesh = bpy.data.meshes.new(name)
    made = bmesh.new()
    mesh_maker(made)
    bmesh.ops.recalc_face_normals(made, faces=made.faces)
    made.to_mesh(mesh)
    made.free()
    thing = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(thing)
    return set_material(thing, material_name)


def _apply(thing, kind, **settings):
    """Add a modifier and make its result the real mesh."""
    modifier = thing.modifiers.new(kind, kind)
    for key, value in settings.items():
        setattr(modifier, key, value)
    graph = bpy.context.evaluated_depsgraph_get()      # without it `new_from_object` gives back nothing
    mesh = bpy.data.meshes.new_from_object(thing.evaluated_get(graph), preserve_all_data_layers=True, depsgraph=graph)
    thing.modifiers.clear()
    old, thing.data = thing.data, mesh
    bpy.data.meshes.remove(old)
    return thing


def _transform(thing, matrix):
    thing.data.transform(matrix)
    if matrix.determinant() < 0:
        thing.data.flip_normals()
    thing.data.update()
    return thing


def _direction(value):
    return AXES[value].copy() if isinstance(value, str) else Vector(value).normalized()


def _facing(normal, up="z"):
    """Turns a thing drawn on the XY plane (seen from +Z, its top at +Y) so that it looks along `normal`."""
    out, high = _direction(normal), _direction(up)
    if abs(out.dot(high)) > 0.99:
        high = Vector((0, 1, 0)) if abs(out.z) > 0.5 else Vector((0, 0, 1))
    right = high.cross(out).normalized()
    return Matrix((right, out.cross(right), out)).transposed().to_4x4()


def move(thing, by):
    """Shift by (x, y, z) mm."""
    return _transform(thing, Matrix.Translation(Vector(by)))


def turn(thing, degrees, axis="z", pivot=(0, 0, 0)):
    """Turn about an axis through `pivot`, counter-clockwise when the axis points at you."""
    there = Matrix.Translation(Vector(pivot))
    return _transform(thing, there @ Matrix.Rotation(math.radians(degrees), 4, _direction(axis)) @ there.inverted())


def scale(thing, by, pivot=(0, 0, 0)):
    """Stretch by a factor, or by (x, y, z) factors, about `pivot`."""
    factors = (by, by, by) if isinstance(by, (int, float)) else by
    there = Matrix.Translation(Vector(pivot))
    return _transform(thing, there @ Matrix.Diagonal((*factors, 1)) @ there.inverted())


def mirror(thing, axis="x", at=0.0, name=None):
    """A mirrored copy; the plane stands at `at` mm on the axis. The first thing stays."""
    index = "xyz".index(axis)
    pivot = [0, 0, 0]
    pivot[index] = at
    factors = [1, 1, 1]
    factors[index] = -1
    return scale(copy(thing, name), factors, pivot)


def copy(thing, name=None, by=(0, 0, 0)):
    """A second one, shifted by `by`."""
    twin = thing.copy()
    twin.data = thing.data.copy()
    twin.name = name or thing.name
    bpy.context.scene.collection.objects.link(twin)
    return move(twin, by)


def delete(*things):
    for thing in things:
        bpy.data.objects.remove(thing, do_unlink=True)


def bounds(*things):
    """((min x, y, z), (max x, y, z)) in mm."""
    points = [v.co for t in things for v in t.data.vertices]
    return (tuple(min(p[i] for p in points) for i in range(3)), tuple(max(p[i] for p in points) for i in range(3)))


# ---------------------------------------------------------------------------------------------------------------
# Shapes. `at` is the left, front, bottom corner of a box, and the middle of the first end of a round thing.
# ---------------------------------------------------------------------------------------------------------------
def box(name, size, at=(0, 0, 0), radius=0.0, segments=2, material="white_steel", edges="all"):
    """A box. `radius` rounds its edges: "all", or only those that run along "x", "y" or "z", or those of the "top"."""
    def make(b):
        bmesh.ops.create_cube(b, size=1)
        for v in b.verts:
            v.co = Vector(at) + Vector(((v.co.x + 0.5) * size[0], (v.co.y + 0.5) * size[1], (v.co.z + 0.5) * size[2]))
        if radius <= 0:
            return
        if edges == "all":
            chosen = list(b.edges)
        elif edges == "top":
            high = at[2] + size[2]
            chosen = [e for e in b.edges if all(abs(v.co.z - high) < 1e-6 for v in e.verts)]
        else:
            along = AXES[edges]
            chosen = [e for e in b.edges if abs((e.verts[1].co - e.verts[0].co).normalized().dot(along)) > 0.99]
        _bevel(b, chosen, min(radius, min(size) / 2 - 1e-3) if edges == "all" else radius, segments)
    return _object(name, make, material)


def _bevel(b, edges, radius, segments):
    bmesh.ops.bevel(b, geom=edges, offset=radius, segments=segments, profile=0.5, affect="EDGES", clamp_overlap=True)


def plate(name, size, at=(0, 0, 0), corner=10.0, edge=1.0, axis="z", segments=6, material="white_steel"):
    """A flat piece: large round corners (`corner`) in its plane and a small softened rim (`edge`).

    `axis` is the direction of its thickness. A front panel has axis="y".
    """
    index = "xyz".index(axis)
    wide, high = [i for i in range(3) if i != index]
    r = max(0.0, min(corner, size[wide] / 2 - 1e-3, size[high] / 2 - 1e-3))
    outline = []
    for cx, cy, first in ((size[wide] - r, size[high] - r, 0), (r, size[high] - r, 90), (r, r, 180),
                          (size[wide] - r, r, 270)):
        for step in range(segments + 1 if r else 1):
            angle = math.radians(first + (90 * step / segments if r else 45))
            outline.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
    return extrude(name, outline, size[index], at, axis, edge, material)


def extrude(name, outline, height, at=(0, 0, 0), axis="z", edge=0.0, material="white_steel"):
    """A flat outline pulled along an axis. The outline is [(a, b), ...] in the two other axes, in the order x, y, z.

    axis "z": points are (x, y). axis "y": points are (x, z). axis "x": points are (y, z).
    """
    index = "xyz".index(axis)
    wide, high = [i for i in range(3) if i != index]

    def make(b):
        rings = []
        for level in (0, height):
            ring = []
            for a, c in outline:
                p = [0, 0, 0]
                p[wide], p[high], p[index] = at[wide] + a, at[high] + c, at[index] + level
                ring.append(b.verts.new(p))
            rings.append(ring)
        b.faces.new(rings[0])
        b.faces.new(rings[1])
        count = len(outline)
        for i in range(count):
            b.faces.new((rings[0][i], rings[0][(i + 1) % count], rings[1][(i + 1) % count], rings[1][i]))
        if edge > 0:
            b.edges.ensure_lookup_table()
            rim = [e for e in b.edges if abs(e.verts[0].co[index] - e.verts[1].co[index]) < 1e-6]
            _bevel(b, rim, min(edge, height / 2 - 1e-3), 1)
    return _object(name, make, material)


def revolve(name, profile, at=(0, 0, 0), axis="z", sides=64, start=0.0, end=360.0, material="white_steel"):
    """A closed profile [(radius, height), ...] turned about an axis. `start` and `end` in degrees make a part of a ring.

    Degrees count from +X towards +Y (for axis "z"). The front of a machine is at -90.
    """
    full = abs(end - start) >= 360 - 1e-6
    count = sides if full else max(2, round(sides * (end - start) / 360)) + 1

    def make(b):
        rings = []
        for i in range(count):
            angle = math.radians(start + (end - start) * i / (count if full else count - 1))
            on_axis = {}
            ring = []
            for j, (r, h) in enumerate(profile):
                if r < 1e-6 and rings and j in rings[0][1]:
                    ring.append(rings[0][1][j])     # all rings share the point on the axis
                    on_axis[j] = rings[0][1][j]
                    continue
                v = b.verts.new((r * math.cos(angle), r * math.sin(angle), h))
                if r < 1e-6:
                    on_axis[j] = v
                ring.append(v)
            rings.append((ring, on_axis))
        steps = len(profile)
        for i in range(count if full else count - 1):
            one, two = rings[i][0], rings[(i + 1) % count][0]
            for j in range(steps):
                corners = []
                for v in (one[j], two[j], two[(j + 1) % steps], one[(j + 1) % steps]):
                    if v not in corners:
                        corners.append(v)
                if len(corners) > 2:
                    b.faces.new(corners)
        if not full:
            b.faces.new(rings[0][0])
            b.faces.new(rings[-1][0])
    thing = _object(name, make, material)
    return _transform(thing, Matrix.Translation(Vector(at)) @ (Matrix() if axis == "z" else _facing(axis)))


def cylinder(name, radius, height, at=(0, 0, 0), axis="z", edge=0.0, sides=48, top_radius=None, material="white_steel"):
    """A round rod or disc from `at` along the axis ("x", "-y", ...). `edge` softens both rims."""
    top = radius if top_radius is None else top_radius
    e = min(edge, height / 2 - 1e-3, radius, top) if edge > 0 else 0
    low = [(radius - e, 0), (radius, e)] if e else [(radius, 0)]
    high = [(top, height - e), (top - e, height)] if e else [(top, height)]
    return revolve(name, [(0, 0), *low, *high, (0, height)], at, axis, sides, material=material)


def tube(name, outer, inner, height, at=(0, 0, 0), axis="z", edge=0.0, sides=64, start=0.0, end=360.0,
         material="white_steel"):
    """A pipe, a ring, or with `start` and `end` a curved plate."""
    e = min(edge, height / 2 - 1e-3, (outer - inner) / 2 - 1e-3) if edge > 0 else 0
    if e:
        profile = [(inner + e, 0), (outer - e, 0), (outer, e), (outer, height - e), (outer - e, height),
                   (inner + e, height), (inner, height - e), (inner, e)]
    else:
        profile = [(inner, 0), (outer, 0), (outer, height), (inner, height)]
    return revolve(name, profile, at, axis, sides, start, end, material)


def pipe(name, points, radius, sides=12, bend=0.0, material="black_plastic"):
    """A cable, hose or bent handle through the points. `bend` rounds the corners."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = max(0, sides // 4 - 1)
    curve.use_fill_caps = True
    path = [Vector(p) for p in points]
    if bend > 0:
        smooth = [path[0]]
        for before, here, after in zip(path, path[1:], path[2:]):
            one, two = (before - here), (after - here)
            reach = min(bend, one.length / 2, two.length / 2)
            a, c = here + one.normalized() * reach, here + two.normalized() * reach
            smooth += [a.lerp(here, t).lerp(here.lerp(c, t), t) for t in (0, 0.2, 0.4, 0.6, 0.8, 1)]
        path = [*smooth, path[-1]]
    line = curve.splines.new("POLY")
    line.points.add(len(path) - 1)
    for point, p in zip(line.points, path):
        point.co = (*p, 1)
    return _from_curve(name, curve, material)


def _from_curve(name, curve, material_name, matrix=None):
    helper = bpy.data.objects.new(name, curve)
    bpy.context.scene.collection.objects.link(helper)
    mesh = bpy.data.meshes.new_from_object(helper.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(helper, do_unlink=True)
    thing = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(thing)
    if matrix:
        thing.data.transform(matrix)
    return set_material(thing, material_name)


# ---------------------------------------------------------------------------------------------------------------
# Cutting and joining
# ---------------------------------------------------------------------------------------------------------------
def cut(thing, *cutters, inside=None, keep=False):
    """Take the cutters out of the thing. `inside` = material name for the new walls. The cutters are deleted.

    Let a cutter stick out of the surface a little; two walls on exactly the same plane give holes.
    """
    return _boolean(thing, cutters, "DIFFERENCE", inside, keep)


def fuse(thing, *others, keep=False):
    """Melt others into the thing: one closed shell without hidden walls."""
    return _boolean(thing, others, "UNION", None, keep)


def common(thing, *others, keep=False):
    """Keep only what lies inside the others too."""
    return _boolean(thing, others, "INTERSECT", None, keep)


def _boolean(thing, others, operation, inside, keep):
    for other in others:
        if inside:
            set_material(other, inside)
        _apply(thing, "BOOLEAN", operation=operation, object=other, solver="EXACT", material_mode="TRANSFER")
        if not thing.data.polygons:
            raise ValueError(f"nothing left of {thing.name!r} after {operation} with {other.name!r}")
        if not keep:
            delete(other)
    return thing


def soften(thing, radius=1.0, segments=1, angle=40):
    """Bevel every sharp edge of a finished shape, for example after `cut`."""
    return _apply(thing, "BEVEL", width=radius, segments=segments, limit_method="ANGLE",
                  angle_limit=math.radians(angle), use_clamp_overlap=True)


def join(name, things):
    """Put things into one object without melting them. Materials stay."""
    things = list(things)
    slots, vertices, faces, indices = [], [], [], []
    for thing in things:
        first = len(vertices)
        vertices += [tuple(v.co) for v in thing.data.vertices]
        names = [m.name for m in thing.data.materials if m]
        for n in names:
            if n not in slots:
                slots.append(n)
        for face in thing.data.polygons:
            faces.append([first + i for i in face.vertices])
            indices.append(slots.index(names[min(face.material_index, len(names) - 1)]))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    for n in slots:
        mesh.materials.append(material(n))
    mesh.polygons.foreach_set("material_index", indices)
    mesh.update()
    delete(*things)
    whole = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(whole)
    return whole


# ---------------------------------------------------------------------------------------------------------------
# Details of a machine. `at` is a point on the surface, `normal` the direction in which the surface looks.
# ---------------------------------------------------------------------------------------------------------------
def on_surface(thing, at, normal="-y", up="z"):
    """Put a thing drawn around the origin on the XY plane, growing to +Z, onto a surface."""
    return _transform(thing, Matrix.Translation(Vector(at)) @ _facing(normal, up))


def panel(name, width, height, at, normal="-y", up="z", thick=1.0, corner=2.0, edge=0.3, sink=0.2,
          material="screen"):
    """A flat piece on a surface: a screen, a label, a button, a cover. `at` is its middle. It sinks in by `sink` mm."""
    flat = plate(name, (width, height, thick + sink), (-width / 2, -height / 2, -sink), corner, edge, "z", 4, material)
    return on_surface(flat, at, normal, up)


def seam(thing, start, end, normal="-y", width=0.8, depth=1.5, inside="dark_inside"):
    """A straight gap between two panels, cut into the surface of `thing` from one point to another."""
    a, c = Vector(start), Vector(end)
    along = c - a
    groove = box("seam", (width, along.length, 2 * depth), (-width / 2, -along.length / 2, -depth))
    return cut(thing, on_surface(groove, (a + c) / 2, normal, tuple(along.normalized())), inside=inside)


def seam_frame(thing, width, height, at, normal="-y", up="z", corner=0.0, gap=0.8, depth=1.5, inside="dark_inside"):
    """A gap that runs around a door or a cover. `at` is the middle, width x height the piece inside the gap."""
    frame = plate("frame", (width + 2 * gap, height + 2 * gap, 2 * depth),
                  (-width / 2 - gap, -height / 2 - gap, -depth), corner + gap if corner else 0, 0)
    middle = plate("middle", (width, height, 4 * depth), (-width / 2, -height / 2, -2 * depth), corner, 0)
    return cut(thing, on_surface(cut(frame, middle), at, normal, up), inside=inside)


def vents(thing, width, height, count, at, normal="-y", up="z", slot=2.5, depth=3.0, inside="dark_inside"):
    """`count` level slots, spread over width x height around `at`, cut into the surface."""
    step = (height - slot) / (count - 1) if count > 1 else 0
    slots = [plate("slot", (width, slot, 2 * depth), (-width / 2, -height / 2 + i * step, -depth), slot / 2, 0, "z", 2)
             for i in range(count)]
    return cut(thing, on_surface(join("slots", slots), at, normal, up), inside=inside)


def holes(thing, columns, rows, pitch, radius, at, normal="-y", up="z", depth=3.0, sides=10, inside="dark_inside"):
    """A field of round holes around `at`, cut into the surface: a loudspeaker or a perforated sheet."""
    dots = [cylinder("dot", radius, 2 * depth, ((c - (columns - 1) / 2) * pitch, (r - (rows - 1) / 2) * pitch, -depth),
                     sides=sides) for c in range(columns) for r in range(rows)]
    return cut(thing, on_surface(join("dots", dots), at, normal, up), inside=inside)


def feet(places, radius=15.0, height=10.0, material="rubber"):
    """Round feet from the floor (z = 0) up, one at each (x, y)."""
    return join("feet", [cylinder("foot", radius * 0.92, height, (x, y, 0), edge=1, sides=24, top_radius=radius,
                                  material=material) for x, y in places])


def screw(at, normal="-y", radius=3.0, head=1.6, material="brushed_steel", up="z"):
    """The head of a socket screw on a surface."""
    rim = cylinder("screw", radius, head, edge=radius * 0.15, sides=20, material=material)
    socket = cylinder("socket", radius * 0.5, 0.15, (0, 0, head), sides=6, material="dark_inside")
    return on_surface(join("screw", [rim, socket]), at, normal, up)


def _font(name):
    """None = the built-in font. Otherwise a file that comes with Blender, for example "Inter.woff2"; all of them are free."""
    if name is None:
        return None
    folder = pathlib.Path(bpy.utils.system_resource("DATAFILES")) / "fonts"
    return bpy.data.fonts.get(pathlib.Path(name).stem) or bpy.data.fonts.load(str(folder / name), check_existing=True)


def serif(words):
    """The same words in the serif letters of "NotoSansMath-Regular.woff2": the only serif letters that come with Blender."""
    return "".join(chr(0x1D400 + ord(c) - 65) if "A" <= c <= "Z" else chr(0x1D41A + ord(c) - 97) if "a" <= c <= "z" else c
                   for c in words)


def _capital(font=None):
    """Height of a capital letter at size 1. Measured, because it differs between fonts."""
    if font not in _MEASURED:
        curve = bpy.data.curves.new("H", "FONT")
        curve.body = "H"
        if font:
            curve.font = _font(font)
        letter = _from_curve("H", curve, "print_black")
        low, high = bounds(letter)
        _MEASURED[font] = high[1] - low[1]
        delete(letter)
    return _MEASURED[font]


_MEASURED = {}


def text(words, height, at, normal="-y", up="z", thick=0.3, align="centre", material="print_black", bold=0.0,
         spacing=1.0, detail=2, font=None):
    """Print on a surface, as geometry, in Blender's own free font or another one that comes with it (see `_font`, `serif`). `height` = height of a capital letter in mm.

    align: "left", "centre" or "right" of `at`; `at` is at half the height of the capitals. `bold` thickens the strokes (mm).
    """
    curve = bpy.data.curves.new("text", "FONT")
    curve.body = words
    curve.size = height / _capital(font)
    if font:
        curve.font = _font(font)
    curve.align_x = {"left": "LEFT", "centre": "CENTER", "right": "RIGHT"}[align]
    curve.space_character = spacing
    curve.resolution_u = detail
    curve.extrude = thick / 2
    curve.offset = bold / 2
    letters = _from_curve("text", curve, material, Matrix.Translation((0, -height / 2, thick / 2 - 0.05)))
    return on_surface(letters, at, normal, up)


def wrap(thing, radius, centre=(0, 0)):
    """Bend something drawn flat on the front (its face at y = centre - radius) around a round machine with a vertical axis.

    Widths stay true along the curve: 10 mm of print stay 10 mm. Good for text and labels on a cylinder.
    """
    for vertex in thing.data.vertices:
        x, y, z = vertex.co
        angle, r = (x - centre[0]) / radius, centre[1] - y
        vertex.co = (centre[0] + r * math.sin(angle), centre[1] - r * math.cos(angle), z)
    thing.data.update()
    return thing


# ---------------------------------------------------------------------------------------------------------------
# Finish, export
# ---------------------------------------------------------------------------------------------------------------
def finish(thing, sharp=SHARP):
    """Clean shading: round things look round, flat faces look flat, and edges stay edges."""
    b = bmesh.new()
    b.from_mesh(thing.data)
    bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(b, edges=b.edges, dist=1e-4)
    for face in b.faces:
        face.smooth = True
    for edge in b.edges:
        edge.smooth = len(edge.link_faces) == 2 and edge.calc_face_angle(0) < sharp \
            and edge.link_faces[0].material_index == edge.link_faces[1].material_index
    b.to_mesh(thing.data)
    b.free()
    return _apply(thing, "WEIGHTED_NORMAL", keep_sharp=True, weight=100, mode="FACE_AREA")


def triangles(*things):
    return sum(len(face.vertices) - 2 for thing in things for face in thing.data.polygons)


def export(name, things, path, origin=(0, 0, 0)):
    """Write one GLB: one node called `name`, joined by material, in metres, Z up.

    `origin` is the place (mm, machine frame) that becomes 0, 0, 0 of the file: the "at" of the part in spec.json.
    The things stay in the scene, so that `render` can show them. Returns the joined copy, for `render` or `overlaps`.
    """
    whole = finish(join(name, [copy(t) for t in things]))
    out = whole.copy()
    out.data = whole.data.copy()
    whole.name = f"{name}_drawn"
    out.name = out.data.name = name
    bpy.context.scene.collection.objects.link(out)
    out.data.transform(Matrix.Scale(MM, 4) @ Matrix.Translation(-Vector(origin)))
    bpy.ops.object.select_all(action="DESELECT")
    out.select_set(True)
    bpy.context.view_layer.objects.active = out
    path = pathlib.Path(path)
    bpy.ops.export_scene.gltf(
        filepath=str(path), export_format="GLB", use_selection=True, export_yup=False, export_animations=False,
        export_texcoords=False, export_materials="EXPORT", export_extras=False,
        export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
        export_draco_position_quantization=14, export_draco_normal_quantization=10)
    low, high = bounds(whole)
    size = [round(h - l, 1) for l, h in zip(low, high)]
    print(f"EXPORT {path.name}: {path.stat().st_size} bytes, {triangles(out)} triangles, size {size}, at "
          f"{[round(v, 1) for v in low]}")
    delete(out)
    for thing in things:
        thing.hide_render = True        # the joined copy is what is drawn
    return whole


def overlaps(one, other):
    """How many pairs of faces of two things cut each other. 0 = they do not touch.

    Check a motion by turning or moving a `copy` step by step. A thing wholly inside another one is not found.
    """
    def tree(thing):
        return BVHTree.FromPolygons([v.co for v in thing.data.vertices], [tuple(p.vertices) for p in thing.data.polygons])
    return len(tree(one).overlap(tree(other)))


def load_glb(path, at=(0, 0, 0)):
    """A finished GLB of ours back in the scene, in mm, its corner at `at`. For checks on what was really written."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    thing = next(o for o in bpy.data.objects if o not in before and o.type == "MESH")
    place = thing.matrix_world.copy()
    thing.matrix_world = Matrix()
    upright = Matrix.Rotation(-math.pi / 2, 4, "X")         # the importer believes that every file has Y up
    return _transform(thing, Matrix.Translation(Vector(at)) @ Matrix.Scale(1 / MM, 4) @ upright @ place)


def measure(folder):
    """Shoot the rays under "probes" in spec.json at the finished GLB files and write what they hit into measured.json.

    Last line of a build.py. `check.py` then compares the numbers of spec.json with the shapes, without Blender.
    """
    folder = pathlib.Path(folder)
    spec = json.loads((folder / "spec.json").read_text(encoding="utf-8"))
    corners = {part["glb"]: part["at"] for part in spec.get("parts", []) if part.get("glb")}
    files, trees, found = {}, {}, []
    for probe in spec.get("probes", []):
        name = probe["glb"]
        if name not in trees:
            files[name] = hashlib.sha256((folder / name).read_bytes()).hexdigest()
            thing = load_glb(folder / name, corners.get(name, (0, 0, 0)))
            trees[name] = BVHTree.FromPolygons([v.co for v in thing.data.vertices], [tuple(p.vertices) for p in thing.data.polygons])
            delete(thing)
        way = _direction(probe["towards"])
        hit = trees[name].ray_cast(Vector(probe["from"]), way)[0]
        found.append({"glb": name, "from": probe["from"], "towards": probe["towards"],
                      "hit": [round(v, 2) for v in hit] if hit else None})
        print(f"PROBE {probe.get('what', '')}: {found[-1]['hit']}")
    (folder / "measured.json").write_text(json.dumps({"note": "Written by blender_tools.measure, do not edit", "files": files,
                                                      "probes": found}, indent=1) + "\n", encoding="utf-8", newline="\n")


# ---------------------------------------------------------------------------------------------------------------
# Preview pictures
# ---------------------------------------------------------------------------------------------------------------
VIEWS = {       # (azimuth, elevation) in degrees: where the camera stands. 0 = in front, 90 = on the right side
    "front": (0, 8), "right": (90, 8), "back": (180, 8), "left": (-90, 8), "top": (0, 89.9),
    "corner": (-35, 25), "corner_right": (35, 25), "corner_back": (145, 25), "corner_high": (-30, 45),
}


KEY, FILL, SKY, WALL = 9.0, 3.6, 0.36, 0.75     # strength of the two lights, of the sky, and of the wall behind the machine


def render(path, view="corner", things=None, width=900, height=720, lens=70.0, engine="BLENDER_EEVEE", samples=32,
           around=None, margin=1.06, limit=290_000):
    """One picture with neutral light. `view` = a name of VIEWS or (azimuth, elevation) in degrees.

    `things` = what is shown (default: everything that `export` returned and all else not hidden); `around` = things or
    points to frame, for a close-up. Smaller `lens` = stronger perspective, as in many product photos (35 to 100).
    engine "BLENDER_EEVEE" takes seconds; "CYCLES" shows glass and shadows better and takes a minute. The PNG is made smaller until it is under `limit` bytes.
    """
    scene = bpy.context.scene
    shown = list(things) if things else [o for o in scene.objects if o.type == "MESH" and not o.hide_render]
    before = {o: o.hide_render for o in scene.objects}
    for o in scene.objects:
        o.hide_render = o not in shown
    frame = list(around) if around else shown
    points = [Vector(p) for p in frame] if not hasattr(frame[0], "data") else \
        [Vector((x, y, z)) for t in frame for low, high in [bounds(t)] for x in (low[0], high[0])
         for y in (low[1], high[1]) for z in (low[2], high[2])]
    low, high = bounds(*shown)
    middle = (Vector(low) + Vector(high)) / 2
    reach = (Vector(high) - Vector(low)).length

    azimuth, elevation = (math.radians(a) for a in (VIEWS[view] if isinstance(view, str) else view))
    towards = Vector((math.sin(azimuth) * math.cos(elevation), -math.cos(azimuth) * math.cos(elevation),
                      math.sin(elevation)))
    camera_data = bpy.data.cameras.new("camera")
    camera_data.lens, camera_data.clip_start, camera_data.clip_end = lens, 1, reach * 50
    camera = bpy.data.objects.new("camera", camera_data)
    scene.collection.objects.link(camera)
    camera.rotation_euler = towards.to_track_quat("Z", "Y").to_euler()
    scene.camera = camera
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = width, height, 100
    bpy.context.view_layer.update()
    centre = sum(points, Vector()) / len(points)
    wide = [centre + (p - centre) * margin for p in points]
    camera.location = camera.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), [c for p in wide for c in p])[0]

    # One strong light from the upper side, a weak one from the other side, a dim sky. A bright sky would lie on every
    # shiny surface like fog: dark blue would turn grey, and white would lose its shape.
    lights = []
    side = Vector((towards.y, -towards.x, 0)).normalized() if abs(towards.z) < 0.99 else Vector((-1, 0, 0))
    level = Vector((towards.x, towards.y, 0)).normalized() if abs(towards.z) < 0.99 else Vector((0, -1, 0))
    for place, power, wideness in ((level * 0.75 + side * 1.0 + Vector((0, 0, 1.5)), KEY, 0.7),
                                   (level * 0.9 - side * 1.2 + Vector((0, 0, 0.5)), FILL, 1.4)):
        data = bpy.data.lights.new("light", "AREA")
        data.size = reach * wideness
        data.energy = power * reach * reach * 4
        light = bpy.data.objects.new("light", data)
        light.location = middle + place.normalized() * reach * 2
        light.rotation_euler = place.to_track_quat("Z", "Y").to_euler()
        scene.collection.objects.link(light)
        lights.append(light)

    world = bpy.data.worlds.new("world")
    if not world.node_tree:
        world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    sky = next(n for n in nodes if n.type == "BACKGROUND")
    sky.inputs["Color"].default_value = (0.86, 0.88, 0.90, 1)
    who = nodes.new("ShaderNodeLightPath")
    strength = nodes.new("ShaderNodeMix")           # the camera sees a light grey wall, the machine only a dim sky
    links.new(who.outputs["Is Camera Ray"], strength.inputs["Factor"])
    strength.inputs["A"].default_value, strength.inputs["B"].default_value = SKY, WALL
    links.new(strength.outputs["Result"], sky.inputs["Strength"])
    scene.world = world
    scene.render.engine = engine
    if engine != "CYCLES":
        scene.eevee.taa_render_samples = samples
        scene.eevee.use_raytracing = True           # soft shade in corners and gaps
    else:
        scene.cycles.samples, scene.cycles.use_denoising, scene.cycles.device = samples, True, "CPU"
        scene.cycles.max_bounces = 6
        r = reach * 30                              # only Cycles can catch a shadow on an unseen floor
        floor_mesh = bpy.data.meshes.new("floor")
        floor_mesh.from_pydata([(middle.x + x, middle.y + y, low[2] - 0.5) for x, y in ((-r, -r), (r, -r), (r, r), (-r, r))],
                               [], [(0, 1, 2, 3)])
        floor = bpy.data.objects.new("floor", floor_mesh)
        floor.is_shadow_catcher = True
        scene.collection.objects.link(floor)
        lights.append(floor)                        # goes away with them
        scene.render.threads_mode, scene.render.threads = "FIXED", 4
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 100
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    picture = bpy.data.images.load(str(path))
    while path.stat().st_size > limit:
        picture.scale(int(picture.size[0] * 0.88), int(picture.size[1] * 0.88))
        picture.save_render(str(path))
    bpy.data.images.remove(picture)
    print(f"RENDER {path.name}: {path.stat().st_size} bytes")
    delete(camera, *lights)
    for o, hidden in before.items():
        o.hide_render = hidden
