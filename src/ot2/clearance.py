"""Would the pipette hit something? Every move is looked at before it begins, along its whole way.

Everything on the deck is seen as from above: for each spot of the deck (a square of 0.25 mm) how high the highest surface is. A tube is then a hole
with the shape of its inside, and a gel well a slot. The pipette with its nozzles and tips is seen as from below: for each spot how low its
lowest surface is. Both come from the 3D models themselves, so what is drawn is what is checked. The pipette only moves without turning, so on
its way one picture slides over the other, and the smallest distance in height tells whether they meet.

What this cannot see: something that reaches under a roof, and how far a tip is from the side wall of a tube. Neither happens on this deck.

The findings are those of src/plr_collisions, so the report and the red and orange boxes in the viewer are the same.
"""

import json
import math
import pathlib
import struct
from dataclasses import dataclass, field

import numpy as np
from pylabrobot.resources import Container, Resource, TipRack, TipSpot, Trash

from src.plr_collisions.boxes import Box
from src.plr_collisions.check import Finding

GRID = 0.25             # mm
STEP = 0.5              # mm of one step of the way
TOUCH = 0.5             # mm: so deep two things may overlap and still only touch. A calibration is not more exact
MARGIN = 2.0            # mm: a nozzle without a tip that comes nearer than this is "very close": PyLabRobot's own number, `empty_nozzle_clearance`
FAR_UP, NOTHING = 1e6, -1e6


class CollisionAhead(RuntimeError):
    """The move was not begun."""

    def __init__(self, finding: Finding, text: str):
        super().__init__(text)
        self.finding = finding


# ---- shapes

def triangles(path) -> np.ndarray:
    """All triangles of a GLB in mm, n x 3 x 3, as it is drawn: z up, metres."""
    data = pathlib.Path(path).read_bytes()
    length, = struct.unpack("<I", data[12:16])
    scene, binary = json.loads(data[20:20 + length]), data[20 + length + 8:]
    kinds = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
    wide = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}

    def read(index: int) -> np.ndarray:
        accessor = scene["accessors"][index]
        view = scene["bufferViews"][accessor["bufferView"]]
        kind, count = np.dtype(kinds[accessor["componentType"]]), wide[accessor["type"]]
        begin, stride = view.get("byteOffset", 0) + accessor.get("byteOffset", 0), view.get("byteStride") or kind.itemsize * count
        raw = np.frombuffer(binary, "u1", offset=begin, count=stride * (accessor["count"] - 1) + kind.itemsize * count)
        rows = np.lib.stride_tricks.as_strided(raw, (accessor["count"], kind.itemsize * count), (stride, 1))
        return np.ascontiguousarray(rows).view(kind).reshape(accessor["count"], count)
    found = []

    def walk(index: int, above: np.ndarray) -> None:
        node = scene["nodes"][index]
        here = above @ _matrix(node)
        for piece in scene["meshes"][node["mesh"]]["primitives"] if "mesh" in node else ():
            if piece.get("mode", 4) != 4:
                continue
            points = read(piece["attributes"]["POSITION"]).astype(float)
            points = (points @ here[:3, :3].T + here[:3, 3]) * 1000
            order = read(piece["indices"]).reshape(-1) if "indices" in piece else np.arange(len(points))
            found.append(points[order.astype(int)].reshape(-1, 3, 3))
        for child in node.get("children", ()):
            walk(child, here)
    for root in scene["scenes"][scene.get("scene", 0)].get("nodes", ()):
        walk(root, np.eye(4))
    return np.concatenate(found) if found else np.zeros((0, 3, 3))


def _matrix(node: dict) -> np.ndarray:
    if "matrix" in node:
        return np.array(node["matrix"], float).reshape(4, 4).T
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    turn = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    whole = np.eye(4)
    whole[:3, :3] = turn * np.array(node.get("scale", (1, 1, 1)))
    whole[:3, 3] = node.get("translation", (0, 0, 0))
    return whole


