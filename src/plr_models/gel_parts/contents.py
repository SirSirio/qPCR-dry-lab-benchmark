"""Visible liquid: the shape that so much of it takes in a tube, a well or a tip, written as a small GLB when it is needed.

PyLabRobot's viewer colours a whole tube by its volume and knows one colour. Here the liquid is a thing of its own in the tube: a child
resource with the right height and colour. The viewer remembers what a resource looks like by its name, so every new level is a new resource.
"""

import hashlib
import json
import math
import pathlib
import struct
import tempfile
from array import array
from typing import List, Optional, Sequence, Tuple

from pylabrobot.resources import Resource

from ..common.parts import mesh

Colour = Tuple[float, float, float]         # as a colour picker shows it, 0 to 1
FOLDER = pathlib.Path(tempfile.gettempdir()) / "plr_gel_parts"
CLEAR = (0.80, 0.90, 0.96)                  # a sample without dye: water in a clear tube
SIDES = 10
GLOW = 0.30                                 # light goes through a dye in a clear tube, and the viewer does not know that: so it shines a little itself
GAP = 0.04                                  # mm between the liquid and the wall, so that the two surfaces do not flicker


def height_of(volume: float, profile: Sequence[Tuple[float, float]]) -> float:
    """How high so much liquid (uL) stands in a round hole. `profile`: (radius, height above the floor), from the bottom up, in mm."""
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        piece = _cone(r0, r1, z1 - z0)
        if volume <= piece:
            low, high = 0.0, 1.0
            for _ in range(30):
                part = (low + high) / 2
                if _cone(r0, r0 + (r1 - r0) * part, (z1 - z0) * part) < volume:
                    low = part
                else:
                    high = part
            return z0 + (z1 - z0) * high
        volume -= piece
    return profile[-1][1]


def volume_of(height: float, profile: Sequence[Tuple[float, float]]) -> float:
    """The other way round: uL up to this height."""
    whole = 0.0
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        if height <= z0:
            break
        part = min((height - z0) / (z1 - z0), 1) if z1 > z0 else 1
        whole += _cone(r0, r0 + (r1 - r0) * part, (z1 - z0) * part)
    return whole


def _cone(r0: float, r1: float, height: float) -> float:
    return math.pi * height / 3 * (r0 * r0 + r0 * r1 + r1 * r1)


def radius_at(z: float, profile) -> float:
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        if z <= z1:
            return r0 + (r1 - r0) * ((z - z0) / (z1 - z0) if z1 > z0 else 1)
    return profile[-1][0]


class Contents(Resource):
    """What is in a tube, a well or a tip now. Made by `Shown`, never by hand."""

    def __init__(self, name: str, size_x: float, size_y: float, size_z: float, category: str = "liquid", model: Optional[str] = None):
        super().__init__(name, size_x, size_y, size_z, category=category, model=model)
        self.appearance = {"color": 0x3A6FB0}
        if model and (FOLDER / f"{model}.glb").is_file():
            self.mesh = mesh(FOLDER / f"{model}.glb")


def round_column(name: str, layers: Sequence[Tuple[float, Optional[Colour]]], profile, middle: float) -> Contents:
    """Liquid in a round hole, from the bottom up: [(uL, colour or None for air), ...]. `middle`: where its axis is, in x and y (mm)."""
    pieces, volume = [], 0.0
    for part, colour in layers:
        low, high = height_of(volume, profile), height_of(volume + part, profile)
        volume += part
        if colour is None or high - low < 1e-3:
            continue
        levels = [low, *[z for _, z in profile if low < z < high], high]
        pieces.append((colour, _turned([(max(radius_at(z, profile) - GAP, 0.05), z) for z in levels], middle)))
    return _thing(name, pieces, 2 * middle, 2 * middle, max(height_of(volume, profile), 0.1))


