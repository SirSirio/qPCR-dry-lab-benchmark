"""The bench under the robot: a grey top on a dark frame, as in a usual laboratory. Its size is our choice; nothing depends on it."""

import json
import pathlib
import struct
import tempfile

import numpy as np
from pylabrobot.resources import Resource

from src.plr_models.common.parts import mesh

SIZE = (1500.0, 800.0, 900.0)       # mm
TOP, LEG, ASIDE = 38.0, 45.0, 60.0  # thickness of the top, width of a leg, legs from the edge
WHITE, GREY = (0.44, 0.455, 0.47), (0.36, 0.38, 0.41)


class Bench(Resource):
    def __init__(self, name: str = "bench"):
        super().__init__(name, *SIZE, category="bench")
        self.mesh = mesh(_file())


def _file() -> pathlib.Path:
    path = pathlib.Path(tempfile.gettempdir()) / "ot2-lab-bench-3.glb"
    if not path.is_file():
        new = path.with_suffix(".new")
        new.write_bytes(_glb())
        new.replace(path)
    return path


def _glb() -> bytes:
    x, y, z = SIZE
    low = z - TOP
    legs = [((a, b, 0), (a + LEG, b + LEG, low)) for a in (ASIDE, x - ASIDE - LEG) for b in (ASIDE, y - ASIDE - LEG)]
    bars = [((ASIDE, b, low - LEG), (x - ASIDE, b + LEG, low)) for b in (ASIDE, y - ASIDE - LEG)]
    bars += [((a, ASIDE, height), (a + LEG, y - ASIDE, height + LEG)) for a in (ASIDE, x - ASIDE - LEG) for height in (low - LEG, 120)]
    return boxes_as_glb([(WHITE, 0.55, [((0, 0, low), SIZE)]), (GREY, 0.45, legs + bars)])


def boxes_as_glb(parts: list) -> bytes:
    """(colour, roughness, [(low corner, high corner), ...]) in mm -> a GLB in metres, z up."""
    binary, views, accessors, primitives, materials = b"", [], [], [], []

    def add(values: np.ndarray, kind: int, shape: str, **more) -> int:
        nonlocal binary
        views.append({"buffer": 0, "byteOffset": len(binary), "byteLength": values.nbytes})
        accessors.append({"bufferView": len(views) - 1, "componentType": kind, "count": len(values), "type": shape, **more})
        binary += values.tobytes()
        return len(accessors) - 1
    for colour, rough, boxes in parts:
        points, normals = [], []
        for low, high in boxes:
            for axis in range(3):
                for side in (0, 1):
                    normal = np.eye(3)[axis] * (2 * side - 1)
                    b, c = (axis + 1) % 3, (axis + 2) % 3
                    face = []
                    for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        point = [0.0] * 3
                        point[axis], point[b], point[c] = (low, high)[side][axis], (low, high)[u][b], (low, high)[v][c]
                        face.append(point)
                    face = face if side else face[::-1]
                    points += [face[k] for k in (0, 1, 2, 0, 2, 3)]
                    normals += [normal] * 6
        points = np.array(points, "<f4") / 1000
        at = add(points, 5126, "VEC3", min=points.min(axis=0).tolist(), max=points.max(axis=0).tolist())
        lights = add(np.array(normals, "<f4"), 5126, "VEC3")
        primitives.append({"attributes": {"POSITION": at, "NORMAL": lights}, "material": len(materials)})
        linear = [*(c ** 2.2 for c in colour), 1]
        materials.append({"pbrMetallicRoughness": {"baseColorFactor": linear, "metallicFactor": 0, "roughnessFactor": rough}})
    text = json.dumps({"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
                       "meshes": [{"primitives": primitives}], "materials": materials, "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(binary)}]}).encode()
    text += b" " * (-len(text) % 4)
    return (struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(binary)) + struct.pack("<I4s", len(text), b"JSON") + text
            + struct.pack("<I4s", len(binary), b"BIN\0") + binary)
