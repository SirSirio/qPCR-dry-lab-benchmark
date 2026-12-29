"""Few materials for many colours. Runs inside Blender, for build.py and build_arm.py.

A graphics card gets one order for each material of each part, and the parts of the arm that move had more than 300 together. Here the colour goes into
the corners of the faces, and a part needs only as many materials as it has kinds of surface: matt, satin, metal, and lamps that shine.
"""

import blender_tools as bt
import bpy
from mathutils import Matrix, Vector

KINDS = {"matt": (0.0, 0.50, 0.6), "satin": (1.0, 0.22, 1.0), "metal": (0.80, 0.27, 1.0)}         # metallic, roughness, shine
SATIN = {"sleeve_black", "motor_black", "spindle_black"}      # black, and only the light makes one stripe along it, as the photos show
LAYER = "colour"


def _kind(name):
    _, metallic, _, opacity, glow = bt.PALETTE[name]
    if opacity < 1:
        raise ValueError(f"{name}: glass keeps a material of its own")
    if glow:
        return name                         # a lamp stays as it is
    return "satin" if name in SATIN else "metal" if metallic > 0.2 else "matt"


def _material(kind):
    found = bpy.data.materials.get(kind)
    if found:
        return found
    metallic, roughness, shine = KINDS[kind]
    bt.paint(kind, (1, 1, 1), metallic, roughness, shine=shine)
    made = bt.material(kind)
    shader = next(n for n in made.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    colour = made.node_tree.nodes.new("ShaderNodeVertexColor")
    colour.layer_name = LAYER
    made.node_tree.links.new(colour.outputs["Color"], shader.inputs["Base Color"])
    return made


def _recolour(whole):
    """The colour of each face goes to its corners, and the face gets one of the few materials."""
    old = [material.name for material in whole.data.materials]
    kinds = [_kind(paint) for paint in old]
    new = sorted(set(kinds))
    layer = whole.data.color_attributes.new(LAYER, "FLOAT_COLOR", "CORNER")
    slots = []
    for face in whole.data.polygons:
        colour = (*bt.PALETTE[old[face.material_index]][0], 1)
        for corner in face.loop_indices:
            layer.data[corner].color = colour
        slots.append(new.index(kinds[face.material_index]))
    whole.data.materials.clear()
    for kind in new:
        whole.data.materials.append(_material(kind) if kind in KINDS else bt.material(kind))
    whole.data.polygons.foreach_set("material_index", slots)


def export(name, things, path, origin=(0, 0, 0)):
    """`export` of blender_tools, with the colours in the corners. That one makes a new mesh and would lose them, so the last steps are here once more."""
    whole = bt.finish(bt.join(name, [bt.copy(thing) for thing in things]))
    _recolour(whole)
    out = whole.copy()
    out.data = whole.data.copy()
    whole.name = f"{name}_drawn"
    out.name = out.data.name = name
    bpy.context.scene.collection.objects.link(out)
    out.data.transform(Matrix.Scale(bt.MM, 4) @ Matrix.Translation(-Vector(origin)))
    bpy.ops.object.select_all(action="DESELECT")
    out.select_set(True)
    bpy.context.view_layer.objects.active = out
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=False, export_animations=False, export_texcoords=False,
                              export_materials="EXPORT", export_extras=False, export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
                              export_draco_position_quantization=14, export_draco_normal_quantization=10, export_draco_color_quantization=10)
    low, high = bt.bounds(whole)
    print(f"EXPORT {path.name}: {path.stat().st_size} bytes, {bt.triangles(out)} triangles, {len(out.data.materials)} materials, "
          f"size {[round(h - l, 1) for l, h in zip(low, high)]}")
    bt.delete(out)
    for thing in things:
        thing.hide_render = True            # the joined copy is what is drawn
    return whole
