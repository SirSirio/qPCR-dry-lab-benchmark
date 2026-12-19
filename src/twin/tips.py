"""Tips in the 3D view: cone-shaped, and carried on the channels between pick-up and drop.

The viewer draws a resource as a box unless it declares a mesh, so every tip is given one: a
cone-shaped `.glb` generated here (a collar on top, a long taper to a fine point). The shape is
ILLUSTRATIVE, drawn to the tip's own size, not taken from the maker's drawing.

The liquid handler (the chatterbox simulator) keeps the books on tips but moves nothing in the
picture, so after it picks tips up they are taken out of their spots here and mounted on the
channels' shafts, as the STAR's own driver does; dropped, they go back to their spots. The shaft's
`mount_tip` hangs a tip with its top `fitting_depth` above the shaft's end, and a tip stands in its
spot with its top `fitting_depth` above the spot, so with the shaft down at the spot nothing jumps.
"""

import json
import math
import struct
from pathlib import Path

import numpy as np
from pylabrobot.resources import Coordinate
from pylabrobot.resources.n_channel_pipettes import TipMountingShaft

DIP_MM = 3.0            # how far a tip's point goes below a well's or trough's top (illustrative)
MESH_NAME = "pcr_agent_lab_tip_cone.glb"
SIDES = 28

# (radius, height) as fractions of the tip's half-width and length, bottom to top. Illustrative:
# a fine point, a long taper, a shoulder, then the collar the shaft fits into.
PROFILE = [(0.10, 0.0), (0.22, 0.06), (0.62, 0.62), (0.80, 0.80), (0.88, 0.84),
           (1.00, 0.865), (1.00, 1.0)]
COLOUR = [0.93, 0.94, 0.96, 0.55]     # natural polypropylene: whitish, see-through

_seats: dict[str, Coordinate] = {}    # tip name -> where it stood in its spot


def cone_glb(size_xy: float, length: float) -> bytes:
    """A tip-shaped mesh as a binary glTF: metres, Z up, in the tip's own frame (its left front
    bottom corner at the origin, so its axis stands at the middle of its footprint)."""
    r_max, centre = size_xy / 2, size_xy / 2
    ring = [(r * r_max, z * length) for r, z in PROFILE]
    positions, normals, indices = [], [], []

    def add(p, n):
        positions.append(p)
        normals.append(n)
        return len(positions) - 1

    angles = [2 * math.pi * k / SIDES for k in range(SIDES)]
    for (r0, z0), (r1, z1) in zip(ring, ring[1:]):           # the sides, one band per segment
        dr, dz = r1 - r0, z1 - z0
        norm = math.hypot(dr, dz)
        nr, nz = dz / norm, -dr / norm                         # outward, in the profile's plane
        band = []
        for a in angles:
            c, s = math.cos(a), math.sin(a)
            band.append((add((centre + r0 * c, centre + r0 * s, z0), (nr * c, nr * s, nz)),
                         add((centre + r1 * c, centre + r1 * s, z1), (nr * c, nr * s, nz))))
        for k in range(SIDES):
            (a0, a1), (b0, b1) = band[k], band[(k + 1) % SIDES]
            indices += [a0, b0, a1, a1, b0, b1]
    for (r, z), up in ((ring[0], -1.0), (ring[-1], 1.0)):       # the point and the top, closed
        mid = add((centre, centre, z), (0.0, 0.0, up))
        rim = [add((centre + r * math.cos(a), centre + r * math.sin(a), z), (0.0, 0.0, up))
               for a in angles]
        for k in range(SIDES):
            pair = (rim[k], rim[(k + 1) % SIDES])
            indices += [mid, *(pair if up > 0 else pair[::-1])]

    pos = np.asarray(positions, dtype="<f4") / 1000.0          # mm -> m
    nrm = np.asarray(normals, dtype="<f4")
    idx = np.asarray(indices, dtype="<u4")
    blobs = [pos.tobytes(), nrm.tobytes(), idx.tobytes()]
    offsets = np.cumsum([0] + [len(b) for b in blobs]).tolist()
    binary = b"".join(blobs)
    doc = {
        "asset": {"version": "2.0", "generator": "PCR Agent Lab src/twin/tips.py"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": "tip"}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1}, "indices": 2,
                                    "material": 0}]}],
        "materials": [{"name": "polypropylene", "alphaMode": "BLEND", "doubleSided": True,
                       "pbrMetallicRoughness": {"baseColorFactor": COLOUR, "metallicFactor": 0.0,
                                                "roughnessFactor": 0.35}}],
        "buffers": [{"byteLength": len(binary)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": offsets[0], "byteLength": len(blobs[0]), "target": 34962},
            {"buffer": 0, "byteOffset": offsets[1], "byteLength": len(blobs[1]), "target": 34962},
            {"buffer": 0, "byteOffset": offsets[2], "byteLength": len(blobs[2]), "target": 34963}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(pos), "type": "VEC3",
             "min": pos.min(axis=0).tolist(), "max": pos.max(axis=0).tolist()},
            {"bufferView": 1, "componentType": 5126, "count": len(nrm), "type": "VEC3"},
            {"bufferView": 2, "componentType": 5125, "count": len(idx), "type": "SCALAR"}],
    }
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    binary += b"\0" * (-len(binary) % 4)
    total = 12 + 8 + len(text) + 8 + len(binary)
    return (struct.pack("<4sII", b"glTF", 2, total)
            + struct.pack("<II", len(text), 0x4E4F534A) + text
            + struct.pack("<II", len(binary), 0x004E4942) + binary)


def dress_tips(wc, folder: Path) -> None:
    """Write the cone mesh into `folder` and have every tip in the rack declare it. Call before the
    viewer starts: it reads declared meshes when it builds the scene."""
    tips = [spot.children[0] for spot in wc.tips.get_all_items() if spot.children]
    if not tips:
        return
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / MESH_NAME
    path.write_bytes(cone_glb(tips[0].get_size_x(), tips[0].get_size_z()))
    for tip in tips:
        tip.mesh = {"path": str(path.resolve()), "units": "m", "up": "Z"}


def shafts(wc) -> list[TipMountingShaft]:
    """The eight channels' tip mounting shafts, channel 0 (the back one) first."""
    found = {r.name: r for r in wc.star.get_all_children() if isinstance(r, TipMountingShaft)
             and "_pipette_channel_" in r.name}
    return [found[name] for name in sorted(found, key=lambda n: int(n.split("_")[-4]))]


def mount_tips(wc, spots, channels) -> None:
    """Take each spot's tip onto its channel's shaft (after the liquid handler picked them up)."""
    on = shafts(wc)
    for spot, ch in zip(spots, channels):
        if not spot.children or on[ch].has_tip():
            continue
        tip = spot.children[0]
        _seats[tip.name] = tip.location
        tip.unassign()
        on[ch].mount_tip(tip)


def return_tips(wc, spots, channels) -> None:
    """Put each channel's tip back in its spot (after the liquid handler dropped them)."""
    on = shafts(wc)
    for spot, ch in zip(spots, channels):
        if not on[ch].has_tip() or spot.children:
            continue
        tip = on[ch].release_tip()
        seat = _seats.pop(tip.name, None) or Coordinate(
            (spot.get_size_x() - tip.get_size_x()) / 2, (spot.get_size_y() - tip.get_size_y()) / 2,
            tip.fitting_depth - tip.get_size_z())
        spot.assign_child_resource(tip, location=seat)