def block(name: str, size: Tuple[float, float, float], colour: Colour, spilled: float = 0) -> Contents:
    """Liquid in a well with four walls, as in a gel. `spilled`: so many mm around the well the gel is wet, too."""
    x, y, z = size
    pieces = [(colour, _box((GAP, GAP, 0), (x - GAP, y - GAP, z)))]
    if spilled:
        pieces.append((colour, _box((-spilled, -spilled, z + 0.12), (x + spilled, y + spilled, z + 0.3))))
    return _thing(name, pieces, x, y, z, glow=0)


def _box(low, high):
    corners = [(a, b, c) for c in (low[2], high[2]) for a, b in ((low[0], low[1]), (high[0], low[1]), (high[0], high[1]), (low[0], high[1]))]
    points, normals, faces = [], [], []
    for face, normal in (((3, 2, 1, 0), (0, 0, -1)), ((4, 5, 6, 7), (0, 0, 1)), ((0, 1, 5, 4), (0, -1, 0)), ((1, 2, 6, 5), (1, 0, 0)),
                         ((2, 3, 7, 6), (0, 1, 0)), ((3, 0, 4, 7), (-1, 0, 0))):
        first = len(points)
        points += [corners[i] for i in face]
        normals += [normal] * 4
        faces += [first, first + 1, first + 2, first, first + 2, first + 3]
    return points, normals, faces


def _turned(outline: List[Tuple[float, float]], middle: float):
    """A closed body from (radius, height) pairs."""
    points, normals, faces = [], [], []
    around = [(math.cos(2 * math.pi * k / SIDES), math.sin(2 * math.pi * k / SIDES)) for k in range(SIDES)]
    for (r0, z0), (r1, z1) in zip(outline, outline[1:]):
        length = math.hypot(r1 - r0, z1 - z0) or 1
        out, up = (z1 - z0) / length, (r0 - r1) / length
        first = len(points)
        for c, s in around:
            points += [(middle + r0 * c, middle + r0 * s, z0), (middle + r1 * c, middle + r1 * s, z1)]
            normals += [(c * out, s * out, up)] * 2
        for k in range(SIDES):
            a, b = first + 2 * k, first + 2 * ((k + 1) % SIDES)
            faces += [a, b, b + 1, a, b + 1, a + 1]
    for (r, z), up in ((outline[-1], 1),):                       # nobody sees the lower end
        first = len(points)
        points += [(middle + r * c, middle + r * s, z) for c, s in around]
        normals += [(0, 0, up)] * SIDES
        for k in range(1, SIDES - 1):
            faces += [first, first + k + (up < 0), first + k + (up > 0)]
    return points, normals, faces


def _thing(name: str, pieces, x: float, y: float, z: float, glow: float = GLOW) -> Contents:
    pieces = [([round(c * 32) / 32 for c in colour], shape) for colour, shape in pieces]     # so that equal liquids share one file
    said = json.dumps([glow, *[[c, [[round(v, 3) for v in p] for p in shape[0]]] for c, shape in pieces]])
    red, green, blue = (round(255 * c) for c in pieces[-1][0]) if pieces else (255, 255, 255)
    model = "liquid_" + hashlib.sha256(said.encode()).hexdigest()[:16]
    path = FOLDER / f"{model}.glb"
    if not path.is_file():
        FOLDER.mkdir(exist_ok=True)
        new = path.with_suffix(f".{id(pieces)}.new")
        new.write_bytes(_glb(pieces, glow))
        new.replace(path)                                                                   # never half a file for a second program
    made = Contents(name, x, y, z, model=model)
    made.appearance = {"color": red * 65536 + green * 256 + blue}       # for the box that the viewer draws from far away
    return made