def points_on(shape: np.ndarray, apart: float) -> np.ndarray:
    """Points on all triangles, nowhere farther than `apart` from each other."""
    if not len(shape):
        return np.zeros((0, 3))
    longest = np.sqrt(((shape - np.roll(shape, 1, axis=1))[:, :, :2] ** 2).sum(axis=2)).max(axis=1)       # seen from above
    parts = np.maximum(np.ceil(longest / apart).astype(int), 1)
    found = []
    for count in np.unique(parts):
        i, j = np.meshgrid(np.arange(count + 1), np.arange(count + 1), indexing="ij")
        keep = i + j <= count
        a, b = i[keep] / count, j[keep] / count
        weights = np.stack((1 - a - b, a, b), axis=1)
        those = shape[parts == count]
        for some in np.array_split(those, max(1, len(those) * len(weights) // 2_000_000)):
            found.append((weights[None] @ some).reshape(-1, 3))
    return np.concatenate(found)


_meshes: dict[str, np.ndarray] = {}


def shape_of(resource: Resource, root: Resource) -> np.ndarray | None:
    """The drawn triangles of one resource in the frame of `root`; None if it has no model."""
    mesh = getattr(resource, "mesh", None) or package_mesh(resource)
    if not isinstance(mesh, dict) or "path" not in mesh:
        return None
    path = str(mesh["path"])
    if path not in _meshes:
        scale = {"m": 1.0, "cm": 0.01, "mm": 0.001}[mesh.get("units", "mm")]
        found = triangles(path) * scale
        if mesh.get("up", "Y") == "Y":
            found = np.stack((found[..., 0], -found[..., 2], found[..., 1]), axis=-1)
        _meshes[path] = found
    corner = resource.get_location_wrt(root)
    turn = np.array(resource.get_absolute_rotation().get_rotation_matrix())
    before = np.array(root.get_absolute_rotation().get_rotation_matrix())
    return _meshes[path] @ (before.T @ turn).T + np.array([corner.x, corner.y, corner.z])


def package_mesh(resource: Resource) -> dict | None:
    """PyLabRobot draws a resource with a file of its own package when it has one with the name of the model."""
    from pylabrobot.visualizer3D.server import FILTER_SUFFIX, PACKAGE_ROOT, _models_on_disk
    known, name = _models_on_disk(PACKAGE_ROOT), str(resource.model or "")
    path = known.get(name) or (known.get(name[:-len(FILTER_SUFFIX)]) if name.endswith(FILTER_SUFFIX) else None)
    return {"path": path, "units": "m", "up": "Z"} if path else None


@dataclass
class Picture:
    """A map of heights: the square [i, j] is at x = `x` + i * GRID. `who`: the number of the thing in `names`."""
    x: float
    y: float
    height: np.ndarray
    who: np.ndarray
    names: list[str] = field(default_factory=list)


def _squares(points: np.ndarray, x: float, y: float, shape: tuple[int, int]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    i, j = np.round((points[:, 0] - x) / GRID).astype(int), np.round((points[:, 1] - y) / GRID).astype(int)
    good = (i >= 0) & (j >= 0) & (i < shape[0]) & (j < shape[1])
    return i[good], j[good], points[good, 2]


class Surface:
    """All that stands on the deck, from above. Tips in racks are extra, because they go."""

    def __init__(self, deck: Resource, name=lambda name: name, leave_out=()):
        self.deck, self.name = deck, name
        wide, deep = int(deck.get_size_x() / GRID) + 1, int(deck.get_size_y() / GRID) + 1
        self.map = Picture(0.0, 0.0, np.full((wide, deep), 0.0, np.float32), np.zeros((wide, deep), np.int16), ["the deck"])
        self._draw(deck, {id(one) for one in leave_out})
        self.top = float(self.map.height.max())

    def _draw(self, resource: Resource, leave_out: set[int]) -> None:
        for child in resource.children:
            if id(child) in leave_out or isinstance(child, TipSpot):
                continue
            shape = shape_of(child, self.deck)
            if shape is not None:
                self._add(points_on(shape, GRID), child.name)
            elif isinstance(child, Container) and not isinstance(child, Trash) and child.max_volume:
                self._hollow(child)
            elif isinstance(child, Trash):
                self._trash(child)
            elif min(child.get_size_x(), child.get_size_y(), child.get_size_z()) > 0.2 and (child.category != "resource_holder"):
                self._block(child)
            self._draw(child, leave_out)

    def _add(self, points: np.ndarray, name: str) -> None:
        i, j, z = _squares(points, 0, 0, self.map.height.shape)
        if not len(z):
            return
        new = np.full(self.map.height.shape, NOTHING, np.float32) if len(z) > 200_000 else None
        number = self._number(name)
        if new is not None:
            np.maximum.at(new, (i, j), z)
            higher = new > self.map.height
            self.map.height[higher], self.map.who[higher] = new[higher], number
            return
        order = np.argsort(z)
        i, j, z = i[order], j[order], z[order]
        higher = z > self.map.height[i, j]
        self.map.height[i[higher], j[higher]] = z[higher]              # the highest comes last, and stays
        self.map.who[i[higher], j[higher]] = number

    def _number(self, name: str) -> int:
        self.map.names.append(self.name(name))
        return len(self.map.names) - 1

    def _part(self, thing: Resource) -> tuple[slice, slice, float, float]:
        low, high = thing.get_location_wrt(self.deck), thing.get_location_wrt(self.deck, "r", "b", "t")
        return slice(math.ceil(low.x / GRID), math.floor(high.x / GRID) + 1), slice(math.ceil(low.y / GRID), math.floor(high.y / GRID) + 1), low.z, high.z

    def _block(self, thing: Resource) -> None:
        a, b, _, top = self._part(thing)
        if isinstance(thing, TipRack):                          # without a model nobody knows its holes, only that the tips stand on this height
            top = min(spot.get_location_wrt(self.deck).z for spot in thing.get_all_items())
        part = self.map.height[a, b]
        higher = part < top
        part[higher] = top
        self.map.who[a, b][higher] = self._number(thing.name)

    def _hollow(self, thing: Container) -> None:
        """A tube or a well without a model: all of its inside is free."""
        a, b, low, _ = self._part(thing)
        self.map.height[a, b] = low + (thing._material_z_thickness or 0)
        self.map.who[a, b] = self._number(thing.name)

    def _trash(self, thing: Trash) -> None:
        a, b, _, top = self._part(thing)
        self.map.height[a, b] = np.maximum(self.map.height[a, b], top)
        self.map.who[a, b] = self._number("trash")


class Tool:
    """What moves, from below; the place 0, 0, 0 is the lower end of the nozzle at the back."""

    def __init__(self, points: list[tuple[str, np.ndarray]]):
        every = np.concatenate([some for _, some in points])
        low, high = np.floor(every[:, :2].min(axis=0) / GRID) * GRID, every[:, :2].max(axis=0)
        shape = tuple(int(round(n)) + 2 for n in (high - low) / GRID)
        self.map = Picture(low[0], low[1], np.full(shape, FAR_UP, np.float32), np.zeros(shape, np.int16), [name for name, _ in points])
        for number, (_, some) in enumerate(points):
            i, j, z = _squares(some, low[0], low[1], shape)
            order = np.argsort(-z)
            i, j, z = i[order], j[order], z[order]
            lower = z < self.map.height[i, j]
            self.map.height[i[lower], j[lower]] = z[lower]
            self.map.who[i[lower], j[lower]] = number
        self.map.height[self.map.height > FAR_UP / 2] = np.inf
        self.lowest = float(self.map.height.min())


class Clearance:
    """`names`: name of a resource -> what people call it."""

    def __init__(self, world, name=lambda name: name):
        self.world, self.name = world, name
        self.surface = Surface(world.deck, name, leave_out=[tip for spot, *_ in world.spots() for tip in [spot.tip]])
        self.findings: list[Finding] = []
        self.told: list[dict] = []
        self.step = lambda: None                # the number of the step that runs
        self.during = lambda: ""                # what the robot does just now, in words
        self.time = lambda: 0.0
        self.tell = lambda said: None
        self.stop_at_collision = True
        self.checks = 0
        self._bodies: dict[str, list] = {}
        self._tools: dict[tuple, Tool] = {}
        self._tip_shapes: dict[str, np.ndarray] = {}

    # ---- what moves

    def _body(self, model, pipette) -> list[tuple[str, np.ndarray]]:
        """The pipette as it is drawn, with its nozzles, seen from the back nozzle."""
        if pipette.mount not in self._bodies:
            self._bodies[pipette.mount] = [(name, points_on(shape, GRID)) for name, shape in model_parts(model, pipette.mount)]
        return self._bodies[pipette.mount]

    def _tip(self, tip) -> np.ndarray:
        """Its middle at 0, 0 and its upper end at 0."""
        key = f"{tip.model} {tip.get_size_z()}"
        if key not in self._tip_shapes:
            shape = None
            if tip.parent is not None:
                shape = shape_of(tip, tip)
            if shape is None or not len(shape):
                self._tip_shapes[key] = cone(tip.get_size_z())
            else:
                self._tip_shapes[key] = points_on(shape - np.array([tip.get_size_x() / 2, tip.get_size_y() / 2, tip.get_size_z()]), GRID / 2)
        return self._tip_shapes[key]

    def tool(self, machine, pipette) -> Tool:
        key = (pipette.mount, *sorted(pipette.tips))
        if key not in self._tools:
            from . import speeds
            parts = list(self._body(machine.model, pipette))
            for k, tip in pipette.tips.items():
                parts.append((f"the tip on nozzle {k + 1}", self._tip(tip) + np.array([0, -9.0 * k, speeds.TIP_OVERLAP])))
            self._tools[key] = Tool(parts)
        return self._tools[key]

    # ---- the way

    def look(self, machine, pipette, move, taking=()) -> None:
        """Raises CollisionAhead before a contact. `taking`: spots whose tips the nozzles go into."""
        self.checks += 1
        tool = self.tool(machine, pipette)
        highest = max([self.surface.top, *(top for *_, top in self.world.spots())])
        if min(move.start[2], move.end[2]) + tool.lowest > highest + MARGIN:
            return                                      # far above everything
        sideways = math.hypot(move.end[0] - move.start[0], move.end[1] - move.start[1])
        steps = np.linspace(0, 1, max(math.ceil(sideways / STEP), 1) + 1) if sideways > 1e-6 else np.array([1.0 if move.end[2] < move.start[2] else 0.0])
        nearest: dict[tuple[str, str], tuple] = {}
        for share in steps:
            x, y, z = (a + (b - a) * share for a, b in zip(move.start, move.end))
            for gap, part, thing, at in self._gaps(tool, x, y, z, taking):
                if (part, thing) not in nearest or gap < nearest[part, thing][0]:
                    nearest[part, thing] = gap, at, share, (x, y, z)
        for (part, thing), (gap, at, share, where) in sorted(nearest.items(), key=lambda pair: pair[1][0]):
            is_tip = part.startswith("the tip")
            if gap < -TOUCH:
                self._found(machine, pipette, move, "collision", part, thing, at, gap, share, where)
            elif not is_tip and gap < MARGIN:
                self._found(machine, pipette, move, "touches" if gap <= 0.05 else "very close", part, thing, at, gap, share, where)

    def _gaps(self, tool: Tool, x: float, y: float, z: float, taking) -> list[tuple]:
        """For the things under the pipette: how much air there is, or, below 0, how deep they would meet."""
        found = []
        across, along = tool.map.height.shape
        i, j = int(round((x + tool.map.x) / GRID)), int(round((y + tool.map.y) / GRID))
        a, b = max(i, 0), max(j, 0)
        c, d = min(i + across, self.surface.map.height.shape[0]), min(j + along, self.surface.map.height.shape[1])
        if a < c and b < d:
            ground = self.surface.map.height[a:c, b:d]
            mine = tool.map.height[a - i:c - i, b - j:d - j]
            gap = mine + z - ground
            close = gap < MARGIN
            if close.any():
                pairs = tool.map.who[a - i:c - i, b - j:d - j][close].astype(int) * 100_000 + self.surface.map.who[a:c, b:d][close]
                gaps, squares = gap[close], np.argwhere(close)
                for pair in np.unique(pairs):
                    those = pairs == pair
                    k = int(np.flatnonzero(those)[gaps[those].argmin()])
                    ix, iy = squares[k]
                    found.append((float(gaps[k]), tool.map.names[pair // 100_000], self.surface.map.names[pair % 100_000],
                                  ((a + ix) * GRID, (b + iy) * GRID, float(ground[ix, iy]))))
        ignore = {id(spot) for spot in taking}
        for spot, tip_x, tip_y, top in self.world.spots():
            if id(spot) in ignore or top + MARGIN < z + tool.lowest:
                continue
            half = 3.0
            low_x, low_y = tip_x - half - x - tool.map.x, tip_y - half - y - tool.map.y
            p, q = int(low_x / GRID), int(low_y / GRID)
            r, s = p + int(2 * half / GRID), q + int(2 * half / GRID)
            if r <= 0 or s <= 0 or p >= across or q >= along:
                continue
            part = tool.map.height[max(p, 0):r, max(q, 0):s]
            if part.size and part.min() + z - top < MARGIN:
                ix, iy = np.unravel_index(part.argmin(), part.shape)
                who = tool.map.who[max(p, 0):r, max(q, 0):s][ix, iy]
                rack = self.name(spot.parent.name)
                found.append((float(part.min() + z - top), tool.map.names[who], f"the tip {spot.get_identifier()} of {rack}", (tip_x, tip_y, top)))
        return found

    # ---- the report

    def _found(self, machine, pipette, move, kind, part, thing, at, gap, share, where) -> None:
        corner = self.world.deck.get_absolute_location()
        place = (corner.x + at[0], corner.y + at[1], corner.z + at[2])
        size = 9.0 if part.startswith("the tip") else 14.0
        mine = Box(part, place[0], place[1], place[2] + max(gap, 0) + 15, (size, size, 30.0))
        theirs = Box(thing, place[0], place[1], place[2] - 6, (16.0, 16.0, 12.0))
        stop = 1.0 if kind != "collision" else max(0.0, share - (MARGIN + abs(gap)) / max(move.length, 1e-6))
        finding = Finding(kind, part, thing, place, depth=max(0.0, -gap), gap=max(0.0, gap), when=float(share), stop=stop, boxes=(mine, theirs))
        spot = f"at x {at[0] - self.world.deck.slot_locations[0].x:.1f}, y {at[1] - self.world.deck.slot_locations[0].y:.1f}, height {at[2]:.1f} mm"
        what = {"collision": f"{part} would go {-gap:.1f} mm into {thing}", "touches": f"{part} touches {thing}",
                "very close": f"{part} comes very close to {thing}: {gap:.1f} mm"}[kind]
        text = f"{what} {spot}, at lab time {clock_text(self.time())}, while: {self.during()}"
        known = next((k for k, one in enumerate(self.findings) if (one.part, one.thing, one.kind) == (part, thing, kind)), None)
        if known is None:
            said = {"t": round(self.time(), 1), "kind": kind, "part": part, "thing": thing, "gap": round(gap, 2), "step": self.step(), "text": text}
            self.findings.append(finding)
            self.told.append(said)
            self.tell(said)
        if kind == "collision" and self.stop_at_collision:
            raise CollisionAhead(finding, text)

    def text(self, finding: Finding) -> str:
        return self.told[self.findings.index(finding)]["text"]

    def step_of(self, finding: Finding) -> int | None:
        return self.told[self.findings.index(finding)]["step"]


def clock_text(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02}"


def cone(length: float) -> np.ndarray:
    """A tip without a model: thin below, 5 mm wide above. Its middle at 0, 0 and its upper end at 0."""
    found = []
    for z, radius in ((0, 0.35), (12, 0.9), (22, 1.7), (length - 12, 2.4), (length, 2.7)):
        for r in np.arange(0, radius + GRID, GRID):
            angles = np.linspace(0, 2 * np.pi, max(int(2 * np.pi * r / GRID), 1), endpoint=False)
            found.append(np.stack((r * np.cos(angles), r * np.sin(angles), np.full_like(angles, z - length)), axis=1))
    return np.concatenate(found)


def model_parts(model, mount: str) -> list[tuple[str, np.ndarray]]:
    """The drawn parts of the pipette on this mount: name, and its triangles seen from the lower end of the nozzle at the back."""
    if hasattr(model, "clearance_parts"):
        return model.clearance_parts(mount)
    raise NotImplementedError