def _glb(pieces, glow: float) -> bytes:
    binary, views, accessors, primitives, materials = b"", [], [], [], []

    def add(values, kind: str, shape: str, count: int, **more) -> int:
        nonlocal binary
        data = array(kind, values).tobytes()
        views.append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(data)})
        accessors.append({"bufferView": len(views) - 1, "componentType": 5126 if kind == "f" else 5125, "count": count, "type": shape, **more})
        binary += data
        return len(accessors) - 1

    for colour, (points, normals, faces) in pieces:
        metres = [[v / 1000 for v in p] for p in points]
        low, high = ([f(p[i] for p in metres) for i in range(3)] for f in (min, max))
        at = add([v for p in metres for v in p], "f", "VEC3", len(points), min=low, max=high)
        out = add([v for n in normals for v in n], "f", "VEC3", len(normals))
        corners = add(faces, "I", "SCALAR", len(faces))
        primitives.append({"attributes": {"POSITION": at, "NORMAL": out}, "indices": corners, "material": len(materials)})
        linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in colour]
        materials.append({"name": "liquid", "pbrMetallicRoughness": {"baseColorFactor": [*linear, 1], "metallicFactor": 0, "roughnessFactor": 0.15},
                          "emissiveFactor": [c * glow for c in linear]})
    text = json.dumps({"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": "liquid"}],
                       "meshes": [{"primitives": primitives}] if primitives else [], "materials": materials, "accessors": accessors,
                       "bufferViews": views, "buffers": [{"byteLength": len(binary)}]}).encode()
    text += b" " * (-len(text) % 4)
    return (struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(binary)) + struct.pack("<I4s", len(text), b"JSON") + text
            + struct.pack("<I4s", len(binary), b"BIN\0") + binary)


class Shown:
    """For a tube, a well or a tip that shows what is in it. Goes before PyLabRobot's class: `class PcrTube(Shown, Well)`.

    PyLabRobot counts the volume; when it changes, the picture follows. `colour` is ours: set it when something else is poured in.
    """
    STEP = 0.5                              # uL: smaller changes are not worth a new shape
    colour: Colour = CLEAR
    _seen: Tuple = ()                       # the layers in the picture

    def serialize(self) -> dict:
        """The viewer paints a white block into everything that has a number as `max_volume`, over our tube and its liquid. A text it leaves alone."""
        data = super().serialize()
        return {**data, "max_volume": str(data["max_volume"])} if "max_volume" in data else data

    def _shape(self, name: str, layers) -> Contents:
        raise NotImplementedError

    def _watch(self) -> None:
        self.tracker.register_callback(self._follow)

    def _follow(self) -> None:
        self.show([(self.tracker.volume, self.colour)])

    def set_contents(self, volume: float, colour: Colour) -> None:
        """Volume and colour together."""
        if not 0 <= volume <= self.max_volume:
            raise ValueError(f"{self.name} holds 0 to {self.max_volume:g} uL, not {volume:g}")
        self.colour = tuple(colour)
        self.tracker.set_volume(volume)

    def serialize_state(self) -> dict:
        """The colour and the layers belong to the state, as the volume does."""
        return {**super().serialize_state(), "colour": list(self.colour), "layers": [[volume, colour and list(colour)] for volume, colour in self._seen]}

    def load_state(self, state: dict) -> None:
        own = {key: state[key] for key in ("colour", "layers") if key in state}
        super().load_state({key: value for key, value in state.items() if key not in own})
        self.colour = tuple(own.get("colour", self.colour))
        if "layers" in own:
            self._seen = ()                 # what is in the picture may come from a file, and nobody knows its layers
            self.show([(volume, colour and tuple(colour)) for volume, colour in own["layers"]])

    def show(self, layers: Sequence[Tuple[float, Optional[Colour]]]) -> None:
        """Only the picture: [(uL, colour or None for air), ...] from the bottom up. PyLabRobot's own count of the volume stays as it is."""
        layers = [(round(volume / self.STEP) * self.STEP if len(layers) == 1 and volume > self.STEP else volume, colour)
                  for volume, colour in layers if volume > 0.05]
        seen = tuple((round(volume, 2), colour) for volume, colour in layers)
        if seen == self._seen and (seen or not any(isinstance(child, Contents) for child in self.children)):
            return
        self._seen = seen
        for old in [child for child in self.children if isinstance(child, Contents)]:
            old.unassign()
        if any(colour for _, colour in layers):
            self._count = getattr(self, "_count", 0) + 1
            self.assign_child_resource(self._shape(f"{self.name}_liquid_{self._count}", layers), self._floor())
